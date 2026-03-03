"""
Configurações centralizadas do sistema de Prestação de Contas
"""
import os
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# ===== CONFIGURAÇÕES GERAIS =====
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
ENVIRONMENT = os.getenv('ENVIRONMENT', 'production')
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

# ===== CREDENCIAIS FINANCEIRO =====
FINANCIAL_USUARIO = os.getenv('FINANCIAL_USUARIO')
FINANCIAL_SENHA = os.getenv('FINANCIAL_SENHA')
FINANCIAL_CODIGO_SEGURANCA = os.getenv('FINANCIAL_CODIGO_SEGURANCA')

# URLs FINANCEIRO
FINANCIAL_URL_LOGIN = 'http://sistema-financeiro.empresa.com.br/'
FINANCIAL_URL_REL_BANC = 'http://sistema-financeiro.empresa.com.br/folha/rel_banc.jsf'
FINANCIAL_URL_ANALITICO = 'http://sistema-financeiro.empresa.com.br/folha/rel_analitico.jsf'

# ===== CREDENCIAIS CONTABIL =====
ACCOUNTING_USUARIO = os.getenv('ACCOUNTING_USUARIO')
ACCOUNTING_SENHA = os.getenv('ACCOUNTING_SENHA')

# URLs CONTABIL
ACCOUNTING_URL_LOGIN = 'https://sistema-contabil.empresa.com.br/painel.asp'
ACCOUNTING_URL_UPLOAD = 'https://sistema-contabil.empresa.com.br/upload.asp'

# ===== GOOGLE DRIVE =====
SERVICE_ACCOUNT_FILE = os.getenv('SERVICE_ACCOUNT_FILE', 'service_account.json')
SERVICE_ACCOUNT_PATH = os.path.join(PROJECT_ROOT, SERVICE_ACCOUNT_FILE)

# ===== DIRETÓRIOS =====
ARQUIVOS_DIR = os.path.join(PROJECT_ROOT, 'arquivos')
ARQUIVOS_BANCARIA = os.path.join(ARQUIVOS_DIR, 'bancaria')
ARQUIVOS_ANALITICO = os.path.join(ARQUIVOS_DIR, 'analitico')
ARQUIVOS_EM_BRANCO = os.path.join(ARQUIVOS_DIR, 'arquivos_em_branco')
LOGS_DIR = os.path.join(PROJECT_ROOT, 'logs')
TEMP_DIR = os.path.join(PROJECT_ROOT, 'temp')

# Criar diretórios se não existirem
for directory in [ARQUIVOS_DIR, ARQUIVOS_BANCARIA, ARQUIVOS_ANALITICO,
                  ARQUIVOS_EM_BRANCO, LOGS_DIR, TEMP_DIR]:
    os.makedirs(directory, exist_ok=True)

# ===== CONFIGURAÇÕES DO SERVIDOR =====
SERVER_HOST = os.getenv('SERVER_HOST', '0.0.0.0')
SERVER_PORT = int(os.getenv('SERVER_PORT', '5569'))

# ===== CONFIGURAÇÕES DE MICROSERVIÇOS =====
# NOTA: Os endpoints CONTABIL agora estão integrados no server.py principal (porta 5569)
# Mantido apenas API de condomínios externa
MICROSERVICES = {
    'condominios_api': {
        'host': 'localhost',
        'port': 5333,
        'base_path': ''
    }
}

# Endpoints unificados no server principal (porta 5569):
# FINANCEIRO:
# - /api/financeiro/folhapagamento/executar
# - /api/financeiro/bancario/executar
# - /api/financeiro/analitico/executar
# CONTABIL:
# - /api/contabil/upload_folhapagamento/executar
# - /api/contabil/upload_autonomo/executar
# - /api/contabil/upload_unico/executar
# (Endpoints antigos mantidos como aliases para compatibilidade)

# ===== CONFIGURAÇÕES DE AUTOMAÇÃO =====
SELENIUM_HEADLESS = os.getenv('SELENIUM_HEADLESS', 'False').lower() == 'true'
SELENIUM_DOWNLOAD_DIR = os.path.join(PROJECT_ROOT, 'downloads')
SELENIUM_TIMEOUT = int(os.getenv('SELENIUM_TIMEOUT', '30'))

# ===== CONFIGURAÇÕES DE LOGGING =====
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
LOG_FILE = os.path.join(LOGS_DIR, 'robot.log')
LOG_MAX_SIZE = int(os.getenv('LOG_MAX_SIZE', '10485760'))  # 10MB
LOG_BACKUP_COUNT = int(os.getenv('LOG_BACKUP_COUNT', '5'))

# ===== JWT (para API Gateway) =====
JWT_SECRET = os.getenv('JWT_SECRET', 'CHANGE_ME_your_jwt_secret_key_here')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = int(os.getenv('JWT_EXPIRATION_HOURS', '24'))

# ===== CONFIGURAÇÕES DE RETRY =====
MAX_RETRIES = int(os.getenv('MAX_RETRIES', '3'))
RETRY_DELAY = int(os.getenv('RETRY_DELAY', '5'))  # segundos

# ===== ROBOT CONFIG =====
ROBOT_CONFIG_FILE = os.path.join(PROJECT_ROOT, 'robot_config.json')


def get_config_value(key, default=None):
    """
    Obtém valor de configuração de forma segura

    Args:
        key: Chave da configuração
        default: Valor padrão se não encontrar

    Returns:
        Valor da configuração
    """
    return globals().get(key, default)


def validate_credentials():
    """
    Valida se as credenciais necessárias estão configuradas

    Returns:
        dict: Dicionário com status de validação
    """
    validation = {
        'financeiro': bool(FINANCIAL_USUARIO and FINANCIAL_SENHA and FINANCIAL_CODIGO_SEGURANCA),
        'contabil': bool(ACCOUNTING_USUARIO and ACCOUNTING_SENHA),
        'google_drive': os.path.exists(SERVICE_ACCOUNT_PATH)
    }

    validation['all_valid'] = all(validation.values())

    return validation


if __name__ == '__main__':
    # Teste de configurações
    print("=" * 50)
    print("CONFIGURAÇÕES DO SISTEMA")
    print("=" * 50)
    print(f"Ambiente: {ENVIRONMENT}")
    print(f"Debug: {DEBUG}")
    print(f"Servidor: {SERVER_HOST}:{SERVER_PORT}")
    print(f"\nDiretório do projeto: {PROJECT_ROOT}")
    print(f"\nValidação de credenciais:")
    validation = validate_credentials()
    print(f"  FINANCEIRO: {'✅' if validation['financeiro'] else '❌'}")
    print(f"  CONTABIL: {'✅' if validation['contabil'] else '❌'}")
    print(f"  Google Drive: {'✅' if validation['google_drive'] else '❌'}")
    print(f"\nTodas válidas: {'✅' if validation['all_valid'] else '❌'}")
