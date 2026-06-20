from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Protocol

from .core import Advertisement, TrackerDetection, TrackerKind, derived_identifier, short_uuid

APPLE_ID = 0x004C
SAMSUNG_ID = 0x0075
GOOGLE_ID = 0x00E0
XIAOMI_ID = 0x038F


class Detector(Protocol):
    def detect(self, ad: Advertisement) -> TrackerDetection | None: ...


@dataclass(frozen=True)
class HeuristicDetector:
    kind: TrackerKind
    model: str
    confidence: float
    evidence_label: str
    predicate: Callable[[Advertisement], list[str]]

    def detect(self, ad: Advertisement) -> TrackerDetection | None:
        evidence = self.predicate(ad)
        if not evidence:
            return None
        return TrackerDetection(
            kind=self.kind,
            model=self.model,
            confidence=self.confidence,
            rssi=ad.rssi,
            address=ad.address,
            derived_id=derived_identifier(ad, self.model),
            evidence=tuple(evidence),
            timestamp=ad.timestamp,
        )


class DetectorEngine:
    def __init__(self, detectors: Iterable[Detector]):
        self.detectors = list(detectors)

    def process(self, ad: Advertisement) -> TrackerDetection | None:
        matches = [d.detect(ad) for d in self.detectors]
        matches = [m for m in matches if m is not None]
        if not matches:
            return None
        return max(matches, key=lambda m: m.confidence)


def default_detectors() -> list[Detector]:
    return [
        HeuristicDetector(
            TrackerKind.APPLE_FIND_MY,
            "AirTag or Find My network accessory",
            0.92,
            "Apple Find My manufacturer frame",
            _apple_find_my,
        ),
        HeuristicDetector(
            TrackerKind.SAMSUNG_SMARTTAG,
            "Samsung Galaxy SmartTag / SmartTag2",
            0.88,
            "Samsung SmartThings Find service/name",
            _samsung_smarttag,
        ),
        HeuristicDetector(TrackerKind.TILE, "Tile tracker", 0.82, "Tile service/name", _tile),
        HeuristicDetector(TrackerKind.CHIPOLO, "Chipolo tracker", 0.84, "Chipolo name/service", _chipolo),
        HeuristicDetector(TrackerKind.PEBBLEBEE, "Pebblebee tracker", 0.84, "Pebblebee name/service", _pebblebee),
        HeuristicDetector(TrackerKind.XIAOMI, "Xiaomi / Mi item tracker", 0.82, "Xiaomi name/manufacturer", _xiaomi),
        HeuristicDetector(TrackerKind.EUFY, "eufy SmartTrack", 0.82, "eufy SmartTrack name", _eufy),
        HeuristicDetector(TrackerKind.MOTOROLA, "Motorola Moto Tag", 0.82, "Moto Tag name", _motorola),
        HeuristicDetector(TrackerKind.GENERIC_TRACKER, "Other popular item tracker", 0.78, "known tracker brand/name", _generic_tracker),
        HeuristicDetector(
            TrackerKind.ANDROID_FIND_MY,
            "Android Find My Device network accessory",
            0.74,
            "Google Fast Pair / Find My Device network signal",
            _android_find_my,
        ),
    ]


def _name(ad: Advertisement) -> str:
    return (ad.local_name or "").lower()


def _short_services(ad: Advertisement) -> set[str]:
    return {short_uuid(u) for u in ad.normalized_service_uuids()}


def _service_data_short(ad: Advertisement) -> dict[str, bytes]:
    return {short_uuid(k): v for k, v in ad.service_data.items()}


def _has_any_name(name: str, tokens: Iterable[str]) -> bool:
    return any(token in name for token in tokens)


def _apple_find_my(ad: Advertisement) -> list[str]:
    data = ad.manufacturer_data.get(APPLE_ID)
    ev: list[str] = []
    if data:
        # Apple's Offline Finding / Find My BLE frame is commonly manufacturer
        # data company 0x004c with type 0x12 and length 0x19.
        if len(data) >= 2 and data[0] == 0x12 and data[1] in (0x19, 0x1A):
            ev.append("Apple company id 0x004c, Find My type 0x12")
        # Some Find My accessories advertise nearby/interactions under Apple data.
        if len(data) > 4 and data[0] in (0x07, 0x0F, 0x10) and b"\x12\x19" in data:
            ev.append("Apple manufacturer payload contains Find My marker")
    services = _short_services(ad)
    if "fd44" in services:
        ev.append("Apple nearby/Finding service UUID 0xfd44")
    if "airtag" in _name(ad):
        ev.append("local name contains AirTag")
    return ev


def _samsung_smarttag(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    services = _short_services(ad)
    name = _name(ad)
    if "fd5a" in services:
        ev.append("SmartThings Find service UUID 0xfd5a")
    if any(token in name for token in ("smarttag", "ei-t5300", "ei-t5600", "ei-t7300")):
        ev.append("Samsung SmartTag model/name")
    data = ad.manufacturer_data.get(SAMSUNG_ID)
    if data and (b"EI-T" in data or len(data) >= 8):
        ev.append("Samsung company id 0x0075 manufacturer data")
    return ev


def _tile(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    services = _short_services(ad)
    name = _name(ad)
    if "feed" in services or "feec" in services:
        ev.append("Tile BLE service UUID")
    if name.startswith("tile") or " tile" in name:
        ev.append("local name contains Tile")
    return ev


def _chipolo(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    name = _name(ad)
    services = _short_services(ad)
    if "chipolo" in name or name.startswith(("ch-", "one point", "card point")):
        ev.append("local name contains Chipolo / Point tracker")
    if "feaa" in services and "chipolo" in name:
        ev.append("Chipolo compatible beacon service")
    if "fe2c" in services and ("chipolo" in name or "point" in name):
        ev.append("Google Fast Pair service with Chipolo/Point name")
    return ev


def _pebblebee(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    name = _name(ad)
    services = _short_services(ad)
    if _has_any_name(name, ("pebblebee", "pebble bee")) or name.startswith(("pb-", "pbb-")):
        ev.append("local name contains Pebblebee")
    if "fe2c" in services and _has_any_name(name, ("pebblebee", "pebble bee")):
        ev.append("Google Fast Pair service with Pebblebee name")
    return ev


def _android_find_my(ad: Advertisement) -> list[str]:
    """Detect Android Find My Device network accessories.

    Public advertisements vary by vendor and firmware. Known Android FMDN
    tags commonly use Google's Fast Pair service UUID (0xfe2c); when possible
    we combine it with tracker-like names to reduce false positives.
    """

    ev: list[str] = []
    name = _name(ad)
    services = _short_services(ad)
    service_data = _service_data_short(ad)
    google_data = ad.manufacturer_data.get(GOOGLE_ID)

    has_fast_pair = "fe2c" in services or bool(service_data.get("fe2c"))
    explicit_fmd_name = _has_any_name(name, ("find my device", "fmdn", "google find", "android find"))
    tracker_like_name = _has_any_name(
        name,
        (
            "tracker",
            "tag",
            "card",
            "clip",
            "moto tag",
            "one point",
            "card point",
            "pebblebee",
            "chipolo",
        ),
    )

    if explicit_fmd_name:
        ev.append("local name mentions Android Find My Device")
    if has_fast_pair and tracker_like_name:
        ev.append("Google Fast Pair service/data with tracker-like name")
    if google_data and (explicit_fmd_name or tracker_like_name):
        ev.append("Google manufacturer data 0x00e0 with tracker/FMD name")
    return ev


def _xiaomi(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    name = _name(ad)
    services = _short_services(ad)
    data = ad.manufacturer_data.get(XIAOMI_ID)
    if _has_any_name(name, ("xiaomi", "mi tag", "mi smart tag", "mitag", "redmi tag")):
        ev.append("local name contains Xiaomi/Mi tracker")
    if data and _has_any_name(name, ("tag", "tracker", "mi")):
        ev.append("Xiaomi company id 0x038f with tracker-like name")
    if "fe95" in services and _has_any_name(name, ("tag", "tracker", "mi")):
        ev.append("Xiaomi service UUID 0xfe95 with tracker-like name")
    return ev


def _eufy(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    name = _name(ad)
    services = _short_services(ad)
    if _has_any_name(name, ("eufy", "smarttrack", "smart track", "t87b", "t87c")):
        ev.append("local name contains eufy SmartTrack")
    if "fe2c" in services and _has_any_name(name, ("eufy", "smarttrack", "smart track")):
        ev.append("Google Fast Pair service with eufy SmartTrack name")
    return ev


def _motorola(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    name = _name(ad)
    services = _short_services(ad)
    if _has_any_name(name, ("moto tag", "mototag", "motorola tag")):
        ev.append("local name contains Moto Tag")
    if "fe2c" in services and _has_any_name(name, ("moto tag", "mototag", "motorola tag")):
        ev.append("Google Fast Pair service with Moto Tag name")
    return ev


def _generic_tracker(ad: Advertisement) -> list[str]:
    ev: list[str] = []
    name = _name(ad)
    services = _short_services(ad)
    known_names = (
        "aircard",
        "atuvos",
        "baseus tag",
        "cube tracker",
        "cube pro",
        "esky",
        "jio tag",
        "jiotag",
        "key finder",
        "key tracker",
        "keysmart",
        "nutale",
        "nut finder",
        "nut tracker",
        "orbitkey",
        "orbit card",
        "rolling square",
        "smart finder",
        "smart tag",
        "tracker card",
        "ugreen finder",
        "yip smart tag",
    )
    if _has_any_name(name, known_names):
        ev.append("local name matches known item-tracker brand/model")
    if "fe2c" in services and _has_any_name(name, ("finder", "tracker", "tag", "card")):
        ev.append("Google Fast Pair service with generic tracker-like name")
    return ev
