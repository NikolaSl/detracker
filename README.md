# DeTRACKER

MIT licensed. Copyright (c) 2026 LZ1NKL Nikola Slavchev.

DeTRACKER scans Bluetooth Low Energy advertisements and flags popular item trackers such as Apple AirTag / Find My tags, Android Find My Device network tags, Samsung SmartTag2, Tile, Chipolo, Pebblebee, Xiaomi/Mi, eufy SmartTrack, Motorola Moto Tag and other common tracker brands.

The project is split into:

- **Agnostic core** (`detracker.core`, `detracker.detectors`) that accepts normalized BLE advertisements.
- **Hardware adapters** (`detracker.scanners`) for real BLE hardware via `bleak`, plus a mock scanner for development.
- **CLI application** (`detracker`) that shows detected trackers with RSSI, ecosystem and a safe derived identifier.

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[ble]'
```

BLE scans use `bleak`:

- Linux: BlueZ backend
- Windows: native Windows Bluetooth backend

Check your setup with:

```bash
detracker --check
```

Linux BLE scans usually require either root or capabilities:

```bash
sudo setcap 'cap_net_raw,cap_net_admin+eip' "$(readlink -f .venv/bin/python)"
```

## Run

Mock/demo scan:

```bash
detracker --mock -d 6
```

Real BLE scan:

```bash
detracker -d 30
```

Output summary includes both tracker events and unique tracker ids. Show only one row per unique tracker id:

```bash
detracker -d 30 --unique
```

On Windows, run this from **native Windows Python/PowerShell**, not from WSL. WSL2 cannot use most internal Bluetooth adapters; for WSL2 you need a separate USB Bluetooth dongle passed through with `usbipd-win`.

JSON output:

```bash
detracker -j -d 30
```

Read Android/ESP32 adapter JSON lines from stdin:

```bash
detracker --stdin-json --json < advertisements.jsonl
```

## Android / ESP32 integration

The core is hardware agnostic. Feed platform advertisements into `DetectorEngine.process()`:

```python
from detracker.core import Advertisement
from detracker.detectors import DetectorEngine, default_detectors

engine = DetectorEngine(default_detectors())
result = engine.process(Advertisement(
    address="AA:BB:CC:DD:EE:FF",
    rssi=-61,
    manufacturer_data={0x004C: bytes.fromhex("1219") + b"\x00" * 25},
    service_uuids=[],
))
```

For Android, map `ScanResult` fields (`device.address`, `rssi`, `scanRecord.manufacturerSpecificData`, service UUIDs, local name) to `Advertisement`. For ESP32, map NimBLE/ESP-IDF callback data to the same fields. See `docs/platform-adapters.md`, `docs/linux-wsl.md`, `platform/android/AndroidScanMapper.kt` and `platform/esp32/detracker_esp32.ino`.

## Detection notes

BLE tracker detection is heuristic because vendors rotate addresses and identifiers. DeTRACKER reports a privacy-preserving `derived_id` (SHA-256 hash prefix from public advertisement material) instead of trying to deanonymize devices.
