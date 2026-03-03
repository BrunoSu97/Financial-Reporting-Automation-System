import sys
import os
# Import integrador para rotas CONTABIL
# Como server.py agora está na raiz, o diretório atual é o projeto
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)
try:
    from financial_accounting_integrator import FinancialAccountingIntegrator
except ImportError:
    FinancialAccountingIntegrator = None

# Import do sistema de logging centralizado
try:
    from utils.robot_logger import robot_logger, log_service_message, setup_service_logging
except ImportError:
    robot_logger = None
    def log_service_message(service, message, level='info'):
        print(f"[{service}] {message}")
    def setup_service_logging(service):
        pass
#!/usr/bin/env python3

# -*- coding: utf-8 -*-
from flask import Flask, request, jsonify
from flask_socketio import SocketIO
from threading import Thread
from datetime import datetime
import time
import os
import logging
from pathlib import Path
import requests

# Função de log - integrada com robot.log
try:
    from financial_accounting_integrator import log_message as integrator_log
    def log_message(msg, level=None):
        integrator_log(msg, level)
        log_service_message('WEB_INTERFACE', msg, level or 'info')
except ImportError:
    def log_message(msg, level=None):
        print(f"LOG [{level or 'info'}]: {msg}")
        log_service_message('WEB_INTERFACE', msg, level or 'info')

# Função auxiliar para logar em endpoint específico
def log_endpoint(endpoint_name, message, level='info'):
    """
    Loga mensagem apenas no robot.log centralizado

    Args:
        endpoint_name: Nome do endpoint (ex: 'FOLHAPAGAMENTO', 'SALARIO')
        message: Mensagem a ser logada
        level: Nível do log ('info', 'error', 'warning', 'debug')
    """
    # Log no robot.log centralizado
    log_service_message('WEB_INTERFACE', f"[{endpoint_name}] {message}", level)

# Função de progresso (dummy se não existir)
def update_progress(progress, message):
    pass

# Função de validação para parâmetros Google Drive
def validate_google_drive_params(base_folder_name=None):
    """Valida parâmetros do Google Drive"""
    errors = []
    
    if base_folder_name:
        # Validar nome da pasta (sem caracteres especiais perigosos)
        if not isinstance(base_folder_name, str):
            errors.append("base_folder_name deve ser uma string")
        elif len(base_folder_name.strip()) == 0:
            errors.append("base_folder_name não pode estar vazio")
        elif len(base_folder_name) > 100:
            errors.append("base_folder_name não pode ter mais de 100 caracteres")
        else:
            # Caracteres não permitidos no Google Drive
            forbidden_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
            if any(char in base_folder_name for char in forbidden_chars):
                errors.append(f"base_folder_name contém caracteres não permitidos: {', '.join(forbidden_chars)}")
    
    return errors

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Variáveis globais
current_execution = None
execution_cancelled = False
execution_start_time = None
execution_type = None

# ===== ROTAS PARA FLUXOS INTEGRADOS FINANCEIRO + CONTABIL =====
from flask import make_response
import requests

# ===== NOVA ROTA PARA SALÁRIO =====
@app.route('/api/execute/salario', methods=['POST'])
@app.route('/api/execute/salario/executar', methods=['POST'])
def api_execute_salario():
    """Executa folha de pagamento Financeiro e ambos uploads Contabil em sequência"""
    # Recebe todos os parâmetros necessários
    data = request.get_json() or {}

    # Parâmetros para Financeiro e Contabil
    codigo_condominio_raw = data.get('codigo_condominio')
    conta_contabil = data.get('conta_contabil')
    
    # Processar codigo_condominio (mesmo que API folhapagamento)
    if codigo_condominio_raw is None:
        return jsonify({
            'success': False,
            'error': 'Parâmetro codigo_condominio é obrigatório para API salário'
        }), 400
    elif isinstance(codigo_condominio_raw, (int, str)):
        # Valor único
        codigo_condominio = int(codigo_condominio_raw)
    elif isinstance(codigo_condominio_raw, list):
        # Lista de códigos - API salário processará um por vez
        try:
            codigo_condominio = [int(codigo) for codigo in codigo_condominio_raw]
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'error': 'codigo_condominio deve conter apenas números válidos'
            }), 400
    else:
        return jsonify({
            'success': False,
            'error': 'codigo_condominio deve ser um número ou lista de números'
        }), 400
    numero_relatorio = data.get('numero_relatorio')
    # Aceita mes como '8', '8-1', etc.
    mes_param = data.get('mes')
    ano = int(data.get('ano')) if data.get('ano') else None
    if mes_param:
        if isinstance(mes_param, int):
            mes = mes_param
        elif isinstance(mes_param, str):
            if '-' in mes_param:
                # Exemplo: '8-1'
                partes = mes_param.split('-')
                try:
                    base_mes = int(partes[0])
                    ajuste = int(partes[1])
                    mes = base_mes
                except Exception:
                    mes = None
            else:
                try:
                    mes = int(mes_param)
                except Exception:
                    mes = None
        else:
            mes = None
    else:
        mes = None
    instrucao = data.get('instrucao')
    autonomos = data.get('autonomos', False)
    base_folder_name = data.get('base_folder_name', 'RELATORIOS-FINANCEIROS')  # Pasta destino Google Drive
    drive_compartilhado_id_upload = data.get('drive_compartilhado_id_upload')  # ID do drive para upload

    # Ajuste de mês/ano para Financeiro (se mes_param tem '-1', faz ajuste)
    if mes_param and isinstance(mes_param, str) and '-' in mes_param and ano is not None:
        base_mes, ajuste = mes_param.split('-')
        try:
            base_mes = int(base_mes)
            ajuste = int(ajuste)
            wise_mes = base_mes - ajuste
            wise_ano = ano
            while wise_mes < 1:
                wise_mes += 12
                wise_ano -= 1
            while wise_mes > 12:
                wise_mes -= 12
                wise_ano += 1
        except Exception:
            wise_mes = mes
            wise_ano = ano
    else:
        wise_mes = mes
        wise_ano = ano

    # URL da API FINANCEIRO
    url_wise = 'http://localhost:5569/api/execute/integrado/folhapagamento'

    # Monta payload para Financeiro (com mês/ano ajustados)
    payload_wise = {
        'codigo_condominio': codigo_condominio,
        'conta_contabil': conta_contabil,
        'numero_relatorio': numero_relatorio,
        'mes': wise_mes,
        'ano': wise_ano,
        'instrucao': instrucao,
        'autonomos': autonomos,
        'base_folder_name': base_folder_name,  # Pasta destino Google Drive
        'drive_compartilhado_id_upload': drive_compartilhado_id_upload  # ID do drive para upload
    }


    # Chama Financeiro
    try:
        resp_wise = requests.post(url_wise, json=payload_wise)
        wise_result = resp_wise.json() if resp_wise.status_code == 200 else {'success': False, 'error': resp_wise.text}
    except Exception as e:
        wise_result = {'success': False, 'error': f'Erro ao chamar Financeiro: {str(e)}'}

    # Aguarda Financeiro realmente iniciar (status running=True)
    status_url = 'http://localhost:5569/api/execution/status'
    max_wait = 600  # segundos (10 minutos)
    wait_interval = 2  # segundos
    waited = 0
    log_message("[SALARIO] Polling até Financeiro iniciar...")
    while waited < max_wait:
        try:
            log_message(f"[SALARIO] Polling (aguardando iniciar): {waited}s")
            status_resp = requests.get(status_url)
            status_json = status_resp.json()
            log_message(f"[SALARIO] Status response: {status_json}")
            if status_json.get('running'):
                log_message("[SALARIO] Financeiro iniciou execução.")
                break
        except Exception as e:
            log_message(f"[SALARIO] Erro ao consultar status: {e}", 'error')
            break
        time.sleep(wait_interval)
        waited += wait_interval

    # Agora aguarda Financeiro terminar (status running=False)
    waited = 0
    log_message("[SALARIO] Polling até Financeiro terminar...")
    while waited < max_wait:
        try:
            log_message(f"[SALARIO] Polling (aguardando terminar): {waited}s")
            status_resp = requests.get(status_url)
            status_json = status_resp.json()
            log_message(f"[SALARIO] Status response: {status_json}")
            if not status_json.get('running'):
                time.sleep(1)  # Pequeno delay extra
                log_message("[SALARIO] Financeiro terminou execução.")
                break
        except Exception as e:
            log_message(f"[SALARIO] Erro ao consultar status: {e}", 'error')
            break
        time.sleep(wait_interval)
        waited += wait_interval

    # ========================================
    # VALIDAÇÃO AUTOMÁTICA DE PARES DE ARQUIVOS
    # ========================================
    validacao_resultado = None

    # Só valida se o processo Financeiro teve sucesso
    if wise_result.get('success'):
        try:
            log_message("[SALARIO] 🔍 Iniciando validação automática de pares de arquivos...", 'info')

            # Construir date_string para validação (formato: MM/YYYY)
            date_string_validacao = None
            if mes and ano:
                date_string_validacao = f"{mes:02d}/{ano}"
                log_message(f"[SALARIO] 📅 Data string para validação: {date_string_validacao}", 'info')

            # Determinar base_folder_name (pode vir de base_folder_name ou usar padrão)
            folder_validacao = base_folder_name if base_folder_name else 'RELATORIOS-FINANCEIROS'
            log_message(f"[SALARIO] 📁 Pasta para validação: {folder_validacao}", 'info')

            # Executar validação
            if date_string_validacao:
                from financial_automations.google_drive_upload import validar_pares_arquivos

                validacao_resultado = validar_pares_arquivos(
                    date_string=date_string_validacao,
                    base_folder_name=folder_validacao,
                    drive_compartilhado_id=drive_compartilhado_id_upload
                )

                # Log do resultado
                if validacao_resultado and validacao_resultado.get('success'):
                    total_condominios = validacao_resultado.get('total_condominios', 0)
                    completos = validacao_resultado.get('completos', 0)
                    incompletos = validacao_resultado.get('incompletos', 0)

                    log_message(
                        f"[SALARIO] ✅ Validação concluída: {completos}/{total_condominios} pares completos, "
                        f"{incompletos} incompletos",
                        'info'
                    )

                    # Se houver incompletos, logar detalhes
                    if incompletos > 0:
                        pares_incompletos = validacao_resultado.get('pares_incompletos', {})
                        for codigo, info in list(pares_incompletos.items())[:5]:  # Mostrar até 5 primeiros
                            faltando = []
                            if not info.get('analitico'):
                                faltando.append('ANALÍTICO')
                            if not info.get('bancario'):
                                faltando.append('BANCÁRIO')
                            log_message(
                                f"[SALARIO] ⚠️  Condomínio {codigo}: Faltam {', '.join(faltando)}",
                                'warning'
                            )
                else:
                    log_message(
                        f"[SALARIO] ❌ Erro na validação: {validacao_resultado.get('error', 'Erro desconhecido')}",
                        'error'
                    )
            else:
                log_message("[SALARIO] ⏭️  Validação pulada: mes/ano não fornecidos", 'warning')

        except Exception as e:
            log_message(f"[SALARIO] ❌ Erro ao executar validação: {str(e)}", 'error')
            validacao_resultado = {
                'success': False,
                'error': f'Erro ao validar pares: {str(e)}'
            }
    else:
        log_message("[SALARIO] ⏭️  Validação pulada: processo Financeiro não teve sucesso", 'warning')

    # Retorna resultado FINANCEIRO + validação
    response_data = {
        'financial_folhapagamento': wise_result
    }

    # Adicionar validação se foi executada
    if validacao_resultado:
        response_data['validacao_pares'] = validacao_resultado

    return jsonify(response_data)

@app.route('/api/execute/integrado/bancario', methods=['POST'])
@app.route('/api/execute/integrado/bancario/executar', methods=['POST'])
def api_execute_integrado_bancario():
    """Executa fluxo integrado bancário: FINANCEIRO → CONTABIL"""
    global current_execution, execution_cancelled
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    execution_cancelled = False
    
    # Obtém parâmetros da requisição
    data = request.get_json() or {}
    codigo_condominio = data.get('codigo_condominio')  # None para todos, int para específico
    conta_contabil = data.get('conta_contabil')
    base_folder_name = data.get('base_folder_name', 'RELATORIOS-FINANCEIROS')  # Google Drive folder
    
    # Validar parâmetros Google Drive
    drive_errors = validate_google_drive_params(base_folder_name)
    if drive_errors:
        return jsonify({
            'success': False,
            'error': 'Parâmetros Google Drive inválidos',
            'details': drive_errors
        }), 400
    
    def run_integrado_bancario():
        global current_execution, execution_cancelled
    # current_execution deve ser a thread, não string
        
        try:
            if codigo_condominio:
                log_message(f"🏦 === INICIANDO FLUXO INTEGRADO BANCÁRIO - CONDOMÍNIO {codigo_condominio} ===")
            else:
                log_message("🏦 === INICIANDO FLUXO INTEGRADO BANCÁRIO - TODOS CONDOMÍNIOS ===")
            log_message("📥 FINANCEIRO (Download) → 📤 CONTABIL (Upload)")
            
            # Importa o integrador
            try:
                # Adiciona o diretório pai ao path se necessário
                import sys
                current_dir = os.path.dirname(os.path.abspath(__file__))
                if current_dir not in sys.path:
                    sys.path.append(current_dir)
                
                from financial_accounting_integrator import FinancialAccountingIntegrator
                
                log_message("✅ Integrador importado com sucesso")
                
                # Cria instância do integrador
                integrator = FinancialAccountingIntegrator()
                
                # Executa fluxo bancário integrado
                socketio.emit('progress_update', {
                    'progress': 10,
                    'message': f'Iniciando automação FINANCEIRO bancária{"" if not codigo_condominio else f" para condomínio {codigo_condominio}"}...'
                })
                
                resultado = integrator.executar_fluxo_bancario_completo(codigo_condominio, conta_contabil, base_folder_name)
                
                if resultado:
                    log_message("🎉 FLUXO BANCÁRIO INTEGRADO CONCLUÍDO COM SUCESSO!", 'success')
                    log_message("✅ Arquivo baixado do FINANCEIRO e enviado para CONTABIL")
                    
                    socketio.emit('execution_complete', {
                        'tipo': 'integrado_bancario',
                        'success': True,
                        'message': 'Fluxo bancário integrado concluído com sucesso!'
                    })
                else:
                    log_message("❌ FLUXO BANCÁRIO INTEGRADO FALHOU!", 'error')
                    log_message("⚠️ Verifique os logs para detalhes")
                    
                    socketio.emit('execution_error', {
                        'tipo': 'integrado_bancario',
                        'error': 'Fluxo bancário integrado falhou'
                    })
                
            except ImportError as e:
                error_msg = f"❌ Erro ao importar integrador: {str(e)}"
                log_message(error_msg, 'error')
                log_message("📁 Certifique-se de que financial_accounting_integrator.py existe", 'warning')
                
                socketio.emit('execution_error', {
                    'tipo': 'integrado_bancario',
                    'error': error_msg
                })
                
        except Exception as e:
            error_msg = f"❌ Erro inesperado no fluxo integrado: {str(e)}"
            log_message(error_msg, 'error')
            
            socketio.emit('execution_error', {
                'tipo': 'integrado_bancario',
                'error': error_msg
            })
        finally:
                current_execution = None
    
    # Executa em thread separada
    thread = Thread(target=run_integrado_bancario)
    current_execution = thread
    thread.start()
    
    return jsonify({
        'success': True,
        'message': 'Fluxo bancário integrado iniciado'
    })

@app.route('/api/execute/integrado/analitico', methods=['POST'])
@app.route('/api/execute/integrado/analitico/executar', methods=['POST'])
def api_execute_integrado_analitico():
    """Executa fluxo integrado analítico: FINANCEIRO → CONTABIL"""
    global current_execution, execution_cancelled
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    execution_cancelled = False
    
    # Obtém parâmetros da requisição
    data = request.get_json() or {}
    codigo_condominio = data.get('codigo_condominio')  # None para todos, int para específico
    conta_contabil = data.get('conta_contabil')
    base_folder_name = data.get('base_folder_name', 'RELATORIOS-FINANCEIROS')  # Google Drive folder
    
    # Validar parâmetros Google Drive
    drive_errors = validate_google_drive_params(base_folder_name)
    if drive_errors:
        return jsonify({
            'success': False,
            'error': 'Parâmetros Google Drive inválidos',
            'details': drive_errors
        }), 400
    
    def run_integrado_analitico():
        global current_execution, execution_cancelled
    # current_execution deve ser a thread, não string
        
        try:
            if codigo_condominio:
                log_message(f"📊 === INICIANDO FLUXO INTEGRADO ANALÍTICO - CONDOMÍNIO {codigo_condominio} ===")
            else:
                log_message("📊 === INICIANDO FLUXO INTEGRADO ANALÍTICO - TODOS CONDOMÍNIOS ===")
            log_message("📥 FINANCEIRO (Download) → 📤 CONTABIL (Upload)")
            
            # Importa o integrador
            try:
                import sys
                current_dir = os.path.dirname(os.path.abspath(__file__))
                if current_dir not in sys.path:
                    sys.path.append(current_dir)
                
                from financial_accounting_integrator import FinancialAccountingIntegrator
                
                log_message("✅ Integrador importado com sucesso")
                
                # Cria instância do integrador
                integrator = FinancialAccountingIntegrator()
                
                # Executa fluxo analítico integrado
                socketio.emit('progress_update', {
                    'progress': 10,
                    'message': f'Iniciando automação FINANCEIRO analítica{"" if not codigo_condominio else f" para condomínio {codigo_condominio}"}...'
                })
                
                resultado = integrator.executar_fluxo_analitico_completo(codigo_condominio, conta_contabil, base_folder_name)
                
                if resultado:
                    log_message("🎉 FLUXO ANALÍTICO INTEGRADO CONCLUÍDO COM SUCESSO!", 'success')
                    log_message("✅ Arquivo baixado do FINANCEIRO e enviado para CONTABIL")
                    
                    socketio.emit('execution_complete', {
                        'tipo': 'integrado_analitico',
                        'success': True,
                        'message': 'Fluxo analítico integrado concluído com sucesso!'
                    })
                else:
                    log_message("❌ FLUXO ANALÍTICO INTEGRADO FALHOU!", 'error')
                    log_message("⚠️ Verifique os logs para detalhes")
                    
                    socketio.emit('execution_error', {
                        'tipo': 'integrado_analitico',
                        'error': 'Fluxo analítico integrado falhou'
                    })
                
            except ImportError as e:
                error_msg = f"❌ Erro ao importar integrador: {str(e)}"
                log_message(error_msg, 'error')
                
                socketio.emit('execution_error', {
                    'tipo': 'integrado_analitico',
                    'error': error_msg
                })
                
        except Exception as e:
            error_msg = f"❌ Erro inesperado no fluxo integrado: {str(e)}"
            log_message(error_msg, 'error')
            
            socketio.emit('execution_error', {
                'tipo': 'integrado_analitico',
                'error': error_msg
            })
        finally:
            current_execution = None
    
    # Executa em thread separada
    thread = Thread(target=run_integrado_analitico)
    current_execution = thread
    thread.start()
    
    return jsonify({
        'success': True,
        'message': 'Fluxo analítico integrado iniciado'
    })

@app.route('/api/financeiro/folhapagamento', methods=['POST'])
@app.route('/api/financeiro/folhapagamento/executar', methods=['POST'])
# Aliases para compatibilidade (manter endpoints antigos funcionando)
@app.route('/api/execute/integrado/folhapagamento', methods=['POST'])
@app.route('/api/execute/integrado/folhapagamento/executar', methods=['POST'])
def api_execute_integrado_folhapagamento():
    """Executa os fluxos bancário e analítico juntos (folha de pagamento)"""
    global current_execution, execution_cancelled

    # Log de início da requisição
    log_endpoint('FOLHAPAGAMENTO', '🚀 Nova requisição recebida', 'info')

    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    execution_cancelled = False
    
    # Obtém parâmetros da requisição
    data = request.get_json() or {}
    codigo_condominio_raw = data.get('codigo_condominio')  # None, int, str ou list
    conta_contabil = data.get('conta_contabil')
    numero_relatorio = data.get('numero_relatorio')
    mes = data.get('mes')
    ano = data.get('ano')
    instrucao = data.get('instrucao')
    autonomos = data.get('autonomos', False)
    base_folder_name = data.get('base_folder_name', 'RELATORIOS-FINANCEIROS')  # Google Drive folder
    # Aceitar tanto 'drive_compartilhado_id' quanto 'drive_compartilhado_id_upload' para compatibilidade
    drive_compartilhado_id_upload = data.get('drive_compartilhado_id_upload') or data.get('drive_compartilhado_id')

    # Log de debug para base_folder_name
    log_endpoint('FOLHAPAGAMENTO', f"📂 Parâmetro recebido - base_folder_name: '{base_folder_name}'", 'info')
    log_endpoint('FOLHAPAGAMENTO', f"☁️ Parâmetro recebido - drive_compartilhado_id: '{drive_compartilhado_id_upload}'", 'info')
    log_endpoint('FOLHAPAGAMENTO', f"📋 Todos os parâmetros recebidos: {list(data.keys())}", 'debug')

    # Parâmetros de exceções para condomínios
    condominios_usar_mes_atual = data.get('condominios_usar_mes_atual', [])  # Lista de condomínios que usam mês atual
    condominios_excluir = data.get('condominios_excluir', [])  # Lista de condomínios a excluir do lote
    
    # Processar codigo_condominio para múltiplos formatos
    codigos_condominios = []
    if codigo_condominio_raw is None:
        # None = todos os condomínios (comportamento original)
        codigos_condominios = None
    elif isinstance(codigo_condominio_raw, (int, str)):
        # Verificar se é "todos" (string especial)
        if isinstance(codigo_condominio_raw, str) and codigo_condominio_raw.lower() == 'todos':
            codigos_condominios = None  # Tratar como todos os condomínios
        # Verificar se é um range (formato "6-482", "482 -", "482-" ou "150,160,170")
        elif isinstance(codigo_condominio_raw, str) and ("-" in codigo_condominio_raw or "," in codigo_condominio_raw):
            try:
                from utils.condominios_utils import expandir_range_condominios
                codigos_condominios = expandir_range_condominios(codigo_condominio_raw)
                log_message(f"🔄 Range expandido '{codigo_condominio_raw}' -> {len(codigos_condominios)} condomínios")
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': f'Erro ao processar range de condomínios: {str(e)}'
                }), 400
        else:
            # Valor único - converter para lista
            try:
                codigos_condominios = [int(codigo_condominio_raw)]
            except ValueError:
                return jsonify({
                    'success': False,
                    'error': f'codigo_condominio inválido: "{codigo_condominio_raw}". Use um número, "todos", ou range ("6-482", "482-")'
                }), 400
    elif isinstance(codigo_condominio_raw, list):
        # Lista de códigos
        try:
            codigos_condominios = [int(codigo) for codigo in codigo_condominio_raw]
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'error': 'codigo_condominio deve conter apenas números válidos'
            }), 400
    else:
        return jsonify({
            'success': False,
            'error': 'codigo_condominio deve ser um número, lista de números, range ("482 -"), ou omitido (para todos)'
        }), 400
    
    # Validar parâmetros Google Drive
    drive_errors = validate_google_drive_params(base_folder_name)
    if drive_errors:
        log_endpoint('FOLHAPAGAMENTO', f"❌ Validação falhou: {drive_errors}", 'error')
        return jsonify({
            'success': False,
            'error': 'Parâmetros Google Drive inválidos',
            'details': drive_errors
        }), 400

    # Log de confirmação dos parâmetros processados
    if codigos_condominios:
        log_endpoint('FOLHAPAGAMENTO', f"📋 Processando {len(codigos_condominios)} condomínios", 'info')
    else:
        log_endpoint('FOLHAPAGAMENTO', f"📋 Processando TODOS os condomínios", 'info')

    def run_integrado_folhapagamento():
        global current_execution, execution_cancelled
    # current_execution deve ser a thread, não string
        try:
            # Importar os no escopo da função para garantir disponibilidade na thread
            import os

            if codigos_condominios:
                if len(codigos_condominios) == 1:
                    msg = f"🚀🚀 === INICIANDO FOLHA DE PAGAMENTO (FINANCEIRO bancário + analítico) - CONDOMÍNIO {codigos_condominios[0]} ==="
                    log_message(msg)
                    log_endpoint('FOLHAPAGAMENTO', f"Iniciando processamento - Condomínio {codigos_condominios[0]}", 'info')
                else:
                    msg = f"🚀🚀 === INICIANDO FOLHA DE PAGAMENTO (FINANCEIRO bancário + analítico) - MÚLTIPLOS CONDOMÍNIOS {codigos_condominios} ==="
                    log_message(msg)
                    log_endpoint('FOLHAPAGAMENTO', f"Iniciando processamento - {len(codigos_condominios)} condomínios", 'info')
            else:
                msg = "🚀🚀 === INICIANDO FOLHA DE PAGAMENTO (FINANCEIRO bancário + analítico) - TODOS CONDOMÍNIOS ==="
                log_message(msg)
                log_endpoint('FOLHAPAGAMENTO', "Iniciando processamento - TODOS os condomínios", 'info')
            log_message("🏦 Bancário (FINANCEIRO) + 📊 Analítico (FINANCEIRO) - CONTABIL DESATIVADO")

            try:
                import sys
                current_dir = os.path.dirname(os.path.abspath(__file__))
                if current_dir not in sys.path:
                    sys.path.append(current_dir)

                from financial_automations.relacao_bancaria import FinancialAutomation
                from financial_automations.analitico import FinancialAutomacaoAnalitico
                from utils.robot_config_reader import robot_config

                log_message("✅ Automação Financeiro importada com sucesso")

                # Determinar mensagem baseada nos condomínios
                if codigos_condominios:
                    if len(codigos_condominios) == 1:
                        condominios_msg = f" para condomínio {codigos_condominios[0]}"
                    else:
                        condominios_msg = f" para {len(codigos_condominios)} condomínios {codigos_condominios}"
                else:
                    condominios_msg = " para todos os condomínios"
                
                socketio.emit('progress_update', {
                    'progress': 5,
                    'message': f'Iniciando folha de pagamento (FINANCEIRO bancário + analítico){condominios_msg}...'
                })

                # Determinar quais condomínios processar
                condominios_para_processar = []
                if codigos_condominios is None:
                    # None = todos os condomínios - usar método original
                    log_message("Processando TODOS os condomínios disponíveis")
                    if autonomos:
                        financial_analitico = FinancialAutomacaoAnalitico()
                        sucesso_total = financial_analitico.processar_todos_condominios(
                            mes=mes,
                            ano=ano,
                            numero_relatorio=numero_relatorio,
                            instrucao_selecao=instrucao,
                            autonomo=True,
                            base_folder_name=base_folder_name,
                            drive_compartilhado_id_upload=drive_compartilhado_id_upload,
                            condominios_usar_mes_atual=condominios_usar_mes_atual,
                            condominios_excluir=condominios_excluir
                        )
                    else:
                        financial_bancario = FinancialAutomation()
                        sucesso_bancario = financial_bancario.processar_todos_condominios(
                            mes=mes,
                            ano=ano,
                            numero_relatorio=numero_relatorio,
                            base_folder_name=base_folder_name,
                            drive_compartilhado_id_upload=drive_compartilhado_id_upload,
                            condominios_usar_mes_atual=condominios_usar_mes_atual,
                            condominios_excluir=condominios_excluir
                        )
                        financial_analitico = FinancialAutomacaoAnalitico()
                        sucesso_analitico = financial_analitico.processar_todos_condominios(
                            mes=mes,
                            ano=ano,
                            numero_relatorio=numero_relatorio,
                            instrucao_selecao=instrucao,
                            base_folder_name=base_folder_name,
                            drive_compartilhado_id_upload=drive_compartilhado_id_upload,
                            condominios_usar_mes_atual=condominios_usar_mes_atual,
                            condominios_excluir=condominios_excluir
                        )
                        sucesso_total = sucesso_bancario and sucesso_analitico

                        # ============================================================
                        # VALIDAÇÃO NO GOOGLE DRIVE + REPROCESSAMENTO COM RETRY
                        # ============================================================
                        import json
                        pasta_arquivos = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arquivos")

                        # REPROCESSAMENTO COM RETRY: Tenta até conseguir todos os pares ou atingir máximo de tentativas
                        from financial_automations.google_drive_upload import validar_pares_arquivos

                        MAX_TENTATIVAS_RETRY = 5  # Máximo de rodadas de retry (aumentado para cobrir mais erros)
                        tentativa_atual = 0

                        # Construir date_string para validação no Drive (formato MM/YYYY)
                        if mes and ano:
                            # Processar mês se tiver formato "X-Y"
                            mes_validacao = mes
                            if isinstance(mes, str) and '-' in str(mes):
                                try:
                                    partes = str(mes).split('-')
                                    mes_validacao = int(partes[0])
                                except:
                                    mes_validacao = mes
                            date_string_validacao = f"{int(mes_validacao):02d}/{ano}"
                        else:
                            # Usar mês/ano atual
                            date_string_validacao = datetime.now().strftime("%m/%Y")

                        while tentativa_atual < MAX_TENTATIVAS_RETRY:
                            tentativa_atual += 1

                            log_message(f"\n🔍 ========================================")
                            log_message(f"🔍 VALIDAÇÃO NO GOOGLE DRIVE - TENTATIVA {tentativa_atual}/{MAX_TENTATIVAS_RETRY}")
                            log_message(f"🔍 Período: {date_string_validacao}")
                            log_message(f"🔍 ========================================\n")

                            # Validar pares diretamente no Google Drive
                            resultado_validacao = validar_pares_arquivos(
                                date_string=date_string_validacao,
                                base_folder_name=base_folder_name,
                                drive_compartilhado_id=drive_compartilhado_id_upload
                            )

                            if not resultado_validacao.get('success'):
                                log_message(f"❌ Erro na validação do Drive: {resultado_validacao.get('error', 'Desconhecido')}")
                                break

                            # Filtrar pares incompletos excluindo condomínios que não devem ser processados
                            pares_incompletos_todos = resultado_validacao.get('pares_incompletos', {})
                            pares_incompletos = {
                                k: v for k, v in pares_incompletos_todos.items()
                                if not robot_config.deve_excluir_do_lote(str(k), condominios_excluir)
                            }

                            # Se todos os pares estão completos, sucesso!
                            if not pares_incompletos:
                                log_message(f"\n🎉 ========================================")
                                log_message(f"🎉 TODOS OS PARES ESTÃO COMPLETOS NO DRIVE!")
                                log_message(f"🎉 Total: {resultado_validacao.get('completos', 0)} condomínios com par completo")
                                log_message(f"🎉 ========================================\n")
                                break

                            # Se é a última tentativa, não reprocessar mais
                            if tentativa_atual >= MAX_TENTATIVAS_RETRY:
                                log_message(f"\n⚠️ ========================================")
                                log_message(f"⚠️ MÁXIMO DE TENTATIVAS ATINGIDO ({MAX_TENTATIVAS_RETRY})")
                                log_message(f"⚠️ Ainda restam {len(pares_incompletos)} condomínios com pares incompletos")
                                log_message(f"⚠️ ========================================\n")

                                # Listar detalhadamente quais condomínios e arquivos faltam
                                log_message(f"📋 DETALHAMENTO DOS CONDOMÍNIOS COM FALHAS:")
                                for codigo, info in sorted(pares_incompletos.items(), key=lambda x: int(x[0])):
                                    falta_bancario = not info.get('bancario', False)
                                    falta_analitico = not info.get('analitico', False)
                                    arquivos_faltando = []
                                    if falta_bancario:
                                        arquivos_faltando.append('BANCÁRIO (relbanc)')
                                    if falta_analitico:
                                        arquivos_faltando.append('ANALÍTICO')
                                    log_message(f"   ❌ Condomínio {codigo}: Falta {', '.join(arquivos_faltando)}")

                                # Salvar lista final de falhas em logs/financeiro/YYYY-MM/
                                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                                ano_mes = datetime.now().strftime("%Y-%m")
                                pasta_logs_wise = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "financeiro", ano_mes)
                                os.makedirs(pasta_logs_wise, exist_ok=True)
                                json_file = os.path.join(pasta_logs_wise, f"validacao_final_{timestamp}.json")
                                with open(json_file, 'w', encoding='utf-8') as f:
                                    json.dump({
                                        'tentativas': tentativa_atual,
                                        'pares_incompletos': pares_incompletos,
                                        'data_validacao': date_string_validacao
                                    }, f, indent=2, ensure_ascii=False)
                                log_message(f"\n💾 Lista final de falhas salva em: {json_file}")
                                break

                            # Reprocessar condomínios com pares incompletos
                            log_message(f"\n🔄 ========================================")
                            log_message(f"🔄 REPROCESSAMENTO - TENTATIVA {tentativa_atual}/{MAX_TENTATIVAS_RETRY}")
                            log_message(f"🔄 {len(pares_incompletos)} condomínios com arquivo faltando")
                            log_message(f"🔄 ========================================\n")

                            # Salvar lista de falhas em logs/financeiro/YYYY-MM/
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            ano_mes = datetime.now().strftime("%Y-%m")
                            pasta_logs_wise = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "financeiro", ano_mes)
                            os.makedirs(pasta_logs_wise, exist_ok=True)
                            json_file = os.path.join(pasta_logs_wise, f"validacao_tentativa{tentativa_atual}_{timestamp}.json")
                            with open(json_file, 'w', encoding='utf-8') as f:
                                json.dump(pares_incompletos, f, indent=2, ensure_ascii=False)
                            log_message(f"💾 Lista de falhas salva em: {json_file}\n")

                            recuperados = 0
                            total_para_reprocessar = len(pares_incompletos)

                            # Retry individual para cada tipo de arquivo
                            MAX_RETRY_INDIVIDUAL = 2  # Até 2 tentativas por arquivo dentro de cada rodada

                            for idx, (codigo, info) in enumerate(pares_incompletos.items(), 1):
                                falta_bancario = not info.get('bancario', False)
                                falta_analitico = not info.get('analitico', False)

                                log_message(f"\n🔄 [{idx}/{total_para_reprocessar}] Reprocessando condomínio {codigo}")

                                # Obter mês correto
                                mes_para_usar = robot_config.obter_mes_para_condominio(
                                    int(codigo),
                                    mes,
                                    condominios_usar_mes_atual
                                )

                                try:
                                    # Reprocessar arquivo bancário se faltando (com retry individual)
                                    if falta_bancario:
                                        sucesso_bancario_retry = False
                                        for retry_bancario in range(MAX_RETRY_INDIVIDUAL):
                                            if sucesso_bancario_retry:
                                                break
                                            if retry_bancario > 0:
                                                log_message(f"   🔄 Tentativa {retry_bancario + 1}/{MAX_RETRY_INDIVIDUAL} BANCÁRIO para condomínio {codigo}...")
                                                time.sleep(3)  # Delay antes de retry
                                            else:
                                                log_message(f"   🔄 Reprocessando BANCÁRIO para condomínio {codigo}...")

                                            financial_bancario_retry = FinancialAutomation()
                                            try:
                                                sucesso_bancario_retry = financial_bancario_retry.processar_condominio_individual(
                                                    codigo_condominio=int(codigo),
                                                    mes=mes_para_usar,
                                                    ano=ano,
                                                    numero_relatorio=numero_relatorio,
                                                    executar_ahreas=False,
                                                    base_folder_name=base_folder_name,
                                                    drive_compartilhado_id_upload=drive_compartilhado_id_upload
                                                )
                                                if sucesso_bancario_retry:
                                                    log_message(f"   ✅ Bancário processado para condomínio {codigo}")
                                                    recuperados += 1
                                                elif retry_bancario == MAX_RETRY_INDIVIDUAL - 1:
                                                    log_message(f"   ❌ Falha ao processar bancário para condomínio {codigo} após {MAX_RETRY_INDIVIDUAL} tentativas")
                                            except Exception as e_bancario:
                                                log_message(f"   ⚠️ Erro tentativa {retry_bancario + 1} bancário {codigo}: {e_bancario}")
                                            finally:
                                                if hasattr(financial_bancario_retry, 'driver') and financial_bancario_retry.driver:
                                                    financial_bancario_retry.fechar_navegador()

                                    # Reprocessar arquivo analítico se faltando (com retry individual)
                                    if falta_analitico:
                                        sucesso_analitico_retry = False
                                        for retry_analitico in range(MAX_RETRY_INDIVIDUAL):
                                            if sucesso_analitico_retry:
                                                break
                                            if retry_analitico > 0:
                                                log_message(f"   🔄 Tentativa {retry_analitico + 1}/{MAX_RETRY_INDIVIDUAL} ANALÍTICO para condomínio {codigo}...")
                                                time.sleep(3)  # Delay antes de retry
                                            else:
                                                log_message(f"   🔄 Reprocessando ANALÍTICO para condomínio {codigo}...")

                                            financial_analitico_retry = FinancialAutomacaoAnalitico()
                                            try:
                                                sucesso_analitico_retry = financial_analitico_retry.processar_condominio_individual(
                                                    codigo_condominio=int(codigo),
                                                    mes=mes_para_usar,
                                                    ano=ano,
                                                    numero_relatorio=numero_relatorio,
                                                    instrucao_selecao=instrucao,
                                                    executar_ahreas=False,
                                                    base_folder_name=base_folder_name,
                                                    drive_compartilhado_id_upload=drive_compartilhado_id_upload
                                                )
                                                if sucesso_analitico_retry:
                                                    log_message(f"   ✅ Analítico processado para condomínio {codigo}")
                                                    recuperados += 1
                                                elif retry_analitico == MAX_RETRY_INDIVIDUAL - 1:
                                                    log_message(f"   ❌ Falha ao processar analítico para condomínio {codigo} após {MAX_RETRY_INDIVIDUAL} tentativas")
                                            except Exception as e_analitico:
                                                log_message(f"   ⚠️ Erro tentativa {retry_analitico + 1} analítico {codigo}: {e_analitico}")
                                            finally:
                                                if hasattr(financial_analitico_retry, 'driver') and financial_analitico_retry.driver:
                                                    financial_analitico_retry.fechar_navegador()

                                    # Pequeno delay entre condomínios para evitar sobrecarga
                                    time.sleep(2)

                                except Exception as e:
                                    log_message(f"   ❌ Erro ao reprocessar condomínio {codigo}: {e}")

                            log_message(f"\n✅ Tentativa {tentativa_atual} concluída!")
                            log_message(f"   • Condomínios reprocessados: {total_para_reprocessar}")
                            log_message(f"   • Arquivos recuperados: {recuperados}")

                            # Pequena pausa antes da próxima validação
                            time.sleep(5)

                else:
                    # Lista específica de condomínios
                    condominios_para_processar = codigos_condominios
                    sucessos = []
                    total_condominios = len(condominios_para_processar)

                    for i, codigo in enumerate(condominios_para_processar, 1):
                        # Verificar se o condomínio deve ser excluído
                        if robot_config.deve_excluir_do_lote(str(codigo), condominios_excluir):
                            log_message(f"⏭️  Condomínio {codigo} pulado - Configurado para exclusão do lote")
                            socketio.emit('progress_update', {
                                'progress': int((i / total_condominios) * 90) + 5,
                                'message': f'Condomínio {codigo} pulado (exclusão configurada)...'
                            })
                            sucessos.append(None)  # Marca como pulado
                            continue

                        log_message(f"📋 Processando condomínio {codigo} ({i}/{total_condominios})")

                        socketio.emit('progress_update', {
                            'progress': int((i / total_condominios) * 90) + 5,
                            'message': f'Processando condomínio {codigo} ({i}/{total_condominios})...'
                        })

                        sucesso_condominio = True

                        # Aplicar exceções de mês antes de processar
                        mes_para_usar = robot_config.obter_mes_para_condominio(
                            codigo,
                            mes,
                            condominios_usar_mes_atual
                        )

                        if autonomos:
                            # Executa apenas Financeiro analítico para este condomínio
                            financial_analitico = None
                            try:
                                financial_analitico = FinancialAutomacaoAnalitico()
                                sucesso_analitico = financial_analitico.processar_condominio_individual(
                                    codigo_condominio=codigo,
                                    mes=mes_para_usar,
                                    ano=ano,
                                    numero_relatorio=numero_relatorio,
                                    instrucao_selecao=instrucao,
                                    executar_ahreas=False,
                                    base_folder_name=base_folder_name,
                                    autonomo=True,
                                    drive_compartilhado_id_upload=drive_compartilhado_id_upload
                                )
                                sucesso_condominio = sucesso_analitico
                            except Exception as e:
                                log_message(f"✗ Erro ao executar Financeiro analítico para condomínio {codigo}: {e}", 'error')
                                sucesso_condominio = False

                            # LIMPEZA: Limpar arquivos temporários após processamento
                            try:
                                if financial_analitico and hasattr(financial_analitico, 'limpar_arquivos_temporarios'):
                                    financial_analitico.limpar_arquivos_temporarios()
                            except Exception as e:
                                log_message(f"⚠️ Erro ao limpar arquivos analíticos temporários: {e}")
                        else:
                            # Executa Financeiro bancário e analítico para este condomínio
                            # Armazena instâncias para limpeza posterior
                            financial_bancario = None
                            financial_analitico = None

                            try:
                                financial_bancario = FinancialAutomation()
                                sucesso_bancario = financial_bancario.processar_condominio_individual(
                                    codigo_condominio=codigo,
                                    mes=mes_para_usar,
                                    ano=ano,
                                    numero_relatorio=numero_relatorio,
                                    instrucao_selecao=instrucao,
                                    executar_ahreas=False,
                                    base_folder_name=base_folder_name,
                                    drive_compartilhado_id_upload=drive_compartilhado_id_upload
                                )
                            except Exception as e:
                                log_message(f"✗ Erro ao executar Financeiro bancário para condomínio {codigo}: {e}", 'error')
                                sucesso_bancario = False

                            try:
                                financial_analitico = FinancialAutomacaoAnalitico()
                                sucesso_analitico = financial_analitico.processar_condominio_individual(
                                    codigo_condominio=codigo,
                                    mes=mes_para_usar,
                                    ano=ano,
                                    numero_relatorio=numero_relatorio,
                                    instrucao_selecao=instrucao,
                                    executar_ahreas=False,
                                    base_folder_name=base_folder_name,
                                    drive_compartilhado_id_upload=drive_compartilhado_id_upload
                                )
                            except Exception as e:
                                log_message(f"✗ Erro ao executar Financeiro analítico para condomínio {codigo}: {e}", 'error')
                                sucesso_analitico = False

                            sucesso_condominio = sucesso_bancario and sucesso_analitico

                            # LIMPEZA: Limpar arquivos temporários após processamento
                            try:
                                if financial_bancario and hasattr(financial_bancario, 'limpar_arquivos_temporarios'):
                                    financial_bancario.limpar_arquivos_temporarios()
                            except Exception as e:
                                log_message(f"⚠️ Erro ao limpar arquivos bancários temporários: {e}")

                            try:
                                if financial_analitico and hasattr(financial_analitico, 'limpar_arquivos_temporarios'):
                                    financial_analitico.limpar_arquivos_temporarios()
                            except Exception as e:
                                log_message(f"⚠️ Erro ao limpar arquivos analíticos temporários: {e}")

                        sucessos.append(sucesso_condominio)
                        if sucesso_condominio:
                            log_message(f"✅ Condomínio {codigo} processado com sucesso!")
                        else:
                            log_message(f"❌ Falha ao processar condomínio {codigo}", 'error')
                    
                    # Calcular resultado final
                    processados = [s for s in sucessos if s is not None]  # Remove os pulados (None)
                    pulados = [s for s in sucessos if s is None]
                    sucessos_count = sum(processados)
                    sucesso_total = len(processados) > 0 and sucessos_count == len(processados)

                    log_message(f"📊 Resultado da primeira passada:")
                    log_message(f"   • Total na lista: {total_condominios}")
                    log_message(f"   • Pulados (exclusão): {len(pulados)}")
                    log_message(f"   • Processados: {len(processados)}")
                    log_message(f"   • Sucessos: {sucessos_count}")
                    log_message(f"   • Falhas: {len(processados) - sucessos_count}")

                    # ============================================================
                    # VALIDAÇÃO NO GOOGLE DRIVE + REPROCESSAMENTO COM RETRY
                    # (Para lista específica de condomínios)
                    # ============================================================
                    if not autonomos:
                        from financial_automations.google_drive_upload import validar_pares_arquivos
                        import json

                        MAX_TENTATIVAS_RETRY = 5  # Máximo de rodadas de retry (aumentado para cobrir mais erros)
                        tentativa_atual = 0
                        pasta_arquivos = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arquivos")

                        # Construir date_string para validação no Drive (formato MM/YYYY)
                        if mes and ano:
                            mes_validacao = mes
                            if isinstance(mes, str) and '-' in str(mes):
                                try:
                                    partes = str(mes).split('-')
                                    mes_validacao = int(partes[0])
                                except:
                                    mes_validacao = mes
                            date_string_validacao = f"{int(mes_validacao):02d}/{ano}"
                        else:
                            date_string_validacao = datetime.now().strftime("%m/%Y")

                        # Converter lista de condomínios para conjunto de strings para validação
                        codigos_para_validar = set(str(c) for c in codigos_condominios)

                        while tentativa_atual < MAX_TENTATIVAS_RETRY:
                            tentativa_atual += 1

                            log_message(f"\n🔍 ========================================")
                            log_message(f"🔍 VALIDAÇÃO NO GOOGLE DRIVE - TENTATIVA {tentativa_atual}/{MAX_TENTATIVAS_RETRY}")
                            log_message(f"🔍 Período: {date_string_validacao}")
                            log_message(f"🔍 Condomínios a validar: {len(codigos_para_validar)}")
                            log_message(f"🔍 ========================================\n")

                            # Validar pares diretamente no Google Drive
                            resultado_validacao = validar_pares_arquivos(
                                date_string=date_string_validacao,
                                base_folder_name=base_folder_name,
                                drive_compartilhado_id=drive_compartilhado_id_upload
                            )

                            if not resultado_validacao.get('success'):
                                log_message(f"❌ Erro na validação do Drive: {resultado_validacao.get('error', 'Desconhecido')}")
                                break

                            # Filtrar apenas os condomínios da lista específica
                            pares_incompletos_todos = resultado_validacao.get('pares_incompletos', {})
                            pares_incompletos = {k: v for k, v in pares_incompletos_todos.items() if k in codigos_para_validar}

                            # Verificar também condomínios que nem aparecem no Drive (ambos faltando)
                            pares_completos = set(resultado_validacao.get('pares_completos', []))
                            for codigo in codigos_para_validar:
                                if codigo not in pares_completos and codigo not in pares_incompletos:
                                    # Condomínio não tem nenhum arquivo no Drive
                                    pares_incompletos[codigo] = {
                                        'bancario': False,
                                        'analitico': False,
                                        'arquivos': []
                                    }
                                    log_message(f"   📝 Condomínio {codigo} sem arquivos no Drive - marcado para reprocessamento")

                            # Se todos os pares estão completos, sucesso!
                            if not pares_incompletos:
                                log_message(f"\n🎉 ========================================")
                                log_message(f"🎉 TODOS OS PARES ESTÃO COMPLETOS NO DRIVE!")
                                log_message(f"🎉 Total: {len(codigos_para_validar)} condomínios com par completo")
                                log_message(f"🎉 ========================================\n")
                                sucesso_total = True
                                break

                            # Se é a última tentativa, não reprocessar mais
                            if tentativa_atual >= MAX_TENTATIVAS_RETRY:
                                log_message(f"\n⚠️ ========================================")
                                log_message(f"⚠️ MÁXIMO DE TENTATIVAS ATINGIDO ({MAX_TENTATIVAS_RETRY})")
                                log_message(f"⚠️ Ainda restam {len(pares_incompletos)} condomínios com pares incompletos")
                                log_message(f"⚠️ ========================================\n")

                                # Listar detalhadamente quais condomínios e arquivos faltam
                                log_message(f"📋 DETALHAMENTO DOS CONDOMÍNIOS COM FALHAS:")
                                for codigo, info in sorted(pares_incompletos.items(), key=lambda x: int(x[0])):
                                    falta_bancario = not info.get('bancario', False)
                                    falta_analitico = not info.get('analitico', False)
                                    arquivos_faltando = []
                                    if falta_bancario:
                                        arquivos_faltando.append('BANCÁRIO (relbanc)')
                                    if falta_analitico:
                                        arquivos_faltando.append('ANALÍTICO')
                                    log_message(f"   ❌ Condomínio {codigo}: Falta {', '.join(arquivos_faltando)}")

                                # Salvar lista final de falhas em logs/financeiro/YYYY-MM/
                                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                                ano_mes = datetime.now().strftime("%Y-%m")
                                pasta_logs_wise = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "financeiro", ano_mes)
                                os.makedirs(pasta_logs_wise, exist_ok=True)
                                json_file = os.path.join(pasta_logs_wise, f"validacao_lista_final_{timestamp}.json")
                                with open(json_file, 'w', encoding='utf-8') as f:
                                    json.dump({
                                        'tentativas': tentativa_atual,
                                        'pares_incompletos': pares_incompletos,
                                        'data_validacao': date_string_validacao,
                                        'codigos_solicitados': list(codigos_para_validar)
                                    }, f, indent=2, ensure_ascii=False)
                                log_message(f"\n💾 Lista final de falhas salva em: {json_file}")
                                break

                            # Reprocessar condomínios com pares incompletos
                            log_message(f"\n🔄 ========================================")
                            log_message(f"🔄 REPROCESSAMENTO - TENTATIVA {tentativa_atual}/{MAX_TENTATIVAS_RETRY}")
                            log_message(f"🔄 {len(pares_incompletos)} condomínios com arquivo faltando")
                            log_message(f"🔄 ========================================\n")
                            log_endpoint('FOLHAPAGAMENTO', f"Reprocessamento tentativa {tentativa_atual} para {len(pares_incompletos)} condomínios", 'info')

                            # Salvar lista de falhas em logs/financeiro/YYYY-MM/
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            ano_mes = datetime.now().strftime("%Y-%m")
                            pasta_logs_wise = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "financeiro", ano_mes)
                            os.makedirs(pasta_logs_wise, exist_ok=True)
                            json_file = os.path.join(pasta_logs_wise, f"validacao_lista_tentativa{tentativa_atual}_{timestamp}.json")
                            with open(json_file, 'w', encoding='utf-8') as f:
                                json.dump(pares_incompletos, f, indent=2, ensure_ascii=False)
                            log_message(f"💾 Lista de falhas salva em: {json_file}\n")

                            recuperados = 0
                            total_para_reprocessar = len(pares_incompletos)

                            # Retry individual para cada tipo de arquivo
                            MAX_RETRY_INDIVIDUAL = 2  # Até 2 tentativas por arquivo dentro de cada rodada

                            for idx, (codigo, info) in enumerate(pares_incompletos.items(), 1):
                                falta_bancario = not info.get('bancario', False)
                                falta_analitico = not info.get('analitico', False)

                                log_message(f"\n🔄 [{idx}/{total_para_reprocessar}] Reprocessando condomínio {codigo}")
                                log_message(f"   • Bancário faltante: {'SIM' if falta_bancario else 'NÃO'}")
                                log_message(f"   • Analítico faltante: {'SIM' if falta_analitico else 'NÃO'}")

                                socketio.emit('progress_update', {
                                    'progress': 90 + int((idx / total_para_reprocessar) * 10),
                                    'message': f'Reprocessamento {tentativa_atual}: Condomínio {codigo} ({idx}/{total_para_reprocessar})...'
                                })

                                mes_para_usar = robot_config.obter_mes_para_condominio(int(codigo), mes, condominios_usar_mes_atual)

                                try:
                                    # Reprocessar arquivo bancário se faltando (com retry individual)
                                    if falta_bancario:
                                        sucesso_bancario_retry = False
                                        for retry_bancario in range(MAX_RETRY_INDIVIDUAL):
                                            if sucesso_bancario_retry:
                                                break
                                            if retry_bancario > 0:
                                                log_message(f"   🔄 Tentativa {retry_bancario + 1}/{MAX_RETRY_INDIVIDUAL} BANCÁRIO para condomínio {codigo}...")
                                                time.sleep(3)  # Delay antes de retry
                                            else:
                                                log_message(f"   🔄 Reprocessando BANCÁRIO para condomínio {codigo}...")

                                            financial_bancario_retry = FinancialAutomation()
                                            try:
                                                sucesso_bancario_retry = financial_bancario_retry.processar_condominio_individual(
                                                    codigo_condominio=int(codigo),
                                                    mes=mes_para_usar,
                                                    ano=ano,
                                                    numero_relatorio=numero_relatorio,
                                                    executar_ahreas=False,
                                                    base_folder_name=base_folder_name,
                                                    drive_compartilhado_id_upload=drive_compartilhado_id_upload
                                                )
                                                if sucesso_bancario_retry:
                                                    log_message(f"   ✅ Bancário processado para condomínio {codigo}")
                                                    recuperados += 1
                                                elif retry_bancario == MAX_RETRY_INDIVIDUAL - 1:
                                                    log_message(f"   ❌ Falha ao processar bancário para condomínio {codigo} após {MAX_RETRY_INDIVIDUAL} tentativas")
                                            except Exception as e_bancario:
                                                log_message(f"   ⚠️ Erro tentativa {retry_bancario + 1} bancário {codigo}: {e_bancario}")
                                            finally:
                                                if hasattr(financial_bancario_retry, 'driver') and financial_bancario_retry.driver:
                                                    financial_bancario_retry.fechar_navegador()

                                    # Reprocessar arquivo analítico se faltando (com retry individual)
                                    if falta_analitico:
                                        sucesso_analitico_retry = False
                                        for retry_analitico in range(MAX_RETRY_INDIVIDUAL):
                                            if sucesso_analitico_retry:
                                                break
                                            if retry_analitico > 0:
                                                log_message(f"   🔄 Tentativa {retry_analitico + 1}/{MAX_RETRY_INDIVIDUAL} ANALÍTICO para condomínio {codigo}...")
                                                time.sleep(3)  # Delay antes de retry
                                            else:
                                                log_message(f"   🔄 Reprocessando ANALÍTICO para condomínio {codigo}...")

                                            financial_analitico_retry = FinancialAutomacaoAnalitico()
                                            try:
                                                sucesso_analitico_retry = financial_analitico_retry.processar_condominio_individual(
                                                    codigo_condominio=int(codigo),
                                                    mes=mes_para_usar,
                                                    ano=ano,
                                                    numero_relatorio=numero_relatorio,
                                                    instrucao_selecao=instrucao,
                                                    executar_ahreas=False,
                                                    base_folder_name=base_folder_name,
                                                    drive_compartilhado_id_upload=drive_compartilhado_id_upload
                                                )
                                                if sucesso_analitico_retry:
                                                    log_message(f"   ✅ Analítico processado para condomínio {codigo}")
                                                    recuperados += 1
                                                elif retry_analitico == MAX_RETRY_INDIVIDUAL - 1:
                                                    log_message(f"   ❌ Falha ao processar analítico para condomínio {codigo} após {MAX_RETRY_INDIVIDUAL} tentativas")
                                            except Exception as e_analitico:
                                                log_message(f"   ⚠️ Erro tentativa {retry_analitico + 1} analítico {codigo}: {e_analitico}")
                                            finally:
                                                if hasattr(financial_analitico_retry, 'driver') and financial_analitico_retry.driver:
                                                    financial_analitico_retry.fechar_navegador()

                                    # Pequeno delay entre condomínios para evitar sobrecarga
                                    time.sleep(2)

                                except Exception as e:
                                    log_message(f"   ❌ Erro ao reprocessar condomínio {codigo}: {e}")

                            log_message(f"\n✅ Tentativa {tentativa_atual} concluída!")
                            log_message(f"   • Condomínios reprocessados: {total_para_reprocessar}")
                            log_message(f"   • Arquivos recuperados: {recuperados}")

                            # Pequena pausa antes da próxima validação
                            time.sleep(5)

                        # Recalcular resultado final após reprocessamento
                        processados = [s for s in sucessos if s is not None]
                        sucessos_count = sum(processados)
                        sucesso_total = len(processados) > 0 and sucessos_count == len(processados)

                    log_message(f"")
                    log_message(f"📊 Resultado FINAL:")
                    log_message(f"   • Total na lista: {total_condominios}")
                    log_message(f"   • Pulados (exclusão): {len(pulados)}")
                    log_message(f"   • Processados: {len(processados)}")
                    log_message(f"   • Sucessos: {sucessos_count}")
                    log_message(f"   • Falhas: {len(processados) - sucessos_count}")
                
                # Emitir resultado final
                if sucesso_total:
                    tipo_processamento = "analítico (autônomos)" if autonomos else "bancário + analítico"
                    log_message(f"🎉 Folha de pagamento (FINANCEIRO {tipo_processamento}) concluída!", 'success')
                    log_endpoint('FOLHAPAGAMENTO', f"✅ Processamento concluído com sucesso - {tipo_processamento}", 'info')
                    socketio.emit('execution_complete', {
                        'tipo': 'integrado_wise',
                        'success': True,
                        'message': f'Folha de pagamento Financeiro ({tipo_processamento}) concluída com sucesso!'
                    })
                else:
                    log_message("⚠️ Execução parcial - alguns condomínios podem ter falhado", 'warning')
                    log_endpoint('FOLHAPAGAMENTO', "⚠️ Execução parcial - alguns condomínios falharam", 'warning')
                    socketio.emit('execution_complete', {
                        'tipo': 'integrado_wise',
                        'success': False,
                        'message': 'Execução parcial - verificar logs para detalhes'
                    })

            except ImportError as e:
                error_msg = f"❌ Erro ao importar automações Financeiro: {str(e)}"
                log_message(error_msg, 'error')
                log_endpoint('FOLHAPAGAMENTO', f"❌ Erro de importação: {str(e)}", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'integrado_folhapagamento',
                    'error': error_msg
                })
        except Exception as e:
            error_msg = f"❌ Erro inesperado nos fluxos Financeiro: {str(e)}"
            log_message(error_msg, 'error')
            log_endpoint('FOLHAPAGAMENTO', f"❌ Erro inesperado: {str(e)}", 'error')
            socketio.emit('execution_error', {
                'tipo': 'integrado_folhapagamento',
                'error': error_msg
            })
        finally:
            log_endpoint('FOLHAPAGAMENTO', "🏁 Execução finalizada", 'info')
            current_execution = None

    # Executa em thread separada
    thread = Thread(target=run_integrado_folhapagamento)
    current_execution = thread
    thread.start()

    return jsonify({
        'success': True,
        'message': 'Folha de pagamento Financeiro (bancário + analítico) iniciada'
    })

@app.route('/api/execute/contabil/bancario', methods=['POST'])
def api_execute_accounting_bancario():
    """Executa upload bancário CONTABIL"""
    global current_execution, execution_cancelled
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    execution_cancelled = False
    
    data = request.get_json() or {}
    codigo_condominio = data.get('codigo_condominio')
    conta_contabil = data.get('conta_contabil')
    
    def run_accounting_bancario():
        global current_execution, execution_cancelled
    # current_execution deve ser a thread, não string
        
        try:
            log_message(f"📤 === INICIANDO UPLOAD BANCÁRIO CONTABIL === (Cond: {codigo_condominio or 'Todos'}, Conta: {conta_contabil})")
            
            integrator = FinancialAccountingIntegrator()
            
            socketio.emit('progress_update', {
                'progress': 10,
                'message': f'Iniciando upload bancário CONTABIL para condomínio {codigo_condominio or "todos"}...'
            })
            
            resultado = integrator.executar_accounting_bancario_upload_only(
                codigo_condominio=codigo_condominio,
                conta_contabil=conta_contabil
            )
            
            if resultado:
                log_message("🎉 UPLOAD BANCÁRIO CONTABIL CONCLUÍDO COM SUCESSO!", 'success')
                socketio.emit('execution_complete', {
                    'tipo': 'accounting_bancario',
                    'success': True,
                    'message': 'Upload bancário CONTABIL concluído com sucesso!'
                })
            else:
                log_message("❌ UPLOAD BANCÁRIO CONTABIL FALHOU!", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'accounting_bancario',
                    'error': 'Upload bancário CONTABIL falhou'
                })
                
        except Exception as e:
            error_msg = f"❌ Erro inesperado no upload bancário CONTABIL: {str(e)}"
            log_message(error_msg, 'error')
            socketio.emit('execution_error', {
                'tipo': 'accounting_bancario',
                'error': error_msg
            })
        finally:
            current_execution = None
    
    thread = Thread(target=run_accounting_bancario)
    current_execution = thread
    thread.start()
    
    return jsonify({
        'success': True,
        'message': 'Upload bancário CONTABIL iniciado'
    })



@app.route('/api/execute/contabil/ambos', methods=['POST'])
@app.route('/api/execute/contabil/ambos/executar', methods=['POST'])
def api_execute_ahreas_ambos():
    """Executa ambos os uploads CONTABIL sequencialmente"""
    global current_execution, execution_cancelled
    # ...existing code...
    return jsonify({
        'success': True,
        'message': 'Ambos os uploads CONTABIL iniciados'
    })


# ===== ROTAS PARA AUTOMAÇÕES CONTABIL DIRETAS =====

@app.route('/api/execute/contabil-bancario', methods=['POST'])
@app.route('/api/execute/contabil-bancario/executar', methods=['POST'])
def api_execute_accounting_bancario_direto():
    """Executa automação bancária CONTABIL com parâmetros personalizados"""
    global current_execution, execution_cancelled
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    try:
        data = request.get_json()
        
        # Parâmetros obrigatórios
        codigo_condominio = data.get('codigo_condominio')
        if not codigo_condominio:
            return jsonify({
                'success': False,
                'error': 'Parâmetro codigo_condominio é obrigatório'
            }), 400
            
        # Parâmetros opcionais com valores padrão
        conta_contabil = data.get('conta_contabil')
        mes = data.get('mes')  # Novo: mês (aceita "8", "8-1", etc.)
        ano = data.get('ano')  # Novo: ano (ex: 2025)
        data_inicial = data.get('data_inicial')  # Formato: DD/MM/YYYY
        data_final = data.get('data_final')      # Formato: DD/MM/YYYY
        historico = data.get('historico')  # Histórico para o campo Histórico
        
        # Calcular datas automaticamente baseado em mês/ano
        if mes and ano:
            try:
                import calendar
                mes_int = int(mes)
                ano_int = int(ano)
                
                # Validar mês (1-12)
                if not (1 <= mes_int <= 12):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro mes deve estar entre 1 e 12'
                    }), 400
                
                # Validar ano (deve ser razoável)
                if not (2020 <= ano_int <= 2030):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro ano deve estar entre 2020 e 2030'
                    }), 400
                
                primeiro_dia = 1
                ultimo_dia = calendar.monthrange(ano_int, mes_int)[1]
                data_inicial = f"{primeiro_dia:02d}/{mes_int:02d}/{ano_int}"
                data_final = f"{ultimo_dia:02d}/{mes_int:02d}/{ano_int}"
                log_message(f"📅 Datas calculadas automaticamente: {data_inicial} a {data_final}")
                
            except ValueError:
                return jsonify({
                    'success': False,
                    'error': 'Parâmetros mes e ano devem ser números válidos'
                }), 400
        
        # Definir arquivo automaticamente baseado no código do condomínio
        arquivo_caminho = data.get('arquivo_caminho')
        if not arquivo_caminho:
            import os
            pasta_principal = os.path.dirname(os.path.abspath(__file__))
            arquivo_caminho = os.path.join(pasta_principal, "arquivos", "bancaria", f"relbanc_{codigo_condominio}.pdf")
            log_message(f"📁 Arquivo definido automaticamente: {arquivo_caminho}")
        
        log_message(f"🏦 === INICIANDO AUTOMAÇÃO BANCÁRIA CONTABIL ===")
        log_message(f"📋 Condomínio: {codigo_condominio}")
        log_message(f"💳 Conta Contábil: {conta_contabil}")
        log_message(f"📅 Data Inicial: {data_inicial or 'Mês atual'}")
        log_message(f"📅 Data Final: {data_final or 'Mês atual'}")
        log_message(f"📁 Arquivo: {arquivo_caminho or 'Automático'}")
        
        def execute_accounting_bancario():
            global execution_cancelled
            try:
                update_progress(10, "Inicializando automação bancária CONTABIL...")
                if execution_cancelled:
                    return
                
                # Importa a automação CONTABIL
                from accounting_automations.upload_bancario import AccountingUploadBancario
                
                update_progress(30, "Criando instância da automação...")
                automacao = AccountingUploadBancario()
                
                if execution_cancelled:
                    return
                
                update_progress(50, f"Executando upload bancário para condomínio {codigo_condominio}...")
                
                # Executa com parâmetros customizados
                resultado = automacao.executar_upload_completo(
                    codigo_condominio=codigo_condominio,
                    conta_contabil=conta_contabil,
                    data_inicial=data_inicial,
                    data_final=data_final,
                    arquivo_caminho=arquivo_caminho,
                    historico=historico
                )
                
                if execution_cancelled:
                    return
                
                update_progress(100, "Upload bancário concluído!")
                
                if resultado:
                    socketio.emit('execution_complete', {
                        'tipo': 'accounting_bancario_direto',
                        'success': True,
                        'message': f'Upload bancário CONTABIL concluído para condomínio {codigo_condominio}!',
                        'condominio': codigo_condominio,
                        'conta_contabil': conta_contabil
                    })
                else:
                    socketio.emit('execution_error', {
                        'tipo': 'accounting_bancario_direto',
                        'error': f'Falha no upload bancário para condomínio {codigo_condominio}'
                    })
                    
            except Exception as e:
                log_message(f"❌ Erro na automação bancária CONTABIL: {str(e)}", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'accounting_bancario_direto',
                    'error': f'Erro na automação bancária CONTABIL: {str(e)}'
                })
            finally:
                # Garantir que o navegador seja fechado
                try:
                    if 'automacao' in locals():
                        automacao.fechar()
                        log_message("🔄 Navegador CONTABIL fechado")
                except:
                    pass
                # Limpar variáveis globais
                global current_execution, execution_start_time, execution_type
                current_execution = None
                execution_start_time = None
                execution_type = None
        
        execution_cancelled = False
        execution_start_time = datetime.now()
        execution_type = 'accounting_bancario_direto'
        current_execution = Thread(target=execute_accounting_bancario)
        current_execution.start()
        
        return jsonify({
            'success': True,
            'message': 'Automação bancária CONTABIL iniciada'
        })
        
    except Exception as e:
        log_message(f"❌ Erro na API bancária CONTABIL: {str(e)}", 'error')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/execute/contabil-analitico', methods=['POST'])
@app.route('/api/execute/contabil-analitico/executar', methods=['POST'])
def api_execute_accounting_analitico_direto():
    """Executa automação analítica CONTABIL com parâmetros personalizados"""
    global current_execution, execution_cancelled
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    try:
        data = request.get_json()
        
        # Parâmetros obrigatórios
        codigo_condominio = data.get('codigo_condominio')
        if not codigo_condominio:
            return jsonify({
                'success': False,
                'error': 'Parâmetro codigo_condominio é obrigatório'
            }), 400
            
        # Parâmetros opcionais com valores padrão
        conta_contabil = data.get('conta_contabil')
        mes = data.get('mes')  # Novo: mês (aceita "8", "8-1", etc.)
        ano = data.get('ano')  # Novo: ano (ex: 2025)
        data_inicial = data.get('data_inicial')  # Formato: DD/MM/YYYY
        data_final = data.get('data_final')      # Formato: DD/MM/YYYY
        historico = data.get('historico')  # Histórico para o campo Histórico
        
        # Calcular datas automaticamente baseado em mês/ano
        if mes and ano:
            try:
                import calendar
                mes_int = int(mes)
                ano_int = int(ano)
                
                # Validar mês (1-12)
                if not (1 <= mes_int <= 12):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro mes deve estar entre 1 e 12'
                    }), 400
                
                # Validar ano (deve ser razoável)
                if not (2020 <= ano_int <= 2030):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro ano deve estar entre 2020 e 2030'
                    }), 400
                
                primeiro_dia = 1
                ultimo_dia = calendar.monthrange(ano_int, mes_int)[1]
                data_inicial = f"{primeiro_dia:02d}/{mes_int:02d}/{ano_int}"
                data_final = f"{ultimo_dia:02d}/{mes_int:02d}/{ano_int}"
                log_message(f"📅 Datas calculadas automaticamente: {data_inicial} a {data_final}")
                
            except ValueError:
                return jsonify({
                    'success': False,
                    'error': 'Parâmetros mes e ano devem ser números válidos'
                }), 400
        
        # Definir arquivo automaticamente baseado no código do condomínio
        arquivo_caminho = data.get('arquivo_caminho')
        if not arquivo_caminho:
            import os
            pasta_principal = os.path.dirname(os.path.abspath(__file__))
            arquivo_caminho = os.path.join(pasta_principal, "arquivos", "analitico", f"analitico_{codigo_condominio}.pdf")
            log_message(f"📁 Arquivo definido automaticamente: {arquivo_caminho}")
        
        log_message(f"📊 === INICIANDO AUTOMAÇÃO ANALÍTICA CONTABIL ===")
        log_message(f"📋 Condomínio: {codigo_condominio}")
        log_message(f"💳 Conta Contábil: {conta_contabil}")
        log_message(f"📅 Data Inicial: {data_inicial or 'Mês atual'}")
        log_message(f"📅 Data Final: {data_final or 'Mês atual'}")
        log_message(f"📁 Arquivo: {arquivo_caminho or 'Automático'}")
        
        def execute_accounting_analitico():
            global execution_cancelled
            try:
                update_progress(10, "Inicializando automação analítica CONTABIL...")
                if execution_cancelled:
                    return
                
                # Importa a automação CONTABIL
                from accounting_automations.upload_analitico import AccountingUploadAnalitico
                
                update_progress(30, "Criando instância da automação...")
                automacao = AccountingUploadAnalitico()
                
                if execution_cancelled:
                    return
                
                update_progress(50, f"Executando upload analítico para condomínio {codigo_condominio}...")
                
                # Executa com parâmetros customizados
                resultado = automacao.executar_upload_completo(
                    codigo_condominio=codigo_condominio,
                    conta_contabil=conta_contabil,
                    data_inicial=data_inicial,
                    data_final=data_final,
                    arquivo_caminho=arquivo_caminho,
                    historico=historico
                )
                
                if execution_cancelled:
                    return
                
                update_progress(100, "Upload analítico concluído!")
                
                if resultado:
                    socketio.emit('execution_complete', {
                        'tipo': 'accounting_analitico_direto',
                        'success': True,
                        'message': f'Upload analítico CONTABIL concluído para condomínio {codigo_condominio}!',
                        'condominio': codigo_condominio,
                        'conta_contabil': conta_contabil
                    })
                else:
                    socketio.emit('execution_error', {
                        'tipo': 'accounting_analitico_direto',
                        'error': f'Falha no upload analítico para condomínio {codigo_condominio}'
                    })
                    
            except Exception as e:
                log_message(f"❌ Erro na automação analítica CONTABIL: {str(e)}", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'accounting_analitico_direto',
                    'error': f'Erro na automação analítica CONTABIL: {str(e)}'
                })
            finally:
                # Garantir que o navegador seja fechado
                try:
                    if 'automacao' in locals():
                        automacao.fechar()
                        log_message("🔄 Navegador CONTABIL fechado")
                except:
                    pass
                # Limpar variáveis globais
                global current_execution, execution_start_time, execution_type
                current_execution = None
                execution_start_time = None
                execution_type = None
        
        execution_cancelled = False
        execution_start_time = datetime.now()
        execution_type = 'accounting_analitico_direto'
        current_execution = Thread(target=execute_accounting_analitico)
        current_execution.start()
        
        return jsonify({
            'success': True,
            'message': 'Automação analítica CONTABIL iniciada'
        })
        
    except Exception as e:
        log_message(f"❌ Erro na API analítica CONTABIL: {str(e)}", 'error')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/contabil/upload_folhapagamento', methods=['POST'])
@app.route('/api/contabil/upload_folhapagamento/executar', methods=['POST'])
@app.route('/api/execute/upload_folhapagamento', methods=['POST'])
@app.route('/api/execute/upload_folhapagamento/executar', methods=['POST'])
# Aliases para compatibilidade (manter endpoints antigos funcionando)
@app.route('/api/execute/uploadfolhapagamento', methods=['POST'])
@app.route('/api/execute/uploadfolhapagamento/executar', methods=['POST'])
def api_execute_uploadfolhapagamento():
    """Executa ambas automações CONTABIL sequencialmente com parâmetros personalizados"""
    global current_execution, execution_cancelled, execution_start_time, execution_type
    # Ensure globals are initialized before usage
    execution_start_time = execution_start_time if 'execution_start_time' in globals() else None
    execution_type = execution_type if 'execution_type' in globals() else None
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    try:
        data = request.get_json()
        
        # Parâmetros obrigatórios
        codigo_condominio_raw = data.get('codigo_condominio')
        if not codigo_condominio_raw:
            return jsonify({
                'success': False,
                'error': 'Parâmetro codigo_condominio é obrigatório'
            }), 400
        
        # Processar codigo_condominio para múltiplos formatos
        if isinstance(codigo_condominio_raw, (int, str)):
            # Verificar se é um range (formato "6-482", "482 -", "482-" ou "150,160,170")
            if isinstance(codigo_condominio_raw, str) and ("-" in codigo_condominio_raw or "," in codigo_condominio_raw):
                try:
                    from utils.condominios_utils import expandir_range_condominios
                    codigos_condominios = expandir_range_condominios(codigo_condominio_raw)
                    log_message(f"🔄 Range expandido '{codigo_condominio_raw}' -> {len(codigos_condominios)} condomínios")
                except Exception as e:
                    return jsonify({
                        'success': False,
                        'error': f'Erro ao processar range de condomínios: {str(e)}'
                    }), 400
            else:
                # Valor único - converter para lista
                try:
                    codigos_condominios = [int(codigo_condominio_raw)]
                except ValueError:
                    return jsonify({
                        'success': False,
                        'error': f'codigo_condominio inválido: "{codigo_condominio_raw}". Use um número ou range ("6-482", "482-")'
                    }), 400
        elif isinstance(codigo_condominio_raw, list):
            # Lista de códigos
            try:
                codigos_condominios = [int(codigo) for codigo in codigo_condominio_raw]
            except (ValueError, TypeError):
                return jsonify({
                    'success': False,
                    'error': 'codigo_condominio deve conter apenas números válidos'
                }), 400
        else:
            return jsonify({
                'success': False,
                'error': 'codigo_condominio deve ser um número, lista de números, ou range ("482 -")'
            }), 400
            
        # Parâmetros opcionais com valores padrão
        conta_contabil = data.get('conta_contabil')
        mes = data.get('mes')  # Novo: mês (aceita "8", "8-1", etc.)
        ano = data.get('ano')  # Novo: ano (ex: 2025)
        data_inicial = data.get('data_inicial')  # Formato: DD/MM/YYYY
        data_final = data.get('data_final')      # Formato: DD/MM/YYYY
        historico = data.get('historico')  # Histórico para o campo Histórico
        
        # Parâmetros para localização automática de arquivos (integração com API salário)
        pasta_principal = data.get('pasta_principal')  # Pasta para coletar arquivos do Google Drive (OPCIONAL)
        subpasta = data.get('subpasta')               # Subpasta específica (ex: "ADIANTAMENTO") - OBRIGATÓRIO
        extensao = data.get('extensao', '.pdf')       # Extensão do arquivo
        drive_compartilhado_id = data.get('drive_compartilhado_id')  # ID do Drive compartilhado - OBRIGATÓRIO

        # VALIDAÇÃO: Parâmetros obrigatórios para busca no Google Drive
        if not subpasta:
            return jsonify({
                'success': False,
                'error': 'Parâmetro "subpasta" é obrigatório',
                'message': 'O endpoint /api/execute/uploadfolhapagamento requer busca de arquivos no Google Drive',
                'required_params': ['subpasta', 'drive_compartilhado_id'],
                'optional_params': ['pasta_principal']
            }), 400

        if not drive_compartilhado_id:
            return jsonify({
                'success': False,
                'error': 'Parâmetro "drive_compartilhado_id" é obrigatório',
                'message': 'O endpoint /api/execute/uploadfolhapagamento requer busca de arquivos no Google Drive',
                'required_params': ['subpasta', 'drive_compartilhado_id'],
                'optional_params': ['pasta_principal']
            }), 400

        log_message(f"✅ Parâmetros Google Drive validados:")
        if pasta_principal:
            log_message(f"   📁 Pasta Principal: {pasta_principal}")
        else:
            log_message(f"   📁 Pasta Principal: Raiz do Drive Compartilhado (busca direta por subpasta)")
        log_message(f"   📂 Subpasta: {subpasta}")
        log_message(f"   ☁️ Drive Compartilhado ID: {drive_compartilhado_id}")

        # Calcular datas automaticamente baseado em mês/ano
        if mes and ano:
            try:
                import calendar
                
                # Processar parâmetro de mês (aceita "8", "8-1", etc.)
                if isinstance(mes, str) and '-' in mes:
                    # Formato "8-1" - usar base_mes para validação e datas
                    partes = mes.split('-')
                    mes_int = int(partes[0])  # Usa mês base (8 no caso "8-1")
                else:
                    mes_int = int(mes)
                    
                ano_int = int(ano)
                
                # Validar mês (1-12)
                if not (1 <= mes_int <= 12):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro mes deve estar entre 1 e 12'
                    }), 400
                
                # Validar ano (deve ser razoável)
                if not (2020 <= ano_int <= 2030):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro ano deve estar entre 2020 e 2030'
                    }), 400
                
                primeiro_dia = 1
                ultimo_dia = calendar.monthrange(ano_int, mes_int)[1]
                data_inicial = f"{primeiro_dia:02d}/{mes_int:02d}/{ano_int}"
                data_final = f"{ultimo_dia:02d}/{mes_int:02d}/{ano_int}"
                log_message(f"📅 Datas calculadas automaticamente: {data_inicial} a {data_final}")
                
            except ValueError:
                return jsonify({
                    'success': False,
                    'error': 'Parâmetros mes e ano devem ser números válidos'
                }), 400
        
        
        # Log inicial baseado no número de condomínios
        if len(codigos_condominios) == 1:
            log_message(f"🏦📊 === INICIANDO AMBAS AUTOMAÇÕES CONTABIL - CONDOMÍNIO {codigos_condominios[0]} ===")
        else:
            log_message(f"🏦📊 === INICIANDO AMBAS AUTOMAÇÕES CONTABIL - {len(codigos_condominios)} CONDOMÍNIOS ===")
            log_message(f"📋 Condomínios: {codigos_condominios}")
        
        log_message(f"💳 Conta Contábil: {conta_contabil}")
        log_message(f"📅 Data Inicial: {data_inicial or 'Mês atual'}")
        log_message(f"📅 Data Final: {data_final or 'Mês atual'}")
        
        def execute_uploadfolhapagamento():
            global execution_cancelled
            sucessos_totais = []
            total_condominios = len(codigos_condominios)
            
            try:
                # Processar cada condomínio individualmente
                for i, codigo_condominio in enumerate(codigos_condominios, 1):
                    log_message(f"📋 Processando condomínio {codigo_condominio} ({i}/{total_condominios})")
                    
                    # Definir arquivos para este condomínio específico
                    arquivo_bancario = data.get('arquivo_bancario')
                    arquivo_analitico = data.get('arquivo_analitico')

                    # Se subpasta for fornecida, usar localização automática do Google Drive
                    # pasta_principal é OPCIONAL - se None, busca direto na raiz por subpasta
                    if subpasta:
                        log_message(f"🔍 Localizando arquivos automaticamente no Google Drive para condomínio {codigo_condominio}")
                        
                        # Processar parâmetro de mês para localização de arquivo
                        mes_arquivo = mes
                        ano_arquivo = ano
                        
                        # Se mês tem formato "X-Y", calcular mês correto para localização de arquivo
                        if mes and isinstance(mes, str) and '-' in str(mes):
                            try:
                                partes = str(mes).split('-')
                                base_mes = int(partes[0])
                                ajuste = int(partes[1])
                                mes_arquivo = base_mes - ajuste
                                ano_arquivo = int(ano) if ano else None
                                
                                # Ajustar mês e ano se necessário
                                while mes_arquivo < 1:
                                    mes_arquivo += 12
                                    ano_arquivo -= 1
                                    
                                log_message(f"📅 Parâmetro {mes} ajustado para localização: mês {mes_arquivo}/{ano_arquivo}")
                            except Exception as e:
                                log_message(f"⚠️ Erro ao processar parâmetro de mês {mes}: {e}", 'warning')
                                mes_arquivo = mes
                                ano_arquivo = ano
                        
                        # Buscar arquivo bancário no Google Drive
                        if not arquivo_bancario:
                            try:
                                # Usar Google Drive API se drive_compartilhado_id fornecido
                                if drive_compartilhado_id:
                                    from accounting_automations.upload_unico import localizar_arquivo_google_drive, baixar_arquivo_google_drive

                                    resultado_drive = localizar_arquivo_google_drive(
                                        pasta_principal_id=pasta_principal,
                                        subpasta=subpasta,
                                        codigo_condominio=str(codigo_condominio),
                                        ano=str(ano_arquivo) if ano_arquivo else None,
                                        mes=str(mes_arquivo) if mes_arquivo else None,
                                        extensao=extensao,
                                        drive_compartilhado_id=drive_compartilhado_id,
                                        tipo_arquivo='bancario'  # Buscar especificamente arquivo bancário (relbanc_)
                                    )

                                    if resultado_drive:
                                        # Extrair URL e nome
                                        if isinstance(resultado_drive, dict):
                                            arquivo_url = resultado_drive.get('url')
                                            nome_arquivo = resultado_drive.get('nome', f"bancario_{codigo_condominio}{extensao}")
                                        else:
                                            arquivo_url = resultado_drive
                                            nome_arquivo = f"bancario_{codigo_condominio}{extensao}"

                                        # Validar URL
                                        if not arquivo_url:
                                            log_message(f"⚠️ URL do arquivo bancário não encontrada", 'warning')
                                            arquivo_bancario = None
                                        else:
                                            log_message(f"✅ Arquivo bancário encontrado: {nome_arquivo}")
                                            log_message(f"📥 Baixando arquivo bancário do Google Drive...")

                                            # Baixar arquivo
                                            arquivo_bancario = baixar_arquivo_google_drive(arquivo_url, nome_arquivo)

                                            if arquivo_bancario:
                                                log_message(f"✅ Arquivo bancário baixado: {arquivo_bancario}")
                                            else:
                                                log_message(f"❌ Falha ao baixar arquivo bancário", 'error')
                                    else:
                                        arquivo_bancario = None
                                        log_message(f"⚠️ Arquivo bancário não encontrado no Drive", 'warning')
                                else:
                                    # Usar busca local (compatibilidade)
                                    from accounting_automations.upload_unico import localizar_arquivo_uploadunico

                                    arquivo_bancario = localizar_arquivo_uploadunico(
                                        pasta_principal=pasta_principal,
                                        subpasta=subpasta,
                                        codigo_condominio=str(codigo_condominio),
                                        ano=str(ano_arquivo) if ano_arquivo else None,
                                        mes=str(mes_arquivo) if mes_arquivo else None,
                                        extensao=extensao
                                    )

                                    if arquivo_bancario:
                                        log_message(f"✅ Arquivo bancário encontrado local: {arquivo_bancario}")
                                    else:
                                        log_message(f"⚠️ Arquivo bancário não encontrado local", 'warning')
                                    
                            except Exception as e:
                                log_message(f"❌ Erro ao localizar arquivo bancário no Drive: {e}", 'error')
                                arquivo_bancario = None
                        
                        # Buscar arquivo analítico no Google Drive (usando mesma lógica)
                        if not arquivo_analitico:
                            try:
                                # Usar Google Drive API se drive_compartilhado_id fornecido
                                if drive_compartilhado_id:
                                    from accounting_automations.upload_unico import localizar_arquivo_google_drive, baixar_arquivo_google_drive

                                    resultado_drive_analitico = localizar_arquivo_google_drive(
                                        pasta_principal_id=pasta_principal,
                                        subpasta=subpasta,
                                        codigo_condominio=str(codigo_condominio),
                                        ano=str(ano_arquivo) if ano_arquivo else None,
                                        mes=str(mes_arquivo) if mes_arquivo else None,
                                        extensao=extensao,
                                        drive_compartilhado_id=drive_compartilhado_id,
                                        tipo_arquivo='analitico'  # Buscar especificamente arquivo analítico
                                    )

                                    if resultado_drive_analitico:
                                        # Extrair URL e nome
                                        if isinstance(resultado_drive_analitico, dict):
                                            arquivo_url_analitico = resultado_drive_analitico.get('url')
                                            nome_arquivo_analitico = resultado_drive_analitico.get('nome', f"analitico_{codigo_condominio}{extensao}")
                                        else:
                                            arquivo_url_analitico = resultado_drive_analitico
                                            nome_arquivo_analitico = f"analitico_{codigo_condominio}{extensao}"

                                        # Validar URL
                                        if not arquivo_url_analitico:
                                            log_message(f"⚠️ URL do arquivo analítico não encontrada", 'warning')
                                            arquivo_analitico = None
                                        else:
                                            log_message(f"✅ Arquivo analítico encontrado: {nome_arquivo_analitico}")
                                            log_message(f"📥 Baixando arquivo analítico do Google Drive...")

                                            # Baixar arquivo
                                            arquivo_analitico = baixar_arquivo_google_drive(arquivo_url_analitico, nome_arquivo_analitico)

                                            if arquivo_analitico:
                                                log_message(f"✅ Arquivo analítico baixado: {arquivo_analitico}")
                                            else:
                                                log_message(f"❌ Falha ao baixar arquivo analítico", 'error')
                                    else:
                                        arquivo_analitico = None
                                        log_message(f"⚠️ Arquivo analítico não encontrado no Drive", 'warning')
                                else:
                                    # Usar busca local (compatibilidade)
                                    from accounting_automations.upload_unico import localizar_arquivo_uploadunico

                                    arquivo_analitico = localizar_arquivo_uploadunico(
                                        pasta_principal=pasta_principal,
                                        subpasta=subpasta,
                                        codigo_condominio=str(codigo_condominio),
                                        ano=str(ano_arquivo) if ano_arquivo else None,
                                        mes=str(mes_arquivo) if mes_arquivo else None,
                                        extensao=extensao
                                    )

                                    if arquivo_analitico:
                                        log_message(f"✅ Arquivo analítico encontrado local: {arquivo_analitico}")
                                    else:
                                        log_message(f"⚠️ Arquivo analítico não encontrado local", 'warning')

                            except Exception as e:
                                log_message(f"❌ Erro ao localizar arquivo analítico no Drive: {e}", 'error')
                                arquivo_analitico = None

                    # VALIDAÇÃO: Verificar se arquivos foram obtidos do Google Drive
                    # NÃO há fallback para pasta local - arquivos DEVEM vir do Drive
                    if not arquivo_bancario:
                        error_msg = f"❌ Arquivo bancário não encontrado no Google Drive para condomínio {codigo_condominio}"
                        log_message(error_msg, 'error')
                        log_message(f"💡 Verifique se os parâmetros 'pasta_principal', 'subpasta' e 'drive_compartilhado_id' foram fornecidos corretamente", 'warning')
                        log_message(f"💡 O arquivo deve existir no Google Drive em: {pasta_principal}/{subpasta}", 'warning')
                        sucessos_totais.append(False)
                        continue  # Pula para o próximo condomínio

                    if not arquivo_analitico:
                        error_msg = f"❌ Arquivo analítico não encontrado no Google Drive para condomínio {codigo_condominio}"
                        log_message(error_msg, 'error')
                        log_message(f"💡 Verifique se os parâmetros 'pasta_principal', 'subpasta' e 'drive_compartilhado_id' foram fornecidos corretamente", 'warning')
                        log_message(f"💡 O arquivo deve existir no Google Drive em: {pasta_principal}/{subpasta}", 'warning')
                        sucessos_totais.append(False)
                        continue  # Pula para o próximo condomínio

                    sucesso_condominio = True
                    
                    # ===== AUTOMAÇÃO BANCÁRIA =====
                    progress_base = int((i - 1) / total_condominios * 90)
                    update_progress(progress_base + 5, f"[{i}/{total_condominios}] Iniciando automação bancária para condomínio {codigo_condominio}...")
                    log_message(f"1️⃣ Executando Automação Bancária CONTABIL - Condomínio {codigo_condominio}")
                    
                    if execution_cancelled:
                        return
                    
                    from accounting_automations.upload_bancario import AccountingUploadBancario
                    
                    update_progress(progress_base + 15, f"[{i}/{total_condominios}] Criando instância bancária...")
                    automacao_bancario = AccountingUploadBancario()
                    
                    if execution_cancelled:
                        return
                    
                    update_progress(progress_base + 25, f"[{i}/{total_condominios}] Executando upload bancário condomínio {codigo_condominio}...")

                    resultado_bancario = automacao_bancario.executar_upload_completo(
                        codigo_condominio=codigo_condominio,
                        conta_contabil=conta_contabil,
                        data_inicial=data_inicial,
                        data_final=data_final,
                        arquivo_caminho=arquivo_bancario,
                        historico=historico
                    )

                    if execution_cancelled:
                        return

                    # Extrair sucesso, URLs e instância do resultado bancário
                    sucesso_bancario = resultado_bancario.get('sucesso') if isinstance(resultado_bancario, dict) else resultado_bancario
                    urls_extraidas = None
                    instancia_bancario = None

                    if sucesso_bancario and isinstance(resultado_bancario, dict):
                        urls_extraidas = resultado_bancario.get('urls_extraidas')
                        instancia_bancario = resultado_bancario.get('instancia')
                        log_message(f"♻️ URLs extraídas do bancário serão reutilizadas no analítico")

                    if sucesso_bancario:
                        log_message(f"✅ Automação Bancária CONTABIL concluída com sucesso para condomínio {codigo_condominio}!")
                    else:
                        log_message(f"❌ Automação Bancária CONTABIL falhou para condomínio {codigo_condominio}", 'error')
                        sucesso_condominio = False
                    
                    # Aguarda 3 segundos entre execuções
                    update_progress(progress_base + 35, f"[{i}/{total_condominios}] Aguardando antes da automação analítica...")
                    time.sleep(3)
                    
                    # ===== AUTOMAÇÃO ANALÍTICA =====
                    update_progress(progress_base + 40, f"[{i}/{total_condominios}] Iniciando automação analítica para condomínio {codigo_condominio}...")
                    log_message(f"2️⃣ Executando Automação Analítica CONTABIL - Condomínio {codigo_condominio}")
                    
                    if execution_cancelled:
                        return
                    
                    from accounting_automations.upload_analitico import AccountingUploadAnalitico
                    
                    update_progress(progress_base + 55, f"[{i}/{total_condominios}] Criando instância analítica...")
                    automacao_analitico = AccountingUploadAnalitico()
                    
                    if execution_cancelled:
                        return
                    
                    update_progress(progress_base + 70, f"[{i}/{total_condominios}] Executando upload analítico condomínio {codigo_condominio}...")

                    sucesso_analitico = automacao_analitico.executar_upload_completo(
                        codigo_condominio=codigo_condominio,
                        conta_contabil=conta_contabil,
                        data_inicial=data_inicial,
                        data_final=data_final,
                        arquivo_caminho=arquivo_analitico,
                        historico=historico,
                        urls_extraidas=urls_extraidas,
                        instancia_bancario=instancia_bancario
                    )
                    
                    if execution_cancelled:
                        return
                    
                    if sucesso_analitico:
                        log_message(f"✅ Automação Analítica CONTABIL concluída com sucesso para condomínio {codigo_condominio}!")
                    else:
                        log_message(f"❌ Automação Analítica CONTABIL falhou para condomínio {codigo_condominio}", 'error')
                        sucesso_condominio = False

                    # Fecha driver após ambas automações (se houver instância reutilizada)
                    if instancia_bancario and hasattr(instancia_bancario, 'driver'):
                        try:
                            instancia_bancario.driver.quit()
                            log_message(f"🔒 Driver fechado após conclusão das automações")
                        except Exception as e:
                            log_message(f"⚠️ Erro ao fechar driver: {e}", 'warning')

                    # Sucesso do condomínio = bancário E analítico
                    sucesso_condominio = sucesso_bancario and sucesso_analitico
                    sucessos_totais.append(sucesso_condominio)
                    
                    if sucesso_condominio:
                        log_message(f"🎉 Condomínio {codigo_condominio} processado com sucesso!")
                    else:
                        log_message(f"⚠️ Condomínio {codigo_condominio} teve falhas - verifique logs", 'warning')
                    
                    # Pequena pausa entre condomínios (exceto o último)
                    if i < total_condominios:
                        log_message(f"⏳ Pausa antes do próximo condomínio...")
                        time.sleep(2)
                
                # Resultado final de todos os condomínios
                sucessos_count = sum(sucessos_totais)
                update_progress(100, f"Processamento concluído: {sucessos_count}/{total_condominios} condomínios com sucesso!")
                log_message(f"📊 Resultado final: {sucessos_count}/{total_condominios} condomínios processados com sucesso")
                
                # Resultado geral baseado em todos os condomínios
                sucesso_geral = sucessos_count == total_condominios
                
                if sucesso_geral:
                    socketio.emit('execution_complete', {
                        'tipo': 'uploadfolhapagamento',
                        'success': True,
                        'message': f'Ambas automações CONTABIL concluídas para {total_condominios} condomínio(s)!',
                        'condominios': codigos_condominios,
                        'conta_contabil': conta_contabil,
                        'sucessos': sucessos_count,
                        'total': total_condominios
                    })
                elif sucessos_count > 0:
                    socketio.emit('execution_complete', {
                        'tipo': 'uploadfolhapagamento',
                        'success': False,
                        'message': f'Execução parcial - {sucessos_count}/{total_condominios} condomínios processados com sucesso',
                        'condominios': codigos_condominios,
                        'conta_contabil': conta_contabil,
                        'sucessos': sucessos_count,
                        'total': total_condominios
                    })
                else:
                    socketio.emit('execution_error', {
                        'tipo': 'uploadfolhapagamento',
                        'error': f'Todas as automações falharam para os {total_condominios} condomínio(s)',
                        'condominios': codigos_condominios
                    })
                    
            except Exception as e:
                log_message(f"❌ Erro nas automações CONTABIL: {str(e)}", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'uploadfolhapagamento',
                    'error': f'Erro nas automações CONTABIL: {str(e)}'
                })
            finally:
                # Garantir que os navegadores sejam fechados
                try:
                    if 'automacao_bancario' in locals():
                        automacao_bancario.fechar()
                        log_message("🔄 Navegador bancário CONTABIL fechado")
                except:
                    pass
                try:
                    if 'automacao_analitico' in locals():
                        automacao_analitico.fechar()
                        log_message("🔄 Navegador analítico CONTABIL fechado")
                except:
                    pass

                # Limpar arquivos temporários da pasta temp/
                try:
                    import os
                    import glob
                    pasta_projeto = os.path.dirname(os.path.abspath(__file__))
                    pasta_temp = os.path.join(pasta_projeto, "temp")
                    if os.path.exists(pasta_temp):
                        # Limpar arquivos PDF baixados do Google Drive
                        arquivos_temp = glob.glob(os.path.join(pasta_temp, "*.pdf"))
                        for arquivo_temp in arquivos_temp:
                            try:
                                os.remove(arquivo_temp)
                                log_message(f"🗑️ Arquivo temporário removido: {os.path.basename(arquivo_temp)}")
                            except:
                                pass
                        log_message(f"🧹 Limpeza de arquivos temporários concluída")
                except Exception as e:
                    log_message(f"⚠️ Erro ao limpar arquivos temporários: {e}", 'warning')

                # Limpar variáveis globais
                global current_execution, execution_start_time, execution_type
                current_execution = None
                execution_start_time = None
                execution_type = None
        
        execution_cancelled = False
        execution_start_time = datetime.now()
        execution_type = 'uploadfolhapagamento'
        current_execution = Thread(target=execute_uploadfolhapagamento)
        current_execution.start()
        
        return jsonify({
            'success': True,
            'message': 'Ambas automações CONTABIL iniciadas'
        })
        
    except Exception as e:
        log_message(f"❌ Erro na API ambas CONTABIL: {str(e)}", 'error')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/contabil/upload_autonomo', methods=['POST'])
@app.route('/api/contabil/upload_autonomo/executar', methods=['POST'])
@app.route('/api/execute/upload_autonomo', methods=['POST'])
@app.route('/api/execute/upload_autonomo/executar', methods=['POST'])
# Aliases para compatibilidade (manter endpoints antigos funcionando)
@app.route('/api/execute/upload-autonomo', methods=['POST'])
@app.route('/api/execute/upload-autonomo/executar', methods=['POST'])
def api_execute_upload_autonomo():
    """Executa automação autônoma CONTABIL com parâmetros personalizados"""
    global current_execution, execution_cancelled
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    try:
        data = request.get_json()
        
        # Parâmetros - codigo_condominio pode ser omitido para processar todos
        codigo_condominio_raw = data.get('codigo_condominio')
        
        if codigo_condominio_raw is None:
            # Processa todos os condomínios
            from financial_automations.consulta_api import CondominiosAPI
            condominios_api = CondominiosAPI()
            condominios_todos = condominios_api.obter_lista_condominios()
            
            if not condominios_todos:
                return jsonify({
                    'success': False,
                    'error': 'Não foi possível obter a lista de condomínios'
                }), 400
            
            codigo_condominio = [cond['codigo'] for cond in condominios_todos]
            log_message(f"🏢 Processando todos os condomínios: {len(codigo_condominio)} encontrados")
        elif isinstance(codigo_condominio_raw, list):
            codigo_condominio = codigo_condominio_raw
        else:
            codigo_condominio = codigo_condominio_raw
            
        # Parâmetros opcionais com valores padrão
        conta_contabil = data.get('conta_contabil')
        mes = data.get('mes')  # Novo: mês (aceita "8", "8-1", etc.)
        ano = data.get('ano')  # Novo: ano (ex: 2025)
        data_inicial = data.get('data_inicial')  # Formato: DD/MM/YYYY
        data_final = data.get('data_final')      # Formato: DD/MM/YYYY
        historico = data.get('historico')  # Histórico para o campo Histórico
        
        # Calcular datas automaticamente baseado em mês/ano
        if mes and ano:
            try:
                import calendar
                ano_int = int(ano)
                
                # Processa parâmetro de mês: separar lógica arquivo vs CONTABIL
                if isinstance(mes, str) and '-' in mes:
                    # Exemplo: '8-1' -> arquivo mês 7, CONTABIL mês 8
                    partes = mes.split('-')
                    base_mes = int(partes[0])
                    ajuste = int(partes[1])
                    
                    # Para CONTABIL: usa mês base (sem ajuste)
                    mes_ahreas = base_mes
                    ano_ahreas = ano_int
                    
                    log_message(f"📅 Parâmetro {mes}: CONTABIL usará mês {mes_ahreas}/{ano_ahreas}")
                else:
                    # Se não tem ajuste, usa o mês diretamente
                    mes_ahreas = int(mes)
                    ano_ahreas = ano_int
                
                # Validar mês CONTABIL (1-12)
                if not (1 <= mes_ahreas <= 12):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro mes deve estar entre 1 e 12'
                    }), 400
                
                # Validar ano (deve ser razoável)
                if not (2020 <= ano_ahreas <= 2030):
                    return jsonify({
                        'success': False,
                        'error': 'Parâmetro ano deve estar entre 2020 e 2030'
                    }), 400
                
                # Calcular datas para CONTABIL (usa mês original, sem ajuste)
                primeiro_dia = 1
                ultimo_dia = calendar.monthrange(ano_ahreas, mes_ahreas)[1]
                data_inicial = f"{primeiro_dia:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                data_final = f"{ultimo_dia:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                log_message(f"📅 Datas CONTABIL calculadas: {data_inicial} a {data_final}")
                
            except (ValueError, TypeError) as e:
                return jsonify({
                    'success': False,
                    'error': f'Erro ao processar parâmetros mes/ano: {str(e)}'
                }), 400
        
        # Parâmetros para localização de arquivos (como uploadunico) 
        drive_compartilhado_id = data.get('drive_compartilhado_id')  # ID do Drive compartilhado (prioridade)
        pasta_principal = data.get('pasta_principal')  # Pasta raiz para buscar arquivos (opcional)
        subpasta = data.get('subpasta')  # Subpasta específica  
        extensao = data.get('extensao', '.pdf')  # Extensão do arquivo
        
        log_message(f"🔄 === INICIANDO AUTOMAÇÃO AUTÔNOMA CONTABIL ===")
        log_message(f"📋 Condomínio: {codigo_condominio}")
        log_message(f"💳 Conta Contábil: {conta_contabil}")
        log_message(f"📅 Data Inicial: {data_inicial or 'Calculada automaticamente'}")
        log_message(f"📅 Data Final: {data_final or 'Calculada automaticamente'}")
        log_message(f"📝 Histórico: {historico or 'N/A'}")
        log_message(f"☁️ Drive Compartilhado ID: {drive_compartilhado_id or 'N/A'}")
        log_message(f"📁 Pasta Principal: {pasta_principal or 'N/A (será localizada automaticamente)'}")
        log_message(f"📂 Subpasta: {subpasta or 'N/A'}")
        log_message(f"📄 Extensão: {extensao}")
        
        def execute_upload_autonomo():
            global execution_cancelled
            try:
                update_progress(10, "Inicializando automação autônoma CONTABIL...")
                if execution_cancelled:
                    return
                
                # Importa a automação CONTABIL Autônoma
                from accounting_automations.upload_autonomo import UploadAutonomo
                
                update_progress(30, "Criando instância da automação...")
                automacao = UploadAutonomo()
                
                if execution_cancelled:
                    return
                
                # Se é lista, processa cada condomínio
                if isinstance(codigo_condominio, list):
                    total_condominios = len(codigo_condominio)
                    resultados_sucesso = 0
                    resultados_falha = 0
                    
                    for i, codigo in enumerate(codigo_condominio):
                        if execution_cancelled:
                            return
                        
                        progresso = 30 + (i * 60 // total_condominios)
                        update_progress(progresso, f"Processando condomínio {codigo} ({i+1}/{total_condominios})...")
                        
                        try:
                            resultado_individual = automacao.executar_processamento_completo(
                                codigo_condominio=codigo,
                                conta_contabil=conta_contabil,
                                data_inicial=data_inicial,
                                data_final=data_final,
                                historico=historico,
                                pasta_principal=pasta_principal,
                                subpasta=subpasta,
                                mes_param=mes,
                                ano=ano,
                                extensao=extensao,
                                drive_compartilhado_id=drive_compartilhado_id
                            )
                            
                            if resultado_individual:
                                resultados_sucesso += 1
                                log_message(f"✅ Condomínio {codigo} processado com sucesso")
                            else:
                                resultados_falha += 1
                                log_message(f"❌ Falha no processamento do condomínio {codigo}")
                                
                        except Exception as e:
                            resultados_falha += 1
                            log_message(f"❌ Erro no condomínio {codigo}: {str(e)}")
                    
                    # Resultado final para múltiplos condomínios
                    if execution_cancelled:
                        return
                        
                    update_progress(100, f"Processamento concluído: {resultados_sucesso} sucessos, {resultados_falha} falhas")
                    
                    socketio.emit('execution_complete', {
                        'tipo': 'upload_autonomo',
                        'success': True,
                        'message': f'Processamento concluído para {total_condominios} condomínios',
                        'resultados': {
                            'total': total_condominios,
                            'sucessos': resultados_sucesso,
                            'falhas': resultados_falha
                        }
                    })
                    
                else:
                    # Condomínio único (código original)
                    update_progress(50, f"Executando processamento autônomo para condomínio {codigo_condominio}...")
                    
                    resultado = automacao.executar_processamento_completo(
                        codigo_condominio=codigo_condominio,
                        conta_contabil=conta_contabil,
                        data_inicial=data_inicial,
                        data_final=data_final,
                        historico=historico,
                        pasta_principal=pasta_principal,
                        subpasta=subpasta,
                        mes_param=mes,
                        ano=ano,
                        extensao=extensao,
                        drive_compartilhado_id=drive_compartilhado_id
                    )
                    
                    if execution_cancelled:
                        return
                    
                    update_progress(100, "Processamento autônomo concluído!")
                    
                    if resultado:
                        socketio.emit('execution_complete', {
                            'tipo': 'upload_autonomo',
                            'success': True,
                            'message': f'Processamento autônomo CONTABIL concluído para condomínio {codigo_condominio}!',
                            'condominio': codigo_condominio,
                            'conta_contabil': conta_contabil
                        })
                    else:
                        socketio.emit('execution_error', {
                            'tipo': 'upload_autonomo',
                            'error': f'Falha no processamento autônomo para condomínio {codigo_condominio}'
                        })
                    
            except Exception as e:
                log_message(f"❌ Erro na automação autônoma CONTABIL: {str(e)}", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'upload_autonomo',
                    'error': f'Erro na automação autônoma CONTABIL: {str(e)}'
                })
            finally:
                # Garantir que o navegador seja fechado
                try:
                    if 'automacao' in locals():
                        automacao.fechar()
                        log_message("🔄 Navegador CONTABIL fechado")
                except:
                    pass

                # Limpar arquivos temporários da pasta temp/
                try:
                    import os
                    import glob
                    pasta_projeto = os.path.dirname(os.path.abspath(__file__))
                    pasta_temp = os.path.join(pasta_projeto, "temp")
                    if os.path.exists(pasta_temp):
                        # Limpar arquivos PDF baixados do Google Drive
                        arquivos_temp = glob.glob(os.path.join(pasta_temp, "*.pdf"))
                        for arquivo_temp in arquivos_temp:
                            try:
                                os.remove(arquivo_temp)
                                log_message(f"🗑️ Arquivo temporário removido: {os.path.basename(arquivo_temp)}")
                            except:
                                pass
                        log_message(f"🧹 Limpeza de arquivos temporários concluída")
                except Exception as e:
                    log_message(f"⚠️ Erro ao limpar arquivos temporários: {e}", 'warning')

                # Limpar variáveis globais
                global current_execution, execution_start_time, execution_type
                current_execution = None
                execution_start_time = None
                execution_type = None

        execution_cancelled = False
        execution_start_time = datetime.now()
        execution_type = 'upload_autonomo'
        current_execution = Thread(target=execute_upload_autonomo)
        current_execution.start()
        
        return jsonify({
            'success': True,
            'message': 'Automação autônoma CONTABIL iniciada'
        })
        
    except Exception as e:
        log_message(f"❌ Erro na API autônoma CONTABIL: {str(e)}", 'error')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ===== ENDPOINTS DE GERENCIAMENTO DE EXECUÇÃO =====

@app.route('/api/execution/status', methods=['GET'])
def api_execution_status():
    """Retorna o status atual da execução"""
    global current_execution, execution_start_time, execution_type
    
    # current_execution can be a Thread or a string (legacy/bug)
    is_thread = hasattr(current_execution, 'is_alive')
    thread_alive = False
    if is_thread:
        thread_alive = current_execution.is_alive()
    if current_execution and thread_alive:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'running': True,
            'execution_type': execution_type or 'unknown',
            'duration_seconds': int(duration),
            'start_time': execution_start_time.isoformat() if execution_start_time else None,
            'thread_alive': thread_alive
        })
    else:
        return jsonify({
            'running': False,
            'execution_type': None,
            'duration_seconds': 0,
            'start_time': None,
            'thread_alive': False
        })

@app.route('/api/execution/cancel', methods=['POST'])
def api_execution_cancel():
    """Cancela a execução atual"""
    global current_execution, execution_cancelled, execution_start_time, execution_type
    
    if not current_execution:
        return jsonify({
            'success': False,
            'message': 'Nenhuma execução em andamento para cancelar'
        }), 404
    
    execution_cancelled = True
    log_message("🛑 Cancelamento solicitado via API", 'warning')
    
    return jsonify({
        'success': True,
        'message': 'Cancelamento solicitado - execução será interrompida'
    })

@app.route('/api/execution/force-stop', methods=['POST'])
def api_execution_force_stop():
    """Força a parada da execução (use com cuidado)"""
    global current_execution, execution_cancelled, execution_start_time, execution_type
    
    if not current_execution:
        return jsonify({
            'success': False,
            'message': 'Nenhuma execução em andamento'
        }), 404
    
    try:
        execution_cancelled = True
        
        # Se a thread não estiver mais viva, limpa as variáveis
        if hasattr(current_execution, 'is_alive') and not current_execution.is_alive():
            current_execution = None
            execution_start_time = None 
            execution_type = None
            log_message("🧹 Execução órfã removida", 'warning')
            
            return jsonify({
                'success': True,
                'message': 'Execução órfã removida do sistema'
            })
        else:
            log_message("🛑 Força parada solicitada - limpando estado", 'warning')
            # Força limpeza do estado (use com cuidado)
            current_execution = None
            execution_start_time = None
            execution_type = None
            
            return jsonify({
                'success': True,
                'message': 'Estado de execução forçadamente limpo'
            })
    
    except Exception as e:
        log_message(f"❌ Erro ao forçar parada: {e}", 'error')
        return jsonify({
            'success': False,
            'message': f'Erro ao forçar parada: {str(e)}'
        }), 500

# ===== ROTA PARA UPLOAD ÚNICO CONTABIL =====

@app.route('/api/contabil/upload_unico', methods=['POST'])
@app.route('/api/contabil/upload_unico/executar', methods=['POST'])
@app.route('/api/execute/upload_unico', methods=['POST'])
@app.route('/api/execute/upload_unico/executar', methods=['POST'])
# Aliases para compatibilidade (manter endpoints antigos funcionando)
@app.route('/api/execute/uploadunico', methods=['POST'])
@app.route('/api/execute/uploadunico/executar', methods=['POST'])
def api_execute_uploadunico():
    """Executa upload único CONTABIL com localização automática do arquivo"""
    global current_execution, execution_cancelled, execution_start_time, execution_type
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    try:
        data = request.get_json()
        
        # Parâmetros obrigatórios para localização automática
        drive_compartilhado_id = data.get('drive_compartilhado_id')
        subpasta = data.get('subpasta')
        
        if not drive_compartilhado_id or not subpasta:
            return jsonify({
                'success': False,
                'error': 'Parâmetros drive_compartilhado_id e subpasta são obrigatórios para localização automática'
            }), 400
        
        # Parâmetros opcionais
        pasta_principal = data.get('pasta_principal')  # Agora opcional
        codigo_condominio_raw = data.get('codigo_condominio')

        # Processar codigo_condominio (pode ser único, lista, "todos" ou omitido para todos)
        if codigo_condominio_raw is None or (isinstance(codigo_condominio_raw, str) and codigo_condominio_raw.lower() == 'todos'):
            # Se omitido ou "todos", obter todos os condomínios da API
            from financial_automations.consulta_api import CondominiosAPI
            condominios_api = CondominiosAPI()
            condominios_todos = condominios_api.obter_lista_condominios()

            if not condominios_todos:
                return jsonify({
                    'success': False,
                    'error': 'Não foi possível obter a lista de condomínios'
                }), 400

            codigo_condominio = [cond['codigo'] for cond in condominios_todos]
            log_message(f"🏢 Processando todos os condomínios: {len(codigo_condominio)} encontrados")
        elif isinstance(codigo_condominio_raw, list):
            codigo_condominio = codigo_condominio_raw
        else:
            # Detectar se é um range (formato "6-482", "160 -", "160-" ou "150,160,170")
            if isinstance(codigo_condominio_raw, str) and ("-" in codigo_condominio_raw or "," in codigo_condominio_raw):
                from utils.condominios_utils import expandir_range_condominios
                codigo_condominio = expandir_range_condominios(codigo_condominio_raw)
                log_message(f"🔄 Range expandido '{codigo_condominio_raw}' -> {len(codigo_condominio)} condomínios")
            else:
                codigo_condominio = [codigo_condominio_raw] if codigo_condominio_raw else [None]
        
        ano = data.get('ano')
        mes_param = data.get('mes')  # Aceita '8', '8-1', etc.
        extensao = data.get('extensao', '.pdf')
        conta_contabil = data.get('conta_contabil')
        historico = data.get('historico')  # Histórico para o campo Histórico
        
        # Processar parâmetro de mês (similar ao API salário)
        mes_arquivo = None    # Para localizar arquivo
        ano_arquivo = None    # Para localizar arquivo 
        mes_ahreas = None     # Para usar no CONTABIL
        ano_ahreas = None     # Para usar no CONTABIL
        
        if mes_param:
            if isinstance(mes_param, int):
                mes_arquivo = mes_param
                mes_ahreas = mes_param
                ano_arquivo = int(ano) if ano else None
                ano_ahreas = int(ano) if ano else None
            elif isinstance(mes_param, str):
                if '-' in mes_param:
                    # Exemplo: '1-1' -> arquivo mês 12 ano anterior, CONTABIL mês 1 ano atual
                    try:
                        partes = mes_param.split('-')
                        base_mes = int(partes[0])
                        ajuste = int(partes[1])
                        
                        # Para arquivo: mês base - ajuste com ajuste de ano
                        mes_arquivo = base_mes - ajuste
                        ano_arquivo = int(ano) if ano else None
                        
                        # Ajustar mês e ano do arquivo
                        while mes_arquivo < 1:
                            mes_arquivo += 12
                            if ano_arquivo:
                                ano_arquivo -= 1
                        while mes_arquivo > 12:
                            mes_arquivo -= 12
                            if ano_arquivo:
                                ano_arquivo += 1
                        
                        # Para CONTABIL: mês base (atual) sem ajuste
                        mes_ahreas = base_mes
                        ano_ahreas = int(ano) if ano else None
                        
                        log_message(f"📅 Parâmetro {mes_param}:")
                        log_message(f"   📁 Arquivo: mês {mes_arquivo}/{ano_arquivo}")
                        log_message(f"   🏢 CONTABIL: mês {mes_ahreas}/{ano_ahreas}")
                    except Exception as e:
                        log_message(f"⚠️ Erro ao processar parâmetro mês {mes_param}: {e}", 'warning')
                        mes_arquivo = None
                        ano_arquivo = None
                        mes_ahreas = None
                        ano_ahreas = None
                else:
                    try:
                        mes_arquivo = int(mes_param)
                        mes_ahreas = int(mes_param)
                        ano_arquivo = int(ano) if ano else None
                        ano_ahreas = int(ano) if ano else None
                    except Exception:
                        mes_arquivo = None
                        ano_arquivo = None
                        mes_ahreas = None
                        ano_ahreas = None
        
        log_message(f"🔍 === LOCALIZANDO ARQUIVO PARA UPLOAD ÚNICO ===")
        log_message(f"☁️ Drive Compartilhado ID: {drive_compartilhado_id}")
        log_message(f"📂 Subpasta: {subpasta}")
        log_message(f"📁 Pasta Principal: {pasta_principal or 'N/A (será localizada automaticamente)'}")
        
        # Mostrar expansão de condomínios se for range
        if "-" in str(codigo_condominio) or "," in str(codigo_condominio):
            try:
                from utils.condominios_utils import expandir_range_condominios
                condominios_expandidos = expandir_range_condominios(codigo_condominio)
                log_message(f"🏢 Formato range: {codigo_condominio}")
                log_message(f"🏢 Condomínios expandidos: {len(condominios_expandidos)} condomínios")
                log_message(f"🏢 Range: {condominios_expandidos[0]} até {condominios_expandidos[-1]}")
            except Exception as e:
                log_message(f"🏢 Condomínios: {codigo_condominio}")
        else:
            log_message(f"🏢 Condomínios: {codigo_condominio}")
        
        log_message(f"📁 Buscar arquivo: {mes_arquivo or 'N/A'}/{ano_arquivo or 'N/A'}")
        log_message(f"🏢 Usar no CONTABIL: {mes_ahreas or 'N/A'}/{ano_ahreas or 'N/A'}")
        
        def execute_uploadunico():
            global execution_cancelled
            try:
                update_progress(10, "Iniciando processamento de upload único...")
                if execution_cancelled:
                    return
                
                # Importa a automação CONTABIL Upload Único
                from accounting_automations.upload_unico import AccountingUploadUnico, localizar_arquivo_google_drive
                
                update_progress(20, "Criando instância da automação...")
                automacao = AccountingUploadUnico()
                
                if execution_cancelled:
                    return
                
                # Processar cada condomínio
                total_condominios = len(codigo_condominio)
                resultados_sucesso = 0
                resultados_falha = 0
                
                for i, codigo_atual in enumerate(codigo_condominio):
                    if execution_cancelled:
                        return
                    
                    progresso_base = 20 + (i * 60 // total_condominios)
                    update_progress(progresso_base, f"Processando condomínio {codigo_atual} ({i+1}/{total_condominios})...")
                    
                    try:
                        # Localizar arquivo para o condomínio atual
                        update_progress(progresso_base + 10, f"Localizando arquivo para condomínio {codigo_atual}...")
                        
                        arquivo_encontrado = localizar_arquivo_google_drive(
                            pasta_principal_id=pasta_principal,
                            subpasta=subpasta,
                            codigo_condominio=str(codigo_atual) if codigo_atual else None,
                            ano=str(ano_arquivo) if ano_arquivo else ano,
                            mes=str(mes_arquivo) if mes_arquivo else None,
                            extensao=extensao,
                            drive_compartilhado_id=drive_compartilhado_id
                        )
                        
                        if not arquivo_encontrado:
                            log_message(f"❌ Arquivo não encontrado para condomínio {codigo_atual}")
                            resultados_falha += 1
                            continue
                        
                        # Processar resultado do arquivo encontrado
                        if isinstance(arquivo_encontrado, dict):
                            # Novo formato: {'url': ..., 'nome': ...}
                            arquivo_url = arquivo_encontrado.get('url')
                            nome_arquivo = arquivo_encontrado.get('nome', f"{codigo_atual}_arquivo.pdf")

                            if not arquivo_url:
                                log_message(f"❌ URL do arquivo não encontrada para condomínio {codigo_atual}")
                                resultados_falha += 1
                                continue

                            log_message(f"✅ Arquivo encontrado: {nome_arquivo}")
                            log_message(f"📥 Baixando arquivo do Google Drive...")

                            from accounting_automations.upload_unico import baixar_arquivo_google_drive
                            arquivo_local = baixar_arquivo_google_drive(arquivo_url, nome_arquivo)

                            if not arquivo_local:
                                log_message(f"❌ Falha ao baixar arquivo do Google Drive para condomínio {codigo_atual}")
                                resultados_falha += 1
                                continue

                            log_message(f"✅ Arquivo baixado localmente: {arquivo_local}")
                            arquivo_upload_final = arquivo_local

                        elif isinstance(arquivo_encontrado, str):
                            # Formato antigo: string com caminho ou URL
                            if "drive.google.com" in arquivo_encontrado:
                                log_message(f"📥 Baixando arquivo do Google Drive (formato legado)...")
                                from accounting_automations.upload_unico import baixar_arquivo_google_drive

                                nome_arquivo = f"{codigo_atual}_arquivo.pdf"
                                arquivo_local = baixar_arquivo_google_drive(arquivo_encontrado, nome_arquivo)

                                if not arquivo_local:
                                    log_message(f"❌ Falha ao baixar arquivo do Google Drive para condomínio {codigo_atual}")
                                    resultados_falha += 1
                                    continue

                                log_message(f"✅ Arquivo baixado localmente: {arquivo_local}")
                                arquivo_upload_final = arquivo_local
                            else:
                                # Caminho local
                                arquivo_upload_final = arquivo_encontrado
                        else:
                            log_message(f"❌ Formato de arquivo não reconhecido para condomínio {codigo_atual}")
                            resultados_falha += 1
                            continue
                        
                        # Calcular datas se ano e mês foram fornecidos
                        data_inicial = data.get('data_inicial')
                        data_final = data.get('data_final')
                        
                        if ano_ahreas and mes_ahreas and not data_inicial and not data_final:
                            try:
                                import calendar
                                ano_int = int(ano_ahreas)
                                mes_int = int(mes_ahreas)
                                ultimo_dia = calendar.monthrange(ano_int, mes_int)[1]
                                data_inicial = f"01/{str(mes_int).zfill(2)}/{ano_int}"
                                data_final = f"{str(ultimo_dia).zfill(2)}/{str(mes_int).zfill(2)}/{ano_int}"
                                log_message(f"📅 Datas calculadas para CONTABIL: {data_inicial} a {data_final}")
                            except (ValueError, TypeError):
                                log_message("⚠️ Erro ao calcular datas - usando valores padrão", 'warning')
                        
                        update_progress(progresso_base + 30, f"Executando upload para condomínio {codigo_atual}...")
                        
                        # Executar upload para o condomínio atual
                        # Skip login apenas para condomínios subsequentes (i > 0)
                        resultado = automacao.run_automation(
                            arquivo_upload=arquivo_upload_final,
                            codigo_condominio=codigo_atual,
                            data_inicial=data_inicial,
                            data_final=data_final,
                            conta_contabil=conta_contabil,
                            historico=historico,
                            skip_login=(i > 0)  # Pula login do 2º condomínio em diante
                        )
                        
                        if resultado:
                            resultados_sucesso += 1
                            log_message(f"✅ Upload concluído com sucesso para condomínio {codigo_atual}")
                        else:
                            resultados_falha += 1
                            log_message(f"❌ Falha no upload para condomínio {codigo_atual}")
                            
                    except Exception as e:
                        resultados_falha += 1
                        log_message(f"❌ Erro no processamento do condomínio {codigo_atual}: {str(e)}")
                
                if execution_cancelled:
                    return
                
                update_progress(100, f"Processamento concluído: {resultados_sucesso} sucessos, {resultados_falha} falhas")
                
                # Resultado final
                if total_condominios == 1:
                    # Condomínio único - mantém formato original
                    if resultados_sucesso > 0:
                        socketio.emit('execution_complete', {
                            'tipo': 'uploadunico',
                            'success': True,
                            'message': f'Upload único CONTABIL concluído com sucesso!',
                            'condominio': codigo_condominio[0],
                            'conta_contabil': conta_contabil
                        })
                    else:
                        socketio.emit('execution_error', {
                            'tipo': 'uploadunico',
                            'error': f'Falha no upload único'
                        })
                else:
                    # Múltiplos condomínios
                    socketio.emit('execution_complete', {
                        'tipo': 'uploadunico',
                        'success': True,
                        'message': f'Processamento concluído para {total_condominios} condomínios',
                        'resultados': {
                            'total': total_condominios,
                            'sucessos': resultados_sucesso,
                            'falhas': resultados_falha
                        }
                    })
                    
            except Exception as e:
                log_message(f"❌ Erro no upload único CONTABIL: {str(e)}", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'uploadunico',
                    'error': f'Erro no upload único CONTABIL: {str(e)}'
                })
            finally:
                # Garantir que o navegador seja fechado
                try:
                    if 'automacao' in locals():
                        automacao.fechar()
                        log_message("🔄 Navegador CONTABIL fechado")
                except:
                    pass
                
                # Limpar arquivos temporários do uploadunico
                try:
                    import os
                    import glob
                    pasta_projeto = os.path.dirname(os.path.abspath(__file__))
                    pasta_temp = os.path.join(pasta_projeto, "temp")
                    if os.path.exists(pasta_temp):
                        # Limpar tanto arquivos com nome original quanto temporários
                        arquivos_temp = glob.glob(os.path.join(pasta_temp, "*.pdf"))
                        for arquivo_temp in arquivos_temp:
                            try:
                                os.remove(arquivo_temp)
                                log_message(f"🗑️ Arquivo temporário removido: {os.path.basename(arquivo_temp)}")
                            except:
                                pass
                        log_message(f"🧹 Limpeza de arquivos temporários concluída")
                except:
                    pass
                
                # Limpar variáveis globais
                global current_execution, execution_start_time, execution_type
                current_execution = None
                execution_start_time = None
                execution_type = None
        
        execution_cancelled = False
        execution_start_time = datetime.now()
        execution_type = 'uploadunico'
        current_execution = Thread(target=execute_uploadunico)
        current_execution.start()
        
        return jsonify({
            'success': True,
            'message': 'Upload único CONTABIL iniciado'
        })
        
    except Exception as e:
        log_message(f"❌ Erro na API upload único CONTABIL: {str(e)}", 'error')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ===== ENDPOINT ESPECÍFICO PARA GOOGLE DRIVE UPLOAD =====

@app.route('/api/execute/google-drive-upload', methods=['POST'])
@app.route('/api/execute/google-drive-upload/executar', methods=['POST'])
def api_google_drive_upload():
    """Executa upload direto de arquivo para Google Drive"""
    global current_execution, execution_cancelled, execution_start_time, execution_type
    
    if current_execution:
        duration = (datetime.now() - execution_start_time).total_seconds() if execution_start_time else 0
        return jsonify({
            'success': False,
            'error': 'Uma execução já está em andamento',
            'current_execution': {
                'type': execution_type or 'unknown',
                'duration_seconds': int(duration),
                'start_time': execution_start_time.isoformat() if execution_start_time else None,
                'thread_alive': current_execution.is_alive() if hasattr(current_execution, 'is_alive') else False
            },
            'solutions': [
                'Aguarde a execução atual terminar',
                'Use GET /api/execution/status para verificar o status',
                'Use POST /api/execution/cancel para cancelar',
                'Use POST /api/execution/force-stop para forçar parada (cuidado)'
            ]
        }), 409
    
    try:
        data = request.get_json()
        
        # Parâmetros obrigatórios
        file_path = data.get('file_path')
        condominio_code = data.get('condominio_code')
        file_type = data.get('file_type')  # "bancario" ou "analitico"
        
        if not file_path:
            return jsonify({
                'success': False,
                'error': 'Parâmetro file_path é obrigatório'
            }), 400
            
        if not condominio_code:
            return jsonify({
                'success': False,
                'error': 'Parâmetro condominio_code é obrigatório'
            }), 400
            
        if not file_type or file_type not in ['bancario', 'analitico']:
            return jsonify({
                'success': False,
                'error': 'Parâmetro file_type deve ser "bancario" ou "analitico"'
            }), 400
        
        # Parâmetros opcionais
        date_string = data.get('date_string')  # Formato MM/YYYY
        base_folder_name = data.get('base_folder_name', 'RELATORIOS-FINANCEIROS')
        
        # Verificar se arquivo existe
        if not os.path.exists(file_path):
            return jsonify({
                'success': False,
                'error': f'Arquivo não encontrado: {file_path}'
            }), 404
        
        log_message(f"☁️ === INICIANDO UPLOAD GOOGLE DRIVE DIRETO ===")
        log_message(f"📁 Arquivo: {file_path}")
        log_message(f"🏢 Condomínio: {condominio_code}")
        log_message(f"📊 Tipo: {file_type}")
        log_message(f"📅 Data: {date_string or 'Automática'}")
        log_message(f"📂 Pasta Base: {base_folder_name}")
        
        def execute_google_drive_upload():
            global execution_cancelled
            try:
                update_progress(10, "Inicializando upload Google Drive...")
                if execution_cancelled:
                    return
                
                # Importa a função de upload
                try:
                    import sys
                    current_dir = os.path.dirname(os.path.abspath(__file__))
                    if current_dir not in sys.path:
                        sys.path.append(current_dir)
                    
                    from financial_automations.google_drive_upload import upload_arquivo_wise
                    
                    update_progress(30, "Módulo Google Drive importado...")
                    
                    if execution_cancelled:
                        return
                    
                    update_progress(50, f"Fazendo upload do arquivo {os.path.basename(file_path)}...")
                    
                    # Executa upload
                    resultado = upload_arquivo_wise(
                        file_path=file_path,
                        condominio_code=condominio_code,
                        file_type=file_type,
                        date_string=date_string,
                        base_folder_name=base_folder_name
                    )
                    
                    if execution_cancelled:
                        return
                    
                    update_progress(100, "Upload Google Drive concluído!")
                    
                    if resultado:
                        socketio.emit('execution_complete', {
                            'tipo': 'google_drive_upload',
                            'success': True,
                            'message': f'Upload Google Drive concluído com sucesso!',
                            'file_path': file_path,
                            'condominio_code': condominio_code,
                            'file_type': file_type,
                            'base_folder_name': base_folder_name
                        })
                    else:
                        socketio.emit('execution_error', {
                            'tipo': 'google_drive_upload',
                            'error': f'Falha no upload Google Drive'
                        })
                        
                except ImportError as e:
                    socketio.emit('execution_error', {
                        'tipo': 'google_drive_upload',
                        'error': f'Módulo Google Drive não disponível: {str(e)}'
                    })
                    
            except Exception as e:
                log_message(f"❌ Erro no upload Google Drive: {str(e)}", 'error')
                socketio.emit('execution_error', {
                    'tipo': 'google_drive_upload',
                    'error': f'Erro no upload Google Drive: {str(e)}'
                })
            finally:
                # Limpar variáveis globais
                global current_execution, execution_start_time, execution_type
                current_execution = None
                execution_start_time = None
                execution_type = None
        
        execution_cancelled = False
        execution_start_time = datetime.now()
        execution_type = 'google_drive_upload'
        current_execution = Thread(target=execute_google_drive_upload)
        current_execution.start()
        
        return jsonify({
            'success': True,
            'message': 'Upload Google Drive iniciado'
        })
        
    except Exception as e:
        log_message(f"❌ Erro na API Google Drive: {str(e)}", 'error')
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@socketio.on('connect')
def handle_connect():
    log_message("🔗 Cliente conectado à interface web")

@socketio.on('disconnect')
def handle_disconnect():
    log_message("🔌 Cliente desconectado da interface web")

@socketio.on('cancel_execution')
def handle_cancel():
    global execution_cancelled
    execution_cancelled = True
    log_message("🛑 Cancelamento solicitado pelo usuário", 'warning')

# ===== ENDPOINTS DO ORQUESTRADOR =====
import jwt
from datetime import datetime, timedelta
from functools import wraps

# Configuração JWT
JWT_SECRET = os.getenv('JWT_SECRET', 'CHANGE_ME_your_jwt_secret_key_here')
JWT_ALGORITHM = 'HS256'

# Registro de robôs disponíveis
REGISTERED_ROBOTS = {}

def load_robot_config():
    """Carrega configuração dos robôs registrados"""
    try:
        import json
        config_path = os.path.join(os.path.dirname(__file__), 'robot_config.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {}

def jwt_required(f):
    """Decorator para validar JWT"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            return jsonify({"erro": "Token JWT ausente"}), 401
        
        token = auth_header.split(' ')[1]
        try:
            jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        except Exception as e:
            return jsonify({"erro": "Token inválido"}), 401
            
        return f(*args, **kwargs)
    return decorated_function

@app.route('/health', methods=['GET'])
def health_check():
    """Health check do orquestrador"""
    return jsonify({
        "status": "online",
        "service": "orquestrador-financeiro",
        "timestamp": datetime.utcnow().isoformat(),
        "robots_registered": len(REGISTERED_ROBOTS)
    }), 200

# Health checks específicos para cada robô
@app.route('/api/execute/integrado/bancario/health', methods=['GET'])
def financial_bancario_health():
    """Health check do robô Financeiro bancário"""
    return robot_health_response('financial_bancario')

@app.route('/api/execute/integrado/analitico/health', methods=['GET'])
def financial_analitico_health():
    """Health check do robô Financeiro analítico"""
    return robot_health_response('financial_analitico')

@app.route('/api/execute/integrado/folhapagamento/health', methods=['GET'])
def financial_folhapagamento_health():
    """Health check do robô Financeiro folha de pagamento"""
    return robot_health_response('financial_folhapagamento')

@app.route('/api/execute/contabil/bancario/health', methods=['GET'])
def accounting_bancario_health():
    """Health check do robô Contabil bancário"""
    return robot_health_response('accounting_bancario')

@app.route('/api/execute/contabil-analitico/health', methods=['GET'])
@app.route('/api/execute/contabil/analitico/health', methods=['GET'])  # Alias para compatibilidade
def accounting_analitico_health():
    """Health check do robô Contabil analítico"""
    return robot_health_response('accounting_analitico')

@app.route('/api/execute/upload_autonomo/health', methods=['GET'])
@app.route('/api/execute/upload-autonomo/health', methods=['GET'])  # Alias para compatibilidade
@app.route('/api/contabil/upload_autonomo/health', methods=['GET'])  # Alias para compatibilidade
def upload_autonomo_health():
    """Health check do robô upload autônomo"""
    return jsonify({
        "status": "online",
        "robot": "upload_autonomo",
        "type": "local",
        "endpoint": "/api/contabil/upload_autonomo/executar",
        "timestamp": datetime.now().isoformat(),
        "service": "upload-autonomo"
    }), 200

@app.route('/api/contabil/upload_folhapagamento/health', methods=['GET'])
@app.route('/api/execute/upload_folhapagamento/health', methods=['GET'])  # Alias para compatibilidade
@app.route('/api/execute/uploadfolhapagamento/health', methods=['GET'])  # Alias para compatibilidade
def upload_folhapagamento_health():
    """Health check do robô upload folha de pagamento"""
    return jsonify({
        "status": "online",
        "robot": "upload_folhapagamento",
        "type": "local",
        "endpoint": "/api/contabil/upload_folhapagamento/executar",
        "timestamp": datetime.now().isoformat(),
        "service": "upload-folhapagamento"
    }), 200

@app.route('/api/contabil/upload_unico/health', methods=['GET'])
@app.route('/api/execute/upload_unico/health', methods=['GET'])  # Alias para compatibilidade
@app.route('/api/execute/uploadunico/health', methods=['GET'])  # Alias para compatibilidade
def upload_unico_health():
    """Health check do robô upload único"""
    return jsonify({
        "status": "online",
        "robot": "upload_unico",
        "type": "local",
        "endpoint": "/api/contabil/upload_unico/executar",
        "timestamp": datetime.now().isoformat(),
        "service": "upload-unico"
    }), 200


def robot_health_response(robot_name):
    """Função helper para gerar resposta de health check"""
    try:
        if robot_name not in REGISTERED_ROBOTS:
            return jsonify({
                "status": "not_found",
                "robot": robot_name,
                "error": f"Robô '{robot_name}' não encontrado",
                "available_robots": list(REGISTERED_ROBOTS.keys())
            }), 404
        
        robot_config = REGISTERED_ROBOTS[robot_name]
        
        # Para robôs locais
        if robot_config.get('type') == 'local':
            return jsonify({
                "status": "online",
                "robot": robot_name,
                "type": "local",
                "description": robot_config.get('description', ''),
                "endpoint": robot_config.get('endpoint', ''),
                "timestamp": datetime.utcnow().isoformat(),
                "service": "financial-robot-local",
                "parameters": robot_config.get('parameters', {})
            }), 200
        
        # Para robôs externos
        elif robot_config.get('type') == 'external':
            robot_url = robot_config.get('url')
            if not robot_url:
                return jsonify({
                    "status": "misconfigured",
                    "robot": robot_name,
                    "error": "URL do robô não configurada"
                }), 500
            
            try:
                response = requests.get(f"{robot_url}/health", timeout=10)
                if response.status_code == 200:
                    robot_health = response.json()
                    robot_health.update({
                        "robot": robot_name,
                        "type": "external",
                        "url": robot_url
                    })
                    return jsonify(robot_health), 200
                else:
                    return jsonify({
                        "status": "unhealthy",
                        "robot": robot_name,
                        "type": "external",
                        "url": robot_url,
                        "error": f"Health check retornou status {response.status_code}"
                    }), 502
            except requests.exceptions.RequestException as e:
                return jsonify({
                    "status": "unreachable",
                    "robot": robot_name,
                    "type": "external", 
                    "url": robot_url,
                    "error": f"Erro de conexão: {str(e)}"
                }), 502
        
        else:
            return jsonify({
                "status": "unknown_type",
                "robot": robot_name,
                "error": f"Tipo de robô '{robot_config.get('type')}' não suportado"
            }), 500
            
    except Exception as e:
        return jsonify({
            "status": "error",
            "robot": robot_name,
            "error": f"Erro interno: {str(e)}"
        }), 500

@app.route('/gerar-token', methods=['GET'])
def gerar_token():
    """Gera token JWT para autenticação"""
    payload = {
        "exp": datetime.utcnow() + timedelta(hours=24),
        "iat": datetime.utcnow(),
        "sub": "orquestrador-client"
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return jsonify({
        "token": token,
        "expires_in": 86400,
        "type": "Bearer"
    })

@app.route('/execute', methods=['POST'])
@jwt_required
def execute_robot():
    """Endpoint principal para execução de robôs via orquestrador"""
    try:
        params = request.get_json() or {}
        robot_name = params.get('robot')
        
        if not robot_name:
            return jsonify({
                "erro": "Parâmetro 'robot' é obrigatório",
                "robots_disponiveis": list(REGISTERED_ROBOTS.keys())
            }), 400
        
        # Verifica se o robô está registrado
        if robot_name not in REGISTERED_ROBOTS:
            return jsonify({
                "erro": f"Robô '{robot_name}' não encontrado",
                "robots_disponiveis": list(REGISTERED_ROBOTS.keys())
            }), 404
        
        robot_config = REGISTERED_ROBOTS[robot_name]
        
        # Roteamento interno para robôs locais
        if robot_config.get('type') == 'local':
            return route_to_local_robot(robot_name, params)
        
        # Roteamento para robôs externos via HTTP
        elif robot_config.get('type') == 'external':
            return route_to_external_robot(robot_config, params)
        
        else:
            return jsonify({
                "erro": f"Tipo de robô '{robot_config.get('type')}' não suportado"
            }), 400
            
    except Exception as e:
        log_message(f"Erro na execução via orquestrador: {str(e)}", 'error')
        return jsonify({
            "erro": "Erro interno do orquestrador",
            "detalhes": str(e)
        }), 500

def route_to_local_robot(robot_name, params):
    """Roteia comando para robô local (APIs já existentes)"""
    try:
        # Mapeamento de robôs locais para endpoints existentes
        local_routes = {
            'financial_bancario': '/api/execute/integrado/bancario',
            'financial_analitico': '/api/execute/integrado/analitico', 
            'financial_folhapagamento': '/api/execute/integrado/folhapagamento',
            'accounting_bancario': '/api/execute/contabil/bancario',
            'accounting_analitico': '/api/execute/contabil-analitico',
            'upload_autonomo': '/api/execute/upload-autonomo'
        }
        
        if robot_name not in local_routes:
            return jsonify({"erro": f"Robô local '{robot_name}' não mapeado"}), 400
        
        # Chama o endpoint local correspondente
        endpoint = local_routes[robot_name]
        
        # Remove o parâmetro 'robot' dos parâmetros
        clean_params = {k: v for k, v in params.items() if k != 'robot'}
        
        # Simula uma requisição interna
        with app.test_request_context(endpoint, method='POST', json=clean_params):
            from flask import current_app
            response = current_app.view_functions[endpoint.replace('/', '').replace('-', '_')]()
            
        return jsonify({
            "mensagem": f"Execução do robô '{robot_name}' iniciada localmente",
            "status": "recebido",
            "robot": robot_name,
            "tipo": "local"
        }), 200
        
    except Exception as e:
        return jsonify({
            "erro": f"Erro ao executar robô local '{robot_name}'",
            "detalhes": str(e)
        }), 500

def route_to_external_robot(robot_config, params):
    """Roteia comando para robô externo via HTTP"""
    try:
        robot_url = robot_config.get('url')
        if not robot_url:
            return jsonify({"erro": "URL do robô não configurada"}), 400
        
        # Remove o parâmetro 'robot' dos parâmetros
        clean_params = {k: v for k, v in params.items() if k != 'robot'}
        
        # Faz requisição para o robô externo
        headers = {'Content-Type': 'application/json'}
        
        # Se o robô requer autenticação, adiciona o token
        if robot_config.get('requires_auth'):
            token_response = requests.get(f"{robot_url}/gerar-token")
            if token_response.status_code == 200:
                token = token_response.json().get('token')
                headers['Authorization'] = f"Bearer {token}"
        
        response = requests.post(
            f"{robot_url}/execute",
            json=clean_params,
            headers=headers,
            timeout=30
        )
        
        return jsonify({
            "mensagem": f"Comando enviado para robô externo",
            "status": "enviado",
            "robot_response": response.json() if response.status_code == 200 else None,
            "robot_status_code": response.status_code
        }), 200 if response.status_code == 200 else 502
        
    except requests.exceptions.RequestException as e:
        return jsonify({
            "erro": "Erro de comunicação com robô externo",
            "detalhes": str(e)
        }), 502
    except Exception as e:
        return jsonify({
            "erro": "Erro ao executar robô externo",
            "detalhes": str(e)
        }), 500

@app.route('/robots', methods=['GET'])
@jwt_required
def list_robots():
    """Lista robôs registrados no orquestrador"""
    return jsonify({
        "robots": REGISTERED_ROBOTS,
        "count": len(REGISTERED_ROBOTS)
    })

@app.route('/robots/register', methods=['POST'])
@jwt_required
def register_robot():
    """Registra um novo robô no orquestrador"""
    try:
        robot_data = request.get_json() or {}
        robot_name = robot_data.get('name')
        
        if not robot_name:
            return jsonify({"erro": "Nome do robô é obrigatório"}), 400
        
        REGISTERED_ROBOTS[robot_name] = robot_data
        
        return jsonify({
            "mensagem": f"Robô '{robot_name}' registrado com sucesso",
            "robot": robot_data
        }), 201
        
    except Exception as e:
        return jsonify({
            "erro": "Erro ao registrar robô",
            "detalhes": str(e)
        }), 500

# Endpoint de validação de pares de arquivos
@app.route('/api/validar-pares', methods=['POST'])
@app.route('/api/validar-pares/executar', methods=['POST'])
def validar_pares_arquivos_endpoint():
    """Valida se todos os condomínios têm pares completos (analítico + bancário) no Google Drive"""
    try:
        log_endpoint('VALIDAÇÃO', 'Iniciando validação de pares de arquivos')

        data = request.get_json() or {}

        # Parâmetros
        date_string = data.get('date_string')  # Formato MM/YYYY
        base_folder_name = data.get('base_folder_name', 'RELATORIOS-FINANCEIROS')
        drive_compartilhado_id = data.get('drive_compartilhado_id')

        # Validação de parâmetros obrigatórios
        if not date_string:
            return jsonify({
                'success': False,
                'error': 'Parâmetro date_string é obrigatório (formato: MM/YYYY)'
            }), 400

        # Validar formato da data
        try:
            mes, ano = date_string.split('/')
            if len(mes) != 2 or len(ano) != 4:
                raise ValueError
        except:
            return jsonify({
                'success': False,
                'error': 'date_string deve estar no formato MM/YYYY (ex: 07/2025)'
            }), 400

        log_endpoint('VALIDAÇÃO', f'Parâmetros: date_string={date_string}, base_folder={base_folder_name}')

        # Importar função de validação
        try:
            from financial_automations.google_drive_upload import validar_pares_arquivos
        except ImportError as e:
            log_endpoint('VALIDAÇÃO', f'Erro ao importar módulo de validação: {e}', 'error')
            return jsonify({
                'success': False,
                'error': 'Módulo de validação não disponível'
            }), 500

        # Executar validação
        resultado = validar_pares_arquivos(
            date_string=date_string,
            base_folder_name=base_folder_name,
            drive_compartilhado_id=drive_compartilhado_id
        )

        if resultado.get('success'):
            log_endpoint('VALIDAÇÃO', f"Validação concluída: {resultado['completos']}/{resultado['total_condominios']} pares completos")
        else:
            log_endpoint('VALIDAÇÃO', f"Erro na validação: {resultado.get('error', 'Erro desconhecido')}", 'error')

        return jsonify(resultado), 200 if resultado.get('success') else 500

    except Exception as e:
        log_endpoint('VALIDAÇÃO', f'Erro durante validação: {e}', 'error')
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# Carrega configuração inicial dos robôs
REGISTERED_ROBOTS.update(load_robot_config())

if __name__ == '__main__':
    print("Iniciando Servidor Web FINANCEIRO...")
    print("Interface disponivel em: http://localhost:5569")
    print("Pressione Ctrl+C para parar")

    # Inicializar logging centralizado com captura de prints
    setup_service_logging('WEB_INTERFACE')  # Não passa capture_prints aqui devido ao fallback
    if robot_logger:
        robot_logger.log_microservice('WEB_INTERFACE', 'Serviço web iniciado na porta 5569')
        robot_logger.log_microservice('WEB_INTERFACE', 'Interface disponível em: http://localhost:5569')

        # Criar logs separados por endpoint principal
        try:
            from utils.robot_logger import create_service_logger

            # Criar pasta de logs de endpoints se não existir
            import os
            endpoint_logs_dir = 'logs/endpoints'
            os.makedirs(endpoint_logs_dir, exist_ok=True)

            # Criar loggers para endpoints principais
            endpoints_to_log = [
                ('FOLHAPAGAMENTO', 'logs/endpoints/folhapagamento.log'),
                ('SALARIO', 'logs/endpoints/salario.log'),
                ('UPLOADFOLHAPAGAMENTO', 'logs/endpoints/uploadfolhapagamento.log'),
                ('UPLOAD_AUTONOMO', 'logs/endpoints/upload_autonomo.log'),
                ('UPLOAD_UNICO', 'logs/endpoints/upload_unico.log'),
                ('BANCARIO', 'logs/endpoints/bancario.log'),
                ('ANALITICO', 'logs/endpoints/analitico.log')
            ]

            for service_name, log_file in endpoints_to_log:
                create_service_logger(service_name, log_file)

            print(f"📋 Logs separados por endpoint criados em: {endpoint_logs_dir}/")
            robot_logger.log_microservice('WEB_INTERFACE', f'✅ Logs separados configurados para {len(endpoints_to_log)} endpoints')
        except Exception as e:
            print(f"⚠️  Não foi possível criar logs separados: {e}")

        # Ativar print capture se disponível
        try:
            from utils.robot_logger import activate_print_capture
            activate_print_capture('WEB_INTERFACE')
            print("🔗 Print capture ativo - todos os prints serão salvos em robot.log")
        except ImportError:
            pass

    try:
        socketio.run(
            app,
            host='0.0.0.0',
            port=5569,
            debug=False,
            allow_unsafe_werkzeug=True
        )
    except KeyboardInterrupt:
        print("\n👋 Servidor encerrado")
        if robot_logger:
            robot_logger.log_microservice('WEB_INTERFACE', 'Servidor encerrado pelo usuário')
    except Exception as e:
        print(f"❌ Erro ao iniciar servidor: {e}")
        if robot_logger:
            robot_logger.log_microservice('WEB_INTERFACE', f'Erro ao iniciar servidor: {e}', 'error')
