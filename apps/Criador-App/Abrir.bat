@echo off
rem Criador de personagens, terceira versao: le os personagens da pasta do jogo e grava nele so quando voce clica em "Gravar no jogo".
set PYTHONIOENCODING=utf8
set PYTHONDONTWRITEBYTECODE=1
cd /d "%~dp0motor"
python servidor_v3.py
if errorlevel 1 pause
