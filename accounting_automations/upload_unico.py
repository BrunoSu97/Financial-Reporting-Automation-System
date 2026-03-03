import time
import logging
import logging.handlers
import os
import calendar
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys

class AccountingUploadUnico:
    def __init__(self, log_file=None):
        """Inicializa a automação para upload único no CONTABIL.

        Args:
            log_file: Caminho do arquivo de log (ex: 'uploadunico/logs/uploadunico.log')
        """
        from dotenv import load_dotenv
        load_dotenv()
        self.logger = self._setup_logger(log_file)
        self.usuario = os.getenv('ACCOUNTING_USUARIO')
        self.senha = os.getenv('ACCOUNTING_SENHA')
        self.url_login = "https://sistema-contabil.empresa.com.br/Contabil/Lancamentos/CadLancamentos.aspx"
        self.chrome_options = Options()
        self.driver = webdriver.Chrome(options=self.chrome_options)
        self.wait = WebDriverWait(self.driver, 10)

    def _setup_logger(self, log_file=None):
        """Configura um logger para esta classe com suporte a arquivo.

        Args:
            log_file: Caminho do arquivo de log. Se None, usa apenas console.
        """
        logger = logging.getLogger(self.__class__.__name__)
        logger.setLevel(logging.INFO)

        # Remove handlers existentes para evitar duplicação
        logger.handlers.clear()

        # Adiciona console handler (sempre)
        console_handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        # Adiciona file handler se log_file foi especificado
        if log_file:
            try:
                # Criar diretório se não existir
                log_path = Path(log_file)
                log_path.parent.mkdir(parents=True, exist_ok=True)

                # Handler com rotação automática
                file_handler = logging.handlers.RotatingFileHandler(
                    log_file,
                    maxBytes=5 * 1024 * 1024,  # 5 MB
                    backupCount=3,
                    encoding='utf-8',
                    mode='a'
                )
                file_handler.setLevel(logging.INFO)
                file_handler.setFormatter(formatter)
                logger.addHandler(file_handler)

                logger.info(f"Log configurado para arquivo: {log_file}")
            except Exception as e:
                logger.warning(f"Não foi possível configurar log em arquivo: {e}")

        # Impede propagação para o logger raiz
        logger.propagate = False

        return logger

    def limpar_campo_completamente(self, elemento):
        """Limpa completamente o conteúdo de um campo de input."""
        try:
            elemento.click()
            time.sleep(0.8)
            elemento.send_keys(Keys.CONTROL + "a")
            time.sleep(0.3)
            elemento.send_keys(Keys.DELETE)
            time.sleep(0.3)
            elemento.clear()
            time.sleep(0.3)
            
            # Força limpeza com BACKSPACE múltiplo
            valor_atual = elemento.get_attribute('value')
            if valor_atual and len(valor_atual) > 0:
                for _ in range(len(valor_atual) + 5):
                    elemento.send_keys(Keys.BACKSPACE)
                    
            self.logger.info(" Campo limpo com sucesso")
        except Exception as e:
            self.logger.warning(f"Erro ao limpar campo: {e}")
            elemento.clear()

    def preencher_campos_upload_unico(self, codigo_condominio=None, data_inicial=None, data_final=None, conta_contabil=None, historico=None):
        """
        Preenche os campos necessários para o upload único, conforme parâmetros informados.
        """
        self.logger.info("Preenchendo campos para upload único...")
        try:
            # Preencher Condomínio Inicial
            if codigo_condominio:
                valor_condominio = str(codigo_condominio)
                self.logger.info(f"[1/7] Preenchendo Condomínio Inicial: {valor_condominio}")
                campo_condominio_inicial = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="txtCondominioInicial"]')))
                self.limpar_campo_completamente(campo_condominio_inicial)
                time.sleep(1)
                campo_condominio_inicial.send_keys(valor_condominio)
                time.sleep(2)
                
            # Preencher Condomínio Final
            if codigo_condominio:
                valor_condominio = str(codigo_condominio)
                self.logger.info(f"[2/7] Preenchendo Condomínio Final: {valor_condominio}")
                campo_condominio_final = self.driver.find_element(By.XPATH, '//*[@id="txtCondominioFinal"]')
                self.limpar_campo_completamente(campo_condominio_final)
                time.sleep(1)
                campo_condominio_final.send_keys(valor_condominio)
                time.sleep(2)
                
            # Preencher Data Inicial
            if data_inicial:
                self.logger.info(f"[3/7] Preenchendo Data Inicial: {data_inicial}")
                campo_data_inicial = self.driver.find_element(By.XPATH, '//*[@id="dtDataInicial_dateInput"]')
                self.limpar_campo_completamente(campo_data_inicial)
                time.sleep(1)
                campo_data_inicial.send_keys(data_inicial)
                campo_data_inicial.send_keys(Keys.TAB)
                time.sleep(2)
                
            # Preencher Data Final
            if data_final:
                self.logger.info(f"[4/7] Preenchendo Data Final: {data_final}")
                campo_data_final = self.driver.find_element(By.XPATH, '//*[@id="dtDataFinal_dateInput"]')
                self.limpar_campo_completamente(campo_data_final)
                time.sleep(1)
                campo_data_final.send_keys(data_final)
                campo_data_final.send_keys(Keys.TAB)
                time.sleep(2)
                
            # Preencher Conta Contábil
            if conta_contabil:
                valor_conta = str(conta_contabil)
                self.logger.info(f"[5/7] Preenchendo Conta Contábil: {valor_conta}")
                campo_conta_contabil = self.driver.find_element(By.XPATH, '//*[@id="txtContaContabilFiltro"]')
                self.limpar_campo_completamente(campo_conta_contabil)
                time.sleep(1)
                campo_conta_contabil.send_keys(valor_conta)
                time.sleep(2)
                
            # Preencher Histórico
            if historico:
                self.logger.info(f"[6/7] Preenchendo Histórico: {historico}")
                campo_historico = self.driver.find_element(By.XPATH, '//*[@id="txtHistoricoFiltro"]')
                self.limpar_campo_completamente(campo_historico)
                time.sleep(1)
                campo_historico.send_keys(historico)
                time.sleep(2)
            
            # Clicar no botão Filtrar
            self.logger.info(f"[7/7] Clicando no botão Filtrar...")
            botao_filtrar = self.driver.find_element(By.XPATH, '//*[@id="imgFiltrar"]')
            time.sleep(1)
            botao_filtrar.click()
            time.sleep(4)
            self.logger.info(" Campos preenchidos e filtro aplicado com sucesso!")
            return True
        except Exception as e:
            self.logger.error(f"Erro ao preencher campos do upload único: {e}", exc_info=True)
            return False

    def fazer_login(self):
        try:
            self.logger.info("Iniciando processo de login...")
            self.driver.get(self.url_login)
            time.sleep(3)
            campo_usuario = self.wait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='goLogin_idusuario']")))
            campo_senha = self.driver.find_element(By.XPATH, "//*[@id='goLogin_idpassword']")
            botao_login = self.driver.find_element(By.XPATH, "//*[@id='goLogin_btnEntrar']")
            campo_usuario.send_keys(self.usuario)
            campo_senha.send_keys(self.senha)
            botao_login.click()
            self.logger.info("Login realizado com sucesso!")
            return True
        except Exception as e:
            self.logger.error(f"Erro durante o login: {e}", exc_info=True)
            return False

    def navegar_para_pagina_inicial(self):
        """Navega para a página inicial de lançamentos contábeis (para próximo condomínio)"""
        try:
            self.logger.info(" Navegando para página inicial de lançamentos...")
            self.driver.get(self.url_login)
            time.sleep(5)

            # Aguardar elemento chave da página carregar
            try:
                self.wait.until(EC.presence_of_element_located((By.XPATH, '//*[@id="txtCondominioInicial"]')))
                self.logger.info(" Navegação para página inicial concluída")
                return True
            except:
                self.logger.warning(" Elemento txtCondominioInicial não encontrado, aguardando mais...")
                time.sleep(3)
                # Tentar novamente
                try:
                    self.wait.until(EC.presence_of_element_located((By.XPATH, '//*[@id="txtCondominioInicial"]')))
                    self.logger.info(" Navegação para página inicial concluída (2ª tentativa)")
                    return True
                except:
                    self.logger.error(" Página não carregou corretamente após navegação")
                    return False

        except Exception as e:
            self.logger.error(f" Erro ao navegar para página inicial: {e}", exc_info=True)
            return False

    def anexar_arquivo_unico(self, url_contabil, arquivo_upload):
        try:
            self.logger.info(f" Navegando para: {url_contabil}")
            self.driver.get(url_contabil)
            time.sleep(5)
            botao_alterar = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="btnAlterar"]')))
            botao_alterar.click()
            time.sleep(2)
            campo_upload = self.wait.until(EC.presence_of_element_located((By.XPATH, '//*[@id="rduArquivosfile0"]')))
            self.logger.info(f" Enviando arquivo: {os.path.basename(arquivo_upload)}")
            campo_upload.send_keys(arquivo_upload)
            time.sleep(2)
            self.logger.info(" Preenchendo campo Sequência...")
            campo_sequencia = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="rgImagens_ctl00_ctl04_txtSequenciaGrid"]')))
            self.limpar_campo_completamente(campo_sequencia)
            time.sleep(1)
            campo_sequencia.send_keys("3")
            time.sleep(1)
            botao_gravar = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="btnGravar"]')))
            botao_gravar.click()
            time.sleep(3)
            self.logger.info(" Anexo de arquivo único concluído com sucesso!")
            return True
        except Exception as e:
            self.logger.error(f" Erro no anexo de arquivo único: {e}", exc_info=True)
            return False

    def processar_multiplos_condominios_uploadunico(self, drive_compartilhado_id=None, pasta_principal=None, subpasta=None,
                                                     codigo_condominio=None, ano=None, mes=None, extensao='.pdf',
                                                     conta_contabil=None, data_inicial=None, data_final=None, historico=None):
        """
        Processa múltiplos condomínios executando o ciclo completo para cada um.

        Ciclo completo por condomínio:
        1. Localiza arquivo no Google Drive
        2. Baixa arquivo para temp/
        3. Executa automação completa
        4. Remove arquivo temporário
        5. Próximo condomínio
        """
        import os

        try:
            self.logger.info(f"🔄 LOTE: Iniciando processamento em lote para: '{codigo_condominio}'")

            # Expandir range de condomínios
            from utils.condominios_utils import expandir_range_condominios
            codigos_condominios = expandir_range_condominios(codigo_condominio)

            if not codigos_condominios:
                return {"success": False, "message": "Nenhum condomínio encontrado para processar"}

            total_condominios = len(codigos_condominios)
            self.logger.info(f"🔄 LOTE: Total de condomínios para processar: {total_condominios}")

            resultados = {
                "success": True,
                "total_condominios": total_condominios,
                "processados": [],
                "sucessos": 0,
                "pulados": 0,
                "falhas": 0
            }

            # PROCESSAR PARÂMETRO MÊS (igual condomínio único)
            mes_arquivo = None
            ano_arquivo = None

            if mes and ano:
                self.logger.info(f"📅 Processando parâmetro mês: '{mes}' / ano: '{ano}'")

                # Processar mês para localizar arquivo (mês - 1)
                if isinstance(mes, str) and '-' in mes:
                    try:
                        mes_parts = mes.split('-')
                        if len(mes_parts) == 2:
                            mes_calc = int(mes_parts[0]) - int(mes_parts[1])
                            ano_calc = int(ano)

                            if mes_calc <= 0:
                                mes_calc = 12 + mes_calc
                                ano_calc -= 1

                            mes_arquivo = mes_calc
                            ano_arquivo = ano_calc
                            self.logger.info(f"📁 Mês ajustado para buscar arquivo: {mes_arquivo}/{ano_arquivo}")
                    except:
                        mes_arquivo = int(mes) if str(mes).isdigit() else None
                        ano_arquivo = int(ano)
                else:
                    mes_arquivo = int(mes) if str(mes).isdigit() else None
                    ano_arquivo = int(ano)

                # Calcular data_inicial e data_final para CONTABIL (mês original)
                if not data_inicial or not data_final:
                    try:
                        import calendar
                        mes_ahreas = int(mes.split('-')[0]) if '-' in str(mes) else int(mes)
                        ano_ahreas = int(ano)

                        ultimo_dia = calendar.monthrange(ano_ahreas, mes_ahreas)[1]
                        data_inicial = f"{1:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                        data_final = f"{ultimo_dia:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                        self.logger.info(f"📅 Datas calculadas: {data_inicial} a {data_final}")
                    except Exception as e:
                        self.logger.warning(f"⚠️ Erro ao calcular datas: {e}")

            # Processar cada condomínio sequencialmente
            for i, codigo in enumerate(codigos_condominios, 1):
                self.logger.info(f"\n{'='*60}")
                self.logger.info(f"🔄 LOTE: Processando condomínio {codigo} ({i}/{total_condominios})")
                self.logger.info(f"{'='*60}")

                arquivo_local = None

                try:
                    # 1. LOCALIZAR ARQUIVO NO GOOGLE DRIVE
                    self.logger.info(f"🔍 Localizando arquivo para condomínio {codigo}...")
                    resultado_drive = localizar_arquivo_google_drive(
                        pasta_principal_id=pasta_principal,
                        subpasta=subpasta,
                        codigo_condominio=str(codigo),
                        ano=str(ano_arquivo) if ano_arquivo else ano,  # Usa ano ajustado
                        mes=str(mes_arquivo) if mes_arquivo else mes,  # Usa mês ajustado
                        extensao=extensao,
                        drive_compartilhado_id=drive_compartilhado_id
                    )

                    if not resultado_drive:
                        self.logger.warning(f"⚠️ Arquivo não encontrado para condomínio {codigo} - PULANDO")
                        resultados["pulados"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "status": "pulado",
                            "motivo": "Arquivo não encontrado no Google Drive"
                        })
                        continue

                    # Extrair URL e nome
                    if isinstance(resultado_drive, dict):
                        arquivo_url = resultado_drive.get('url')
                        nome_original = resultado_drive.get('nome', f"arquivo_{codigo}{extensao}")
                    else:
                        arquivo_url = resultado_drive
                        nome_original = f"arquivo_{codigo}{extensao}"

                    # Validar se a URL foi extraída corretamente
                    if not arquivo_url:
                        self.logger.error(f"❌ URL do arquivo não encontrada no resultado do Google Drive para condomínio {codigo}")
                        resultados["falhas"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "status": "erro",
                            "erro": "URL do arquivo não encontrada"
                        })
                        continue

                    self.logger.info(f"✅ Arquivo localizado: {nome_original}")

                    # 2. BAIXAR ARQUIVO PARA TEMP/ (ANTES DO LOGIN)
                    self.logger.info(f"📥 Baixando arquivo '{nome_original}'...")
                    arquivo_local = baixar_arquivo_google_drive(arquivo_url, nome_original)

                    if not arquivo_local or not os.path.exists(arquivo_local):
                        self.logger.error(f"❌ Falha ao baixar arquivo para condomínio {codigo}")
                        resultados["falhas"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "status": "erro",
                            "erro": "Falha ao baixar arquivo"
                        })
                        continue

                    self.logger.info(f"✅ Arquivo baixado: {arquivo_local}")

                    # 3. FAZER LOGIN (somente no primeiro condomínio)
                    if i == 1:
                        self.logger.info(f"🔐 Fazendo login no CONTABIL...")
                        if not self.fazer_login():
                            self.logger.error("❌ Falha no login inicial. Abortando processamento em lote.")
                            # Remover arquivo já baixado
                            if arquivo_local and os.path.exists(arquivo_local):
                                os.remove(arquivo_local)
                            return {"success": False, "message": "Falha no login inicial"}

                    # 4. EXECUTAR AUTOMAÇÃO COMPLETA
                    self.logger.info(f"🤖 Executando automação para condomínio {codigo}...")

                    # Navegar para página inicial se não for o primeiro
                    if i > 1:
                        if not self.navegar_para_pagina_inicial():
                            self.logger.error(f"❌ Falha ao navegar para página inicial")
                            resultados["falhas"] += 1
                            continue

                    resultado_automation = self.run_automation(
                        arquivo_upload=arquivo_local,
                        codigo_condominio=str(codigo),
                        data_inicial=data_inicial,
                        data_final=data_final,
                        conta_contabil=conta_contabil,
                        historico=historico,
                        skip_login=True  # Sempre True, pois login já foi feito
                    )

                    if resultado_automation:
                        self.logger.info(f"✅ LOTE: Condomínio {codigo}: processamento completo")
                        resultados["sucessos"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "status": "sucesso",
                            "arquivo": nome_original
                        })
                    else:
                        self.logger.error(f"❌ LOTE: Condomínio {codigo}: falha na automação")
                        resultados["falhas"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "status": "erro",
                            "erro": "Falha na automação CONTABIL"
                        })

                except Exception as e:
                    self.logger.error(f"❌ LOTE: Erro ao processar condomínio {codigo}: {e}")
                    resultados["falhas"] += 1
                    resultados["processados"].append({
                        "codigo": codigo,
                        "status": "erro",
                        "erro": str(e)
                    })

                finally:
                    # 4. REMOVER ARQUIVO TEMPORÁRIO
                    if arquivo_local and os.path.exists(arquivo_local):
                        try:
                            pasta_temp_projeto = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "temp")
                            if arquivo_local.startswith(pasta_temp_projeto):
                                os.remove(arquivo_local)
                                self.logger.info(f"🗑️ Arquivo temporário removido: {os.path.basename(arquivo_local)}")
                        except Exception as e:
                            self.logger.warning(f"⚠️ Erro ao remover arquivo temporário: {e}")

                # Pequena pausa entre condomínios
                import time
                time.sleep(2)

            # Resumo final
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"🔄 LOTE: RESUMO FINAL")
            self.logger.info(f"{'='*60}")
            self.logger.info(f"✅ Sucessos: {resultados['sucessos']}")
            self.logger.info(f"⚠️ Pulados (arquivo não encontrado): {resultados['pulados']}")
            self.logger.info(f"❌ Erros: {resultados['falhas']}")
            self.logger.info(f"📊 Total processado: {total_condominios}")
            self.logger.info(f"{'='*60}")

            return resultados

        except Exception as e:
            self.logger.error(f"❌ Erro no processamento em lote: {e}", exc_info=True)
            return {"success": False, "message": str(e), "processados": []}

    def processar_todos_arquivos_pasta(self, drive_compartilhado_id=None, pasta_principal=None, subpasta=None,
                                       ano=None, mes=None, extensao='.pdf',
                                       conta_contabil=None, data_inicial=None, data_final=None, historico=None):
        """
        Processa TODOS os arquivos de uma pasta do Google Drive, sem filtrar por código de condomínio.

        Ciclo completo por arquivo:
        1. Lista TODOS os arquivos da pasta (sem filtro de condomínio)
        2. Para cada arquivo:
           - Baixa arquivo para temp/
           - Executa automação completa
           - Remove arquivo temporário
        3. Próximo arquivo
        """
        import os

        try:
            self.logger.info(f"🔄 TODOS: Iniciando processamento de TODOS os arquivos da pasta")

            # 1. Inicializar GoogleDriveUploader (igual UploadFolhaPagamento)
            import sys
            import os
            parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if parent_dir not in sys.path:
                sys.path.append(parent_dir)

            from financial_automations.google_drive_upload import GoogleDriveUploader

            # Inicializar uploader
            self.logger.info(f"☁️ Inicializando GoogleDriveUploader com Drive ID: {drive_compartilhado_id}")
            uploader = GoogleDriveUploader(drive_compartilhado_id=drive_compartilhado_id)

            if not uploader.service:
                error_msg = "Serviço Google Drive não disponível"
                self.logger.error(f"❌ {error_msg}")
                return {"success": False, "message": error_msg}

            # 2. Navegação hierárquica (igual UploadFolhaPagamento)
            target_folder_id = None

            # Processar parâmetro mês se fornecido
            mes_busca = mes
            ano_busca = ano
            if mes and isinstance(mes, str) and '-' in mes:
                try:
                    mes_parts = mes.split('-')
                    if len(mes_parts) == 2:
                        mes_calc = int(mes_parts[0]) - int(mes_parts[1])
                        ano_calc = int(ano) if ano else None

                        if mes_calc <= 0 and ano_calc:
                            mes_calc = 12 + mes_calc
                            ano_calc -= 1

                        mes_busca = f"{mes_calc:02d}"
                        ano_busca = str(ano_calc) if ano_calc else ano_busca
                        self.logger.info(f"📅 Mês especial '{mes}' convertido para busca: {mes_busca}/{ano_busca}")
                except:
                    pass

            self.logger.info(f"📁 Buscando na hierarquia: {subpasta}/{ano_busca}/{mes_busca}")

            # Buscar subpasta principal
            subpasta_id = uploader.find_folder_by_name(subpasta, drive_compartilhado_id)

            if subpasta_id:
                self.logger.info(f"✅ Subpasta '{subpasta}' encontrada!")

                # Buscar pasta do ano dentro da subpasta
                if ano_busca:
                    year_folder_id = uploader.find_folder_by_name(str(ano_busca), subpasta_id)

                    if year_folder_id:
                        self.logger.info(f"✅ Pasta do ano '{ano_busca}' encontrada dentro de '{subpasta}'!")

                        # Buscar pasta do mês dentro do ano
                        if mes_busca:
                            target_folder_id = uploader.find_folder_by_name(str(mes_busca), year_folder_id)

                            if target_folder_id:
                                self.logger.info(f"✅ Pasta do mês '{mes_busca}' encontrada! Estrutura: {subpasta}/{ano_busca}/{mes_busca}")
                            else:
                                self.logger.warning(f"⚠️ Pasta do mês '{mes_busca}' não encontrada, usando pasta do ano")
                                target_folder_id = year_folder_id
                        else:
                            # Se não tem mês, usar pasta do ano
                            target_folder_id = year_folder_id
                            self.logger.info(f"📁 Usando pasta do ano: {subpasta}/{ano_busca}")
                    else:
                        self.logger.warning(f"⚠️ Pasta do ano '{ano_busca}' não encontrada, usando apenas subpasta")
                        target_folder_id = subpasta_id
                else:
                    # Se não tem ano, usar só a subpasta
                    target_folder_id = subpasta_id
                    self.logger.info(f"📁 Usando apenas subpasta: {subpasta}")
            else:
                error_msg = f"Subpasta '{subpasta}' não encontrada no drive compartilhado"
                self.logger.error(f"❌ {error_msg}")
                return {"success": False, "message": error_msg}

            if not target_folder_id:
                error_msg = f"Nenhuma pasta alvo encontrada"
                self.logger.error(f"❌ {error_msg}")
                return {"success": False, "message": error_msg}

            self.logger.info(f"✅ Pasta alvo localizada: ID = {target_folder_id}")

            # 3. Listar arquivos com paginação (igual UploadFolhaPagamento)
            self.logger.info(f"📂 Listando TUDO na pasta (ID: {target_folder_id})")

            shared_drive_id = uploader.shared_drive_id

            # Primeiro: listar TUDO (arquivos e pastas) para debug com paginação
            query_all = f"'{target_folder_id}' in parents and trashed=false"

            params_all = {
                'q': query_all,
                'fields': 'nextPageToken, files(id, name, mimeType, size)',
                'supportsAllDrives': True,
                'includeItemsFromAllDrives': True,
                'pageSize': 1000
            }

            if shared_drive_id:
                params_all['corpora'] = 'drive'
                params_all['driveId'] = shared_drive_id

            todos_itens = []
            page_token = None
            pagina = 1

            # Busca com paginação completa
            while True:
                if page_token:
                    params_all['pageToken'] = page_token

                self.logger.info(f"📄 Processando página {pagina}...")
                results_all = uploader.service.files().list(**params_all).execute()

                itens_pagina = results_all.get('files', [])
                todos_itens.extend(itens_pagina)

                page_token = results_all.get('nextPageToken')
                if not page_token:
                    break

                pagina += 1

            self.logger.info(f"📋 TOTAL de itens na pasta: {len(todos_itens)} (processadas {pagina} páginas)")

            # Segundo: listar apenas arquivos com parâmetros robustos
            query = f"'{target_folder_id}' in parents and mimeType != 'application/vnd.google-apps.folder' and trashed=false"

            params_arquivos = {
                'q': query,
                'fields': 'nextPageToken, files(id, name, size, webViewLink)',
                'supportsAllDrives': True,
                'includeItemsFromAllDrives': True,
                'pageSize': 1000
            }

            if shared_drive_id:
                params_arquivos['corpora'] = 'drive'
                params_arquivos['driveId'] = shared_drive_id

            arquivos = []
            page_token = None
            pagina = 1

            # Busca de arquivos com paginação
            while True:
                if page_token:
                    params_arquivos['pageToken'] = page_token

                results = uploader.service.files().list(**params_arquivos).execute()

                arquivos_pagina = results.get('files', [])
                arquivos.extend(arquivos_pagina)

                page_token = results.get('nextPageToken')
                if not page_token:
                    break

                pagina += 1

            self.logger.info(f"📄 Total de arquivos encontrados: {len(arquivos)} (processadas {pagina} páginas)")

            # Filtrar apenas arquivos com a extensão correta
            arquivos_filtrados = [arq for arq in arquivos if arq['name'].endswith(extensao)]
            self.logger.info(f"📋 Arquivos {extensao}: {len(arquivos_filtrados)} de {len(arquivos)} total")

            # Se não há arquivos na pasta atual, verificar subpastas
            if len(arquivos_filtrados) == 0:
                pastas = [item for item in todos_itens if item.get('mimeType') == 'application/vnd.google-apps.folder']
                self.logger.info(f"🔍 Verificando {len(pastas)} subpastas em busca de arquivos...")

                for pasta in pastas:
                    self.logger.info(f"📁 Verificando subpasta: {pasta['name']}")

                    # Listar arquivos na subpasta com parâmetros robustos
                    query_sub = f"'{pasta['id']}' in parents and mimeType != 'application/vnd.google-apps.folder' and trashed=false"

                    params_sub = {
                        'q': query_sub,
                        'fields': 'nextPageToken, files(id, name, size, webViewLink)',
                        'supportsAllDrives': True,
                        'includeItemsFromAllDrives': True,
                        'pageSize': 1000
                    }

                    if shared_drive_id:
                        params_sub['corpora'] = 'drive'
                        params_sub['driveId'] = shared_drive_id

                    arquivos_sub = []
                    page_token_sub = None
                    pagina_sub = 1

                    # Paginação para subpasta
                    while True:
                        if page_token_sub:
                            params_sub['pageToken'] = page_token_sub

                        results_sub = uploader.service.files().list(**params_sub).execute()
                        arquivos_pagina_sub = results_sub.get('files', [])
                        arquivos_sub.extend(arquivos_pagina_sub)

                        page_token_sub = results_sub.get('nextPageToken')
                        if not page_token_sub:
                            break

                        pagina_sub += 1

                    # Filtrar por extensão
                    arquivos_sub_filtrados = [arq for arq in arquivos_sub if arq['name'].endswith(extensao)]

                    if arquivos_sub_filtrados:
                        self.logger.info(f"  ✅ {len(arquivos_sub_filtrados)} arquivos {extensao} encontrados")
                        # Adicionar estes arquivos à lista principal
                        arquivos_filtrados.extend(arquivos_sub_filtrados)
                    else:
                        self.logger.info(f"  📄 {len(arquivos_sub)} arquivos na subpasta '{pasta['name']}' (nenhum {extensao})")

            arquivos = arquivos_filtrados

            if not arquivos:
                return {"success": False, "message": "Nenhum arquivo encontrado na pasta ou subpastas"}

            # 3. Extrair códigos de condomínio dos nomes dos arquivos
            self.logger.info(f"📋 Total de arquivos encontrados: {len(arquivos)}")
            self.logger.info(f"📋 Extraindo códigos dos nomes dos arquivos...")
            import re
            condominios_encontrados = {}  # {codigo: arquivo_info}

            padroes = [
                r'^nota_(\d+)\.pdf$',      # nota_614.pdf (PADRÃO para notas)
                r'^(\d+)\.pdf$',            # 614.pdf
                r'.*_(\d+)\.pdf$',          # qualquer_614.pdf
                r'(\d+)_.*\.pdf$',          # 614_qualquer.pdf
            ]

            for arquivo in arquivos:
                nome = arquivo['name']
                for padrao in padroes:
                    match = re.search(padrao, nome, re.IGNORECASE)
                    if match:
                        codigo = match.group(1)
                        # Guardar primeiro arquivo encontrado para cada código
                        if codigo not in condominios_encontrados:
                            condominios_encontrados[codigo] = arquivo
                            self.logger.info(f"  ✅ Condomínio {codigo} → {nome}")
                        break

            if not condominios_encontrados:
                return {"success": False, "message": "Nenhum código de condomínio encontrado nos nomes dos arquivos"}

            # Ordenar códigos numericamente
            codigos_ordenados = sorted(condominios_encontrados.keys(), key=lambda x: int(x))
            total_condominios = len(codigos_ordenados)
            self.logger.info(f"🔄 TODOS: Total de condomínios únicos para processar: {total_condominios}")
            self.logger.info(f"📋 Códigos: {', '.join(codigos_ordenados[:10])}{'...' if len(codigos_ordenados) > 10 else ''}")

            resultados = {
                "success": True,
                "total_condominios": total_condominios,
                "processados": [],
                "sucessos": 0,
                "pulados": 0,
                "falhas": 0
            }

            # PROCESSAR PARÂMETRO MÊS (se fornecido)
            mes_arquivo = None
            ano_arquivo = None

            if mes and ano:
                self.logger.info(f"📅 Processando parâmetro mês: '{mes}' / ano: '{ano}'")

                # Processar mês para localizar arquivo (mês - 1)
                if isinstance(mes, str) and '-' in mes:
                    try:
                        mes_parts = mes.split('-')
                        if len(mes_parts) == 2:
                            mes_calc = int(mes_parts[0]) - int(mes_parts[1])
                            ano_calc = int(ano)

                            if mes_calc <= 0:
                                mes_calc = 12 + mes_calc
                                ano_calc -= 1

                            mes_arquivo = mes_calc
                            ano_arquivo = ano_calc
                            self.logger.info(f"📁 Mês ajustado para buscar arquivo: {mes_arquivo}/{ano_arquivo}")
                    except:
                        mes_arquivo = int(mes) if str(mes).isdigit() else None
                        ano_arquivo = int(ano)
                else:
                    mes_arquivo = int(mes) if str(mes).isdigit() else None
                    ano_arquivo = int(ano)

                # Calcular data_inicial e data_final para CONTABIL (mês original)
                if not data_inicial or not data_final:
                    try:
                        import calendar
                        mes_ahreas = int(mes.split('-')[0]) if '-' in str(mes) else int(mes)
                        ano_ahreas = int(ano)

                        ultimo_dia = calendar.monthrange(ano_ahreas, mes_ahreas)[1]
                        data_inicial = f"{1:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                        data_final = f"{ultimo_dia:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                        self.logger.info(f"📅 Datas calculadas: {data_inicial} a {data_final}")
                    except Exception as e:
                        self.logger.warning(f"⚠️ Erro ao calcular datas: {e}")

            # Processar cada condomínio sequencialmente
            for i, codigo in enumerate(codigos_ordenados, 1):
                arquivo = condominios_encontrados[codigo]
                nome_arquivo = arquivo.get('name')

                self.logger.info(f"\n{'='*60}")
                self.logger.info(f"🔄 CONDOMÍNIO {codigo} ({i}/{total_condominios})")
                self.logger.info(f"📄 Arquivo: {nome_arquivo}")
                self.logger.info(f"{'='*60}")

                arquivo_local = None

                try:
                    # Extrair URL do arquivo
                    arquivo_id = arquivo.get('id')
                    if not arquivo_id:
                        self.logger.error(f"❌ Arquivo sem ID: {arquivo}")
                        resultados["falhas"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "arquivo": nome_arquivo,
                            "status": "erro",
                            "erro": "Arquivo sem ID"
                        })
                        continue

                    # Construir URL
                    if 'webViewLink' in arquivo and arquivo['webViewLink']:
                        arquivo_url = arquivo['webViewLink']
                    else:
                        arquivo_url = f"https://drive.google.com/file/d/{arquivo_id}/view"

                    # 1. BAIXAR ARQUIVO PARA TEMP/
                    self.logger.info(f"📥 Baixando arquivo '{nome_arquivo}'...")
                    arquivo_local = baixar_arquivo_google_drive(arquivo_url, nome_arquivo)

                    if not arquivo_local or not os.path.exists(arquivo_local):
                        self.logger.error(f"❌ Falha ao baixar arquivo {nome_arquivo}")
                        resultados["falhas"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "arquivo": nome_arquivo,
                            "status": "erro",
                            "erro": "Falha ao baixar arquivo"
                        })
                        continue

                    self.logger.info(f"✅ Arquivo baixado: {arquivo_local}")

                    # 2. EXECUTAR AUTOMAÇÃO
                    # Login somente no primeiro condomínio (skip_login=False)
                    # Demais condomínios reutilizam a sessão (skip_login=True)
                    skip_login = (i > 1)
                    self.logger.info(f"🤖 Executando automação para condomínio {codigo}...")

                    resultado_automation = self.run_automation(
                        arquivo_upload=arquivo_local,
                        codigo_condominio=codigo,
                        data_inicial=data_inicial,
                        data_final=data_final,
                        conta_contabil=conta_contabil,
                        historico=historico,
                        skip_login=skip_login
                    )

                    if resultado_automation:
                        self.logger.info(f"✅ Sucesso: Condomínio {codigo}")
                        resultados["sucessos"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "arquivo": nome_arquivo,
                            "status": "sucesso"
                        })
                    else:
                        self.logger.error(f"❌ Falha na automação: Condomínio {codigo}")
                        resultados["falhas"] += 1
                        resultados["processados"].append({
                            "codigo": codigo,
                            "arquivo": nome_arquivo,
                            "status": "erro",
                            "erro": "Falha na automação CONTABIL"
                        })

                    # 4. LIMPAR ARQUIVO TEMPORÁRIO
                    if arquivo_local and os.path.exists(arquivo_local):
                        try:
                            pasta_temp_projeto = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "temp")
                            if arquivo_local.startswith(pasta_temp_projeto):
                                os.remove(arquivo_local)
                                self.logger.info(f"🗑️ Arquivo temporário removido: {os.path.basename(arquivo_local)}")
                        except Exception as e:
                            self.logger.warning(f"⚠️ Erro ao remover temporário: {e}")

                except Exception as e:
                    self.logger.error(f"❌ Erro ao processar condomínio {codigo}: {e}", exc_info=True)
                    resultados["falhas"] += 1
                    resultados["processados"].append({
                        "codigo": codigo,
                        "arquivo": nome_arquivo,
                        "status": "erro",
                        "erro": str(e)
                    })

            # Resumo final
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"🏁 PROCESSAMENTO COMPLETO - MODO TODOS")
            self.logger.info(f"✅ Sucessos: {resultados['sucessos']}")
            self.logger.info(f"⏭️ Pulados: {resultados['pulados']}")
            self.logger.info(f"❌ Erros: {resultados['falhas']}")
            self.logger.info(f"📊 Total de condomínios processados: {total_condominios}")
            self.logger.info(f"{'='*60}")

            return resultados

        except Exception as e:
            self.logger.error(f"❌ Erro no processamento de todos os arquivos: {e}", exc_info=True)
            return {"success": False, "message": str(e), "processados": []}

    def fechar(self):
        if self.driver:
            self.logger.info("Fechando navegador.")
            self.driver.quit()

    def extrair_numeros_tabela(self):
        """Extrai os números da coluna 'Número' de todas as linhas da tabela."""
        self.logger.info(" Iniciando extração dos números da tabela...")
        
        try:
            time.sleep(5)
            
            xpath_tabela = '/html/body/form/div[8]/div/div[1]/div[4]/div/div[1]/div/table'
            tabela = self.wait.until(EC.presence_of_element_located((By.XPATH, xpath_tabela)))
            self.logger.info(" Tabela encontrada!")
            
            xpath_linhas = f'{xpath_tabela}/tbody/tr'
            linhas = self.driver.find_elements(By.XPATH, xpath_linhas)
            total_linhas = len(linhas)
            self.logger.info(f" Total de linhas encontradas: {total_linhas}")
            
            if total_linhas == 0:
                self.logger.warning(" Nenhuma linha encontrada na tabela!")
                return {"erro": "Nenhuma linha encontrada", "total_linhas": 0, "numeros": []}
            
            numeros_extraidos = []
            
            for i, linha in enumerate(linhas, 1):
                try:
                    xpath_numero = f'{xpath_tabela}/tbody/tr[{i}]/td[4]'
                    elemento_numero = linha.find_element(By.XPATH, f'./td[4]')
                    numero_texto = elemento_numero.text.strip()
                    
                    self.logger.info(f" Linha {i}: Número extraído = '{numero_texto}'")
                    
                    numeros_extraidos.append({
                        "linha": i,
                        "numero": numero_texto,
                        "xpath": xpath_numero
                    })
                    
                except Exception as e:
                    self.logger.warning(f" Erro ao extrair número da linha {i}: {e}")
                    numeros_extraidos.append({
                        "linha": i,
                        "numero": None,
                        "erro": str(e),
                        "xpath": f'{xpath_tabela}/tbody/tr[{i}]/td[4]'
                    })
            
            resultado = {
                "data_extracao": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_linhas": total_linhas,
                "numeros_extraidos": len([n for n in numeros_extraidos if n.get("numero")]),
                "numeros": numeros_extraidos
            }
            
            self.logger.info(" Extração concluída com sucesso!")
            self.logger.info(f" Total extraído: {resultado['numeros_extraidos']}/{resultado['total_linhas']}")
            
            return resultado
            
        except Exception as e:
            erro_msg = f"Erro ao extrair números da tabela: {e}"
            self.logger.error(erro_msg, exc_info=True)
            return {"erro": erro_msg, "total_linhas": 0, "numeros": []}

    def construir_url_contabil_catalogo(self, lancamento_id):
        """Constrói URL específica para o sistema Empresa - Catálogo de Documentos."""
        try:
            self.logger.info(f" Construindo URL Empresa para lançamento: {lancamento_id}")
            
            url_base = "https://sistema-contabil.empresa.com.br/ControleDocumentos/Catalogo.aspx"
            lancamento_formatado = str(lancamento_id).zfill(8)
            
            params = "Funcao=L&Titulo=LancamentosContabeis&Subtitulo=GqIOeYPCAI4%3d&Condominio=&Bloco=&Unidade=&aux=1"
            url_catalogo = f"{url_base}?Lancamento={lancamento_formatado}&{params}"
            
            self.logger.info(f" URL Empresa construída: {url_catalogo}")
            return url_catalogo
            
        except Exception as e:
            self.logger.error(f" Erro ao construir URL Empresa: {e}")
            raise ValueError(f"Erro na construção da URL Empresa para lançamento {lancamento_id}: {e}")

    def gerar_urls_empresa_dos_numeros(self, resultado_extracao):
        """Gera URLs Empresa para todos os números extraídos."""
        try:
            self.logger.info(" Gerando URLs Empresa para números extraídos...")
            
            if resultado_extracao.get("erro"):
                return resultado_extracao
            
            urls_empresa = []
            numeros = resultado_extracao.get("numeros", [])
            
            for item in numeros:
                numero = item.get("numero")
                linha = item.get("linha")
                
                if numero and numero.strip():
                    try:
                        lancamento_id = int(numero.strip())
                        url_contabil = self.construir_url_contabil_catalogo(lancamento_id)
                        
                        urls_empresa.append({
                            "linha": linha,
                            "numero": numero,
                            "lancamento_id": lancamento_id,
                            "url_contabil": url_contabil,
                            "status": "sucesso"
                        })
                        
                    except (ValueError, TypeError) as e:
                        urls_empresa.append({
                            "linha": linha,
                            "numero": numero,
                            "lancamento_id": None,
                            "url_contabil": None,
                            "erro": f"ID inválido: {e}",
                            "status": "erro"
                        })
                else:
                    urls_empresa.append({
                        "linha": linha,
                        "numero": numero,
                        "lancamento_id": None,
                        "url_contabil": None,
                        "erro": "Número vazio ou inválido",
                        "status": "erro"
                    })
            
            resultado_com_urls = resultado_extracao.copy()
            resultado_com_urls["urls_empresa"] = urls_empresa
            resultado_com_urls["urls_empresa_geradas"] = len([u for u in urls_empresa if u.get("status") == "sucesso"])
            
            self.logger.info(f" URLs Empresa geradas: {resultado_com_urls['urls_empresa_geradas']}/{len(urls_empresa)}")
            return resultado_com_urls
            
        except Exception as e:
            self.logger.error(f" Erro ao gerar URLs Empresa: {e}")
            resultado_extracao["erro_urls_empresa"] = str(e)
            return resultado_extracao



    def processar_primeira_linha(self, resultado_com_urls, arquivo_upload):
        """Processa apenas a primeira linha com upload único."""
        try:
            self.logger.info(" Iniciando processamento da primeira linha (upload único)...")
            
            urls_empresa = resultado_com_urls.get("urls_empresa", [])
            
            if not urls_empresa:
                self.logger.warning(" Nenhuma URL Empresa encontrada")
                return {"erro": "Nenhuma URL Empresa disponível"}
            
            urls_sucesso = [url for url in urls_empresa if url.get("status") == "sucesso"]
            
            if not urls_sucesso:
                self.logger.warning(" Nenhuma URL Empresa válida encontrada")
                return {"erro": "Nenhuma URL Empresa válida"}
            
            # Processa apenas a primeira linha
            primeira_url = urls_sucesso[0]
            self.logger.info(f"1⃣ Processando primeira linha: {primeira_url['linha']}")
            
            sucesso_anexo = self.anexar_arquivo_unico(
                primeira_url["url_contabil"], 
                arquivo_upload
            )
            
            resultado = {
                "tipo": "primeira_linha_uploadunico",
                "linha": primeira_url["linha"],
                "numero": primeira_url["numero"],
                "url": primeira_url["url_contabil"],
                "anexo": sucesso_anexo,
                "status": "sucesso" if sucesso_anexo else "erro_anexo"
            }
            
            self.logger.info(f" Processamento primeira linha concluído: {'Sucesso' if sucesso_anexo else 'Falha'}")
            return {"processamento": [resultado]}
            
        except Exception as e:
            self.logger.error(f" Erro no processamento da primeira linha: {e}")
            return {"erro": str(e)}

    def run_automation(self, arquivo_upload, codigo_condominio=None, data_inicial=None, data_final=None, conta_contabil=None, historico=None, skip_login=False):
        """Executa o fluxo completo de automação para upload único.
        
        Args:
            arquivo_upload: Caminho do arquivo para upload (obrigatório)
            codigo_condominio: Código do condomínio para upload (opcional)
            data_inicial: Data inicial no formato DD/MM/YYYY (opcional)
            data_final: Data final no formato DD/MM/YYYY (opcional)
            conta_contabil: Conta Contábil para upload (opcional)
            historico: Texto para o campo Histórico (opcional)
            skip_login: Se True, pula o processo de login (para condomínios subsequentes)
        """
        self.logger.info(" Iniciando automação de upload único no CONTABIL...")
        
        if not arquivo_upload:
            raise ValueError("arquivo_upload é obrigatório")
            
        self.logger.info(f" Arquivo para upload: {arquivo_upload}")
        
        try:
            # Só faz login se não for para pular (primeiro condomínio ou sessão única)
            if not skip_login:
                if not self.fazer_login():
                    self.logger.error("Falha no login. Abortando automação.")
                    return False
            else:
                self.logger.info("⏭ Pulando login - continuando com sessão existente")
                # Navegar para página inicial para processar próximo condomínio
                if not self.navegar_para_pagina_inicial():
                    self.logger.error("Falha ao navegar para página inicial. Abortando automação.")
                    return False
            
            if not self.preencher_campos_upload_unico(codigo_condominio, data_inicial, data_final, conta_contabil, historico):
                self.logger.error("Falha ao preencher filtros. Abortando automação.")
                return False
            
            # Extrai números da tabela
            resultado_extracao = self.extrair_numeros_tabela()
            
            if resultado_extracao.get("erro"):
                self.logger.error("Falha ao extrair dados da tabela.")
                return False
            
            # Gera URLs Empresa
            resultado_com_urls = self.gerar_urls_empresa_dos_numeros(resultado_extracao)
            
            # Processa primeira linha (upload único)
            resultado_processamento = self.processar_primeira_linha(resultado_com_urls, arquivo_upload)
            
            self.logger.info(" Automação de upload único concluída!")
            self.logger.info(f" Dados extraídos: {resultado_extracao['numeros_extraidos']} números")
            self.logger.info(f" URLs Empresa: {resultado_com_urls.get('urls_empresa_geradas', 0)} URLs")
            
            return True
            
        except Exception as e:
            self.logger.error(f" Erro na automação de upload único: {e}", exc_info=True)
            return False

    def executar_upload_unico(self, drive_compartilhado_id=None, pasta_principal=None, subpasta=None,
                             codigo_condominio=None, ano=None, mes=None, extensao='.pdf',
                             conta_contabil=None, data_inicial=None, data_final=None, historico=None):
        """
        Método principal para execução de upload único com localização automática de arquivos.

        Args:
            drive_compartilhado_id: ID do drive compartilhado (obrigatório)
            pasta_principal: ID da pasta principal no Google Drive (opcional)
            subpasta: Nome da subpasta (obrigatório)
            codigo_condominio: Código do condomínio (opcional, suporta range: "6 -" ou lista: "6,19,23")
            ano: Ano (opcional, usado com mes para calcular datas automaticamente)
            mes: Mês (opcional, suporta formato "9-1" = setembro-1 = agosto para busca de arquivo)
            extensao: Extensão do arquivo (padrão .pdf)
            conta_contabil: Conta contábil (opcional, sem padrão)
            data_inicial: Data inicial DD/MM/YYYY (opcional, calculada automaticamente se mes+ano fornecidos)
            data_final: Data final DD/MM/YYYY (opcional, calculada automaticamente se mes+ano fornecidos)
            historico: Histórico para upload (opcional)

        Returns:
            dict: Resultado da execução
        """
        import tempfile
        import os

        try:
            self.logger.info(f"🚀 Iniciando executar_upload_unico")
            self.logger.info(f"📁 Drive: {drive_compartilhado_id}, Subpasta: {subpasta}")

            # DETECTAR SE É PROCESSAMENTO EM LOTE
            if codigo_condominio and (" -" in str(codigo_condominio) or "," in str(codigo_condominio)):
                self.logger.info(f"🔄 Detectado processamento em lote: '{codigo_condominio}'")
                return self.processar_multiplos_condominios_uploadunico(
                    drive_compartilhado_id=drive_compartilhado_id,
                    pasta_principal=pasta_principal,
                    subpasta=subpasta,
                    codigo_condominio=codigo_condominio,
                    ano=ano,
                    mes=mes,
                    extensao=extensao,
                    conta_contabil=conta_contabil,
                    data_inicial=data_inicial,
                    data_final=data_final,
                    historico=historico
                )

            # DETECTAR SE É PROCESSAMENTO DE TODOS OS ARQUIVOS
            if codigo_condominio and codigo_condominio.lower().strip() == "todos":
                self.logger.info(f"🔄 Detectado modo TODOS: processando todos os arquivos da pasta")
                return self.processar_todos_arquivos_pasta(
                    drive_compartilhado_id=drive_compartilhado_id,
                    pasta_principal=pasta_principal,
                    subpasta=subpasta,
                    ano=ano,
                    mes=mes,
                    extensao=extensao,
                    conta_contabil=conta_contabil,
                    data_inicial=data_inicial,
                    data_final=data_final,
                    historico=historico
                )

            # Validações obrigatórias
            if not drive_compartilhado_id:
                error_msg = "drive_compartilhado_id é obrigatório"
                self.logger.error(f"❌ {error_msg}")
                return {'success': False, 'error': error_msg}

            if not subpasta:
                error_msg = "subpasta é obrigatório"
                self.logger.error(f"❌ {error_msg}")
                return {'success': False, 'error': error_msg}

            # PROCESSAR PARÂMETRO MÊS (igual upload_autonomo)
            # Se mes e ano fornecidos, calcular datas automaticamente
            mes_arquivo = None
            ano_arquivo = None

            if mes and ano:
                self.logger.info(f"📅 Processando parâmetro mês: '{mes}' / ano: '{ano}'")

                # Processar mês para localizar arquivo (mês - 1)
                if isinstance(mes, str) and '-' in mes:
                    try:
                        mes_parts = mes.split('-')
                        if len(mes_parts) == 2:
                            mes_calc = int(mes_parts[0]) - int(mes_parts[1])
                            ano_calc = int(ano)

                            if mes_calc <= 0:
                                mes_calc = 12 + mes_calc
                                ano_calc -= 1

                            mes_arquivo = mes_calc
                            ano_arquivo = ano_calc
                            self.logger.info(f"📁 Mês ajustado para buscar arquivo: {mes_arquivo}/{ano_arquivo}")
                    except:
                        mes_arquivo = int(mes) if str(mes).isdigit() else None
                        ano_arquivo = int(ano)
                else:
                    mes_arquivo = int(mes) if str(mes).isdigit() else None
                    ano_arquivo = int(ano)

                # Calcular data_inicial e data_final para CONTABIL (mês original)
                if not data_inicial or not data_final:
                    try:
                        import calendar
                        mes_ahreas = int(mes.split('-')[0]) if '-' in str(mes) else int(mes)
                        ano_ahreas = int(ano)

                        ultimo_dia = calendar.monthrange(ano_ahreas, mes_ahreas)[1]
                        data_inicial = f"{1:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                        data_final = f"{ultimo_dia:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                        self.logger.info(f"📅 Datas calculadas: {data_inicial} a {data_final}")
                    except Exception as e:
                        self.logger.warning(f"⚠️ Erro ao calcular datas: {e}")

            # Localizar arquivo no Google Drive
            self.logger.info("🔍 Localizando arquivo no Google Drive...")
            self.logger.info(f"📁 Drive ID: {drive_compartilhado_id}")
            self.logger.info(f"📂 Subpasta: {subpasta}")
            self.logger.info(f"📅 Busca arquivo - Ano: {ano_arquivo or ano}, Mês: {mes_arquivo or mes}")
            self.logger.info(f"🏢 Condomínio: {codigo_condominio}")

            resultado_drive = localizar_arquivo_google_drive(
                pasta_principal_id=pasta_principal,
                subpasta=subpasta,
                codigo_condominio=codigo_condominio,
                ano=str(ano_arquivo) if ano_arquivo else ano,  # Usa ano ajustado
                mes=str(mes_arquivo) if mes_arquivo else mes,  # Usa mês ajustado
                extensao=extensao,
                drive_compartilhado_id=drive_compartilhado_id
            )

            if not resultado_drive:
                error_msg = f"Arquivo não encontrado no Google Drive para condomínio {codigo_condominio}"
                self.logger.error(f"❌ {error_msg}")
                return {'success': False, 'error': error_msg}

            # Extrair URL e nome do arquivo do resultado
            if isinstance(resultado_drive, dict):
                arquivo_url = resultado_drive.get('url')
                nome_original = resultado_drive.get('nome', f"arquivo_{codigo_condominio}{extensao}")
            else:
                # Fallback para compatibilidade com versão antiga (retorna só URL)
                arquivo_url = resultado_drive
                nome_original = f"arquivo_{codigo_condominio}{extensao}"

            # Validar se a URL foi extraída corretamente
            if not arquivo_url:
                error_msg = f"URL do arquivo não encontrada no resultado do Google Drive"
                self.logger.error(f"❌ {error_msg}")
                self.logger.error(f"❌ Resultado recebido: {resultado_drive}")
                return {'success': False, 'error': error_msg}

            self.logger.info(f"✅ Arquivo localizado no Google Drive: {nome_original}")
            self.logger.info(f"🔗 URL: {arquivo_url}")

            # IMPORTANTE: Baixar o arquivo do Google Drive para temp local
            self.logger.info(f"📥 Baixando arquivo '{nome_original}' do Google Drive...")
            arquivo_local = baixar_arquivo_google_drive(arquivo_url, nome_original)

            if not arquivo_local or not os.path.exists(arquivo_local):
                error_msg = f"Falha ao baixar arquivo do Google Drive"
                self.logger.error(f"❌ {error_msg}")
                return {'success': False, 'error': error_msg}

            self.logger.info(f"✅ Arquivo baixado com sucesso: {arquivo_local}")

            # Executar automação com o arquivo LOCAL baixado
            resultado_automation = self.run_automation(
                arquivo_upload=arquivo_local,  # ← Caminho local agora
                codigo_condominio=codigo_condominio,
                data_inicial=data_inicial,
                data_final=data_final,
                conta_contabil=conta_contabil,
                historico=historico
            )

            # Estruturar resultado
            resultado = {
                'success': bool(resultado_automation),
                'codigo_condominio': codigo_condominio,
                'arquivo_utilizado': arquivo_local,  # ← Caminho local
                'arquivo_original': nome_original,  # ← Nome original
                'automation_result': resultado_automation
            }

            if resultado_automation:
                self.logger.info("✅ Upload único executado com sucesso!")
                resultado['message'] = 'Upload único executado com sucesso'
            else:
                self.logger.error("❌ Falha na execução da automação")
                resultado['error'] = 'Falha na automação CONTABIL'

            # Limpeza de arquivo temporário
            # Arquivos baixados do Google Drive ficam em temp/ (não tempfile.gettempdir())
            if arquivo_local and os.path.exists(arquivo_local):
                try:
                    # Verificar se está na pasta temp do projeto
                    pasta_temp_projeto = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "temp")
                    if arquivo_local.startswith(pasta_temp_projeto):
                        os.remove(arquivo_local)
                        self.logger.info(f"🗑️ Arquivo temporário removido: {os.path.basename(arquivo_local)}")
                    else:
                        self.logger.info(f"📁 Arquivo mantido (não temporário): {os.path.basename(arquivo_local)}")
                except Exception as e:
                    self.logger.warning(f"⚠️ Erro ao remover arquivo temporário: {e}")

            return resultado

        except Exception as e:
            error_msg = f"Erro na execução do upload único: {str(e)}"
            self.logger.error(f"❌ {error_msg}", exc_info=True)
            return {
                'success': False,
                'error': error_msg,
                'codigo_condominio': codigo_condominio
            }


def baixar_arquivo_google_drive(url_arquivo, nome_arquivo_local):
    """
    Baixa arquivo do Google Drive usando a URL fornecida.
    
    Args:
        url_arquivo: URL do arquivo no Google Drive
        nome_arquivo_local: Nome para salvar o arquivo localmente
        
    Returns:
        Caminho do arquivo baixado ou None se falhar
    """
    try:
        from googleapiclient.discovery import build
        from google.oauth2 import service_account
        import os
        import io

        print(f"[DOWNLOAD] 📥 Baixando arquivo do Google Drive...")
        print(f"[DOWNLOAD] 🔗 URL: {url_arquivo}")

        # Validar se url_arquivo não é None
        if url_arquivo is None:
            print(f"[DOWNLOAD] ❌ URL do arquivo é None (vazio)")
            return None

        # Extrair file_id da URL
        if "/file/d/" in url_arquivo:
            file_id = url_arquivo.split("/file/d/")[1].split("/")[0]
        elif "id=" in url_arquivo:
            file_id = url_arquivo.split("id=")[1].split("&")[0]
        else:
            print(f"[DOWNLOAD] ❌ Formato de URL não suportado: {url_arquivo}")
            return None
        
        print(f"[DOWNLOAD] 🆔 File ID extraído: {file_id}")
        
        # Inicializar Google Drive API
        pasta_projeto = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        service_account_path = os.path.join(pasta_projeto, "service_account.json")
        
        if not os.path.exists(service_account_path):
            print(f"[DOWNLOAD] ❌ Service account não encontrado: {service_account_path}")
            return None
            
        credentials = service_account.Credentials.from_service_account_file(
            service_account_path,
            scopes=['https://www.googleapis.com/auth/drive']
        )
        service = build('drive', 'v3', credentials=credentials)
        
        # Criar pasta temporária se não existir
        pasta_temp = os.path.join(pasta_projeto, "temp")
        if not os.path.exists(pasta_temp):
            os.makedirs(pasta_temp)
            print(f"[DOWNLOAD] 📁 Pasta temp criada: {pasta_temp}")
        
        # Caminho completo do arquivo local
        caminho_arquivo_local = os.path.join(pasta_temp, nome_arquivo_local)
        
        # Baixar arquivo
        print(f"[DOWNLOAD] ⬇️ Baixando arquivo...")
        request = service.files().get_media(fileId=file_id, supportsAllDrives=True)
        
        with io.BytesIO() as fh:
            from googleapiclient.http import MediaIoBaseDownload
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while done is False:
                status, done = downloader.next_chunk()
                if status:
                    print(f"[DOWNLOAD] 📊 Progresso: {int(status.progress() * 100)}%")
            
            # Salvar arquivo localmente
            with open(caminho_arquivo_local, 'wb') as arquivo_local:
                arquivo_local.write(fh.getvalue())
        
        # Verificar se o arquivo foi baixado
        if os.path.exists(caminho_arquivo_local):
            tamanho = os.path.getsize(caminho_arquivo_local)
            print(f"[DOWNLOAD] ✅ Arquivo baixado com sucesso!")
            print(f"[DOWNLOAD] 📁 Caminho: {caminho_arquivo_local}")
            print(f"[DOWNLOAD] 📏 Tamanho: {tamanho} bytes")
            return caminho_arquivo_local
        else:
            print(f"[DOWNLOAD] ❌ Falha ao salvar arquivo localmente")
            return None
            
    except Exception as e:
        print(f"[DOWNLOAD] ❌ Erro ao baixar arquivo: {e}")
        import traceback
        traceback.print_exc()
        return None


def buscar_arquivo_local_paginacao(pasta_id, filtros=[], drive_compartilhado_id=None):
    """Função auxiliar para buscar TODOS os arquivos com paginação completa"""
    try:
        from googleapiclient.discovery import build
        from google.oauth2 import service_account
        import os
        
        print(f"[DRIVE]  Inicializando Google Drive API...")
        
        # Inicializar Google Drive API
        pasta_projeto = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        service_account_path = os.path.join(pasta_projeto, "service_account.json")
        credentials = service_account.Credentials.from_service_account_file(
            service_account_path,
            scopes=['https://www.googleapis.com/auth/drive']
        )
        service = build('drive', 'v3', credentials=credentials)
        
        # PRIMEIRA BUSCA: SEM FILTROS - pega TODOS os arquivos
        print(f"[DRIVE]  Buscando TODOS os arquivos (sem filtros)...")
        query_sem_filtros = f"'{pasta_id}' in parents and trashed=false"
        
        params_sem_filtros = {
            'q': query_sem_filtros,
            'fields': 'nextPageToken, files(id, name, webViewLink, mimeType, size)',
            'supportsAllDrives': True,
            'includeItemsFromAllDrives': True,
            'pageSize': 1000  # Máximo permitido
        }
        
        if drive_compartilhado_id:
            params_sem_filtros['corpora'] = 'drive'
            params_sem_filtros['driveId'] = drive_compartilhado_id
        
        todos_arquivos = []
        page_token = None
        pagina = 1
        
        # Loop para pegar todas as páginas
        while True:
            if page_token:
                params_sem_filtros['pageToken'] = page_token
            
            print(f"[DRIVE]  Processando página {pagina}...")
            response = service.files().list(**params_sem_filtros).execute()
            
            arquivos_pagina = response.get('files', [])
            todos_arquivos.extend(arquivos_pagina)
            
            print(f"[DRIVE]  Página {pagina}: {len(arquivos_pagina)} arquivos")
            
            page_token = response.get('nextPageToken')
            if not page_token:
                break
            
            pagina += 1
        
        print(f"[DRIVE]  Total de arquivos encontrados (sem filtros): {len(todos_arquivos)}")
        
        # SEGUNDA BUSCA: COM FILTROS (se houver)
        if filtros:
            print(f"[DRIVE]  Aplicando filtros localmente...")
            arquivos_filtrados = []
            
            for arquivo in todos_arquivos:
                nome_arquivo = arquivo.get('name', '').lower()
                passa_filtros = True
                
                for filtro in filtros:
                    # Processa filtros do tipo "name contains '.pdf'"
                    if "name contains" in filtro:
                        extensao_busca = filtro.split("'")[1].lower()
                        if extensao_busca not in nome_arquivo:
                            passa_filtros = False
                            break
                
                if passa_filtros:
                    arquivos_filtrados.append(arquivo)
            
            print(f"[DRIVE]  Após aplicar filtros: {len(arquivos_filtrados)} arquivos")
            return arquivos_filtrados
        else:
            return todos_arquivos
        
    except Exception as e:
        print(f"[DRIVE]  Erro ao buscar arquivos: {e}")
        import traceback
        traceback.print_exc()
        return []


def localizar_arquivos_multiplos_condominios(pasta_principal_id: Optional[str], subpasta: str, codigo_condominio: str, ano: Optional[str] = None, mes: Optional[str] = None, extensao: str = '.pdf', drive_compartilhado_id: Optional[str] = None, tipo_arquivo: Optional[str] = None) -> Dict:
    """
    Localiza arquivos para múltiplos condomínios usando formato de range.

    Args:
        pasta_principal_id: ID da pasta principal
        subpasta: Nome da subpasta
        codigo_condominio: Formato do range (ex: "160 -", "150,160,170")
        ano: Ano desejado
        mes: Mês desejado
        extensao: Extensão do arquivo
        drive_compartilhado_id: ID do drive compartilhado
        tipo_arquivo: tipo do arquivo a buscar ('bancario' para relbanc_, 'analitico' para analitico_, None para qualquer)

    Returns:
        Dict com resultados de todos os condomínios processados
    """
    print(f"[LOTE]  Iniciando processamento em lote para: '{codigo_condominio}'")
    
    # Expandir range de condomínios
    from utils.condominios_utils import expandir_range_condominios
    codigos_condominios = expandir_range_condominios(codigo_condominio)
    
    if not codigos_condominios:
        return {"success": False, "message": "Nenhum condomínio encontrado para processar"}
    
    total_condominios = len(codigos_condominios)
    print(f"[LOTE]  Total de condomínios para processar: {total_condominios}")
    
    resultados = {
        "success": True,
        "total_condominios": total_condominios,
        "processados": [],
        "sucessos": 0,
        "falhas": 0,
        "arquivos_encontrados": []
    }
    
    # Processar cada condomínio
    for i, codigo in enumerate(codigos_condominios, 1):
        print(f"\n[LOTE]  Processando condomínio {codigo} ({i}/{total_condominios})")
        
        try:
            # Chamar função individual para cada condomínio
            arquivo_encontrado = localizar_arquivo_google_drive_individual(
                pasta_principal_id=pasta_principal_id,
                subpasta=subpasta,
                codigo_condominio=str(codigo),
                ano=ano,
                mes=mes,
                extensao=extensao,
                drive_compartilhado_id=drive_compartilhado_id,
                tipo_arquivo=tipo_arquivo
            )
            
            resultado_condominio = {
                "codigo": codigo,
                "status": "sucesso" if arquivo_encontrado else "nao_encontrado",
                "arquivo": arquivo_encontrado
            }
            
            if arquivo_encontrado:
                resultados["sucessos"] += 1
                resultados["arquivos_encontrados"].append({
                    "codigo": codigo,
                    "arquivo": arquivo_encontrado
                })
                print(f"[LOTE]  Condomínio {codigo}: arquivo encontrado")
            else:
                resultados["falhas"] += 1
                print(f"[LOTE]  Condomínio {codigo}: arquivo não encontrado")
                
        except Exception as e:
            print(f"[LOTE]  Erro ao processar condomínio {codigo}: {e}")
            resultado_condominio = {
                "codigo": codigo,
                "status": "erro",
                "erro": str(e),
                "arquivo": None
            }
            resultados["falhas"] += 1
        
        resultados["processados"].append(resultado_condominio)
    
    # Resumo final
    print(f"\n[LOTE]  RESUMO FINAL:")
    print(f"[LOTE]  Sucessos: {resultados['sucessos']}")
    print(f"[LOTE]  Falhas: {resultados['falhas']}")
    print(f"[LOTE]  Total processado: {total_condominios}")
    
    return resultados


def localizar_arquivo_google_drive_individual(pasta_principal_id: Optional[str], subpasta: str, codigo_condominio: str, ano: Optional[str] = None, mes: Optional[str] = None, extensao: str = '.pdf', drive_compartilhado_id: Optional[str] = None, tipo_arquivo: Optional[str] = None) -> Optional[str]:
    """
    Função interna para localizar arquivo de um único condomínio.
    (Esta é a função original renomeada)

    Args:
        tipo_arquivo: tipo do arquivo a buscar ('bancario' para relbanc_, 'analitico' para analitico_, None para qualquer)
    """
    try:
        from googleapiclient.discovery import build
        from google.oauth2 import service_account
        import os
        
        # Inicializar Google Drive API
        pasta_projeto = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        service_account_path = os.path.join(pasta_projeto, "service_account.json")
        
        if not os.path.exists(service_account_path):
            print(f"[DRIVE]  Service account não encontrado: {service_account_path}")
            return None
            
        credentials = service_account.Credentials.from_service_account_file(
            service_account_path,
            scopes=['https://www.googleapis.com/auth/drive']
        )
        service = build('drive', 'v3', credentials=credentials)
        
        print(f"[DRIVE]  Localizando arquivo no Google Drive...")
        print(f"[DRIVE]  Drive compartilhado ID: {drive_compartilhado_id}")
        print(f"[DRIVE]  Pasta principal ID: {pasta_principal_id or 'Será localizada automaticamente'}")
        print(f"[DRIVE]  Subpasta: {subpasta}")
        
        # Validar parâmetros obrigatórios
        if not drive_compartilhado_id:
            print(f"[DRIVE]  drive_compartilhado_id é obrigatório")
            return None
            
        # Validar se o drive compartilhado existe e está acessível
        try:
            print(f"[DRIVE]  Validando acesso ao drive compartilhado...")
            drive_info = service.drives().get(driveId=drive_compartilhado_id).execute()
            print(f"[DRIVE]  Drive compartilhado encontrado: {drive_info.get('name', 'N/A')}")
        except Exception as e:
            print(f"[DRIVE]  Erro ao acessar drive compartilhado '{drive_compartilhado_id}':")
            print(f"[DRIVE]    {str(e)}")
            print(f"[DRIVE]  Verifique:")
            print(f"[DRIVE]    - Se o ID do drive está correto")
            print(f"[DRIVE]    - Se o service account tem permissão no drive")
            return None
        
        # Função auxiliar para buscar pasta
        def buscar_pasta(nome_pasta, pasta_pai_id):
            try:
                query = f"name='{nome_pasta}' and '{pasta_pai_id}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false"
                
                params = {
                    'q': query,
                    'fields': 'files(id, name)',
                    'supportsAllDrives': True,
                    'includeItemsFromAllDrives': True
                }
                
                if drive_compartilhado_id:
                    params['corpora'] = 'drive'
                    params['driveId'] = drive_compartilhado_id
                    
                response = service.files().list(**params).execute()
                pastas = response.get('files', [])
                
                if pastas:
                    return pastas[0]['id']
                else:
                    return None
                
            except Exception as e:
                print(f"[DRIVE]  Erro ao buscar pasta '{nome_pasta}' em '{pasta_pai_id}': {e}")
                return None
        
        # 1. Localizar pasta principal (se não fornecida)
        if not pasta_principal_id:
            print(f"[DRIVE]  Localizando pasta principal automaticamente...")
            # Buscar subpasta diretamente no drive compartilhado
            pasta_principal_id = drive_compartilhado_id
            
        # 2. Localizar subpasta
        print(f"[DRIVE]  Localizando subpasta '{subpasta}'...")
        subpasta_id = buscar_pasta(subpasta, pasta_principal_id)
        
        if not subpasta_id:
            print(f"[DRIVE]  Subpasta '{subpasta}' não encontrada na pasta principal")
            return None
            
        print(f"[DRIVE]  Subpasta encontrada: {subpasta} (ID: {subpasta_id})")
        
        # 3. Localizar pasta do ano
        pasta_atual_id = subpasta_id
        if ano:
            print(f"[DRIVE]  Localizando pasta do ano '{ano}'...")
            ano_id = buscar_pasta(str(ano), pasta_atual_id)
            if ano_id:
                pasta_atual_id = ano_id
                print(f"[DRIVE]  Pasta do ano encontrada: {ano} (ID: {ano_id})")
            else:
                print(f"[DRIVE]  Pasta do ano '{ano}' não encontrada, buscando na subpasta")
        
        # 4. Localizar pasta do mês
        mes_id = None
        if mes:
            print(f"[DRIVE]  Localizando pasta do mês '{mes}'...")
            
            # Tentar diferentes formatos de mês
            mes_opcoes = [
                str(mes).zfill(2),  # "08"
                str(mes),           # "8" 
                f"0{mes}" if len(str(mes)) == 1 else str(mes)  # "08" se for "8"
            ]
            
            for m in mes_opcoes:
                mes_id = buscar_pasta(m, pasta_atual_id)
                if mes_id:
                    pasta_atual_id = mes_id
                    print(f"[DRIVE]  Pasta do mês encontrada: {m} (ID: {mes_id})")
                    
                    break
            
            if not mes_id:
                print(f"[DRIVE]  Pasta do mês '{mes}' não encontrada, buscando na pasta do ano")
        
        # 5. ABORDAGEM SIMPLIFICADA: Buscar TODOS os arquivos da pasta primeiro
        filtros = []
        if extensao:
            filtros.append(f"name contains '{extensao}'")
            
        print(f"[DRIVE]  Buscando todos os arquivos da pasta...")
        todos_arquivos = buscar_arquivo_local_paginacao(pasta_atual_id, filtros, drive_compartilhado_id)
        
        print(f"[DRIVE]  Total de arquivos encontrados: {len(todos_arquivos)}")

        # 6. Análise local inteligente para encontrar o arquivo correto
        arquivo_selecionado = None

        # Tratamento especial: se codigo_condominio é "todos", retornar TODOS os arquivos
        # Mas não podemos retornar uma lista aqui - esta função retorna apenas 1 arquivo
        # O processamento de múltiplos arquivos deve ser feito no nível superior
        if codigo_condominio and codigo_condominio.lower().strip() == "todos":
            print(f"[DRIVE]  ⚠️ AVISO: codigo_condominio='todos' detectado")
            print(f"[DRIVE]  Esta função retorna apenas 1 arquivo. Para processar todos os arquivos,")
            print(f"[DRIVE]  use o método executar_upload_unico que detectará 'todos' e processará em lote.")
            # Retorna None para indicar que não é possível processar "todos" aqui
            return None

        if codigo_condominio and todos_arquivos:
            import re
            codigo_original = codigo_condominio.strip()
            codigo_limpo = codigo_condominio.lstrip('0')
            
            print(f"[DRIVE]  Analisando arquivos para condomínio '{codigo_original}' (código limpo: '{codigo_limpo}')...")
            
            # ETAPA 1: Busca por padrões preferenciais (mais específicos primeiro)
            # Gerar variações do código com zeros à esquerda
            codigo_com_2zeros = codigo_limpo.zfill(3)  # "9" -> "009"
            codigo_com_1zero = codigo_limpo.zfill(2)   # "9" -> "09"

            padroes_preferencia = [
                rf'^{codigo_original}_rb',    # Prioridade 1: "006_rb.pdf" (código original)
                rf'^{codigo_limpo}_rb',       # Prioridade 2: "6_rb.pdf" (código limpo)
                rf'[_\-\.]{codigo_original}_rb', # Prioridade 3: "_006_rb.pdf" (código original com separador)
                rf'[_\-\.]{codigo_limpo}_rb', # Prioridade 4: "_6_rb.pdf" (código limpo com separador)
                rf'^{codigo_original}_analitico',# Prioridade 5: "006_analitico.pdf" (código original)
                rf'^{codigo_limpo}_analitico',# Prioridade 6: "6_analitico.pdf" (código limpo)
                rf'^{codigo_original}\.',     # Prioridade 7: "006.pdf" (código original + ponto)
                rf'^{codigo_limpo}\.',        # Prioridade 8: "6.pdf" (código limpo + ponto)
                rf'^0{codigo_limpo}_rb',      # Prioridade 9: "06_rb.pdf" (uma variação)
                rf'^00{codigo_limpo}_rb',     # Prioridade 10: "006_rb.pdf" (duas variações)
                rf'^0{codigo_limpo}\.',       # Prioridade 11: "09.pdf" (código com um zero)
                rf'^00{codigo_limpo}\.',      # Prioridade 12: "009.pdf" (código com dois zeros)
                # Padrões para formato "nota_XXX.pdf" ou "prefixo_XXX.pdf"
                rf'_{codigo_com_2zeros}$',    # Prioridade 13: "nota_009" (código com 3 dígitos no final)
                rf'_{codigo_com_1zero}$',     # Prioridade 14: "nota_09" (código com 2 dígitos no final)
                rf'_{codigo_limpo}$',         # Prioridade 15: "nota_9" (código limpo no final)
                rf'_{codigo_original}$',      # Prioridade 16: código original no final
            ]

            # Para códigos de 1 dígito (1-9), adicionar padrões específicos
            if len(codigo_limpo) == 1 and codigo_limpo.isdigit():
                padroes_preferencia.extend([
                    rf'^0{codigo_limpo}[^0-9]',   # Prioridade extra: "09_" ou "09." (evita "091")
                    rf'^00{codigo_limpo}[^0-9]',  # Prioridade extra: "009_" ou "009." (evita "0091")
                ])
            
            # Busca por ordem de prioridade usando regex
            for prioridade, padrao_regex in enumerate(padroes_preferencia, 1):
                padrao = re.compile(padrao_regex, re.IGNORECASE)
                for i, arquivo in enumerate(todos_arquivos):
                    nome_arquivo = arquivo['name']
                    nome_arquivo_lower = nome_arquivo.lower()
                    nome_sem_ext = os.path.splitext(nome_arquivo)[0]  # Remove extensão para padrões com $

                    # Usar search para padrões no meio/final, match para padrões no início
                    if padrao_regex.startswith('^'):
                        match_result = padrao.match(nome_arquivo)
                    else:
                        match_result = padrao.search(nome_sem_ext)

                    if match_result:
                        # Aplicar filtro por tipo de arquivo, se especificado
                        if tipo_arquivo:
                            if tipo_arquivo.lower() == 'bancario' and 'relbanc' not in nome_arquivo_lower:
                                continue  # Pula arquivo que não é bancário
                            elif tipo_arquivo.lower() == 'analitico' and 'analitico' not in nome_arquivo_lower:
                                continue  # Pula arquivo que não é analítico

                        tipo_msg = f" (tipo: {tipo_arquivo})" if tipo_arquivo else ""
                        print(f"[DRIVE]  Arquivo encontrado (prioridade {prioridade}){tipo_msg}: {arquivo['name']}")
                        arquivo_selecionado = arquivo

                        break
                if arquivo_selecionado:
                    break
            
            # ETAPA 2: Se não encontrou, busca por regex mais flexível
            if not arquivo_selecionado:
                print(f"[DRIVE]  Busca por padrões flexíveis...")
                
                # Regex mais flexível mas ainda segura
                padroes_flex = [
                    rf'^{codigo_original}[_\-.]',      # Início + separador (código original)
                    rf'^{codigo_limpo}[_\-.]',         # Início + separador (código limpo)
                    rf'[_\-.]{codigo_original}[_\-.]', # Meio com separadores (código original)
                    rf'[_\-.]{codigo_limpo}[_\-.]',    # Meio com separadores (código limpo)
                    rf'[_\-.]{codigo_original}$',      # Final com separador (código original)
                    rf'[_\-.]{codigo_limpo}$',         # Final com separador (código limpo)
                    rf'^{codigo_original}$',           # Código sozinho (código original)
                    rf'^{codigo_limpo}$',              # Código sozinho (código limpo)
                ]
                
                padrao_flex = re.compile('|'.join(padroes_flex), re.IGNORECASE)
                
                candidatos = []
                for i, arquivo in enumerate(todos_arquivos):
                    nome_sem_ext = os.path.splitext(arquivo['name'])[0]
                    nome_arquivo = arquivo['name'].lower()

                    # Verificar se o arquivo corresponde ao padrão
                    if padrao_flex.search(nome_sem_ext):
                        # Aplicar filtro por tipo de arquivo, se especificado
                        if tipo_arquivo:
                            if tipo_arquivo.lower() == 'bancario' and 'relbanc' in nome_arquivo:
                                candidatos.append((i, arquivo))
                            elif tipo_arquivo.lower() == 'analitico' and 'analitico' in nome_arquivo:
                                candidatos.append((i, arquivo))
                            # Se tipo_arquivo especificado mas arquivo não corresponde, ignora
                        else:
                            # Sem filtro de tipo - aceita qualquer arquivo
                            candidatos.append((i, arquivo))

                if candidatos:
                    idx_selecionado, arquivo_selecionado = candidatos[0]  # Pega o primeiro candidato
                    tipo_msg = f" (tipo: {tipo_arquivo})" if tipo_arquivo else ""
                    print(f"[DRIVE]  Arquivo encontrado (regex flexível){tipo_msg}: {arquivo_selecionado['name']}")

                    if len(candidatos) > 1:
                        outros = [c[1]['name'] for c in candidatos[1:]]
                        print(f"[DRIVE]  Outros candidatos ignorados: {outros[:3]}")
            
            # ETAPA 3: Lista arquivos que contêm o código (para debug)
            arquivos_com_codigo = []
            for arq in todos_arquivos:
                nome_lower = arq['name'].lower()
                if codigo_original.lower() in nome_lower or codigo_limpo.lower() in nome_lower:
                    arquivos_com_codigo.append(arq['name'])
            
            if arquivos_com_codigo:
                print(f"[DRIVE]  Arquivos que contêm '{codigo_original}' ou '{codigo_limpo}': {arquivos_com_codigo}")
            
        # Resultado final
        if arquivo_selecionado:
            arquivos = [arquivo_selecionado]
        else:
            arquivos = []
            if codigo_condominio:
                print(f"[DRIVE]  Nenhum arquivo encontrado para condomínio '{codigo_condominio}'")
                if len(todos_arquivos) > 0:
                    print(f"[DRIVE]  Exemplos de arquivos na pasta: {[arq['name'] for arq in todos_arquivos[:5]]}")
            else:
                print(f"[DRIVE]  Nenhum arquivo encontrado na pasta")
        
        # Resultado da seleção de arquivo
        if arquivo_selecionado:
            print(f"[DRIVE]  Resultado: Arquivo '{arquivo_selecionado['name']}' selecionado com sucesso!")
        else:
            print(f"[DRIVE]  Resultado: Nenhum arquivo adequado encontrado para o condomínio '{codigo_condominio}'")
        
        if arquivos:
            arquivo = arquivos[0]  # Pega o primeiro arquivo encontrado

            # Extrair nome do arquivo
            nome_arquivo = arquivo.get('name', 'arquivo_sem_nome.pdf')
            print(f"[DRIVE]  Nome do arquivo: {nome_arquivo}")

            # Extrair ID do arquivo (obrigatório)
            arquivo_id = arquivo.get('id')
            if not arquivo_id:
                print(f"[DRIVE]  ❌ ERRO: Arquivo sem ID. Arquivo: {arquivo}")
                return None

            # Verificar se o arquivo tem webViewLink
            if 'webViewLink' in arquivo and arquivo['webViewLink']:
                url_arquivo = arquivo['webViewLink']
                print(f"[DRIVE]  WebViewLink: {url_arquivo}")
            else:
                # Se não tiver webViewLink, construir URL manualmente
                url_arquivo = f"https://drive.google.com/file/d/{arquivo_id}/view"
                print(f"[DRIVE]  URL construída manualmente: {url_arquivo}")

            return {'url': url_arquivo, 'nome': nome_arquivo}

        return None
        
    except Exception as e:
        print(f"[DRIVE]  Erro ao localizar arquivo no Google Drive: {e}")
        import traceback
        traceback.print_exc()
        
        # Tratamento de erros específicos
        if "401" in str(e) or "invalid_grant" in str(e):
            print(f"[DRIVE]  ERRO ESPECÍFICO: Credenciais inválidas ou expiradas")
            print(f"[DRIVE]    Ação: Regerar o service account JSON")
        elif "403" in str(e) or "Forbidden" in str(e):
            print(f"[DRIVE]  ERRO ESPECÍFICO: Sem permissão de acesso")
            print(f"[DRIVE]    Ação: Verifique se o Service Account tem acesso ao drive")
        
        return None


def localizar_arquivo_google_drive(pasta_principal_id: Optional[str], subpasta: str, codigo_condominio: Optional[str] = None, ano: Optional[str] = None, mes: Optional[str] = None, extensao: str = '.pdf', drive_compartilhado_id: Optional[str] = None, tipo_arquivo: Optional[str] = None):
    """
    Localiza arquivo(s) no Google Drive compartilhado usando API.

    NOVO: Agora suporta processamento em lote com formato de range!

    Args:
        - pasta_principal_id: ID da pasta principal no Google Drive (opcional)
        - subpasta: nome da subpasta desejada
        - codigo_condominio: código do condomínio. FORMATOS SUPORTADOS:
            * "160" -> busca apenas condomínio 160
            * "160 -" -> busca do condomínio 160 até o final
            * "150,160,170" -> busca condomínios específicos
        - ano: ano desejado (opcional)
        - mes: mês desejado (opcional, pode ser '08', '8', etc)
        - extensao: extensão do arquivo a buscar (padrão: .pdf)
        - drive_compartilhado_id: ID do drive compartilhado (obrigatório)
        - tipo_arquivo: tipo do arquivo a buscar ('bancario' para relbanc_, 'analitico' para analitico_, None para qualquer)
    
    Returns:
        - Para condomínio único: Optional[str] (caminho do arquivo ou None)
        - Para múltiplos condomínios: Dict com resultados de todos os processamentos
    """
    # DETECTAR SE É PROCESSAMENTO EM LOTE
    if codigo_condominio and (" -" in codigo_condominio or "," in codigo_condominio):
        print(f"[DRIVE]  Detectado processamento em lote: '{codigo_condominio}'")
        return localizar_arquivos_multiplos_condominios(
            pasta_principal_id=pasta_principal_id,
            subpasta=subpasta,
            codigo_condominio=codigo_condominio,
            ano=ano,
            mes=mes,
            extensao=extensao,
            drive_compartilhado_id=drive_compartilhado_id,
            tipo_arquivo=tipo_arquivo
        )
    
    # PROCESSAMENTO DE CONDOMÍNIO ÚNICO (comportamento original)
    return localizar_arquivo_google_drive_individual(
        pasta_principal_id=pasta_principal_id,
        subpasta=subpasta,
        codigo_condominio=codigo_condominio,
        ano=ano,
        mes=mes,
        extensao=extensao,
        drive_compartilhado_id=drive_compartilhado_id,
        tipo_arquivo=tipo_arquivo
    )


def localizar_arquivo_uploadunico(pasta_principal: str, subpasta: str, codigo_condominio: Optional[str] = None, ano: Optional[str] = None, mes: Optional[str] = None, extensao: str = '.pdf') -> Optional[str]:
    """
    Localiza o arquivo para upload dentro da estrutura flexível de pastas LOCAIS.
    - pasta_principal: caminho raiz (ex: 'G:/Drives compartilhados/AUTOMAÇÕES')
    - subpasta: nome da subpasta desejada
    - codigo_condominio: código do condomínio para filtrar arquivo (opcional)
    - ano: ano desejado (opcional)
    - mes: mês desejado (opcional, pode ser '08', '8', etc)
    - extensao: extensão do arquivo a buscar (padrão: .pdf)
    Retorna o caminho do arquivo encontrado ou None.
    """
    import os
    import re
    
    print(f"[LOCAL]  Localizando arquivo local...")
    print(f"[LOCAL]  Pasta principal: {pasta_principal}")
    print(f"[LOCAL]  Subpasta: {subpasta}")
    
    if not os.path.exists(pasta_principal):
        print(f"[LOCAL]  Pasta principal não encontrada: {pasta_principal}")
        return None
    
    # Implementação simples da função local (placeholder)
    try:
        # Esta função seria para busca local, mas como estamos focando no Google Drive,
        # vou manter uma implementação básica
        print(f"[LOCAL]  Função de busca local não totalmente implementada")
        print(f"[LOCAL]  Use localizar_arquivo_google_drive para busca no Google Drive")
        return None
        
    except Exception as e:
        print(f"[LOCAL]  Erro na busca local: {e}")
        return None
