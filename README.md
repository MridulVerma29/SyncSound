# SyncSound

Play your Windows laptop's audio (YouTube, Spotify, local files) on several Bluetooth speakers at once, with separate on/off, volume and delay for each.

## How it works
Windows audio → VB-CABLE → SyncSound (ring buffer, per-speaker delay) → each speaker

## Requirements
- Windows, Python 3
- [VB-CABLE](https://vb-audio.com/Cable/) (install as administrator, then restart)
- Two or more connected Bluetooth speakers

## Run
    pip install -r requirements.txt
    python syncsound_app.py

Tick your speakers, play something, and raise the delay on whichever speaker sounds ahead.
SyncSound switches the output to the cable on start and restores it on close. Settings are saved in `%APPDATA%\SyncSound\settings.json`.

## Build an .exe
Run `build_exe.bat`. The result is `dist\SyncSound.exe`. VB-CABLE is still required.

## Limitations
- Audio lags behind video.
- Three speakers on one Bluetooth adapter may stutter.
- Volume above 100% can distort.
- Connect speakers before starting the app.
