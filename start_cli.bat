@echo off
set "PYTHON_EXE=C:\Users\33581\AppData\Local\Programs\Python\Python313\python.exe"

echo Starting Cabin Biosignal System CLI...
echo ----------------------------------------
echo [TIP] This window is for the Python CLI.
echo Type 'scan' here to find Bluetooth devices.
echo Type 'help' to see other commands.
echo ----------------------------------------
echo.

"%PYTHON_EXE%" main.py --cli

pause