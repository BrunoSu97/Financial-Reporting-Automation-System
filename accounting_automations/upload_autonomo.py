import os
import time
import json
import logging
import logging.handlers
import calendar
from datetime import datetime
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from dotenv import load_dotenv

class UploadAutonomo:
    def __init__(self, log_file=None):
        """Inicializa a automação para processamento autônomo no CONTABIL.

        Args:
            log_file: Caminho do arquivo de log (ex: 'upload-autonomo/logs/upload-autonomo.log')
        """
        load_dotenv()

        # Configura o logger
        self.logger = self._setup_logger(log_file)
        
        # Código do condomínio para processamento específico
        self.codigo_condominio_atual = None

        # Credenciais do .env
        self.usuario = os.getenv('ACCOUNTING_USUARIO')
        self.senha = os.getenv('ACCOUNTING_SENHA')
        
        self.url_login = "https://sistema-contabil.empresa.com.br/Contabil/Lancamentos/CadLancamentos.aspx"
        
        self.chrome_options = Options()
        # self.chrome_options.add_argument('--headless')
        self.chrome_options.add_argument('--start-maximized')  # Inicia maximizado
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

    def fazer_login(self):
        """Navega para o site e realiza o login."""
        try:
            self.logger.info("Iniciando processo de login...")
            self.driver.get(self.url_login)
            time.sleep(3)

            # XPaths para login
            xpath_campo_usuario = "//*[@id=\"goLogin_idusuario\"]"
            xpath_campo_senha = "//*[@id=\"goLogin_idpassword\"]"
            xpath_botao_login = "//*[@id=\"goLogin_btnEntrar\"]"

            self.logger.info(f"Localizando campo de usuário...")
            campo_usuario = self.wait.until(EC.element_to_be_clickable((By.XPATH, xpath_campo_usuario)))
            
            self.logger.info(f"Localizando campo de senha...")
            campo_senha = self.driver.find_element(By.XPATH, xpath_campo_senha)

            self.logger.info(f"Localizando botão de login...")
            botao_login = self.driver.find_element(By.XPATH, xpath_botao_login)

            self.logger.info("Preenchendo usuário...")
            campo_usuario.send_keys(self.usuario)
            
            self.logger.info("Preenchendo senha...")
            campo_senha.send_keys(self.senha)
            
            self.logger.info("Clicando no botão de login...")
            botao_login.click()

            self.logger.info("Login realizado com sucesso!")
            return True

        except Exception as e:
            self.logger.error(f"Erro durante o login: {e}", exc_info=True)
            return False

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
                    
            self.logger.info("✅ Campo limpo com sucesso")
        except Exception as e:
            self.logger.warning(f"Erro ao limpar campo: {e}")
            elemento.clear()

    def preencher_filtros_autonomo(self, codigo_condominio=None, conta_contabil: str = None, data_inicial=None, data_final=None, historico=None):
        """Preenche os campos de filtro para processamento autônomo.
        
        Args:
            codigo_condominio: Código do condomínio (obrigatório)
            conta_contabil: Conta Contábil para filtro
            data_inicial: Data inicial no formato DD/MM/YYYY
            data_final: Data final no formato DD/MM/YYYY
            historico: Texto para o campo Histórico
        """
        self.logger.info("🔄 Preenchendo filtros para processamento autônomo...")

        # Usa o código do condomínio fornecido (sem fallback)
        if not codigo_condominio:
            raise ValueError("código_condominio é obrigatório")
        
        condominio_valor = str(codigo_condominio)
        self.logger.info(f"🏢 Usando condomínio: {condominio_valor}")
        
        conta_contabil_valor = conta_contabil
        self.logger.info(f"💳 Usando conta contábil: {conta_contabil_valor}")

        # Usa as datas fornecidas (sem fallback para mês atual)
        if not data_inicial or not data_final:
            raise ValueError("data_inicial e data_final são obrigatórias")
        
        data_inicial_str = data_inicial
        data_final_str = data_final
        self.logger.info(f"📅 Usando período: {data_inicial_str} a {data_final_str}")

        try:
            # Preencher Condomínio Inicial
            self.logger.info(f"[1/7] Preenchendo Condomínio Inicial: {condominio_valor}")
            campo_condominio_inicial = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="txtCondominioInicial"]')))
            self.limpar_campo_completamente(campo_condominio_inicial)
            time.sleep(1)
            campo_condominio_inicial.send_keys(condominio_valor)
            time.sleep(2)

            # Preencher Condomínio Final
            self.logger.info(f"[2/7] Preenchendo Condomínio Final: {condominio_valor}")
            campo_condominio_final = self.driver.find_element(By.XPATH, '//*[@id="txtCondominioFinal"]')
            self.limpar_campo_completamente(campo_condominio_final)
            time.sleep(1)
            campo_condominio_final.send_keys(condominio_valor)
            time.sleep(2)

            # Preencher Data Inicial
            self.logger.info(f"[3/7] Preenchendo Data Inicial: {data_inicial_str}")
            campo_data_inicial = self.driver.find_element(By.XPATH, '//*[@id="dtDataInicial_dateInput"]')
            self.limpar_campo_completamente(campo_data_inicial)
            time.sleep(1)
            campo_data_inicial.send_keys(data_inicial_str)
            campo_data_inicial.send_keys(Keys.TAB)
            time.sleep(2)

            # Preencher Data Final
            self.logger.info(f"[4/7] Preenchendo Data Final: {data_final_str}")
            campo_data_final = self.driver.find_element(By.XPATH, '//*[@id="dtDataFinal_dateInput"]')
            self.limpar_campo_completamente(campo_data_final)
            time.sleep(1)
            campo_data_final.send_keys(data_final_str)
            campo_data_final.send_keys(Keys.TAB)
            time.sleep(2)

            # Preencher Conta Contábil
            self.logger.info(f"[5/7] Preenchendo Conta Contábil: {conta_contabil_valor}")
            campo_conta_contabil = self.driver.find_element(By.XPATH, '//*[@id="txtContaContabilFiltro"]')
            self.limpar_campo_completamente(campo_conta_contabil)
            time.sleep(1)
            campo_conta_contabil.send_keys(conta_contabil_valor)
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
            
            self.logger.info("🎉 Filtros aplicados com sucesso!")
            return True
        except Exception as e:
            self.logger.error(f"Erro ao preencher filtros: {e}", exc_info=True)
            return False

    def extrair_numeros_tabela(self):
        """Extrai os números da coluna 'Número' de todas as linhas da tabela."""
        self.logger.info("📊 Iniciando extração dos números da tabela...")
        
        try:
            time.sleep(5)
            
            xpath_tabela = '/html/body/form/div[8]/div/div[1]/div[4]/div/div[1]/div/table'
            tabela = self.wait.until(EC.presence_of_element_located((By.XPATH, xpath_tabela)))
            self.logger.info("✅ Tabela encontrada!")
            
            xpath_linhas = f'{xpath_tabela}/tbody/tr'
            linhas = self.driver.find_elements(By.XPATH, xpath_linhas)
            total_linhas = len(linhas)
            self.logger.info(f"📋 Total de linhas encontradas: {total_linhas}")
            
            if total_linhas == 0:
                self.logger.warning("⚠️ Nenhuma linha encontrada na tabela!")
                return {"erro": "Nenhuma linha encontrada", "total_linhas": 0, "numeros": []}
            
            numeros_extraidos = []
            
            for i, linha in enumerate(linhas, 1):
                try:
                    xpath_numero = f'{xpath_tabela}/tbody/tr[{i}]/td[4]'
                    elemento_numero = linha.find_element(By.XPATH, f'./td[4]')
                    numero_texto = elemento_numero.text.strip()
                    
                    self.logger.info(f"✅ Linha {i}: Número extraído = '{numero_texto}'")
                    
                    numeros_extraidos.append({
                        "linha": i,
                        "numero": numero_texto,
                        "xpath": xpath_numero
                    })
                    
                except Exception as e:
                    self.logger.warning(f"⚠️ Erro ao extrair número da linha {i}: {e}")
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
            
            self.logger.info("🎉 Extração concluída com sucesso!")
            self.logger.info(f"📊 Total extraído: {resultado['numeros_extraidos']}/{resultado['total_linhas']}")
            
            # Log dos números extraídos
            for item in numeros_extraidos:
                if item.get("numero"):
                    self.logger.info(f"🔢 Número extraído: {item['numero']}")
            
            return resultado
            
        except Exception as e:
            erro_msg = f"Erro ao extrair números da tabela: {e}"
            self.logger.error(erro_msg, exc_info=True)
            return {"erro": erro_msg, "total_linhas": 0, "numeros": []}

    def construir_url_contabil_catalogo(self, lancamento_id):
        """Constrói URL específica para o sistema Empresa - Catálogo de Documentos."""
        try:
            self.logger.info(f"🏢 Construindo URL Empresa para lançamento: {lancamento_id}")
            
            url_base = "https://sistema-contabil.empresa.com.br/ControleDocumentos/Catalogo.aspx"
            lancamento_formatado = str(lancamento_id).zfill(8)
            
            params = "Funcao=L&Titulo=LancamentosContabeis&Subtitulo=GqIOeYPCAI4%3d&Condominio=&Bloco=&Unidade=&aux=1"
            url_catalogo = f"{url_base}?Lancamento={lancamento_formatado}&{params}"
            
            self.logger.info(f"✅ URL Empresa construída: {url_catalogo}")
            return url_catalogo
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao construir URL Empresa: {e}")
            raise ValueError(f"Erro na construção da URL Empresa para lançamento {lancamento_id}: {e}")

    def gerar_urls_empresa_dos_numeros(self, resultado_extracao):
        """Gera URLs Empresa para todos os números extraídos."""
        try:
            self.logger.info("🏢 Gerando URLs Empresa para números extraídos...")
            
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
                        
                        self.logger.info(f"✅ URL Empresa gerada para lançamento {lancamento_id} (linha {linha})")
                        
                    except (ValueError, TypeError) as e:
                        urls_empresa.append({
                            "linha": linha,
                            "numero": numero,
                            "lancamento_id": None,
                            "url_contabil": None,
                            "erro": f"ID inválido: {e}",
                            "status": "erro"
                        })
                        self.logger.warning(f"⚠️ Erro ao processar número '{numero}' da linha {linha}: {e}")
                else:
                    urls_empresa.append({
                        "linha": linha,
                        "numero": numero,
                        "lancamento_id": None,
                        "url_contabil": None,
                        "erro": "Número vazio ou inválido",
                        "status": "erro"
                    })
                    self.logger.warning(f"⚠️ Número vazio ou inválido na linha {linha}")
            
            resultado_com_urls = resultado_extracao.copy()
            resultado_com_urls["urls_empresa"] = urls_empresa
            resultado_com_urls["urls_empresa_geradas"] = len([u for u in urls_empresa if u.get("status") == "sucesso"])
            
            self.logger.info(f"🎉 URLs Empresa geradas: {resultado_com_urls['urls_empresa_geradas']}/{len(urls_empresa)}")
            return resultado_com_urls
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao gerar URLs Empresa: {e}")
            resultado_extracao["erro_urls_empresa"] = str(e)
            return resultado_extracao

    def selecionar_tipo_arquivo_dropdown(self):
        """Seleciona 'ENCARGOS TRABALHISTAS' no dropdown Tipo de Arquivo."""
        try:
            # Clica no campo para abrir o dropdown
            campo_input = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="cbTipoArquivo_Input"]')))
            campo_input.click()
            time.sleep(1)
            
            # Tenta primeiro o XPath direto fornecido
            try:
                opcao_encargos = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="cbTipoArquivo_DropDown"]/div/ul/li[8]')))
                
                # Verifica se o texto contém "ENCARGOS TRABALHISTAS"
                if "ENCARGOS TRABALHISTAS" in opcao_encargos.text.upper():
                    self.logger.info("✅ Encontrou opção na posição li[8] - clicando...")
                    opcao_encargos.click()
                    time.sleep(1)
                    return True
                else:
                    self.logger.warning(f"⚠️ li[8] não contém 'ENCARGOS TRABALHISTAS': {opcao_encargos.text}")
            except Exception as e:
                self.logger.warning(f"⚠️ XPath direto li[8] não funcionou: {e}")
            
            # Fallback: busca por todas as opções do dropdown
            self.logger.info("🔍 Buscando 'ENCARGOS TRABALHISTAS' em todas as opções do dropdown...")
            opcoes = self.driver.find_elements(By.XPATH, '//*[@id="cbTipoArquivo_DropDown"]/div/ul/li')
            
            for i, opcao in enumerate(opcoes, 1):
                try:
                    texto_opcao = opcao.text.strip().upper()
                    self.logger.info(f"📋 Opção {i}: '{texto_opcao}'")
                    
                    if "ENCARGOS TRABALHISTAS" in texto_opcao:
                        self.logger.info(f"✅ Encontrou 'ENCARGOS TRABALHISTAS' na opção {i} - clicando...")
                        opcao.click()
                        time.sleep(1)
                        return True
                        
                except Exception as e:
                    self.logger.warning(f"⚠️ Erro ao processar opção {i}: {e}")
                    continue
            
            self.logger.error("❌ Não foi possível encontrar 'ENCARGOS TRABALHISTAS' no dropdown")
            return False
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao selecionar tipo de arquivo no dropdown: {e}")
            return False

    def acessar_link_e_inserir_documento(self, url_contabil, linha_numero, arquivo_localizado=None):
        """
        Acessa o link Empresa e clica em 'Inserir novo documento'.
        
        Args:
            url_contabil: URL do sistema Empresa para acessar
            linha_numero: Número da linha (para logging)
            arquivo_localizado: Caminho do arquivo para upload (opcional)
            
        Returns:
            dict: Resultado da operação com status
        """
        try:
            self.logger.info(f"🌐 Acessando URL Empresa - Linha {linha_numero}")
            self.logger.info(f"🔗 URL: {url_contabil}")
            
            # Navega para a URL
            self.driver.get(url_contabil)
            time.sleep(5)  # Espera a página carregar
            
            # Localiza o botão "Inserir novo documento"
            self.logger.info("🔍 Localizando botão 'Inserir novo documento'...")
            botao_inserir = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="txtInserirCad"]')))
            
            # Clica no botão
            self.logger.info("🖱️ Clicando em 'Inserir novo documento'...")
            botao_inserir.click()
            time.sleep(3)  # Espera após clique
            
            # Seleciona "ENCARGOS TRABALHISTAS" no dropdown Tipo de Arquivo
            self.logger.info("📝 Selecionando 'ENCARGOS TRABALHISTAS' no dropdown Tipo de Arquivo...")
            dropdown_sucesso = self.selecionar_tipo_arquivo_dropdown()
            
            resultado = {
                "linha": linha_numero,
                "url_acessada": url_contabil,
                "botao_inserir_clicado": True,
                "tipo_arquivo_selecionado": dropdown_sucesso,
                "status": "sucesso"
            }
            
            # Se houver arquivo, faz o upload
            if arquivo_localizado and os.path.exists(arquivo_localizado):
                self.logger.info(f"📤 Enviando arquivo: {os.path.basename(arquivo_localizado)}")
                campo_upload = self.wait.until(EC.presence_of_element_located((By.XPATH, '//*[@id="rduArquivosfile0"]')))
                campo_upload.send_keys(arquivo_localizado)
                time.sleep(2)
                
                # Preenche o campo Sequência com "3"
                self.logger.info("📝 Preenchendo campo Sequência...")
                campo_sequencia = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="rgImagens_ctl00_ctl04_txtSequenciaGrid"]')))
                self.limpar_campo_completamente(campo_sequencia)
                time.sleep(1)
                campo_sequencia.send_keys("3")
                time.sleep(1)
                
                # Clica no botão Gravar
                self.logger.info("💾 Clicando no botão Gravar...")
                botao_gravar = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="btnGravar"]')))
                botao_gravar.click()
                time.sleep(3)
                
                self.logger.info(f"✅ Processo completo finalizado: {os.path.basename(arquivo_localizado)}")
                resultado["arquivo_enviado"] = arquivo_localizado
                resultado["upload_realizado"] = True
                resultado["sequencia_preenchida"] = True
                resultado["gravado"] = True
            else:
                self.logger.warning("⚠️ Nenhum arquivo disponível para upload")
                resultado["upload_realizado"] = False
                resultado["sequencia_preenchida"] = False
                resultado["gravado"] = False
            
            self.logger.info(f"✅ Processamento da linha {linha_numero} concluído com sucesso!")
            return resultado
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao processar linha {linha_numero}: {e}", exc_info=True)
            return {
                "linha": linha_numero,
                "url_acessada": url_contabil,
                "botao_inserir_clicado": False,
                "tipo_arquivo_selecionado": False,
                "upload_realizado": False,
                "sequencia_preenchida": False,
                "gravado": False,
                "erro": str(e),
                "status": "erro"
            }

    def processar_todos_os_links(self, resultado_com_urls, arquivo_localizado=None):
        """
        Processa todos os links Empresa gerados, acessando cada um e clicando em 'Inserir novo documento'.
        
        Args:
            resultado_com_urls: Resultado com URLs Empresa geradas
            arquivo_localizado: Caminho do arquivo para upload (opcional)
            
        Returns:
            dict: Resultado do processamento de todos os links
        """
        try:
            self.logger.info("🔄 Iniciando processamento de todos os links Empresa...")
            
            urls_empresa = resultado_com_urls.get("urls_empresa", [])
            
            if not urls_empresa:
                self.logger.warning("⚠️ Nenhuma URL Empresa encontrada")
                return {"erro": "Nenhuma URL Empresa disponível", "processamentos": []}
            
            urls_sucesso = [url for url in urls_empresa if url.get("status") == "sucesso"]
            
            if not urls_sucesso:
                self.logger.warning("⚠️ Nenhuma URL Empresa válida encontrada")
                return {"erro": "Nenhuma URL Empresa válida", "processamentos": []}
            
            self.logger.info(f"📋 Total de URLs para processar: {len(urls_sucesso)}")
            
            processamentos = []
            
            for i, url_info in enumerate(urls_sucesso, 1):
                self.logger.info(f"🔢 Processando URL {i}/{len(urls_sucesso)} - Linha {url_info['linha']}")
                
                resultado_processamento = self.acessar_link_e_inserir_documento(
                    url_contabil=url_info["url_contabil"],
                    linha_numero=url_info["linha"],
                    arquivo_localizado=arquivo_localizado
                )
                
                processamentos.append(resultado_processamento)
                
                # Pequena pausa entre processamentos
                time.sleep(2)
            
            # Contabiliza sucessos e erros
            sucessos = len([p for p in processamentos if p.get("status") == "sucesso"])
            erros = len([p for p in processamentos if p.get("status") == "erro"])
            uploads_realizados = len([p for p in processamentos if p.get("upload_realizado") == True])
            
            resultado_final = {
                "tipo": "processamento_completo_links",
                "total_urls": len(urls_sucesso),
                "sucessos": sucessos,
                "erros": erros,
                "uploads_realizados": uploads_realizados,
                "processamentos": processamentos,
                "arquivo_utilizado": arquivo_localizado
            }
            
            self.logger.info(f"🎉 Processamento completo finalizado!")
            self.logger.info(f"✅ Sucessos: {sucessos}")
            self.logger.info(f"❌ Erros: {erros}")
            self.logger.info(f"📤 Uploads realizados: {uploads_realizados}")
            
            return resultado_final
            
        except Exception as e:
            self.logger.error(f"❌ Erro no processamento completo dos links: {e}")
            return {"erro": str(e), "processamentos": []}

    def criar_pasta_logs_ahreas(self):
        """Cria a pasta de logs organizada: logs/contabil/YYYY-MM/"""
        try:
            # Estrutura: logs/contabil/2026-01/
            ano_mes = datetime.now().strftime("%Y-%m")
            pasta_logs = os.path.join(os.getcwd(), "logs", "contabil", ano_mes)
            if not os.path.exists(pasta_logs):
                os.makedirs(pasta_logs)
                self.logger.info(f"📁 Pasta criada: {pasta_logs}")
            return pasta_logs
        except Exception as e:
            self.logger.error(f"❌ Erro ao criar pasta de logs: {e}")
            return os.getcwd()

    def salvar_json_organizado(self, dados, nome_arquivo, codigo_condominio=None):
        """Salva JSON na pasta logs/contabil/YYYY-MM/ com identificação do condomínio."""
        try:
            pasta_logs = self.criar_pasta_logs_ahreas()
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # Inclui código do condomínio no nome se disponível
            if codigo_condominio:
                nome_completo = f"cond_{codigo_condominio}_{nome_arquivo}_{timestamp}.json"
            else:
                nome_completo = f"{nome_arquivo}_{timestamp}.json"

            caminho_arquivo = os.path.join(pasta_logs, nome_completo)

            json_formatado = json.dumps(dados, indent=2, ensure_ascii=False)
            with open(caminho_arquivo, 'w', encoding='utf-8') as arquivo:
                arquivo.write(json_formatado)

            self.logger.info(f"💾 JSON salvo: {caminho_arquivo}")
            return caminho_arquivo

        except Exception as e:
            self.logger.error(f"❌ Erro ao salvar JSON: {e}")
            return None

    def fechar(self):
        """Fecha o navegador."""
        if self.driver:
            self.logger.info("Fechando navegador.")
            self.driver.quit()

    def localizar_arquivo_para_upload(self, pasta_principal: str, subpasta: str, codigo_condominio: str = None, ano: str = None, mes: str = None, extensao: str = '.pdf', drive_compartilhado_id: str = None):
        """
        Localiza arquivo para upload seguindo a mesma lógica do upload_unico.
        
        Args:
            pasta_principal: Pasta raiz para busca (local) ou ID da pasta (Google Drive)
            subpasta: Subpasta específica
            codigo_condominio: Código do condomínio (opcional)
            ano: Ano para localizar arquivo (opcional)
            mes: Mês para localizar arquivo (opcional)
            extensao: Extensão do arquivo (padrão .pdf)
            drive_compartilhado_id: ID do drive compartilhado (se fornecido, usa Google Drive)
            
        Returns:
            str: Caminho do arquivo encontrado ou None
        """
        try:
            # Se drive_compartilhado_id foi fornecido, usar Google Drive
            if drive_compartilhado_id:
                try:
                    # Importa a função do upload_unico
                    from accounting_automations.upload_unico import localizar_arquivo_google_drive

                    self.logger.info(f"🔍 Localizando arquivo no Google Drive...")
                    self.logger.info(f"📁 Drive Compartilhado ID: {drive_compartilhado_id}")
                    self.logger.info(f"📂 Subpasta: {subpasta}")
                    self.logger.info(f"📅 Ano: {ano}, Mês: {mes}")

                    # pasta_principal não é usado para Google Drive - deixar None para busca automática
                    resultado_drive = localizar_arquivo_google_drive(
                        pasta_principal_id=None,  # Busca automática na hierarquia
                        subpasta=subpasta,
                        codigo_condominio=codigo_condominio,
                        ano=ano,
                        mes=mes,
                        extensao=extensao,
                        drive_compartilhado_id=drive_compartilhado_id
                    )

                    if resultado_drive:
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
                            self.logger.error(f"[ERRO] URL do arquivo não encontrada no resultado do Google Drive")
                            self.logger.error(f"[ERRO] Resultado recebido: {resultado_drive}")
                            return None

                        self.logger.info(f"[OK] Arquivo localizado no Google Drive: {nome_original}")
                        self.logger.info(f"[OK] URL: {arquivo_url}")

                        # IMPORTANTE: Baixar o arquivo do Google Drive para temp local
                        from accounting_automations.upload_unico import baixar_arquivo_google_drive

                        # Usar o nome ORIGINAL do arquivo (sem modificar)
                        self.logger.info(f"📥 Baixando arquivo '{nome_original}' do Google Drive...")
                        arquivo_local = baixar_arquivo_google_drive(arquivo_url, nome_original)

                        if arquivo_local and os.path.exists(arquivo_local):
                            self.logger.info(f"✅ Arquivo baixado com sucesso: {arquivo_local}")
                            return arquivo_local
                        else:
                            self.logger.error(f"[ERRO] Falha ao baixar arquivo do Google Drive")
                            return None
                    else:
                        self.logger.error(f"[ERRO] Arquivo não encontrado no Google Drive")
                        return None
                        
                except Exception as e:
                    self.logger.error(f"❌ Erro ao localizar arquivo no Google Drive: {e}")
                    return None
            
            # Continua com busca local se não for Google Drive
            import re
            
            caminho = os.path.join(pasta_principal, subpasta)
            if not os.path.exists(caminho):
                self.logger.error(f"[ERRO] Subpasta não encontrada: {caminho}")
                return None

            # Tenta entrar na pasta do ano, se existir
            if ano:
                caminho_ano = os.path.join(caminho, str(ano))
                if os.path.exists(caminho_ano) and os.path.isdir(caminho_ano):
                    caminho = caminho_ano
                else:
                    self.logger.warning(f"[AVISO] Pasta do ano '{ano}' não encontrada em: {caminho}")

            # Tenta entrar na pasta do mês, se existir
            if mes:
                mes_opcoes = [str(mes), str(mes).zfill(2)]
                for m in mes_opcoes:
                    caminho_mes = os.path.join(caminho, m)
                    if os.path.exists(caminho_mes) and os.path.isdir(caminho_mes):
                        caminho = caminho_mes
                        break

            # Busca arquivo na pasta final
            arquivos = [f for f in os.listdir(caminho) if f.lower().endswith(extensao)]
            
            if codigo_condominio:
                # Aceita código com ou sem zeros à esquerda
                codigos_possiveis = set([codigo_condominio.lstrip('0'), codigo_condominio.zfill(2), codigo_condominio.zfill(3), codigo_condominio])
                padrao = re.compile(rf'(?:^|[_\-.])(?:{"|".join(codigos_possiveis)})(?:$|[_\-.])', re.IGNORECASE)
                arquivos_filtrados = []
                for f in arquivos:
                    nome_sem_ext = os.path.splitext(f)[0]
                    if padrao.search(nome_sem_ext):
                        arquivos_filtrados.append(f)
                arquivos = arquivos_filtrados
                
            if not arquivos:
                self.logger.error(f"[ERRO] Nenhum arquivo '{extensao}' encontrado em: {caminho}")
                return None

            # Se houver mais de um arquivo, retorna o mais recente
            arquivos_full = [os.path.join(caminho, f) for f in arquivos]
            arquivos_full.sort(key=lambda x: os.path.getmtime(x), reverse=True)
            arquivo_encontrado = arquivos_full[0]
            
            self.logger.info(f"[OK] Arquivo localizado: {arquivo_encontrado}")
            return arquivo_encontrado
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao localizar arquivo: {e}")
            return None

    def processar_parametro_mes(self, mes_param, ano, finalidade="arquivo"):
        """
        Processa parâmetro de mês separando lógica para arquivo vs CONTABIL.
        
        Args:
            mes_param: Parâmetro do mês (pode ser "8", "8-1", etc.)
            ano: Ano base
            finalidade: "arquivo" ou "contabil"
            
        Returns:
            tuple: (mes_final, ano_final) processados conforme finalidade
        """
        try:
            if not mes_param:
                return None, ano
                
            if isinstance(mes_param, int):
                return mes_param, ano
                
            if isinstance(mes_param, str):
                if '-' in mes_param:
                    # Exemplo: '8-1'
                    try:
                        partes = mes_param.split('-')
                        base_mes = int(partes[0])
                        ajuste = int(partes[1])
                        
                        if finalidade == "arquivo":
                            # Para localizar arquivo: aplica ajuste (8-1 = mês 7)
                            mes_final = base_mes - ajuste
                            ano_final = int(ano) if ano else None
                            
                            # Ajustar mês e ano se necessário
                            while mes_final < 1:
                                mes_final += 12
                                if ano_final:
                                    ano_final -= 1
                            while mes_final > 12:
                                mes_final -= 12
                                if ano_final:
                                    ano_final += 1
                                    
                            self.logger.info(f"📁 Parâmetro {mes_param} para localizar arquivo: mês {mes_final}/{ano_final}")
                            return mes_final, ano_final
                        
                        elif finalidade == "contabil":
                            # Para CONTABIL: usa mês base sem ajuste (8-1 -> mês 8)
                            mes_final = base_mes
                            ano_final = int(ano) if ano else None
                            self.logger.info(f"🏢 Parâmetro {mes_param} para CONTABIL: mês {mes_final}/{ano_final}")
                            return mes_final, ano_final
                        
                    except Exception as e:
                        self.logger.warning(f"⚠️ Erro ao processar parâmetro mês {mes_param}: {e}")
                        return None, ano
                else:
                    try:
                        return int(mes_param), ano
                    except Exception:
                        return None, ano
                        
            return None, ano
            
        except Exception as e:
            self.logger.error(f"❌ Erro no processamento do parâmetro mês: {e}")
            return None, ano

    def processar_historico_mes_ano(self, historico_param, ano):
        """
        Processa parâmetro de histórico convertendo formato mês para MM/YYYY.
        
        Args:
            historico_param: Parâmetro do histórico (pode ser "8", "8-1", etc.)
            ano: Ano base
            
        Returns:
            str: Histórico formatado como "MM/YYYY"
        """
        try:
            if not historico_param:
                return None
                
            # Se não parece ser um formato de mês, retorna como está
            if not isinstance(historico_param, (str, int)):
                return str(historico_param)
                
            # Converte para string se for int
            historico_str = str(historico_param)
            
            # Verifica se é formato de mês
            if historico_str.isdigit() or '-' in historico_str:
                # Processa como parâmetro de mês (para arquivo - com ajuste)
                mes_final, ano_final = self.processar_parametro_mes(historico_param, ano, finalidade="arquivo")
                
                if mes_final and ano_final:
                    historico_formatado = f"{mes_final:02d}/{ano_final}"
                    self.logger.info(f"📝 Histórico processado: {historico_param} -> {historico_formatado}")
                    return historico_formatado
                else:
                    self.logger.warning(f"⚠️ Não foi possível processar histórico: {historico_param}")
                    return str(historico_param)
            else:
                # Se não é formato de mês, retorna como texto normal
                return str(historico_param)
                
        except Exception as e:
            self.logger.error(f"❌ Erro ao processar histórico: {e}")
            return str(historico_param) if historico_param else None

    def run_automation(self, codigo_condominio=None, conta_contabil: str = None, data_inicial=None, data_final=None, historico=None, pasta_principal=None, subpasta=None, mes_param=None, ano=None, extensao='.pdf', drive_compartilhado_id=None):
        """Executa o fluxo completo de automação autônoma no CONTABIL.
        
        NOVO: Agora suporta processamento em lote com formato de range!
        
        Args:
            codigo_condominio: Código do condomínio ou formato de range:
                - "160" -> processa apenas condomínio 160
                - "160 -" -> processa do condomínio 160 até o final (da API)
                - "150,160,170" -> processa condomínios específicos
            conta_contabil: Conta Contábil para filtro
            data_inicial: Data inicial no formato DD/MM/YYYY (obrigatório se não fornecer mes/ano)
            data_final: Data final no formato DD/MM/YYYY (obrigatório se não fornecer mes/ano)
            historico: Texto para o campo Histórico (opcional)
            pasta_principal: Pasta raiz para localizar arquivos (opcional)
            subpasta: Subpasta específica (opcional)
            mes_param: Parâmetro do mês, suporta "8", "8-1", etc. (opcional)
            ano: Ano para cálculo de datas (opcional)
            extensao: Extensão do arquivo a buscar (padrão .pdf)
            drive_compartilhado_id: ID do drive compartilhado (opcional)
        """
        self.logger.info("Iniciando automação autônoma no CONTABIL...")
        
        if not codigo_condominio:
            raise ValueError("código_condominio é obrigatório")
        
        # DETECTAR SE É PROCESSAMENTO EM LOTE
        if " -" in codigo_condominio or "," in codigo_condominio:
            self.logger.info(f"Detectado processamento em lote: '{codigo_condominio}'")
            return self.processar_multiplos_condominios(
                codigo_condominio=codigo_condominio,
                conta_contabil=conta_contabil,
                data_inicial=data_inicial,
                data_final=data_final,
                historico=historico,
                pasta_principal=pasta_principal,
                subpasta=subpasta,
                mes_param=mes_param,
                ano=ano,
                extensao=extensao,
                drive_compartilhado_id=drive_compartilhado_id
            )
        
        # PROCESSAMENTO DE CONDOMÍNIO ÚNICO (comportamento original)
        return self.processar_condominio_individual(
            codigo_condominio=codigo_condominio,
            conta_contabil=conta_contabil,
            data_inicial=data_inicial,
            data_final=data_final,
            historico=historico,
            pasta_principal=pasta_principal,
            subpasta=subpasta,
            mes_param=mes_param,
            ano=ano,
            extensao=extensao,
            drive_compartilhado_id=drive_compartilhado_id
        )

    def processar_multiplos_condominios(self, codigo_condominio=None, conta_contabil: str = None, data_inicial=None, data_final=None, historico=None, pasta_principal=None, subpasta=None, mes_param=None, ano=None, extensao='.pdf', drive_compartilhado_id=None):
        """
        Processa múltiplos condomínios usando formato de range e API.
        
        Args:
            codigo_condominio: Formato de range (ex: "160 -", "150,160,170")
            ... outros parâmetros iguais ao processamento individual
            
        Returns:
            dict: Resultados detalhados de todos os condomínios processados
        """
        try:
            self.logger.info(f"LOTE: Iniciando processamento em lote para: '{codigo_condominio}'")
            
            # Importar função de expansão de range
            from utils.condominios_utils import expandir_range_condominios
            
            # Expandir range de condomínios
            codigos_condominios = expandir_range_condominios(codigo_condominio)
            
            if not codigos_condominios:
                return {"success": False, "message": "Nenhum condomínio encontrado para processar"}
            
            total_condominios = len(codigos_condominios)
            self.logger.info(f"LOTE: Total de condomínios para processar: {total_condominios}")
            
            resultados = {
                "success": True,
                "total_condominios": total_condominios,
                "processados": [],
                "sucessos": 0,
                "pulados": 0,
                "falhas": 0
            }
            
            # Processar cada condomínio sequencialmente
            for i, codigo in enumerate(codigos_condominios, 1):
                self.logger.info(f"\nLOTE: Processando condomínio {codigo} ({i}/{total_condominios})")

                try:
                    # IMPORTANTE: Processar condomínio individual já faz:
                    # 1. Localizar e baixar arquivo PRIMEIRO
                    # 2. Depois fazer login (só no primeiro)
                    # 3. Executar automação

                    # Para condomínios subsequentes, navegar para página inicial (não fazer login novamente)
                    if i > 1:
                        self.logger.info("Navegando para página inicial para próximo condomínio...")
                        self.driver.get(self.url_login)
                        time.sleep(3)

                    # Processar condomínio individual
                    # skip_login=False no primeiro (ele vai fazer login DEPOIS de baixar o arquivo)
                    # skip_login=True nos demais (login já foi feito no primeiro)
                    sucesso = self.processar_condominio_individual(
                        codigo_condominio=str(codigo),
                        conta_contabil=conta_contabil,
                        data_inicial=data_inicial,
                        data_final=data_final,
                        historico=historico,
                        pasta_principal=pasta_principal,
                        subpasta=subpasta,
                        mes_param=mes_param,
                        ano=ano,
                        extensao=extensao,
                        drive_compartilhado_id=drive_compartilhado_id,
                        skip_login=True if i > 1 else False  # Só faz login no primeiro
                    )
                    
                    if sucesso:
                        resultado_condominio = {
                            "codigo": codigo,
                            "status": "sucesso",
                            "processamento_completo": True
                        }
                        resultados["sucessos"] += 1
                        self.logger.info(f"✅ LOTE: Condomínio {codigo}: processamento completo")
                    else:
                        resultado_condominio = {
                            "codigo": codigo,
                            "status": "pulado",
                            "motivo": "Arquivo não encontrado no Google Drive",
                            "processamento_completo": False
                        }
                        resultados["pulados"] += 1
                        self.logger.warning(f"⚠️ LOTE: Condomínio {codigo}: PULADO (arquivo não encontrado)")
                        
                except Exception as e:
                    self.logger.error(f"LOTE: Erro ao processar condomínio {codigo}: {e}")
                    resultado_condominio = {
                        "codigo": codigo,
                        "status": "erro",
                        "erro": str(e),
                        "processamento_completo": False
                    }
                    resultados["falhas"] += 1
                
                resultados["processados"].append(resultado_condominio)
                
                # Pequena pausa entre condomínios
                time.sleep(2)
            
            # Resumo final
            self.logger.info(f"\n" + "="*60)
            self.logger.info(f"LOTE: RESUMO FINAL")
            self.logger.info(f"="*60)
            self.logger.info(f"✅ Sucessos: {resultados['sucessos']}")
            self.logger.info(f"⚠️ Pulados (arquivo não encontrado): {resultados['pulados']}")
            self.logger.info(f"❌ Erros: {resultados['falhas']}")
            self.logger.info(f"📊 Total processado: {total_condominios}")
            self.logger.info(f"="*60)
            
            # Salvar resultado final em JSON
            try:
                resultado_final_json = {
                    "tipo": "processamento_lote_automacao",
                    "formato_entrada": codigo_condominio,
                    "data_processamento": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    **resultados
                }
                self.salvar_json_organizado(resultado_final_json, "lote_autonomo")
            except Exception as e:
                self.logger.warning(f"Erro ao salvar JSON do lote: {e}")
            
            return resultados
            
        except Exception as e:
            self.logger.error(f"Erro no processamento em lote: {e}")
            return {"success": False, "message": str(e), "processados": []}

    def processar_condominio_individual(self, codigo_condominio=None, conta_contabil: str = None, data_inicial=None, data_final=None, historico=None, pasta_principal=None, subpasta=None, mes_param=None, ano=None, extensao='.pdf', drive_compartilhado_id=None, skip_login=False):
        """Processa um condomínio individual (lógica original)"""
        self.logger.info(f"Processando condomínio individual: {codigo_condominio}")
        self.codigo_condominio_atual = codigo_condominio
        
        # Processa parâmetro de mês separadamente para arquivo e CONTABIL
        mes_arquivo, ano_arquivo = None, None
        mes_ahreas, ano_ahreas = None, None
        
        if mes_param and ano:
            # Para localizar arquivo: aplica ajuste (8-1 = julho)
            mes_arquivo, ano_arquivo = self.processar_parametro_mes(mes_param, ano, finalidade="arquivo")
            # Para CONTABIL: usa mês original (8-1 -> agosto)
            mes_ahreas, ano_ahreas = self.processar_parametro_mes(mes_param, ano, finalidade="contabil")
            
            # Calcula datas para CONTABIL (usa mês original)
            if not data_inicial or not data_final:
                try:
                    import calendar
                    ultimo_dia = calendar.monthrange(int(ano_ahreas), int(mes_ahreas))[1]
                    data_inicial = f"{1:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                    data_final = f"{ultimo_dia:02d}/{mes_ahreas:02d}/{ano_ahreas}"
                    self.logger.info(f"📅 Datas CONTABIL calculadas: {data_inicial} a {data_final}")
                except Exception as e:
                    self.logger.warning(f"⚠️ Erro ao calcular datas: {e}")
        
        # Validação final de datas
        if not data_inicial or not data_final:
            raise ValueError("data_inicial e data_final são obrigatórias (ou forneça mes e ano)")
        
        # Processa histórico se contém formato de mês
        historico_processado = historico
        if historico and ano:
            historico_processado = self.processar_historico_mes_ano(historico, ano)
        
        # Localiza arquivo se Google Drive OU pasta local foi fornecida
        arquivo_localizado = None
        if drive_compartilhado_id and subpasta:
            # Modo Google Drive
            self.logger.info(f"🔍 Localizando arquivo no Google Drive")
            self.logger.info(f"📁 Drive ID: {drive_compartilhado_id}")
            self.logger.info(f"📂 Subpasta: {subpasta}")

            # Usa mês ajustado para localizar arquivo
            mes_busca = mes_arquivo if mes_param and ano else None
            ano_busca = ano_arquivo if mes_param and ano else ano

            self.logger.info(f"📅 Buscando arquivo: Condomínio {codigo_condominio}, Mês {mes_busca}, Ano {ano_busca}")

            arquivo_localizado = self.localizar_arquivo_para_upload(
                pasta_principal=pasta_principal,  # Pode ser None para Google Drive
                subpasta=subpasta,
                codigo_condominio=str(codigo_condominio),
                ano=str(ano_busca) if ano_busca else None,
                mes=str(mes_busca) if mes_busca else None,
                extensao=extensao,
                drive_compartilhado_id=drive_compartilhado_id
            )

            if arquivo_localizado:
                self.logger.info(f"✅ Arquivo localizado: {arquivo_localizado}")
            else:
                self.logger.error(f"❌ Nenhum arquivo localizado para condomínio {codigo_condominio}")
                self.logger.warning("⚠️ PULANDO condomínio (arquivo não encontrado)")
                return False  # ← Retorna False para indicar que deve pular este condomínio

        elif pasta_principal and subpasta:
            # Modo Local
            self.logger.info(f"🔍 Localizando arquivo local em: {pasta_principal}/{subpasta}")

            # Usa mês ajustado para localizar arquivo
            mes_busca = mes_arquivo if mes_param and ano else None
            ano_busca = ano_arquivo if mes_param and ano else ano

            arquivo_localizado = self.localizar_arquivo_para_upload(
                pasta_principal=pasta_principal,
                subpasta=subpasta,
                codigo_condominio=str(codigo_condominio),
                ano=str(ano_busca) if ano_busca else None,
                mes=str(mes_busca) if mes_busca else None,
                extensao=extensao,
                drive_compartilhado_id=None
            )

            if arquivo_localizado:
                self.logger.info(f"📁 Arquivo localizado: {arquivo_localizado}")
            else:
                self.logger.error(f"❌ Nenhum arquivo localizado para condomínio {codigo_condominio}")
                self.logger.warning("⚠️ PULANDO condomínio (arquivo não encontrado)")
                return False  # ← Retorna False para indicar que deve pular este condomínio
        else:
            self.logger.warning("⚠️ Nenhuma fonte de arquivo configurada (nem Google Drive, nem pasta local)")
            self.logger.warning("⚠️ PULANDO condomínio (nenhuma fonte configurada)")
            return False
        
        try:
            # Só faz login se não for para pular (primeiro condomínio ou sessão única)
            if not skip_login:
                if not self.fazer_login():
                    self.logger.error("Falha no login. Abortando automação.")
                    return False
            else:
                self.logger.info("Pulando login - continuando com sessão existente")
            
            if not self.preencher_filtros_autonomo(codigo_condominio, conta_contabil, data_inicial, data_final, historico_processado):
                self.logger.error("Falha ao preencher filtros. Abortando automação.")
                return False
            
            # Extrai números da tabela
            resultado_extracao = self.extrair_numeros_tabela()
            
            if resultado_extracao.get("erro"):
                self.logger.error("Falha ao extrair dados da tabela.")
                return False
            
            # Gera URLs Empresa para os números extraídos
            resultado_com_urls = self.gerar_urls_empresa_dos_numeros(resultado_extracao)
            
            # Processa todos os links (acessa URLs e clica em 'Inserir novo documento')
            self.logger.info("🔗 Processando todos os links - Acessando URLs e clicando em 'Inserir novo documento'")
            resultado_processamento = self.processar_todos_os_links(resultado_com_urls, arquivo_localizado)
            
            self.logger.info("🎉 Automação autônoma concluída!")
            self.logger.info(f"📊 Dados extraídos: {resultado_extracao['numeros_extraidos']} números")
            self.logger.info(f"🏢 URLs Empresa geradas: {resultado_com_urls.get('urls_empresa_geradas', 0)} URLs")
            self.logger.info(f"🔗 Links processados: {resultado_processamento.get('sucessos', 0)}/{resultado_processamento.get('total_urls', 0)}")
            self.logger.info(f"📤 Uploads realizados: {resultado_processamento.get('uploads_realizados', 0)} arquivos")
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Erro na automação autônoma: {e}", exc_info=True)
            return False
    
    def executar_processamento_completo(self, codigo_condominio=None, conta_contabil=None, data_inicial=None, data_final=None, historico=None, pasta_principal=None, subpasta=None, mes_param=None, ano=None, extensao='.pdf', drive_compartilhado_id=None):
        """
        Método wrapper para execução completa do processamento autônomo com parâmetros personalizados.
        
        Args:
            codigo_condominio: Código do condomínio (obrigatório)
            conta_contabil: Conta contábil (opcional)
            data_inicial: Data inicial (formato DD/MM/YYYY) - obrigatório se não fornecer mes/ano
            data_final: Data final (formato DD/MM/YYYY) - obrigatório se não fornecer mes/ano
            historico: Texto para o campo Histórico - opcional
            pasta_principal: Pasta raiz para localizar arquivos (opcional)
            subpasta: Subpasta específica (opcional)  
            mes_param: Parâmetro do mês, suporta "8", "8-1", etc. (opcional)
            ano: Ano para cálculo de datas (opcional)
            extensao: Extensão do arquivo a buscar (padrão .pdf)
            drive_compartilhado_id: ID do drive compartilhado (opcional)
            
        Returns:
            bool: True se sucesso, False se falha
        """
        try:
            # Validações obrigatórias
            if not codigo_condominio:
                raise ValueError("código_condominio é obrigatório")
            
            # Validação: data ou mes/ano devem ser fornecidos
            if not ((data_inicial and data_final) or (mes_param and ano)):
                raise ValueError("Forneça (data_inicial e data_final) OU (mes_param e ano)")
                
            self.logger.info(f"🔄 Executando processamento autônomo completo para condomínio {codigo_condominio}")
            self.logger.info(f"💳 Conta contábil: {conta_contabil}")
            
            if data_inicial and data_final:
                self.logger.info(f"📅 Período: {data_inicial} a {data_final}")
            
            if mes_param and ano:
                self.logger.info(f"📅 Mês/Ano: {mes_param}/{ano}")
                
            if pasta_principal and subpasta:
                self.logger.info(f"📁 Pasta: {pasta_principal}/{subpasta}")
            
            # Executa a automação principal com todos os parâmetros
            return self.run_automation(
                codigo_condominio=codigo_condominio, 
                conta_contabil=conta_contabil,
                data_inicial=data_inicial,
                data_final=data_final,
                historico=historico,
                pasta_principal=pasta_principal,
                subpasta=subpasta,
                mes_param=mes_param,
                ano=ano,
                extensao=extensao,
                drive_compartilhado_id=drive_compartilhado_id
            )
            
        except Exception as e:
            self.logger.error(f"❌ Erro no processamento autônomo completo: {e}", exc_info=True)
            return False

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("🔄 SISTEMA CONTABIL - PROCESSAMENTO AUTÔNOMO")
    print("="*50)
    print("🔄 Iniciando automação autônoma...")
    print("="*50)
    
    # Parâmetros de exemplo - ajuste conforme necessário
    codigo_condominio = "19"
    conta_contabil = None
    
    # Calcular datas do mês atual
    hoje = datetime.now()
    mes = hoje.month
    ano = hoje.year
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    data_inicial = f"01/{str(mes).zfill(2)}/{ano}"
    data_final = f"{str(ultimo_dia).zfill(2)}/{str(mes).zfill(2)}/{ano}"
    
    automacao = UploadAutonomo()
    try:
        sucesso = automacao.run_automation(
            codigo_condominio=codigo_condominio,
            conta_contabil=conta_contabil,
            data_inicial=data_inicial,
            data_final=data_final,
            historico="PROCESSAMENTO AUTÔNOMO"
        )
        if sucesso:
            print("\n🎉 Automação autônoma concluída com sucesso!")
            print("📊 Verifique os arquivos JSON gerados na pasta logs/analise_json/")
            print("⏱️ O navegador ficará aberto por 5 segundos para verificação.")
            time.sleep(5)
        else:
            print("\n❌ Automação autônoma falhou!")
    except Exception as e:
        print(f"\n💥 Erro durante a automação: {e}")
    finally:
        automacao.fechar()
        print("✅ Automação finalizada.")