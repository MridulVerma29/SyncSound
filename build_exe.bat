@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller || goto :end
python -m PyInstaller --onefile --windowed --name SyncSound --collect-all sounddevice --collect-all _sounddevice_data syncsound_app.py || goto :end
echo Done. Your app is dist\SyncSound.exe
:end
pause
