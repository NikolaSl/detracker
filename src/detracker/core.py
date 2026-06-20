from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from hashlib import sha256
from typing import Any, Mapping, Sequence


class TrackerKind(str, Enum):
    APPLE_FIND_MY = "Apple Find My / AirTag"
    ANDROID_FIND_MY = "Android Find My Device network"
    SAMSUNG_SMARTTAG = "Samsung SmartTag"
    TILE = "Tile"
    CHIPOLO = "Chipolo"
    PEBBLEBEE = "Pebblebee"
    XIAOMI = "Xiaomi tracker"
    EUFY = "eufy SmartTrack"
    MOTOROLA = "Motorola Moto Tag"
    GENERIC_TRACKER = "Generic item tracker"
    UNKNOWN_TRACKER = "Unknown tracker-like BLE device"


@dataclass(frozen=True)
class Advertisement:
    """Hardware-neutral BLE advertisement snapshot.

    Android, ESP32, Linux/BlueZ or test code can all populate this shape.
    Manufacturer IDs use Bluetooth SIG company identifiers.
    """

    address: str
    rssi: int
    manufacturer_data: Mapping[int, bytes] = field(default_factory=dict)
    service_uuids: Sequence[str] = field(default_factory=tuple)
    service_data: Mapping[str, bytes] = field(default_factory=dict)
    local_name: str | None = None
    tx_power: int | None = None
    connectable: bool | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def normalized_service_uuids(self) -> set[str]:
        return {normalize_uuid(u) for u in self.service_uuids} | {normalize_uuid(u) for u in self.service_data}


@dataclass(frozen=True)
class TrackerDetection:
    kind: TrackerKind
    model: str
    confidence: float
    rssi: int
    address: str
    derived_id: str
    evidence: tuple[str, ...]
    timestamp: datetime

    @property
    def signal(self) -> str:
        if self.rssi >= -55:
            return "strong"
        if self.rssi >= -75:
            return "medium"
        return "weak"


def normalize_uuid(uuid: str) -> str:
    u = uuid.lower().strip()
    if len(u) == 4:
        return f"0000{u}-0000-1000-8000-00805f9b34fb"
    if len(u) == 8:
        return f"{u}-0000-1000-8000-00805f9b34fb"
    return u


def short_uuid(uuid: str) -> str:
    u = normalize_uuid(uuid)
    if u.endswith("-0000-1000-8000-00805f9b34fb") and u.startswith("0000"):
        return u[4:8]
    return u


def advertisement_from_json(data: Mapping[str, Any]) -> Advertisement:
    """Build an Advertisement from platform adapter JSON."""

    return Advertisement(
        address=str(data["address"]),
        rssi=int(data.get("rssi", -127)),
        manufacturer_data={int(k): bytes.fromhex(v) for k, v in dict(data.get("manufacturer_data", {})).items()},
        service_uuids=tuple(data.get("service_uuids", ()) or ()),
        service_data={str(k): bytes.fromhex(v) for k, v in dict(data.get("service_data", {})).items()},
        local_name=data.get("local_name"),
        tx_power=data.get("tx_power"),
        connectable=data.get("connectable"),
    )


def derived_identifier(ad: Advertisement, *parts: bytes | str | int) -> str:
    """Return a stable, privacy-preserving identifier for one advertisement pattern."""

    h = sha256()
    h.update(ad.address.lower().encode())
    for key in sorted(ad.manufacturer_data):
        h.update(key.to_bytes(2, "little"))
        h.update(ad.manufacturer_data[key])
    for uuid in sorted(ad.normalized_service_uuids()):
        h.update(uuid.encode())
        data = ad.service_data.get(uuid) or ad.service_data.get(short_uuid(uuid))
        if data:
            h.update(data)
    for part in parts:
        if isinstance(part, int):
            h.update(part.to_bytes(4, "little", signed=False))
        elif isinstance(part, bytes):
            h.update(part)
        else:
            h.update(part.encode())
    return h.hexdigest()[:16]
