@echo off
rem Double-click to start JARVIS Lite. Its server runs in a minimised window;
rem closing the JARVIS window (or that one) stops it.
cd /d "%~dp0"
where py >nul 2>nul && (start "JARVIS server" /min py -3 jarvis.py %* & exit /b)
where python >nul 2>nul && (start "JARVIS server" /min python jarvis.py %* & exit /b)
echo Python was not found. Install it from https://www.python.org/downloads/ and tick "Add Python to PATH".
pause
