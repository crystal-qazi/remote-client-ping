@REM -- no console

@REM @echo off
@REM setlocal

@REM cd /D "%~dp0"

@REM pythonw "%~dp0gevent_app.py"

@REM endlocal



@REM -- console


@echo off
setlocal

:: OPTIONAL — Ask before running
:: set /P AREYOUSURE=Are you sure you want to start the application (Y/[N])?
:: if /I not "%AREYOUSURE%"=="Y" goto END

:: Switch to the folder where this BAT file is located
cd /D "%~dp0"
echo Running from: %~dp0

:: Run using default system Python
python "%~dp0server.py"

:END
endlocal
pause
