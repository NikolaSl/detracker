from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
import platform
from pathlib import Path
import shutil
import subprocess
import sys

from .core import TrackerDetection, advertisement_from_json
from .detectors import DetectorEngine, default_detectors
from .scanners import BleakScannerAdapter, MockScanner, Scanner


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Scan BLE advertisements for item trackers")
    p.add_argument("-d", "--duration", type=float, default=20.0, help="scan duration in seconds")
    p.add_argument("--mock", action="store_true", help="use generated demo advertisements instead of BLE hardware")
    p.add_argument("-j", "--json", action="store_true", help="emit JSON lines")
    p.add_argument("--stdin-json", action="store_true", help="read platform adapter advertisement JSON lines from stdin")
    p.add_argument("-a", "--show-all", action="store_true", help="also show non-matching BLE advertisements")
    p.add_argument("-u", "--unique", action="store_true", help="show only one row per unique tracker id")
    p.add_argument("-c", "--check", action="store_true", help="print platform BLE availability diagnostics and exit")
    return p


def _cell(value: str, width: int) -> str:
    if len(value) <= width:
        return value.ljust(width)
    if width <= 1:
        return value[:width]
    return (value[: width - 1] + "…").ljust(width)


def _row(values: list[str], widths: list[int]) -> str:
    return "  ".join(_cell(v, w) for v, w in zip(values, widths))


def _table_widths() -> list[int]:
    fixed = [17, 4, 6, 10, 16]
    separators = 2 * len(fixed)
    terminal_width = shutil.get_terminal_size(fallback=(120, 24)).columns
    evidence_width = max(24, terminal_width - sum(fixed) - separators)
    return [*fixed, evidence_width]


def _ecosystem_name(kind_value: str) -> str:
    return {
        "Apple Find My / AirTag": "Apple",
        "Android Find My Device network": "Android",
        "Samsung SmartTag": "Samsung",
        "Tile": "Tile",
        "Chipolo": "Chipolo",
        "Pebblebee": "Pebblebee",
        "Xiaomi tracker": "Xiaomi",
        "eufy SmartTrack": "eufy",
        "Motorola Moto Tag": "Moto",
        "Generic item tracker": "Generic",
        "Unknown tracker-like BLE device": "Unknown",
    }.get(kind_value, kind_value)


async def _stdin_ads():
    for line in sys.stdin:
        line = line.strip()
        if line:
            yield advertisement_from_json(json.loads(line))


async def run(scanner: Scanner | None, duration: float, json_output: bool, show_all: bool, unique: bool = False) -> int:
    engine = DetectorEngine(default_detectors())
    seen: dict[str, TrackerDetection] = {}
    tracker_events = 0
    widths = _table_widths()
    if not json_output:
        print(_row(["ADDRESS", "RSSI", "SIGNAL", "ECOSYSTEM", "ID", "EVIDENCE"], widths))
        print(_row(["-" * w for w in widths], widths))

    def emit_detection(detection: TrackerDetection) -> None:
        if json_output:
            data = asdict(detection)
            data["kind"] = detection.kind.value
            data["timestamp"] = detection.timestamp.isoformat()
            data["signal"] = detection.signal
            print(json.dumps(data, ensure_ascii=False), flush=True)
        else:
            print(
                _row(
                    [
                        detection.address,
                        str(detection.rssi),
                        detection.signal,
                        _ecosystem_name(detection.kind.value),
                        detection.derived_id,
                        "; ".join(detection.evidence),
                    ],
                    widths,
                ),
                flush=True,
            )

    source = _stdin_ads() if scanner is None else scanner.scan(duration)
    async for ad in source:
        detection = engine.process(ad)
        if detection is None:
            if show_all and not json_output:
                print(_row([ad.address, str(ad.rssi), "", "Other", "", ad.local_name or ""], widths))
            continue

        tracker_events += 1
        old = seen.get(detection.derived_id)
        if old is None or getattr(old, "rssi") < detection.rssi:
            seen[detection.derived_id] = detection
        if unique and old is not None:
            continue
        emit_detection(detection)

    if not json_output:
        print(f"\nDetected {tracker_events} tracker event(s), {len(seen)} unique tracker(s).")
    return 0


def _run_check(command: list[str], timeout: float = 2.0) -> tuple[bool, str]:
    try:
        out = subprocess.run(command, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f"timed out after {timeout:g}s"
    except OSError as exc:
        return False, str(exc)
    text = (out.stdout + out.stderr).strip()
    return out.returncode == 0, text


def windows_check() -> int:
    print(f"OS: {platform.platform()}")
    print("Windows detected: BLE scanning uses bleak's native Windows backend. Run this from Windows Python, not from WSL.")

    ok = True
    try:
        import bleak  # noqa: F401
        print("bleak: installed")
    except ImportError:
        print("bleak: not installed; run: pip install -e .[ble]")
        ok = False

    powershell = shutil.which("powershell.exe") or shutil.which("powershell") or shutil.which("pwsh")
    if powershell:
        success, text = _run_check(
            [
                powershell,
                "-NoProfile",
                "-Command",
                "Get-PnpDevice -Class Bluetooth -PresentOnly | "
                "Where-Object Status -eq 'OK' | "
                "Select-Object -ExpandProperty FriendlyName",
            ],
            timeout=5,
        )
        devices = [line.strip() for line in text.splitlines() if line.strip()]
        if success and devices:
            print("Bluetooth devices:")
            for device in devices[:10]:
                print(f"  - {device}")
        else:
            print(f"Bluetooth devices: none detected{f' ({text})' if text else ''}")
            ok = False
    else:
        print("PowerShell: not found; cannot query Windows Bluetooth devices")

    print("status: ready" if ok else "status: BLE not ready; mock/stdin modes still work")
    if not ok:
        print("next steps: enable Bluetooth in Windows Settings, pair/enable the adapter, then run from native Windows Python.")
    return 0 if ok else 1


def linux_check() -> int:
    print(f"OS: {platform.platform()}")
    release = platform.uname().release.lower()
    is_wsl = "microsoft" in release or "wsl" in release
    if is_wsl:
        print("WSL detected: BLE scanning needs a USB Bluetooth adapter passed into WSL2 with usbipd-win, or run DeTRACKER on native Windows/Linux.")

    ok = True
    tools: dict[str, str | None] = {}
    for cmd in ("bluetoothctl", "btmgmt", "hciconfig"):
        tools[cmd] = shutil.which(cmd)
        print(f"{cmd}: {tools[cmd] or 'not found'}")
        if cmd == "bluetoothctl" and tools[cmd] is None:
            ok = False

    sys_bt = Path("/sys/class/bluetooth")
    hci_devices = sorted(p.name for p in sys_bt.glob("hci*")) if sys_bt.is_dir() else []
    print(f"kernel HCI devices: {', '.join(hci_devices) if hci_devices else 'none'}")
    if not hci_devices:
        ok = False
        if is_wsl:
            print("WSL: no Bluetooth HCI device is exposed to Linux. Attach a USB Bluetooth dongle with usbipd-win first.")

    # bluetoothctl can hang for several seconds when D-Bus/BlueZ is present but
    # there is no HCI device (common in WSL). Only query it when the kernel sees
    # an adapter, and keep a short timeout so diagnostics stay responsive.
    if tools.get("bluetoothctl") and hci_devices:
        success, text = _run_check(["bluetoothctl", "list"], timeout=2)
        text = text or "no controllers reported"
        print(f"bluetoothctl list: {text}")
        if not success or "Controller" not in text:
            ok = False

    if tools.get("hciconfig"):
        _, text = _run_check(["hciconfig"], timeout=2)
        if text:
            print(f"hciconfig: {text}")

    try:
        import bleak  # noqa: F401
        print("bleak: installed")
    except ImportError:
        print("bleak: not installed; run: pip install -e '.[ble]'")
        ok = False

    if ok:
        print("status: ready")
    else:
        print("status: BLE not ready; mock/stdin modes still work")
        if is_wsl:
            print("next steps: see docs/linux-wsl.md; install usbipd-win on Windows, attach a USB Bluetooth dongle, then start bluetoothd in WSL.")
    return 0 if ok else 1


def platform_check() -> int:
    system = platform.system().lower()
    if system == "windows":
        return windows_check()
    if system == "linux":
        return linux_check()

    print(f"OS: {platform.platform()}")
    print(f"{platform.system()} detected: BLE scanning uses bleak if this OS/backend is supported.")
    try:
        import bleak  # noqa: F401
        print("bleak: installed")
        print("status: ready (not fully verified on this platform)")
        return 0
    except ImportError:
        print("bleak: not installed; run: pip install -e '.[ble]'")
        print("status: BLE not ready; mock/stdin modes still work")
        return 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.check:
        return platform_check()
    scanner: Scanner | None = None if args.stdin_json else (MockScanner() if args.mock else BleakScannerAdapter())
    try:
        return asyncio.run(run(scanner, args.duration, args.json, args.show_all, args.unique))
    except KeyboardInterrupt:
        return 130
    except RuntimeError as exc:
        print(f"error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
