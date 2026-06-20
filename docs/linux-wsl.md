# Linux and WSL2

## Native Linux / Ubuntu

DeTRACKER uses BlueZ through the optional `bleak` package.

```bash
sudo apt update
sudo apt install -y bluetooth bluez python3-venv
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[ble]'
detracker --check
```

If a controller is listed, scan:

```bash
detracker -d 30 -a
```

To suppress repeated events for the same derived tracker id:

```bash
detracker -d 30 --unique
```

If permission is denied, either run with `sudo -E` or grant Python Bluetooth capabilities:

```bash
sudo setcap 'cap_net_raw,cap_net_admin+eip' "$(readlink -f .venv/bin/python)"
```

## Ubuntu on WSL2

WSL2 does **not** automatically expose your laptop Bluetooth adapter to Linux. The app can be tested immediately with mock data:

```bash
PYTHONPATH=src python3 -m detracker.cli --mock -d 6
```

For real BLE scans in WSL2 you need a USB Bluetooth dongle passed through to WSL with `usbipd-win` from an Administrator PowerShell on Windows:

```powershell
winget install dorssel.usbipd-win
usbipd list
usbipd bind --busid <BUSID>
usbipd attach --wsl --busid <BUSID>
```

Then inside WSL:

```bash
sudo apt install -y bluetooth bluez usbutils
lsusb
ls /sys/class/bluetooth
sudo service bluetooth start || sudo /usr/lib/bluetooth/bluetoothd &
PYTHONPATH=src python3 -m detracker.cli --check
```

If `/sys/class/bluetooth` has no `hci*` device or `bluetoothctl list` shows no controller, WSL has not received a usable Bluetooth HCI device. In that case attach a USB Bluetooth dongle with `usbipd-win`, run DeTRACKER on native Linux/Windows, use the mock mode, or feed JSON lines from Android/ESP32 adapters with `--stdin-json`.

## Native Windows alternative

If your Bluetooth adapter is internal and cannot be passed to WSL2, run DeTRACKER directly from Windows Python/PowerShell instead. See `docs/windows.md`.
