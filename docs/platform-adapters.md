# Platform adapters

DeTRACKER core consumes normalized BLE advertisements. Any platform scanner only needs to provide these fields:

```json
{
  "address": "AA:BB:CC:DD:EE:FF",
  "rssi": -62,
  "manufacturer_data": {"76": "121900..."},
  "service_uuids": ["fd5a"],
  "service_data": {},
  "local_name": "EI-T5600"
}
```

`manufacturer_data` keys are decimal Bluetooth SIG company IDs. Values are hex strings.

## Android

Use `BluetoothLeScanner.startScan()` and map each `ScanResult`:

- `result.device.address` -> `address`
- `result.rssi` -> `rssi`
- `result.scanRecord.manufacturerSpecificData` -> `manufacturer_data`
- `result.scanRecord.serviceUuids` -> `service_uuids`
- `result.scanRecord.serviceData` -> `service_data`
- `result.scanRecord.deviceName` -> `local_name`

See `platform/android/AndroidScanMapper.kt` for a minimal mapper.

## ESP32

Use NimBLE-Arduino or ESP-IDF BLE GAP scan callbacks and map advertised device data to the same schema. See `platform/esp32/detracker_esp32.ino` for a serial JSON-lines scanner that can be piped into a host running the Python core.
