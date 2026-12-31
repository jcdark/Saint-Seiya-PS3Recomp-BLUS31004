@echo off
rem Criador de personagens, segunda versao. Nao abre nem altera o jogo.
set PYTHONIOENCODING=utf8
set PYTHONDONTWRITEBYTECODE=1
cd /d "%~dp0motor"
python servidor_v2.py
if errorlevel 1 pause
