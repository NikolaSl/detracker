# Windows

DeTRACKER can scan BLE advertisements on Windows through `bleak`'s native Windows backend.

## Install

Open PowerShell in the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[ble]"
```

If script activation is blocked, either use `cmd.exe` activation or allow local scripts for your user:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Check Bluetooth

```powershell
detracker --check
```

Bluetooth must be enabled in Windows Settings. Run DeTRACKER from native Windows Python/PowerShell, not from inside WSL.

## Scan

```powershell
detracker -d 30 -a
```

To suppress repeated events for the same derived tracker id:

```powershell
detracker -d 30 --unique
```

## WSL note

WSL2 normally cannot access an internal Bluetooth adapter. If you run DeTRACKER in WSL2, use a separate USB Bluetooth dongle and attach it with `usbipd-win`, or run DeTRACKER directly on Windows instead.
