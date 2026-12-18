@echo off
rem Lancement de l'installeur Psychodata (double-clic).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installateur.ps1" %*
pause
