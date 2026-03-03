import os
import json
import requests
import threading
import time
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import jwt
from utils.robot_logger import robot_logger, log_api_call

app = Flask(__name__)
CORS(app)

# Configuração JWT
JWT_SECRET = os.getenv('JWT_SECRET', 'CHANGE_ME_your_jwt_secret_key_here')
JWT_ALG = "HS256"

# Configuração dos microserviços
# NOTA: Arquitetura unificada - todos os endpoints CONTABIL agora estão no servidor principal (porta 5569)
MICROSERVICES = {
    'server_unificado': {  # Nome lógico - servidor principal UNIFICADO (server.py na raiz)
        'host': 'localhost',
        'port': 5569,
        'base_path': '/api',
        'health_endpoint': '/health'
    },
    'condominios_api': {
        'host': 'localhost',
        'port': 5333,
        'base_path': '',
        'health_endpoint': '/health'
    }
}

# Mapeamento de rotas para microserviços
# TODOS os endpoints agora apontam para o servidor unificado (porta 5569)
ROUTE_MAPPING = {
    # Rotas FINANCEIRO - servidor unificado (novos endpoints)
    '/api/financeiro/folhapagamento': 'server_unificado',
    '/api/financeiro/bancario': 'server_unificado',
    '/api/financeiro/analitico': 'server_unificado',

    # Rotas CONTABIL - servidor unificado (novos endpoints)
    '/api/contabil/upload_folhapagamento': 'server_unificado',
    '/api/contabil/upload_autonomo': 'server_unificado',
    '/api/contabil/upload_unico': 'server_unificado',

    # Rotas FINANCEIRO - servidor unificado (endpoints antigos mantidos para compatibilidade)
    '/api/execute/integrado/': 'server_unificado',
    '/api/execute/salario': 'server_unificado',
    '/api/execute/ambos': 'server_unificado',
    '/api/execute/contabil/': 'server_unificado',
    '/api/execute/contabil-': 'server_unificado',
    '/api/execution/': 'server_unificado',

    # Rotas CONTABIL - servidor unificado
    '/api/execute/upload_folhapagamento/': 'server_unificado',
    '/api/execute/upload_autonomo/': 'server_unificado',
    '/api/execute/upload_unico/': 'server_unificado',
    # Aliases para compatibilidade (endpoints antigos)
    '/api/execute/uploadfolhapagamento/': 'server_unificado',
    '/api/execute/upload-autonomo/': 'server_unificado',
    '/api/execute/uploadunico/': 'server_unificado',

    # API de condomínios (única externa)
    '/api/condominios/': 'condominios_api',
}

def log_message(message, level='info'):
    """Log de mensagens com timestamp - integrado com robot.log"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prefix = f"[{timestamp}] [API-GATEWAY]"
    print(f"{prefix} {message}")

    # Enviar para log centralizado
    robot_logger.log_microservice('API_GATEWAY', message, level)

def get_microservice_for_route(path):
    """Determina qual microserviço deve atender a rota e retorna (service_name, route_prefix)"""
    for route_prefix, service_name in ROUTE_MAPPING.items():
        if path.startswith(route_prefix):
            return service_name, route_prefix

    # Fallback para web_interface (servidor principal)
    return 'web_interface', None

def make_request_to_microservice(service_name, method, path, data=None, params=None, route_prefix=None):
    """Faz requisição para um microserviço específico"""
    try:
        service_config = MICROSERVICES.get(service_name)
        if not service_config:
            return {'error': f'Microserviço {service_name} não encontrado'}, 404

        # Remover prefixo da rota para obter o path real do microserviço
        microservice_path = path
        if route_prefix and path.startswith(route_prefix):
            # Remover o prefixo, mantendo apenas o que vem depois
            microservice_path = path[len(route_prefix):]
            # Se sobrou algo, adicionar / no início se necessário
            if microservice_path and not microservice_path.startswith('/'):
                microservice_path = '/' + microservice_path
            # Se ficou vazio, usar /
            if not microservice_path:
                microservice_path = '/'

        # Construir URL
        base_url = f"http://{service_config['host']}:{service_config['port']}"
        url = f"{base_url}{microservice_path}"

        log_message(f"🔄 Roteando {method} {path} → {service_name}{microservice_path} ({url})")

        # Fazer requisição
        response = None
        if method.upper() == 'GET':
            response = requests.get(url, params=params, timeout=30)
        elif method.upper() == 'POST':
            response = requests.post(url, json=data, timeout=30)
        elif method.upper() == 'PUT':
            response = requests.put(url, json=data, timeout=30)
        elif method.upper() == 'DELETE':
            response = requests.delete(url, timeout=30)

        if response:
            return response.json(), response.status_code
        else:
            return {'error': 'Método HTTP não suportado'}, 405

    except requests.exceptions.ConnectionError:
        log_message(f"❌ Erro de conexão com {service_name} na porta {service_config['port']}", 'error')
        return {
            'error': f'Microserviço {service_name} não está disponível',
            'service': service_name,
            'port': service_config['port'],
            'suggestion': f'Inicie o serviço na porta {service_config["port"]}'
        }, 503
    except requests.exceptions.Timeout:
        log_message(f"⏰ Timeout na requisição para {service_name}", 'error')
        return {'error': f'Timeout na requisição para {service_name}'}, 504
    except Exception as e:
        log_message(f"❌ Erro na requisição para {service_name}: {str(e)}", 'error')
        return {'error': f'Erro interno: {str(e)}'}, 500

@app.route('/health', methods=['GET'])
def health():
    """Health check do API Gateway"""
    return jsonify({
        "status": "online",
        "service": "api-gateway",
        "version": "1.0.0",
        "port": 5571,
        "microservices": len(MICROSERVICES),
        "routes_configured": len(ROUTE_MAPPING)
    }), 200

@app.route('/health/all', methods=['GET'])
def health_all():
    """Health check de todos os microserviços"""
    results = {}

    for service_name, config in MICROSERVICES.items():
        try:
            url = f"http://{config['host']}:{config['port']}{config['health_endpoint']}"
            response = requests.get(url, timeout=5)
            results[service_name] = {
                'status': 'online' if response.status_code == 200 else 'error',
                'port': config['port'],
                'response_time': response.elapsed.total_seconds(),
                'data': response.json() if response.status_code == 200 else None
            }
        except Exception as e:
            results[service_name] = {
                'status': 'offline',
                'port': config['port'],
                'error': str(e)
            }

    # Status geral
    online_count = sum(1 for r in results.values() if r['status'] == 'online')
    total_count = len(results)

    return jsonify({
        'gateway_status': 'online',
        'microservices_status': {
            'online': online_count,
            'total': total_count,
            'percentage': round((online_count/total_count)*100, 1) if total_count > 0 else 0
        },
        'services': results
    })

@app.route('/api/services', methods=['GET'])
def list_services():
    """Lista todos os microserviços disponíveis"""
    services = {}
    for service_name, config in MICROSERVICES.items():
        services[service_name] = {
            'host': config['host'],
            'port': config['port'],
            'base_path': config['base_path'],
            'health_endpoint': config['health_endpoint']
        }

    return jsonify({
        'total_services': len(services),
        'services': services,
        'route_mapping': ROUTE_MAPPING
    })

@app.route('/gerar-token', methods=['GET'])
def gerar_token():
    """Gera token JWT para autenticação"""
    payload = {
        "exp": datetime.utcnow() + timedelta(hours=1),
        "iat": datetime.utcnow(),
        "sub": "api-gateway"
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)
    return jsonify({"token": token})

# Rota catch-all para roteamento automático
@app.route('/', defaults={'path': ''}, methods=['GET', 'POST', 'PUT', 'DELETE'])
@app.route('/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE'])
def proxy_request(path):
    """Roteia automaticamente requisições para os microserviços corretos"""
    start_time = time.time()

    # Reconstruir path completo
    full_path = f"/{path}" if path else "/"

    # Logs da requisição
    log_message(f"📨 {request.method} {full_path}")

    # Casos especiais - servir arquivos estáticos
    if path.startswith('css/') or path.startswith('js/') or path.endswith('.html'):
        service_name = 'web_interface'
        route_prefix = None
    else:
        # Determinar microserviço pela rota
        service_name, route_prefix = get_microservice_for_route(full_path)

    # Obter dados da requisição
    data = None
    if request.method in ['POST', 'PUT'] and request.is_json:
        data = request.get_json()

    params = dict(request.args) if request.args else None

    # Fazer requisição para microserviço
    result, status_code = make_request_to_microservice(
        service_name,
        request.method,
        full_path,
        data=data,
        params=params,
        route_prefix=route_prefix
    )

    # Calcular tempo de execução e registrar no log centralizado
    execution_time = time.time() - start_time
    log_api_call(full_path, request.method, status_code, execution_time)

    return jsonify(result), status_code

if __name__ == '__main__':
    print("🌐 ========================================")
    print("    API GATEWAY - Servidor Principal")
    print("🌐 ========================================")
    print()
    print("🚀 Iniciando API Gateway...")
    print("📍 Gateway disponível em: http://localhost:5571")
    print()
    print("🔗 Microserviços gerenciados:")
    for service_name, config in MICROSERVICES.items():
        print(f"   • {service_name}: {config['host']}:{config['port']}")
    print()
    print("📋 Endpoints especiais:")
    print("   • GET  /health - Health do gateway")
    print("   • GET  /health/all - Health de todos os serviços")
    print("   • GET  /api/services - Lista microserviços")
    print()
    print("✨ Todas as rotas são roteadas automaticamente!")
    print("🔄 Pressione Ctrl+C para parar")
    print()

    # Inicializar logging centralizado
    robot_logger.log_microservice('API_GATEWAY', 'Iniciando API Gateway na porta 5571')
    robot_logger.log_microservice('API_GATEWAY', f'Microserviços configurados: {len(MICROSERVICES)}')

    app.run(host='0.0.0.0', port=5571, debug=False)