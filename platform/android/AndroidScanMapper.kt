package org.detracker.platform

import android.bluetooth.le.ScanResult
import android.os.ParcelUuid
import org.json.JSONArray
import org.json.JSONObject

/**
 * Minimal Android mapper from ScanResult to DeTRACKER's hardware-neutral
 * advertisement JSON. Feed this JSON to DetectorEngine-equivalent code or a
 * host service running the Python core.
 */
object AndroidScanMapper {
    fun toJson(result: ScanResult): JSONObject {
        val record = result.scanRecord
        val manufacturer = JSONObject()
        if (record != null) {
            // Android stores manufacturer sections in a SparseArray keyed by SIG company id.
            val md = record.manufacturerSpecificData
            for (i in 0 until md.size()) {
                manufacturer.put(md.keyAt(i).toString(), md.valueAt(i).toHex())
            }
        }

        val services = JSONArray()
        record?.serviceUuids.orEmpty().forEach { services.put(it.uuid.toString()) }

        val serviceData = JSONObject()
        record?.serviceData.orEmpty().forEach { (uuid: ParcelUuid, data: ByteArray) ->
            serviceData.put(uuid.uuid.toString(), data.toHex())
        }

        return JSONObject()
            .put("address", result.device.address)
            .put("rssi", result.rssi)
            .put("manufacturer_data", manufacturer)
            .put("service_uuids", services)
            .put("service_data", serviceData)
            .put("local_name", record?.deviceName)
            .put("tx_power", record?.txPowerLevel)
    }

    private fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it) }
}
