@echo off
chcp 65001 >nul
title Sistema Financeiro - Folhapagamento
cd /d "%~dp0\.."

echo ==========================================
echo    SISTEMA FINANCEIRO - FOLHAPAGAMENTO
echo ==========================================
echo.
echo Funcionalidades:
echo   - Relatorio Bancario
echo   - Relatorio Analitico
echo   - Upload Google Drive
echo   - Limpeza automatica
echo.
echo Endpoint: http://localhost:5569/api/financeiro/folhapagamento/executar
echo   (Alias: /api/execute/integrado/folhapagamento/executar)
echo.

REM Verifica se Python esta instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [X] Python nao encontrado!
    echo Baixe e instale o Python em: https://python.org
    pause
    exit /b 1
)

echo [OK] Python encontrado

REM Verifica se as dependencias estao instaladas
echo.
echo Verificando dependencias...
pip install -r requirements.txt >nul 2>&1
if errorlevel 1 (
    echo [!] Erro ao instalar dependencias. Tentando novamente...
    pip install -r requirements.txt
)

echo [OK] Dependencias verificadas

REM Verifica arquivo .env
echo.
echo Verificando configuracao...
if not exist ".env" (
    echo [!] Arquivo .env nao encontrado!
    echo Configure suas credenciais do Sistema Financeiro no arquivo .env
    echo.
    pause
)

echo [OK] Configuracao verificada

REM Inicia apenas o servidor web (porta 5569)
echo.
echo Iniciando servidor financeiro Folhapagamento...
echo Servidor sera iniciado em: http://localhost:5569
echo Endpoint principal: /api/financeiro/folhapagamento/executar
echo   (Alias: /api/execute/integrado/folhapagamento/executar)
echo.
echo Pressione Ctrl+C para parar o servidor
echo.

REM Executar servidor na raiz do projeto
python server.py

echo.
echo Servidor encerrado
pause
