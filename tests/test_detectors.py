from detracker.core import Advertisement
from detracker.detectors import DetectorEngine, default_detectors


def detect(ad):
    return DetectorEngine(default_detectors()).process(ad)


def test_detects_apple_find_my_frame():
    result = detect(Advertisement("AA:BB:CC:00:00:01", -50, manufacturer_data={0x004C: bytes.fromhex("1219") + b"\x00" * 25}))
    assert result is not None
    assert "Apple" in result.kind.value
    assert result.signal == "strong"


def test_detects_samsung_smarttag2():
    result = detect(Advertisement("AA:BB:CC:00:00:02", -68, manufacturer_data={0x0075: b"EI-T5600"}, service_uuids=["fd5a"], local_name="EI-T5600"))
    assert result is not None
    assert "Samsung" in result.kind.value


def test_detects_tile_service():
    result = detect(Advertisement("AA:BB:CC:00:00:03", -80, service_uuids=["feed"], local_name="Tile"))
    assert result is not None
    assert result.model == "Tile tracker"
    assert result.signal == "weak"


def test_detects_android_find_my_fast_pair_tracker():
    result = detect(Advertisement("AA:BB:CC:00:00:05", -61, service_uuids=["fe2c"], local_name="Moto Tag"))
    assert result is not None
    assert "Motorola" in result.kind.value


def test_detects_pebblebee_android_tracker():
    result = detect(Advertisement("AA:BB:CC:00:00:06", -62, service_uuids=["fe2c"], local_name="Pebblebee Clip"))
    assert result is not None
    assert "Pebblebee" in result.kind.value


def test_detects_xiaomi_tracker_name():
    result = detect(Advertisement("AA:BB:CC:00:00:07", -70, manufacturer_data={0x038F: b"\x01\x02"}, local_name="Mi Smart Tag"))
    assert result is not None
    assert "Xiaomi" in result.kind.value


def test_ignores_unrelated_fast_pair_device():
    result = detect(Advertisement("AA:BB:CC:00:00:08", -40, service_uuids=["fe2c"], local_name="Headphones"))
    assert result is None


def test_ignores_unrelated_device():
    result = detect(Advertisement("AA:BB:CC:00:00:04", -40, local_name="Headphones"))
    assert result is None
