import "@project-chip/matter-node.js";
import { MatterServer, CommissioningServer } from "@project-chip/matter.js";
import { Aggregator, Device, DeviceTypes } from "@project-chip/matter.js/device";
import { BooleanStateCluster, BridgedDeviceBasicInformationCluster, ClusterServer, createDefaultIdentifyClusterServer } from "@project-chip/matter.js/cluster";
import fs from "fs";
import path from "path";
import { spawn, execSync } from "child_process";
import { StorageManager, StorageBackendDisk } from "@project-chip/matter-node.js/storage";
import { loadOrCreateCommissioningCredentials } from "./commissioning_credentials.js";
import { SIGNALS, createSignalEngine, readSignalValues } from "./matter_signals.js";

const PAIRING_FILE = "/var/www/html/ramdisk/matter_pairing.json";
const STATUS_FILE = "/var/www/html/ramdisk/matter_bridge_status.json";
let lastStatusWriteMs = null;

function writeMatterStatus(isCommissioned) {
    const now = Date.now();
    if (lastStatusWriteMs !== null && now >= lastStatusWriteMs && now - lastStatusWriteMs < 60000) return;
    const tmp = `${STATUS_FILE}.${process.pid}.tmp`;
    try {
        fs.writeFileSync(tmp, JSON.stringify({schema: "e3dc_matter_bridge_status_v1", timestamp: now / 1000,
            isCommissioned: Boolean(isCommissioned)}), {encoding: "utf-8", mode: 0o640});
        fs.renameSync(tmp, STATUS_FILE);
        fs.chmodSync(STATUS_FILE, 0o640);
        lastStatusWriteMs = now;
    } catch (error) {
        try { if (fs.existsSync(tmp)) fs.unlinkSync(tmp); } catch (_) {}
        console.error("Matter-Dienststatus konnte nicht lokal gespeichert werden.");
    }
}

function writePairingData(data) {
    const tmp = `${PAIRING_FILE}.${process.pid}.tmp`;
    try {
        fs.writeFileSync(tmp, JSON.stringify(data), { encoding: "utf-8", mode: 0o640 });
        fs.renameSync(tmp, PAIRING_FILE);
        fs.chmodSync(PAIRING_FILE, 0o640);
    } catch (error) {
        try { if (fs.existsSync(tmp)) fs.unlinkSync(tmp); } catch (_) {}
        console.error("Matter-Kopplungsstatus konnte nicht lokal gespeichert werden.");
    }
}

// QR-Code mit der installierten Matter-Bibliothek zeichnen, ohne Internet: 21 Zeilen aus 0 (hell) und 1 (dunkel).
// Klappt das nicht, bleibt der manuelle Code.
async function pairingQrRows(payload) {
    try {
        const { QrCode } = await import("@matter/types");
        // Die Bibliothek liefert Halbblöcke mit hellem Rand; jedes Zeichen steht für zwei Zeilen.
        const lines = QrCode.get(payload).split("\n").slice(1, 12).map((line) => [...line].slice(1, 22));
        const rows = lines.flatMap((line) => ["█▀", "█▄"].map((light) => line.map((c) => (light.includes(c) ? "0" : "1")).join(""))).slice(0, 21);
        return rows.length === 21 && rows.every((row) => row.length === 21) ? rows : null;
    } catch (_) {
        return null;
    }
}

// --- mDNS Proxy via avahi-publish-service ---
let avahiProcess = null;

function startAvahiProxy(discriminator, vendorId, productId) {
    stopAvahiProxy();
    try {
        execSync('command -v avahi-publish-service', { stdio: 'ignore', shell: '/bin/sh' });
        const shortDiscriminator = discriminator >> 8;
        const vpStr = `${vendorId}+${productId}`;
        console.log("[mDNS] Registriere lokalen Matter-Commissioning-Dienst via Avahi.");
        avahiProcess = spawn('avahi-publish-service', [
            '--subtype', `_L${discriminator}._sub._matterc._udp`,
            '--subtype', `_S${shortDiscriminator}._sub._matterc._udp`,
            'E3DC-Hauskraftwerk', '_matterc._udp', '5540',
            `D=${discriminator}`, `VP=${vpStr}`, 'CM=1', 'PH=36', 'AP=0', 'T=1'
        ]);
        avahiProcess.on('exit', () => { avahiProcess = null; });
    } catch(e) {
        console.log('[mDNS] avahi-publish-service nicht verfügbar:', e.message);
    }
}

function stopAvahiProxy() {
    if (avahiProcess) { try { avahiProcess.kill(); } catch {} avahiProcess = null; }
}

async function main() {
    console.log("Starte E3DC Matter Bridge...");

    let storageLocation = path.join(process.cwd(), "matter-storage");
    if (fs.existsSync("/var/www/html/data")) storageLocation = "/var/www/html/data/matter-storage";

    const commissioningCredentials = loadOrCreateCommissioningCredentials(storageLocation);

    const storage = new StorageBackendDisk(storageLocation);
    const storageManager = new StorageManager(storage);
    await storageManager.initialize();

    const matterServer = new MatterServer(storageManager);

    const VENDOR_ID  = 0xFFF1;
    const PRODUCT_ID = 0x8001;

    const commissioningServer = new CommissioningServer({
        port: 5540,
        deviceName: "E3DC Hauskraftwerk",
        deviceType: 0x000E, // Matter DeviceType für AGGREGATOR (Bridge)
        passcode: commissioningCredentials.passcode,
        discriminator: commissioningCredentials.discriminator,
        basicInformation: {
            vendorName: "A9x",
            vendorId: VENDOR_ID,
            productId: PRODUCT_ID,
            nodeLabel: "E3DC-Control",
            productName: "E3DC Matter Bridge",
            productLabel: "E3DC Matter Bridge",
            serialNumber: "E3DC-BRIDGE-1",
            // Neuer Stand der Gerätestruktur: Controller lesen eine bestehende Kopplung danach neu ein.
            softwareVersion: 2,
            softwareVersionString: "2.0",
        }
    });

    // Echte Bridge: Apple Home und Google Home übernehmen Gerätenamen nur von Geräten hinter einem Aggregator.
    const aggregator = new Aggregator([], { uniqueStorageKey: "signal-bridge" });
    const nextStates = createSignalEngine();
    const firstStates = new Map(nextStates(readSignalValues(), performance.now()).map(state => [state.key, state]));
    const contacts = new Map();
    for (const { key, name } of SIGNALS) {
        const { active, reachable } = firstStates.get(key);
        // Kontaktsensor statt Steckdose: Er löst Automationen aus und lässt sich nicht schalten.
        // „Offen“ (stateValue false) heißt: Das Signal ist an.
        const device = new Device(DeviceTypes.CONTACT_SENSOR, { uniqueStorageKey: `signal-${key}` });
        device.addClusterServer(createDefaultIdentifyClusterServer({ identify: async () => {} }));
        const contact = ClusterServer(BooleanStateCluster, { stateValue: !active }, {}, { stateChange: true });
        device.addClusterServer(contact);
        aggregator.addBridgedDevice(device, {
            vendorName: "A9x",
            vendorId: VENDOR_ID,
            productName: name,
            productLabel: name,
            nodeLabel: name,
            serialNumber: `E3DC-${key}`,
            uniqueId: `e3dc-signal-${key}`,
            reachable,
            softwareVersion: 1,
            softwareVersionString: "v1",
            hardwareVersion: 1,
            hardwareVersionString: "v1",
        });
        contacts.set(key, { contact, info: device.getClusterServer(BridgedDeviceBasicInformationCluster) });
    }
    commissioningServer.addDevice(aggregator);

    function updateSignals() {
        for (const { key, active, reachable } of nextStates(readSignalValues(), performance.now())) {
            const { contact, info } = contacts.get(key);
            if (contact.getStateValueAttribute() !== !active) {
                contact.setStateValueAttribute(!active);
                contact.triggerStateChangeEvent({ stateValue: !active });
            }
            // Erst der Zustand, dann die Erreichbarkeit: „Aus“ kommt noch von einem erreichbaren Gerät.
            if (info.getReachableAttribute() !== reachable) info.setReachableAttribute(reachable);
        }
    }

    // Bridge und Endpunkte beim Matter-Server registrieren.
    matterServer.addCommissioningServer(commissioningServer);
    await matterServer.start();

    const isCommissioned = commissioningServer.isCommissioned();
    if (!isCommissioned) {
        const pairingCode = commissioningServer.getPairingCode();
        console.log("Matter Bridge wartet auf eine lokale Kopplung über die geschützte Weboberfläche.");

        const pairingData = {
            manual: pairingCode.manualPairingCode,
            isCommissioned: false
        };
        const qr = await pairingQrRows(pairingCode.qrPairingCode);
        if (qr) pairingData.qr = qr;
        writePairingData(pairingData);

        startAvahiProxy(commissioningCredentials.discriminator, VENDOR_ID, PRODUCT_ID);
        const watcher = setInterval(() => {
            if (commissioningServer.isCommissioned()) {
                stopAvahiProxy();
                writePairingData({ isCommissioned: true });
                clearInterval(watcher);
            }
        }, 10000);
    } else {
        console.log("Gerät ist bereits gepairt.");
        writePairingData({ isCommissioned: true });
    }

    // Alle 5 Sekunden Laufzeitdaten lesen und die Signale nachführen.
    setInterval(() => {
        writeMatterStatus(commissioningServer.isCommissioned());
        updateSignals();
    }, 5000);

    process.on('SIGINT', () => { stopAvahiProxy(); process.exit(0); });
    process.on('SIGTERM', () => { stopAvahiProxy(); process.exit(0); });
}

main().catch(console.error);
