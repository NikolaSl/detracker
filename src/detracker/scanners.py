from __future__ import annotations

import asyncio
import platform
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from .core import Advertisement


class Scanner(ABC):
    @abstractmethod
    async def scan(self, duration: float) -> AsyncIterator[Advertisement]:
        raise NotImplementedError


class MockScanner(Scanner):
    async def scan(self, duration: float) -> AsyncIterator[Advertisement]:
        samples = [
            Advertisement(
                address="7C:2A:31:10:9B:01",
                rssi=-48,
                manufacturer_data={0x004C: bytes.fromhex("1219") + bytes(range(25))},
                local_name=None,
            ),
            Advertisement(
                address="44:23:7C:AA:10:02",
                rssi=-67,
                manufacturer_data={0x0075: b"EI-T5600\x01\x02"},
                service_uuids=["fd5a"],
                local_name="EI-T5600",
            ),
            Advertisement(
                address="C1:3B:00:10:10:03",
                rssi=-79,
                service_uuids=["feed"],
                local_name="Tile",
            ),
            Advertisement(
                address="D0:00:00:00:00:04",
                rssi=-70,
                local_name="Keyboard",
            ),
        ]
        end = asyncio.get_event_loop().time() + duration
        i = 0
        while asyncio.get_event_loop().time() < end:
            s = samples[i % len(samples)]
            yield Advertisement(
                address=s.address,
                rssi=s.rssi,
                manufacturer_data=s.manufacturer_data,
                service_uuids=s.service_uuids,
                service_data=s.service_data,
                local_name=s.local_name,
                tx_power=s.tx_power,
                connectable=s.connectable,
                timestamp=datetime.now(timezone.utc),
            )
            i += 1
            await asyncio.sleep(0.8)


class BleakScannerAdapter(Scanner):
    """BLE scanner using the optional bleak package."""

    async def scan(self, duration: float) -> AsyncIterator[Advertisement]:
        try:
            from bleak import BleakScanner
        except ImportError as exc:
            raise RuntimeError("Install BLE support with: pip install -e '.[ble]'") from exc

        queue: asyncio.Queue[Advertisement] = asyncio.Queue()

        def callback(device, adv):
            service_uuids = list(getattr(adv, "service_uuids", None) or [])
            service_data = dict(getattr(adv, "service_data", None) or {})
            manufacturer_data = dict(getattr(adv, "manufacturer_data", None) or {})
            local_name = getattr(adv, "local_name", None) or getattr(device, "name", None)
            tx_power = getattr(adv, "tx_power", None)
            connectable = getattr(adv, "connectable", None)
            queue.put_nowait(
                Advertisement(
                    address=device.address,
                    rssi=int(device.rssi if getattr(device, "rssi", None) is not None else getattr(adv, "rssi", -127)),
                    manufacturer_data=manufacturer_data,
                    service_uuids=service_uuids,
                    service_data=service_data,
                    local_name=local_name,
                    tx_power=tx_power,
                    connectable=connectable,
                )
            )

        scanner = BleakScanner(callback)
        try:
            await scanner.start()
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            release = platform.uname().release.lower()
            if platform.system() == "Windows":
                hint = "Ensure Bluetooth is enabled in Windows Settings and run `detracker --check`."
            elif "microsoft" in release or "wsl" in release:
                hint = "WSL2 cannot use internal Bluetooth; attach a USB Bluetooth adapter with usbipd-win or run from native Windows Python."
            else:
                hint = "Run `detracker --check` and verify your Bluetooth adapter/permissions."
            raise RuntimeError(f"BLE scan could not start: {message}. {hint}") from exc

        deadline = asyncio.get_event_loop().time() + duration
        try:
            while True:
                remaining = deadline - asyncio.get_event_loop().time()
                if remaining <= 0:
                    break
                try:
                    yield await asyncio.wait_for(queue.get(), timeout=remaining)
                except asyncio.TimeoutError:
                    break
        finally:
            await scanner.stop()
