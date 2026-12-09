@echo off
setlocal
cd /d "%~dp0"
title TEMPEKO CG
where py >nul 2>&1
if errorlevel 1 (
    echo Python nije pronadjen. Instalirajte Python za Windows.
    pause
    exit /b 1
)
py -c "import flask, requests, truststore, tzdata" >nul 2>&1
if errorlevel 1 (
    echo Instaliranje potrebnih biblioteka...
    py -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Instalacija nije uspjela.
        pause
        exit /b 1
    )
)
py pokreni.py
if errorlevel 1 pause
