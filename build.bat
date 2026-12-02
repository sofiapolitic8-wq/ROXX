@echo off
REM Local Windows build: needs Python 3.11+, and Inno Setup 6 for the installer.
setlocal
python -m pip install -r requirements.txt pyinstaller || exit /b 1
python tests\test_core.py || exit /b 1
if not exist tools mkdir tools
powershell -NoProfile -Command "if(!(Test-Path tools\adb.exe)){Invoke-WebRequest https://dl.google.com/android/repository/platform-tools-latest-windows.zip -OutFile pt.zip; Expand-Archive pt.zip -DestinationPath pt -Force; Copy-Item pt\platform-tools\* tools -Recurse -Force; Remove-Item pt,pt.zip -Recurse -Force}"
powershell -NoProfile -Command "if(!(Test-Path tools\scrcpy-server.jar)){Invoke-WebRequest https://github.com/Genymobile/scrcpy/releases/download/v2.7/scrcpy-server-v2.7 -OutFile tools\scrcpy-server.jar}"
pyinstaller --noconfirm --windowed --name XlVROX main.py || exit /b 1
xcopy /E /I /Y tools dist\XlVROX\tools
where iscc >nul 2>nul && iscc installer.iss
echo Done. Portable app: dist\XlVROX\XlVROX.exe   Installer: installer\
