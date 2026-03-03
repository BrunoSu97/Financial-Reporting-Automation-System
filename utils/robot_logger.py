"""
Sistema de Logging Centralizado para Robot de Prestação de Contas
Captura e organiza logs de todos os endpoints e automações

Características:
- Rotação automática de logs (tamanho ou tempo)
- Compressão de logs antigos
- Limpeza automática de logs expirados
- Thread-safe
"""

import os
import sys
import logging
import logging.handlers
import threading
import gzip
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

class RobotLogger:
    """Logger centralizado que unifica todos os logs do sistema em robot.log"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(RobotLogger, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'):
            return

        self._initialized = True
        self.setup_logger()

    def setup_logger(self):
        """
        Configura o logger centralizado com rotação automática

        Configurações:
        - Rotação por tamanho: 10 MB por arquivo
        - Mantém: 5 arquivos de backup
        - Logs antigos: Comprimidos automaticamente
        - Cleanup: Logs > 30 dias são deletados
        """
        # Caminho para robot.log na raiz do projeto
        project_root = Path(__file__).parent.parent
        self.log_file = project_root / "robot.log"
        self.logs_dir = project_root / "logs"

        # Criar diretório de logs se não existir
        self.logs_dir.mkdir(exist_ok=True)

        # Configurar logger principal
        self.logger = logging.getLogger('ROBOT_SYSTEM')
        self.logger.setLevel(logging.INFO)

        # Remover handlers existentes para evitar duplicação
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)

        # Handler com ROTAÇÃO AUTOMÁTICA
        try:
            # RotatingFileHandler: Rotaciona por TAMANHO
            # maxBytes=10MB, backupCount=5 (mantém 5 arquivos antigos)
            file_handler = logging.handlers.RotatingFileHandler(
                self.log_file,
                maxBytes=10 * 1024 * 1024,  # 10 MB
                backupCount=5,  # Mantém 5 backups
                encoding='utf-8',
                mode='a'
            )
            file_handler.setLevel(logging.INFO)

            # Formato simplificado - apenas timestamp e mensagem
            formatter = logging.Formatter(
                '%(asctime)s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)

            # Log inicial
            self.log_system_start()

            # Executar limpeza de logs antigos na inicialização
            self.cleanup_old_logs(days_to_keep=30)

        except Exception as e:
            print(f"[ERRO] Falha ao configurar logging: {e}")
            # Fallback: apenas console se arquivo falhar
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(logging.Formatter('%(message)s'))
            self.logger.addHandler(console_handler)

    def log_system_start(self):
        """Registra início do sistema"""
        self.logger.info("=" * 80)
        self.logger.info("SISTEMA ROBOT DE PRESTAÇÃO DE CONTAS - INICIADO")
        self.logger.info(f"Data/Hora: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
        self.logger.info(f"Arquivo de Log: {self.log_file}")
        self.logger.info("=" * 80)

    def log_endpoint(self, endpoint_name: str, message: str, level: str = 'info'):
        """Log específico para endpoints/APIs"""
        logger_name = f"ENDPOINT_{endpoint_name.upper()}"
        endpoint_logger = logging.getLogger(logger_name)
        endpoint_logger.setLevel(logging.INFO)
        endpoint_logger.propagate = False

        # Usar o mesmo handler do logger principal
        if not endpoint_logger.handlers and self.logger.handlers:
            endpoint_logger.addHandler(self.logger.handlers[0])

        try:
            level_method = getattr(endpoint_logger, level.lower(), endpoint_logger.info)
            level_method(message)
        except Exception:
            pass

    def log_automation(self, automation_name: str, message: str, level: str = 'info'):
        """Log específico para automações"""
        logger_name = f"AUTOMATION_{automation_name.upper()}"
        automation_logger = logging.getLogger(logger_name)
        automation_logger.setLevel(logging.INFO)
        automation_logger.propagate = False

        if not automation_logger.handlers and self.logger.handlers:
            automation_logger.addHandler(self.logger.handlers[0])

        try:
            level_method = getattr(automation_logger, level.lower(), automation_logger.info)
            level_method(message)
        except Exception:
            pass

    def log_microservice(self, service_name: str, message: str, level: str = 'info'):
        """Log específico para microserviços"""
        logger_name = f"MICROSERVICE_{service_name.upper()}"
        service_logger = logging.getLogger(logger_name)
        service_logger.setLevel(logging.INFO)

        # Adicionar handler apenas se não existir
        if not service_logger.handlers and self.logger.handlers:
            service_logger.addHandler(self.logger.handlers[0])

        # Evitar propagação para o root logger
        service_logger.propagate = False

        try:
            level_method = getattr(service_logger, level.lower(), service_logger.info)
            level_method(message)
        except Exception:
            # Fallback silencioso se log falhar
            pass

    def log_api_request(self, endpoint: str, method: str, status_code: int, execution_time: float = None):
        """Log específico para requisições de API"""
        message = f"{method} {endpoint} - Status: {status_code}"
        if execution_time:
            message += f" - Tempo: {execution_time:.2f}s"

        self.log_endpoint("API_REQUEST", message)

    def log_execution_start(self, service_name: str, operation: str, parameters: dict = None):
        """Log início de execução"""
        message = f"INÍCIO - {operation}"
        if parameters:
            params_str = ", ".join([f"{k}={v}" for k, v in parameters.items() if v])
            message += f" | Parâmetros: {params_str}"

        self.log_microservice(service_name, message)

    def log_execution_end(self, service_name: str, operation: str, success: bool, execution_time: float = None):
        """Log fim de execução"""
        status = "SUCESSO" if success else "FALHA"
        message = f"FIM - {operation} - {status}"
        if execution_time:
            message += f" - Tempo: {execution_time:.2f}s"

        level = 'info' if success else 'error'
        self.log_microservice(service_name, message, level)

    def log_error(self, service_name: str, operation: str, error_message: str):
        """Log específico para erros"""
        message = f"ERRO - {operation} - {error_message}"
        self.log_microservice(service_name, message, 'error')

    def log_warning(self, service_name: str, operation: str, warning_message: str):
        """Log específico para avisos"""
        message = f"AVISO - {operation} - {warning_message}"
        self.log_microservice(service_name, message, 'warning')

    def get_recent_logs(self, lines: int = 100) -> list:
        """Retorna as últimas N linhas do log"""
        try:
            with open(self.log_file, 'r', encoding='utf-8') as f:
                return f.readlines()[-lines:]
        except Exception as e:
            return [f"Erro ao ler logs: {str(e)}"]

    def cleanup_old_logs(self, days_to_keep: int = 30):
        """
        Remove logs antigos e comprime logs de backup

        Args:
            days_to_keep: Número de dias de logs para manter (padrão: 30)
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            deleted_count = 0
            compressed_count = 0

            # Procurar arquivos robot.log.* (backups do RotatingFileHandler)
            log_pattern = f"{self.log_file.stem}.log.*"
            project_root = self.log_file.parent

            for log_file in project_root.glob(f"{self.log_file.stem}.*"):
                if log_file.suffix == '.gz':
                    # Já comprimido, verificar idade
                    file_date = datetime.fromtimestamp(log_file.stat().st_mtime)
                    if file_date < cutoff_date:
                        log_file.unlink()
                        deleted_count += 1
                else:
                    # Arquivo de backup não comprimido
                    file_date = datetime.fromtimestamp(log_file.stat().st_mtime)

                    if file_date < cutoff_date:
                        # Muito antigo: deletar
                        log_file.unlink()
                        deleted_count += 1
                    else:
                        # Ainda válido mas > 7 dias: comprimir
                        seven_days_ago = datetime.now() - timedelta(days=7)
                        if file_date < seven_days_ago:
                            self.compress_log_file(log_file)
                            compressed_count += 1

            # Também limpar logs JSON antigos em logs/analise_json/
            self.cleanup_json_logs(days_to_keep)

            if deleted_count > 0 or compressed_count > 0:
                self.logger.info(f"🧹 Limpeza de logs: {deleted_count} deletados, {compressed_count} comprimidos")

        except Exception as e:
            self.logger.error(f"Erro na limpeza de logs: {e}")

    def compress_log_file(self, log_file: Path):
        """
        Comprime um arquivo de log usando gzip

        Args:
            log_file: Caminho do arquivo a ser comprimido
        """
        try:
            gz_file = log_file.with_suffix(log_file.suffix + '.gz')

            with open(log_file, 'rb') as f_in:
                with gzip.open(gz_file, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)

            # Remover original após comprimir
            log_file.unlink()

            # Calcular economia de espaço
            original_size = log_file.stat().st_size if log_file.exists() else 0
            compressed_size = gz_file.stat().st_size
            savings = ((original_size - compressed_size) / original_size * 100) if original_size > 0 else 0

            self.logger.info(f"📦 Log comprimido: {log_file.name} → {gz_file.name} ({savings:.1f}% economia)")

        except Exception as e:
            self.logger.error(f"Erro ao comprimir {log_file}: {e}")

    def cleanup_json_logs(self, days_to_keep: int = 30):
        """
        Limpa logs JSON antigos dos microserviços

        Args:
            days_to_keep: Número de dias de logs para manter
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            deleted_count = 0

            # Limpar logs JSON dos microserviços
            json_log_dirs = [
                self.logs_dir / "analise_json",
                Path(self.log_file.parent) / "uploadfolhapagamento" / "logs" / "analise_json",
                Path(self.log_file.parent) / "upload-autonomo" / "logs" / "analise_json"
            ]

            for json_dir in json_log_dirs:
                if not json_dir.exists():
                    continue

                for json_file in json_dir.glob("*.json"):
                    file_date = datetime.fromtimestamp(json_file.stat().st_mtime)
                    if file_date < cutoff_date:
                        json_file.unlink()
                        deleted_count += 1

            if deleted_count > 0:
                self.logger.info(f"🗑️ Removidos {deleted_count} logs JSON antigos")

        except Exception as e:
            self.logger.error(f"Erro ao limpar logs JSON: {e}")

    def get_log_statistics(self) -> dict:
        """
        Retorna estatísticas sobre os logs do sistema

        Returns:
            Dicionário com estatísticas dos logs
        """
        try:
            stats = {
                'current_log_size': 0,
                'total_backup_size': 0,
                'backup_count': 0,
                'compressed_count': 0,
                'json_logs_count': 0,
                'total_size_mb': 0
            }

            # Tamanho do log atual
            if self.log_file.exists():
                stats['current_log_size'] = self.log_file.stat().st_size

            # Backups do robot.log
            project_root = self.log_file.parent
            for log_file in project_root.glob(f"{self.log_file.stem}.*"):
                size = log_file.stat().st_size
                stats['total_backup_size'] += size
                stats['backup_count'] += 1
                if log_file.suffix == '.gz':
                    stats['compressed_count'] += 1

            # Logs JSON
            json_log_dirs = [
                self.logs_dir / "analise_json",
                Path(self.log_file.parent) / "uploadfolhapagamento" / "logs" / "analise_json",
                Path(self.log_file.parent) / "upload-autonomo" / "logs" / "analise_json"
            ]

            for json_dir in json_log_dirs:
                if json_dir.exists():
                    stats['json_logs_count'] += len(list(json_dir.glob("*.json")))

            # Total em MB
            stats['total_size_mb'] = (stats['current_log_size'] + stats['total_backup_size']) / (1024 * 1024)

            return stats

        except Exception as e:
            self.logger.error(f"Erro ao obter estatísticas: {e}")
            return {}

# Função para capturar prints e direcioná-los para o log
class LogCapture:
    """Captura prints do sistema e os direciona para o robot.log"""

    def __init__(self, service_name: str):
        self.service_name = service_name
        self.robot_logger = RobotLogger()
        self.original_stdout = sys.stdout
        self.original_stderr = sys.stderr

    def write(self, message):
        """Intercepta writes e os envia para o log"""
        # Converter bytes para string se necessário
        if isinstance(message, bytes):
            try:
                message = message.decode('utf-8')
            except Exception:
                message = str(message)

        # Converter para string se não for string nem bytes
        if not isinstance(message, str):
            message = str(message)

        # Permitir passagem de \n sozinho (quebras de linha)
        if message == '\n':
            try:
                self.original_stdout.write(message)
                self.original_stdout.flush()
            except Exception:
                pass
            return

        # Filtrar mensagens vazias ou irrelevantes
        if not message.strip():
            return

        # Evitar loops infinitos e logging de erros de logging
        if any(keyword in message for keyword in ["robot.log", "Logging error", "Call stack:", "Arguments:"]):
            return

        # SEMPRE mostrar no console (terminal)
        try:
            # Se a mensagem já termina com \n, escrever como está
            if message.endswith('\n'):
                self.original_stdout.write(message)
            else:
                # Se não termina com \n, adicionar quebra de linha
                self.original_stdout.write(message + '\n')
            self.original_stdout.flush()
        except Exception:
            pass  # Ignorar erros de escrita no console

        # Filtrar mensagens excessivamente verbosas APENAS para o arquivo de log
        # (console mostra tudo, log de arquivo é seletivo)
        verbose_patterns = ["º", "✓", "✗", "🔄", "📁", "📊"]
        is_verbose = any(pattern in message for pattern in verbose_patterns)

        # Apenas logar no ARQUIVO mensagens importantes (não verbosas) ou erros
        if not is_verbose or "❌" in message or "ERRO" in message.upper():
            try:
                self.robot_logger.log_microservice(self.service_name, message.strip())
            except Exception:
                # Silenciar erros de logging para evitar recursão
                pass

    def flush(self):
        """Flush para compatibilidade"""
        try:
            if hasattr(self.original_stdout, 'flush'):
                self.original_stdout.flush()
        except (OSError, ValueError):
            # Ignorar erros de flush (stream fechado/inválido)
            pass

# Singleton instance
robot_logger = RobotLogger()

def setup_service_logging(service_name: str, capture_prints: bool = True, log_file: Optional[str] = None):
    """
    Configura logging para um serviço específico (apenas robot.log)

    Args:
        service_name: Nome do serviço (ex: 'UPLOAD_AUTONOMO')
        capture_prints: Se deve capturar prints para o log
        log_file: [DEPRECATED] Ignorado - apenas robot.log é usado

    Returns:
        Logger configurado para o serviço
    """
    # Log no robot.log centralizado (eventos principais)
    robot_logger.log_microservice(service_name, f"Configurando logging para serviço {service_name}")

    # Ativar captura de prints se solicitado
    if capture_prints:
        activate_print_capture(service_name)

    return robot_logger

def create_service_logger(service_name: str, log_file: str):
    """
    [DEPRECATED] Esta função não é mais usada - apenas robot.log é mantido.
    Mantida apenas para compatibilidade com código antigo.

    Args:
        service_name: Nome do serviço
        log_file: Caminho do arquivo de log (ignorado)

    Returns:
        None
    """
    # Função deprecated - não faz nada
    robot_logger.log_microservice(service_name, "⚠️ create_service_logger está deprecated - usando apenas robot.log", 'warning')
    return None

    # Código antigo comentado:
    """
    logger_name = f"SERVICE_{service_name.upper()}_LOCAL"
    service_logger = logging.getLogger(logger_name)
    service_logger.setLevel(logging.DEBUG)  # Mais verboso no log local
    service_logger.propagate = False

    # Remover handlers existentes
    for handler in service_logger.handlers[:]:
        service_logger.removeHandler(handler)

    try:
        # Criar diretório se não existir
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        # Handler com rotação para arquivo local
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=5 * 1024 * 1024,  # 5 MB (menor que robot.log)
            backupCount=3,  # 3 backups
            encoding='utf-8',
            mode='a'
        )
        file_handler.setLevel(logging.DEBUG)

        # Formato simplificado para logs locais
        formatter = logging.Formatter(
            '%(asctime)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        service_logger.addHandler(file_handler)

        # Log inicial no arquivo local
        service_logger.info("=" * 80)
        service_logger.info(f"{service_name} - Log Iniciado")
        service_logger.info(f"Arquivo: {log_file}")
        service_logger.info("=" * 80)

        return service_logger

    except Exception as e:
        # Fallback: usar apenas robot.log se falhar
        robot_logger.log_microservice(service_name, f"⚠️ Falha ao criar log local: {e}", 'warning')
        return None
    """

def activate_print_capture(service_name: str):
    """Ativa a captura de prints para o robot.log"""
    import sys

    try:
        # Verificar se já não está ativo para evitar duplicação
        if hasattr(sys.stdout, '_robot_logger_active'):
            robot_logger.log_microservice(service_name, "Print capture já está ativo")
            return

        # Criar e configurar LogCapture
        log_capture = LogCapture(service_name)

        # Substituir stdout
        sys.stdout = log_capture

        # Marcar como ativo
        sys.stdout._robot_logger_active = True

        robot_logger.log_microservice(service_name, "✅ Print capture ativado - prints serão redirecionados para robot.log")

    except Exception as e:
        robot_logger.log_microservice(service_name, f"❌ Erro ao ativar print capture: {e}", 'error')

def log_service_message(service_name: str, message: str, level: str = 'info', to_local: bool = True):
    """
    Função utilitária para log de serviços (apenas robot.log)

    Args:
        service_name: Nome do serviço
        message: Mensagem a ser logada
        level: Nível do log (info, warning, error, debug)
        to_local: [DEPRECATED] Ignorado - apenas robot.log é usado
    """
    # Sempre loga no robot.log centralizado
    robot_logger.log_microservice(service_name, message, level)

def log_api_call(endpoint: str, method: str, status_code: int, execution_time: float = None):
    """Função utilitária para log de APIs"""
    robot_logger.log_api_request(endpoint, method, status_code, execution_time)

def get_log_stats():
    """Função utilitária para obter estatísticas de logs"""
    return robot_logger.get_log_statistics()

def force_cleanup_logs(days_to_keep: int = 30):
    """Força limpeza manual de logs antigos"""
    robot_logger.cleanup_old_logs(days_to_keep)
    print(f"✅ Limpeza de logs concluída (mantidos últimos {days_to_keep} dias)")

def print_log_statistics():
    """Imprime estatísticas detalhadas dos logs"""
    stats = robot_logger.get_log_statistics()

    print("\n" + "="*60)
    print("📊 ESTATÍSTICAS DE LOGS DO SISTEMA")
    print("="*60)
    print(f"📄 Log atual: {stats.get('current_log_size', 0) / 1024 / 1024:.2f} MB")
    print(f"📦 Backups: {stats.get('backup_count', 0)} arquivos ({stats.get('total_backup_size', 0) / 1024 / 1024:.2f} MB)")
    print(f"🗜️  Comprimidos: {stats.get('compressed_count', 0)} arquivos")
    print(f"📋 Logs JSON: {stats.get('json_logs_count', 0)} arquivos")
    print(f"💾 Total: {stats.get('total_size_mb', 0):.2f} MB")
    print("="*60 + "\n")