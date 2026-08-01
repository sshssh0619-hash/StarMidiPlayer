@echo off
py -m pip install -r requirements.txt
py -m PyInstaller --noconfirm --clean StarMidiPlayer.spec
echo.
echo Built: dist\StarMidiPlayer.exe
