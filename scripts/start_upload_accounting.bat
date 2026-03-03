@echo off
chcp 65001 >nul
title Servidor Upload Contabil - Porta 5569
cd /d "%~dp0\.."

echo ========================================
echo   SERVIDOR DE UPLOADS CONTABEIS
echo ========================================
echo.
echo Porta: 5569
echo.

REM Verificar se Python esta instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo Erro: Python nao encontrado!
    echo.
    echo Instale Python 3.11+ antes de continuar.
    pause
    exit /b 1
)

REM Verificar se server.py existe
if not exist "server.py" (
    echo Erro: Arquivo server.py nao encontrado!
    echo.
    echo Certifique-se de executar este script na pasta scripts do projeto.
    pause
    exit /b 1
)

REM Verificar se arquivo .env existe
if not exist ".env" (
    echo Aviso: Arquivo .env nao encontrado!
    echo.
    echo Certifique-se de configurar as credenciais no arquivo .env:
    echo   ACCOUNTING_USUARIO, ACCOUNTING_SENHA
    echo.
)

echo Iniciando servidor de uploads (porta 5569)...
echo.
echo Endpoints disponiveis:
echo   - POST /api/contabil/upload_folhapagamento/executar
echo   - POST /api/contabil/upload_autonomo/executar
echo   - POST /api/contabil/upload_unico/executar
echo.
echo Health check: GET /health
echo.
echo Pressione Ctrl+C para parar o servico
echo.

REM Executar o servidor
python server.py

REM Se chegou aqui, houve erro ou foi interrompido
echo.
echo Servidor de uploads finalizado.
pause
