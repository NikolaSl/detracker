// ESP32 BLE advertisement JSON-lines scanner for DeTRACKER.
// Requires NimBLE-Arduino: https://github.com/h2zero/NimBLE-Arduino

#include <Arduino.h>
#include <NimBLEDevice.h>

static String hexBytes(const uint8_t* data, size_t len) {
  static const char* hex = "0123456789abcdef";
  String out;
  out.reserve(len * 2);
  for (size_t i = 0; i < len; ++i) {
    out += hex[(data[i] >> 4) & 0xF];
    out += hex[data[i] & 0xF];
  }
  return out;
}

class Callback : public NimBLEAdvertisedDeviceCallbacks {
  void onResult(NimBLEAdvertisedDevice* d) override {
    String json = "{";
    json += "\"address\":\"" + String(d->getAddress().toString().c_str()) + "\",";
    json += "\"rssi\":" + String(d->getRSSI()) + ",";

    json += "\"manufacturer_data\":{}";
    if (d->haveManufacturerData()) {
      std::string md = d->getManufacturerData();
      if (md.size() >= 2) {
        uint16_t company = ((uint8_t)md[1] << 8) | (uint8_t)md[0];
        json = json.substring(0, json.length() - 1);
        json += "\"" + String(company) + "\":\"" + hexBytes((const uint8_t*)md.data() + 2, md.size() - 2) + "\"}";
      }
    }

    json += ",\"service_uuids\":[";
    for (int i = 0; i < d->getServiceUUIDCount(); ++i) {
      if (i) json += ",";
      json += "\"" + String(d->getServiceUUID(i).toString().c_str()) + "\"";
    }
    json += "],\"service_data\":{},";

    json += "\"local_name\":";
    if (d->haveName()) json += "\"" + String(d->getName().c_str()) + "\"";
    else json += "null";
    json += "}";

    Serial.println(json);
  }
};

void setup() {
  Serial.begin(115200);
  NimBLEDevice::init("");
  NimBLEScan* scan = NimBLEDevice::getScan();
  scan->setAdvertisedDeviceCallbacks(new Callback(), true);
  scan->setActiveScan(true);
  scan->setInterval(80);
  scan->setWindow(60);
  scan->start(0, nullptr, false);
}

void loop() {
  delay(1000);
}
