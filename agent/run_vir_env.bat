@echo off
setlocal

:: OPTIONAL — Uncomment these lines if you want a confirmation prompt
:: set /P AREYOUSURE=Are you sure you want to start the application (Y/[N])? 
:: if /I not "%AREYOUSURE%"=="Y" goto END

:: Change directory to the folder where this BAT file is located
cd /D "%~dp0"
echo Running from: %~dp0

:: Run Python from the virtual environment in the same folder
"%~dp0.venv\Scripts\python.exe" "%~dp0gevent_app.py"

:END
endlocal
pause
