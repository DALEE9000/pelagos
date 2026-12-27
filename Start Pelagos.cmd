@echo off
setlocal
cd /d "%~dp0"
title Pelagos - World Ocean Atlas
echo Starting Pelagos. Leave this window open while exploring.
echo Press Ctrl+C to stop the local atlas.
python server.py --open
if errorlevel 1 (
    echo Pelagos needs Python 3.10 or later with SQLite.
    pause
)
endlocal
