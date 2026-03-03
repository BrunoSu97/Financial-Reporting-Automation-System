import os
import time
import json
import logging
import calendar
import glob
from datetime import datetime
from urllib.parse import quote
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from dotenv import load_dotenv

class AccountingUploadAnalitico:
    def __init__(self):
        """Inicializa a automação para upload de relatórios analíticos no CONTABIL."""
        load_dotenv()
        
        # Configura o logger
        self.logger = self._setup_logger()
        
        # Código do condomínio para processamento específico
        self.codigo_condominio_atual = None

        # Credenciais do .env
        self.usuario = os.getenv('ACCOUNTING_USUARIO')
        self.senha = os.getenv('ACCOUNTING_SENHA')
        
        self.url_login = "https://sistema-contabil.empresa.com.br/Contabil/Lancamentos/CadLancamentos.aspx"
        
        self.chrome_options = Options()
        # self.chrome_options.add_argument('--headless')
        self.driver = webdriver.Chrome(options=self.chrome_options)
        self.wait = WebDriverWait(self.driver, 10)

    def _setup_logger(self):
        """Configura um logger para esta classe."""
        logger = logging.getLogger(self.__class__.__name__)
        logger.setLevel(logging.INFO)
        
        # Remove handlers existentes para evitar duplicação
        logger.handlers.clear()
        
        # Adiciona apenas um handler
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
        # Impede propagação para o logger raiz (evita logging.basicConfig)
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

    def preencher_filtros_condominio_data(self, codigo_condominio=None, conta_contabil: str = None, data_inicial=None, data_final=None, historico=None):
        """Preenche os campos de filtro para condomínio e data.
        
        Args:
            codigo_condominio: Código do condomínio (obrigatório)
            conta_contabil: Conta Contábil para upload
            data_inicial: Data inicial no formato DD/MM/YYYY
            data_final: Data final no formato DD/MM/YYYY
            historico: Texto para o campo Histórico
        """
        self.logger.info("Preenchendo filtros de condomínio, conta contábil e data...")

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
            self.logger.info(f"[1/6] Preenchendo Condomínio Inicial: {condominio_valor}")
            campo_condominio_inicial = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="txtCondominioInicial"]')))
            self.limpar_campo_completamente(campo_condominio_inicial)
            time.sleep(1)
            campo_condominio_inicial.send_keys(condominio_valor)
            time.sleep(2)

            # Preencher Condomínio Final
            self.logger.info(f"[2/6] Preenchendo Condomínio Final: {condominio_valor}")
            campo_condominio_final = self.driver.find_element(By.XPATH, '//*[@id="txtCondominioFinal"]')
            self.limpar_campo_completamente(campo_condominio_final)
            time.sleep(1)
            campo_condominio_final.send_keys(condominio_valor)
            time.sleep(2)

            # Preencher Data Inicial
            self.logger.info(f"[3/6] Preenchendo Data Inicial: {data_inicial_str}")
            campo_data_inicial = self.driver.find_element(By.XPATH, '//*[@id="dtDataInicial_dateInput"]')
            self.limpar_campo_completamente(campo_data_inicial)
            time.sleep(1)
            campo_data_inicial.send_keys(data_inicial_str)
            campo_data_inicial.send_keys(Keys.TAB)
            time.sleep(2)

            # Preencher Data Final
            self.logger.info(f"[4/6] Preenchendo Data Final: {data_final_str}")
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
            
            self.logger.info(f"🎉 URLs Empresa geradas: {resultado_com_urls['urls_empresa_geradas']}/{len(urls_empresa)}")
            return resultado_com_urls
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao gerar URLs Empresa: {e}")
            resultado_extracao["erro_urls_empresa"] = str(e)
            return resultado_extracao

    def obter_arquivo_analitico_especifico(self, codigo_condominio=None):
        """Obtém o arquivo PDF específico do condomínio da pasta analitico."""
        try:
            # Se caminho customizado foi fornecido, usa ele diretamente
            if hasattr(self, 'arquivo_caminho_customizado') and self.arquivo_caminho_customizado:
                if os.path.exists(self.arquivo_caminho_customizado):
                    self.logger.info(f"✅ Usando arquivo customizado: {self.arquivo_caminho_customizado}")
                    return self.arquivo_caminho_customizado
                else:
                    self.logger.error(f"❌ Arquivo customizado não encontrado: {self.arquivo_caminho_customizado}")
                    return None

            # Constrói o caminho absoluto para a pasta de arquivos a partir da localização deste script
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            pasta_analitico = os.path.join(project_root, "arquivos", "analitico")
            self.logger.info(f"📁 Procurando arquivos analíticos em: {pasta_analitico}")

            if not os.path.exists(pasta_analitico):
                self.logger.error(f"❌ Pasta não encontrada: {pasta_analitico}")
                return None
            
            # Se há código específico, procura arquivo específico
            if codigo_condominio:
                nome_arquivo_especifico = f"analitico_{codigo_condominio}.pdf"
                caminho_especifico = os.path.join(pasta_analitico, nome_arquivo_especifico)
                
                if os.path.exists(caminho_especifico):
                    self.logger.info(f"✅ Arquivo específico encontrado: {nome_arquivo_especifico}")
                    return caminho_especifico
                else:
                    self.logger.warning(f"⚠️ Arquivo específico não encontrado: {nome_arquivo_especifico}")
            
            # Fallback: busca qualquer arquivo PDF (comportamento original)
            padroes = ["*.pdf", "*.PDF"]
            
            for padrao in padroes:
                arquivos = glob.glob(os.path.join(pasta_analitico, padrao))
                if arquivos:
                    arquivos.sort()
                    primeiro_arquivo = arquivos[0]
                    self.logger.info(f"✅ Arquivo analítico (fallback) encontrado: {os.path.basename(primeiro_arquivo)}")
                    return primeiro_arquivo
            
            self.logger.warning("⚠️ Nenhum arquivo PDF encontrado na pasta analitico")
            return None
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao buscar arquivo analítico: {e}")
            return None

    def anexar_arquivo_analitico(self, url_contabil, linha_numero, codigo_condominio=None):
        """Navega para a URL Empresa e anexa o arquivo analítico específico."""
        try:
            self.logger.info(f"📎 Iniciando anexo de arquivo analítico - Linha {linha_numero}")
            if codigo_condominio:
                self.logger.info(f"🎯 Procurando arquivo específico para condomínio: {codigo_condominio}")
            
            # Obtém arquivo analítico específico
            arquivo_analitico = self.obter_arquivo_analitico_especifico(codigo_condominio or self.codigo_condominio_atual)
            if not arquivo_analitico:
                self.logger.error("❌ Não foi possível encontrar arquivo analítico")
                return False
            
            # Navega para a URL
            self.logger.info(f"🌐 Navegando para: {url_contabil}")
            self.driver.get(url_contabil)
            time.sleep(5)
            
            # Clica no botão Alterar
            self.logger.info("🔍 Localizando botão Alterar...")
            botao_alterar = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="btnAlterar"]')))
            self.logger.info("🖱️ Clicando no botão Alterar...")
            botao_alterar.click()
            time.sleep(2)
            
            # Localiza campo de upload
            self.logger.info("📤 Localizando campo de upload...")
            campo_upload = self.wait.until(EC.presence_of_element_located((By.XPATH, '//*[@id="rduArquivosfile0"]')))
            
            # Envia arquivo
            self.logger.info(f"📤 Enviando arquivo: {os.path.basename(arquivo_analitico)}")
            campo_upload.send_keys(arquivo_analitico)
            time.sleep(2)
            
            # Preenche sequência com "3"
            self.logger.info("📝 Preenchendo campo Sequência...")
            campo_sequencia = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="rgImagens_ctl00_ctl04_txtSequenciaGrid"]')))
            self.limpar_campo_completamente(campo_sequencia)
            time.sleep(1)
            campo_sequencia.send_keys("3")
            time.sleep(1)
            
            # Clica em Gravar
            self.logger.info("💾 Clicando em Gravar...")
            botao_gravar = self.wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="btnGravar"]')))
            botao_gravar.click()
            time.sleep(3)
            
            self.logger.info("🎉 Anexo de arquivo analítico concluído com sucesso!")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Erro no anexo de arquivo analítico: {e}", exc_info=True)
            return False

    def processar_ultima_linha(self, resultado_com_urls):
        """Processa apenas a última linha com arquivo analítico."""
        try:
            self.logger.info("🔄 Iniciando processamento da última linha (arquivo analítico)...")
            
            urls_empresa = resultado_com_urls.get("urls_empresa", [])
            
            if not urls_empresa:
                self.logger.warning("⚠️ Nenhuma URL Empresa encontrada")
                return {"erro": "Nenhuma URL Empresa disponível"}
            
            urls_sucesso = [url for url in urls_empresa if url.get("status") == "sucesso"]

            if not urls_sucesso:
                self.logger.warning("⚠️ Nenhuma URL Empresa válida encontrada")
                return {"erro": "Nenhuma URL Empresa válida"}

            # ORDENAR por número da linha para garantir ordem correta
            urls_sucesso_ordenadas = sorted(urls_sucesso, key=lambda x: int(x.get("linha", 0)))

            total_urls = len(urls_sucesso_ordenadas)
            self.logger.info(f"📋 Linhas ordenadas: {[url['linha'] for url in urls_sucesso_ordenadas]}")

            if total_urls == 1:
                self.logger.info("📝 Apenas uma URL disponível - processando como última linha")
                ultima_url = urls_sucesso_ordenadas[0]
            else:
                # Processa última linha (maior número de linha)
                ultima_url = urls_sucesso_ordenadas[-1]  # Última da lista ordenada
            
            self.logger.info(f"🔚 Processando última linha: {ultima_url['linha']}")
            
            sucesso_anexo = self.anexar_arquivo_analitico(
                ultima_url["url_contabil"], 
                ultima_url["linha"],
                self.codigo_condominio_atual
            )
            
            resultado = {
                "tipo": "ultima_linha_analitico",
                "linha": ultima_url["linha"],
                "numero": ultima_url["numero"],
                "url": ultima_url["url_contabil"],
                "anexo": sucesso_anexo,
                "status": "sucesso" if sucesso_anexo else "erro_anexo"
            }
            
            self.logger.info(f"🎉 Processamento última linha concluído: {'Sucesso' if sucesso_anexo else 'Falha'}")
            return {"processamento": [resultado]}
            
        except Exception as e:
            self.logger.error(f"❌ Erro no processamento da última linha: {e}")
            return {"erro": str(e)}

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

    def run_automation(self, codigo_condominio=None, conta_contabil: str = None, data_inicial=None, data_final=None, historico=None, arquivo_caminho=None, urls_extraidas=None, instancia_bancario=None):
        """Executa o fluxo completo de automação para upload analítico.

        Args:
            codigo_condominio: Código do condomínio para upload (obrigatório)
            conta_contabil: Conta Contábil para upload
            data_inicial: Data inicial no formato DD/MM/YYYY (obrigatório)
            data_final: Data final no formato DD/MM/YYYY (obrigatório)
            historico: Texto para o campo Histórico (opcional)
            arquivo_caminho: Caminho específico do arquivo para upload (opcional)
            urls_extraidas: URLs já extraídas do bancário (opcional, para reutilização)
            instancia_bancario: Instância do bancário com driver ativo (opcional, para reutilização)
        """
        self.logger.info("📊 Iniciando automação para upload analítico no CONTABIL...")

        if not codigo_condominio:
            raise ValueError("código_condominio é obrigatório")
        if not data_inicial or not data_final:
            raise ValueError("data_inicial e data_final são obrigatórias")

        # Armazena caminho do arquivo se fornecido
        self.arquivo_caminho_customizado = arquivo_caminho

        self.logger.info(f"🏢 Condomínio: {codigo_condominio}")
        self.codigo_condominio_atual = codigo_condominio

        try:
            # Se recebeu URLs e instância do bancário, reutiliza
            if urls_extraidas and instancia_bancario:
                self.logger.info("♻️ Reutilizando sessão e URLs do upload bancário")
                self.driver = instancia_bancario.driver
                self.wait = instancia_bancario.wait
                resultado_com_urls = urls_extraidas
            else:
                # Fluxo normal: faz login e extrai URLs
                if not self.fazer_login():
                    self.logger.error("Falha no login. Abortando automação.")
                    return False

                if not self.preencher_filtros_condominio_data(codigo_condominio, conta_contabil, data_inicial, data_final, historico):
                    self.logger.error("Falha ao preencher filtros. Abortando automação.")
                    return False

                # Extrai números da tabela
                resultado_extracao = self.extrair_numeros_tabela()

                if resultado_extracao.get("erro"):
                    self.logger.error("Falha ao extrair dados da tabela.")
                    return False

                # Gera URLs Empresa
                resultado_com_urls = self.gerar_urls_empresa_dos_numeros(resultado_extracao)
            
            # Processa última linha (arquivo analítico)
            resultado_processamento = self.processar_ultima_linha(resultado_com_urls)
            
            # Adiciona resultado do processamento
            resultado_final = resultado_com_urls.copy()
            resultado_final["processamento_analitico"] = resultado_processamento
            
            # Salva resultado final
            caminho_arquivo = self.salvar_json_organizado(resultado_final, "analitico", codigo_condominio)

            self.logger.info("🎉 Automação de upload analítico concluída!")
            # Extrai informações de resultado_com_urls (que sempre existe, seja reutilizado ou extraído)
            numeros_extraidos = resultado_com_urls.get('numeros_extraidos', 0)
            urls_geradas = resultado_com_urls.get('urls_empresa_geradas', 0)
            self.logger.info(f"📊 Dados extraídos: {numeros_extraidos} números")
            self.logger.info(f"🏢 URLs Empresa: {urls_geradas} URLs")
            self.logger.info(f"💾 Arquivo salvo: {caminho_arquivo}")

            return True
            
        except Exception as e:
            self.logger.error(f"❌ Erro na automação analítica: {e}", exc_info=True)
            return False
    
    def executar_upload_completo(self, codigo_condominio=None, conta_contabil=None, data_inicial=None, data_final=None, arquivo_caminho=None, historico=None, urls_extraidas=None, instancia_bancario=None):
        """
        Método wrapper para execução completa do upload analítico com parâmetros personalizados.

        Args:
            codigo_condominio: Código do condomínio (obrigatório)
            conta_contabil: Conta contábil (opcional)
            data_inicial: Data inicial (formato DD/MM/YYYY) - obrigatório
            data_final: Data final (formato DD/MM/YYYY) - obrigatório
            arquivo_caminho: Caminho específico do arquivo - opcional
            historico: Texto para o campo Histórico - opcional
            urls_extraidas: URLs já extraídas do bancário (opcional, para reutilização)
            instancia_bancario: Instância do bancário com driver ativo (opcional, para reutilização)

        Returns:
            bool: True se sucesso, False se falha
        """
        try:
            # Validações obrigatórias
            if not codigo_condominio:
                raise ValueError("código_condominio é obrigatório")
            if not data_inicial or not data_final:
                raise ValueError("data_inicial e data_final são obrigatórias")
                
            self.logger.info(f"📊 Executando upload analítico completo para condomínio {codigo_condominio}")
            self.logger.info(f"💳 Conta contábil: {conta_contabil}")
            self.logger.info(f"📅 Período: {data_inicial} a {data_final}")
            
            # Se arquivo específico foi fornecido, define caminho customizado
            if arquivo_caminho:
                self.logger.info(f"📁 Usando arquivo específico: {arquivo_caminho}")

            # Executa a automação principal com todos os parâmetros
            return self.run_automation(
                codigo_condominio=codigo_condominio,
                conta_contabil=conta_contabil,
                data_inicial=data_inicial,
                data_final=data_final,
                historico=historico,
                arquivo_caminho=arquivo_caminho,
                urls_extraidas=urls_extraidas,
                instancia_bancario=instancia_bancario
            )
            
        except Exception as e:
            self.logger.error(f"❌ Erro no upload analítico completo: {e}", exc_info=True)
            return False
    
    def upload_analitico(self, codigo_condominio=None, conta_contabil=None):
        """
        Método simplificado para upload analítico.
        
        Args:
            codigo_condominio: Código do condomínio
            conta_contabil: Conta contábil
            
        Returns:
            bool: True se sucesso, False se falha
        """
        return self.executar_upload_completo(codigo_condominio, conta_contabil)

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("📊 SISTEMA CONTABIL - UPLOAD ANALÍTICO")
    print("="*50)
    print("🔄 Iniciando automação de upload analítico...")
    print("="*50)
    
    automacao = AccountingUploadAnalitico()
    try:
        sucesso = automacao.run_automation()
        if sucesso:
            print("\n🎉 Automação de upload analítico concluída com sucesso!")
            print("📊 Verifique os arquivos JSON gerados na pasta logs/analise_json/")
            print("⏱️ O navegador ficará aberto por 5 segundos para verificação.")
            time.sleep(5)
        else:
            print("\n❌ Automação de upload analítico falhou!")
    except Exception as e:
        print(f"\n💥 Erro durante a automação: {e}")
    finally:
        automacao.fechar()
        print("✅ Automação finalizada.")