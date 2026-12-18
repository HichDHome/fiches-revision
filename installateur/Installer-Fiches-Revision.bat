@echo off
rem Lancement de l'installeur Fiches-Revision (double-clic).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installateur.ps1" %*
pause
