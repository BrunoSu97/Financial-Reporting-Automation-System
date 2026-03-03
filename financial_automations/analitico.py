import os
import time
import glob
import shutil
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from .consulta_api import CondominiosAPI
from utils.robot_config_reader import robot_config

# Sobrescrevendo input para evitar pausas indesejadas
def input(*args, **kwargs):
    """Versão modificada de input que não pausa"""
    if args:
        print(f"[AUTO] {args[0]} - Continuando automaticamente...")
    return ""

# Armazenar o input original caso seja necessário
_original_input = __builtins__['input'] if isinstance(__builtins__, dict) else __builtins__.input
from selenium.webdriver.common.keys import Keys
from dotenv import load_dotenv

class FinancialAutomacaoAnalitico:
    def __init__(self):
        """Inicializa a automação do FINANCEIRO para Relatório Analítico"""
        # Carrega as variáveis de ambiente
        load_dotenv()
        
        # Credenciais do arquivo .env
        self.usuario = os.getenv('FINANCIAL_USUARIO')
        self.senha = os.getenv('FINANCIAL_SENHA')
        self.codigo_seguranca = os.getenv('FINANCIAL_CODIGO_SEGURANCA')
        
        # URLs do sistema
        self.url_login = "http://sistema-financeiro.empresa.com.br/"
        self.url_rel_folha = "http://sistema-financeiro.empresa.com.br/folha/rel_folha.jsf"
        
        # Configurar pasta de arquivos - aponta para a pasta raiz do projeto
        self.pasta_projeto = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Sobe um nível para sair de financial_automations/
        self.pasta_arquivos = os.path.join(self.pasta_projeto, "arquivos")
        
        # Criar pasta arquivos se não existir
        if not os.path.exists(self.pasta_arquivos):
            os.makedirs(self.pasta_arquivos)
            print(f"✓ Pasta 'arquivos' criada em: {self.pasta_arquivos}")
        
        # Criar subpasta analitico se não existir
        self.pasta_analitico = os.path.join(self.pasta_arquivos, "analitico")
        if not os.path.exists(self.pasta_analitico):
            os.makedirs(self.pasta_analitico)
            print(f"✓ Pasta 'analitico' criada em: {self.pasta_analitico}")
        
        # Configurações do Chrome
        self.chrome_options = Options()
        # Remova o comentário da linha abaixo se quiser executar sem interface gráfica
        # self.chrome_options.add_argument('--headless')
        
        # Configurações de download
        prefs = {
            "download.default_directory": self.pasta_arquivos,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True,
            "plugins.always_open_pdf_externally": True  # Para forçar download de PDFs
        }
        
        self.chrome_options.add_experimental_option("prefs", prefs)
        self.chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        self.chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        self.chrome_options.add_experimental_option('useAutomationExtension', False)
        
        # Lista de arquivos para limpeza após fechamento da automação
        self.arquivos_para_limpeza = []
        
        # Inicializar driver e wait
        self.driver = None
        self.wait = None
        self.condominios_api = CondominiosAPI()
        
    def processar_todos_condominios(self, mes=None, ano=None, numero_relatorio=None, instrucao_selecao=None, autonomo=False, drive_compartilhado_id_upload=None,
                                     condominios_usar_mes_atual=None, condominios_excluir=None, base_folder_name='RELATORIOS-FINANCEIROS'):
        """
        Processa relatórios analíticos para todos os condomínios ativos

        Args:
            mes: Mês para processamento
            ano: Ano para processamento
            numero_relatorio: Número do relatório
            instrucao_selecao: Instrução SQL customizada
            autonomo: Se True, nomeia arquivo apenas com código
            drive_compartilhado_id_upload: ID do drive compartilhado
            condominios_usar_mes_atual: Lista de condomínios que devem usar mês atual (ex: ["6"])
            condominios_excluir: Lista de condomínios a excluir do lote (ex: ["19", "43", "497", "498", "501"])
            base_folder_name: Nome da pasta base no Google Drive (padrão: 'RELATORIOS-FINANCEIROS')
        """
        try:
            print("=== Processando todos os condomínios ===")
            condominios = self.condominios_api.obter_lista_condominios()

            if not condominios:
                print("✗ Nenhum condomínio ativo encontrado")
                return False

            print(f"✓ {len(condominios)} condomínios encontrados")

            # Filtrar condomínios excluídos
            condominios_filtrados, excluidos = robot_config.filtrar_condominios_para_lote(
                condominios,
                condominios_excluir
            )

            if excluidos:
                print(f"✓ {len(condominios_filtrados)} condomínios serão processados")
                print(f"   ({len(excluidos)} excluídos: processar individualmente)")
            else:
                print(f"✓ {len(condominios_filtrados)} condomínios serão processados")

            sucesso_total = 0
            falhas_detalhadas = []  # Rastreia condomínios com arquivo analítico faltando

            for condominio in condominios_filtrados:
                codigo = condominio['codigo']
                nome = condominio['nome']

                print(f"\n--- Processando Condomínio {codigo} - {nome} ---")

                # Obter mês correto considerando exceções
                mes_para_usar = robot_config.obter_mes_para_condominio(
                    codigo,
                    mes,
                    condominios_usar_mes_atual
                )

                sucesso = self.processar_condominio_individual(
                    codigo_condominio=codigo,
                    mes=mes_para_usar,
                    ano=ano,
                    numero_relatorio=numero_relatorio,
                    instrucao_selecao=instrucao_selecao,
                    autonomo=autonomo,
                    drive_compartilhado_id_upload=drive_compartilhado_id_upload,
                    base_folder_name=base_folder_name
                )

                if sucesso:
                    sucesso_total += 1
                    print(f"✓ Condomínio {codigo} processado com sucesso")
                else:
                    print(f"✗ Erro ao processar condomínio {codigo}")

            print(f"\n=== Resumo Final ===")
            print(f"Total de condomínios: {len(condominios)}")
            print(f"Excluídos: {len(excluidos)}")
            print(f"Processados: {len(condominios_filtrados)}")
            print(f"Sucessos: {sucesso_total}")
            print(f"Falhas: {len(condominios_filtrados) - sucesso_total}")

            return sucesso_total == len(condominios_filtrados)

        except Exception as e:
            print(f"✗ Erro ao processar todos os condomínios: {e}")
            return False
    
    def processar_condominio_individual(self, codigo_condominio, mes=None, ano=None, executar_ahreas=False, numero_relatorio=None, instrucao_selecao=None, base_folder_name='RELATORIOS-FINANCEIROS', autonomo=False, drive_compartilhado_id_upload=None):
        """Processa relatório analítico para um condomínio específico"""
        try:
            # Log início da automação
            print(f"[ANALITICO] INÍCIO - Condomínio {codigo_condominio} - Período: {mes}/{ano}")

            # Obter dados do condomínio
            condominio = self.condominios_api.consultar_individual(codigo_condominio)
            if not condominio:
                print(f"✗ Condomínio {codigo_condominio} não encontrado")
                return False

            nome_condominio = condominio.get('nome', f'Condominio_{codigo_condominio}')
            print(f"Processando: {nome_condominio} (Código: {codigo_condominio})")
            
            # Executar o relatório completo
            # Substitui {codigo_condominio} pelo valor real, se presente em instrucao_selecao
            instrucao_final = instrucao_selecao
            if instrucao_selecao and '{codigo_condominio}' in str(instrucao_selecao):
                instrucao_final = str(instrucao_selecao).replace('{codigo_condominio}', str(codigo_condominio))

            sucesso = self.executar_relatorio_completo(
                mes=mes,
                ano=ano,
                codigo_condominio=codigo_condominio,
                executar_ahreas=executar_ahreas,
                numero_relatorio=numero_relatorio,
                instrucao_selecao=instrucao_final,
                base_folder_name=base_folder_name,
                autonomo=autonomo,
                drive_compartilhado_id_upload=drive_compartilhado_id_upload
            )

            print(f"[ANALITICO] FIM - Condomínio {codigo_condominio} - {'SUCESSO ✓' if sucesso else 'FALHA ✗'}")
            return sucesso

        except Exception as e:
            print(f"✗ Erro ao processar condomínio {codigo_condominio}: {e}")
            print(f"[ANALITICO] FIM - Condomínio {codigo_condominio} - FALHA ✗")
            return False
    
    def obter_nome_arquivo(self, codigo_condominio, autonomo=False):
        """Gera o nome do arquivo baseado no código do condomínio
        
        Args:
            codigo_condominio: Código do condomínio
            autonomo: Se True, nomeia apenas com o código (ex: "19.pdf")
                     Se False, usa formato padrão (ex: "analitico_19.pdf")
        """
        if autonomo:
            return f"{codigo_condominio}.pdf"
        else:
            return f"analitico_{codigo_condominio}.pdf"
        
    def executar_relatorio_completo(self, mes=None, ano=None, codigo_condominio=None, executar_ahreas=False, numero_relatorio=None, instrucao_selecao=None, base_folder_name='RELATORIOS-FINANCEIROS', autonomo=False, drive_compartilhado_id_upload=None):
        """Executa todo o processo de automação incluindo download do relatório"""
        print("=== INICIANDO AUTOMAÇÃO FINANCEIRO - RELATÓRIO ANALÍTICO COMPLETO ===")
        
        try:
            # Executar automação completa com código do condomínio
            sucesso = self.executar_automacao_completa(
                mes=mes,
                ano=ano,
                numero_relatorio=numero_relatorio,
                codigo_condominio=codigo_condominio,
                instrucao_selecao=instrucao_selecao,
                base_folder_name=base_folder_name,
                autonomo=autonomo,
                drive_compartilhado_id_upload=drive_compartilhado_id_upload
            )
            
            if sucesso:
                nome_arquivo = self.obter_nome_arquivo(codigo_condominio, autonomo) if codigo_condominio else "analitico_19.pdf"
                print(f"✓ Arquivo salvo como: arquivos/analitico/{nome_arquivo}")
                print("=== AUTOMAÇÃO CONCLUÍDA COM SUCESSO ===")
                return True
            else:
                print("✗ Erro na automação")
                return False
            
        except Exception as e:
            print(f"✗ Erro na automação: {e}")
            return False
        
    def iniciar_navegador(self):
        """Inicia o navegador Chrome"""
        try:
            print("=== INICIANDO AUTOMAÇÃO FINANCEIRO - RELATÓRIO ANALÍTICO ===")
            print()
            self.driver = webdriver.Chrome(options=self.chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.wait = WebDriverWait(self.driver, 10)
            print("✓ Navegador iniciado com sucesso")
            return True
        except Exception as e:
            print(f"✗ Erro ao iniciar navegador: {e}")
            return False
    
    def fazer_login(self):
        """Realiza o login no sistema financeiro"""
        try:
            # Acessar página de login
            print(f"Acessando: {self.url_login}")
            self.driver.get(self.url_login)
            self.wait.until(EC.presence_of_element_located((By.XPATH, '//*[@id="idForm:NomeUsuario"]')))
            print("✓ Site carregado com sucesso")
            
            # Valida se as credenciais foram carregadas
            if not all([self.usuario, self.senha, self.codigo_seguranca]):
                print("✗ Credenciais não encontradas no arquivo .env")
                print("Por favor, configure FINANCIAL_USUARIO, FINANCIAL_SENHA e FINANCIAL_CODIGO_SEGURANCA no arquivo .env")
                return False
            
            # Aguardar e preencher usuário
            campo_usuario = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, '//*[@id="idForm:NomeUsuario"]'))
            )
            campo_usuario.clear()
            campo_usuario.send_keys(self.usuario)
            print("✓ Usuário preenchido")
            
            # Aguardar e preencher senha
            campo_senha = self.driver.find_element(By.XPATH, '//*[@id="idForm:Senha"]')
            campo_senha.clear()
            campo_senha.send_keys(self.senha)
            print("✓ Senha preenchida")
            
            # Aguardar e preencher código de segurança
            campo_codigo = self.driver.find_element(By.XPATH, '//*[@id="idForm:CodigoSeguranca"]')
            campo_codigo.clear()
            campo_codigo.send_keys(self.codigo_seguranca)
            print("✓ Código de segurança preenchido")
            
            # Aguarda um momento antes de clicar no botão
            time.sleep(0.5)
            
            # Clicar no botão de login
            botao_login = self.driver.find_element(
                By.XPATH, '//*[@id="idForm:j_id_jsp_1674443494_7_body"]/table[2]/tbody/tr/td[3]/input'
            )
            botao_login.click()
            print("✓ Botão de login clicado")
            
            # Aguardar o login ser processado
            print("Aguardando processamento do login...")
            time.sleep(3)
            
            # Verificar se o login foi bem-sucedido
            current_url = self.driver.current_url
            if current_url != self.url_login:
                print("✓ Login realizado com sucesso!")
                return True
            else:
                print("✗ Erro no login - verifique as credenciais")
                return False
                
        except Exception as e:
            print(f"✗ Erro durante o login: {e}")
            return False
    
    def navegar_e_aguardar_relatorio_folha(self):
        """
        Navega para a página de relatórios de folha e aguarda apenas os campos essenciais ficarem prontos.
        Mais simples e direto, focando no que realmente importa para automação.
        """
        try:
            print(f"Navegando para: {self.url_rel_folha}")
            self.driver.get(self.url_rel_folha)
            print("Aguardando campos essenciais da página de relatórios...")
            elementos_essenciais = [
                '//*[@id="form1:mesBase"]',  # Campo mês
                '//*[@id="form1:anoBase"]',  # Campo ano
            ]
            for xpath in elementos_essenciais:
                try:
                    self.wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
                except Exception as e:
                    print(f"⚠️ Elemento não encontrado imediatamente: {xpath} - {e}")
            # Opcional: Verifica se está na página correta
            if "rel_folha.jsf" in self.driver.current_url:
                print("✓ Campos essenciais carregados e página correta!")
                return True
            else:
                print(f"⚠️ Campos carregados, mas URL inesperada: {self.driver.current_url}")
                return False
        except Exception as e:
            print(f"✗ Erro ao navegar/aguardar campos essenciais: {e}")
            return False
    
    def preencher_campos_relatorio(self, mes=None, ano=None, numero_relatorio=None, codigo_condominio=None, instrucao_selecao=None, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id_upload=None):
        """
        Preenche os campos do relatório analítico
        
        Args:
            mes: Mês desejado (padrão: "07")
            ano: Ano desejado (padrão: ano atual)
            numero_relatorio: Número do relatório (padrão: "1")
            codigo_condominio: Código do condomínio para gerar instrução SQL automática
            
        Funcionalidades:
            - Preenche campos: relatório, mês, ano
            - Clica no botão "Seleciona Colaborador"
            - Preenche instrução SQL: f"empresa={codigo_condominio} AND tipo_mao_obra=1"
            - Clica no botão "Seleções OK" para confirmar
        """
        try:
            print("Preenchendo campos do relatório analítico...")
            print(f"[DEBUG] Parâmetro numero_relatorio recebido: {numero_relatorio} (tipo: {type(numero_relatorio).__name__})")

            # CORREÇÃO GLOBAL: Garantir que base_folder_name sempre existe
            if 'base_folder_name' not in locals():
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] preencher_campos_relatorio: base_folder_name não estava definido, usando padrão")
            elif base_folder_name is None:
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] preencher_campos_relatorio: base_folder_name era None, usando padrão")

            print(f"[INFO] Analítico usando base_folder_name: {base_folder_name}")

            # Definir valores padrão seguindo o padrão da relação bancária
            if numero_relatorio is None:
                numero_relatorio = "1"  # Valor padrão igual ao bancário
                print(f"[DEBUG] numero_relatorio era None, usando padrão: {numero_relatorio}")
            else:
                # Garantir que numero_relatorio seja string
                numero_relatorio = str(numero_relatorio)
                print(f"[DEBUG] numero_relatorio convertido para string: {numero_relatorio}")

            # Mês e ano sempre vêm dos parâmetros recebidos
            mes_para_usar = str(mes) if mes is not None else ''
            ano_para_usar = str(ano) if ano is not None else ''
            print(f"Valores a serem preenchidos - Relatório: {numero_relatorio}, Mês: {mes_para_usar}, Ano: {ano_para_usar}")
            
            # Aguarda a página carregar completamente antes de começar
            print("Aguardando página carregar completamente...")
            time.sleep(1)
            
            # 1º - Campo do mês
            print("1º Passo: Preenchendo campo do mês...")
            try:
                campo_mes = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1:mesBase"]'))
                )
                # Clica, limpa
                campo_mes.click()
                time.sleep(0.2)
                campo_mes.clear()
                print("✓ Campo mês limpo")
                time.sleep(0.5)
                
                # Relocate o elemento após limpeza
                campo_mes_novo = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1:mesBase"]'))
                )
                campo_mes_novo.click()
                time.sleep(0.5)
                
                # Estratégia alternativa: usar send_keys com Ctrl+A antes
                campo_mes_novo.send_keys(Keys.CONTROL + "a")  # Seleciona tudo
                time.sleep(0.5)
                campo_mes_novo.send_keys(Keys.DELETE)  # Deleta
                time.sleep(0.5)
                campo_mes_novo.send_keys(mes_para_usar)  # Preenche
                
                print(f"✓ Campo mês preenchido com: {mes_para_usar}")
                time.sleep(1)
            except Exception as e:
                print(f"✗ Erro ao preencher campo mês: {e}")
                print("Tentando estratégia JavaScript para campo mês...")
                try:
                    script = f"""
                    // Estratégia específica para campo mês
                    var campo = document.getElementById('form1:mesBase');
                    
                    // Se não encontrar por ID, tenta outras abordagens
                    if (!campo) {{
                        var inputs = document.querySelectorAll('input[name*="mes"], input[id*="mes"]');
                        if (inputs.length > 0) {{
                            campo = inputs[0];
                        }}
                    }}
                    
                    if (campo) {{
                        campo.focus();
                        campo.value = '';
                        campo.value = '{mes_para_usar}';
                        campo.dispatchEvent(new Event('input'));
                        campo.dispatchEvent(new Event('change'));
                        campo.dispatchEvent(new Event('blur'));
                        return 'SUCCESS';
                    }} else {{
                        return 'FIELD_NOT_FOUND';
                    }}
                    """
                    result = self.driver.execute_script(script)
                    if result == 'SUCCESS':
                        print(f"✓ Campo mês preenchido via JavaScript com: {mes_para_usar}")
                    else:
                        print(f"✗ Erro JavaScript: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript: {e2}")
                    return False
            
            # 2º - Campo do ano (SIMPLIFICADO)
            print("2º Passo: Preenchendo campo do ano...")
            try:
                # Localiza o campo
                campo_ano = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr[2]/td[2]/input'))
                )

                # Clica, seleciona tudo e substitui (tudo numa sequência)
                campo_ano.click()
                time.sleep(0.3)
                campo_ano.send_keys(Keys.CONTROL + "a")  # Seleciona todo o conteúdo
                time.sleep(0.2)
                campo_ano.send_keys(str(ano_para_usar))  # Substitui diretamente
                time.sleep(0.5)

                # Verificação única
                valor_atual = campo_ano.get_attribute("value")
                if valor_atual == str(ano_para_usar):
                    print(f"✓ Campo ano preenchido corretamente: {ano_para_usar}")
                else:
                    print(f"⚠️ Campo ano com valor incorreto: '{valor_atual}'. Tentando corrigir via JavaScript...")
                    # Fallback JavaScript
                    script = f"""
                    var campo = document.evaluate('//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr[2]/td[2]/input',
                                                   document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (campo) {{
                        campo.value = '{ano_para_usar}';
                        campo.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        return 'SUCCESS';
                    }}
                    return 'FIELD_NOT_FOUND';
                    """
                    result = self.driver.execute_script(script)
                    if result == 'SUCCESS':
                        print(f"✓ Campo ano corrigido via JavaScript: {ano_para_usar}")
                    else:
                        print(f"✗ Não foi possível preencher campo ano")
                        return False

                time.sleep(0.5)
            except Exception as e:
                print(f"✗ Erro ao preencher campo ano: {e}")
                print("Tentando estratégia JavaScript...")

                try:
                    script = f"""
                    var campo = document.evaluate('//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr[2]/td[2]/input',
                                                   document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (campo) {{
                        campo.focus();
                        campo.value = '{ano_para_usar}';
                        campo.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        campo.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        campo.blur();
                        return 'SUCCESS';
                    }}
                    return 'FIELD_NOT_FOUND';
                    """
                    result = self.driver.execute_script(script)

                    if result == 'SUCCESS':
                        print(f"✓ Campo ano preenchido via JavaScript: {ano_para_usar}")
                    else:
                        print(f"✗ Campo ano não encontrado")
                        return False

                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript: {e2}")
                    return False
            
            # 3º - Campo de relatório
            print("3º Passo: Preenchendo campo de relatório...")
            try:
                campo_relatorio = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input'))
                )
                # Clica, limpa
                campo_relatorio.click()
                time.sleep(0.2)
                campo_relatorio.clear()
                print("✓ Campo relatório limpo")
                time.sleep(0.5)
                
                # Relocate o elemento após limpeza
                campo_relatorio_novo = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input'))
                )
                campo_relatorio_novo.click()
                time.sleep(0.2)
                
                # Estratégia robusta: usar Ctrl+A e depois preencher
                campo_relatorio_novo.send_keys(Keys.CONTROL + "a")  # Seleciona tudo
                time.sleep(0.2)
                campo_relatorio_novo.send_keys(Keys.DELETE)  # Deleta
                time.sleep(0.2)
                campo_relatorio_novo.send_keys(numero_relatorio)  # Preenche
                
                print(f"✓ Campo relatório preenchido com: {numero_relatorio}")
                
                # Verificação adicional: confirma se o valor foi realmente preenchido
                valor_atual = campo_relatorio_novo.get_attribute("value")
                if valor_atual == numero_relatorio:
                    print("✓ Verificação: Campo relatório confirmado com valor correto")
                else:
                    print(f"⚠️ Verificação: Campo relatório contém '{valor_atual}', esperado '{numero_relatorio}'. Tentando corrigir...")
                    # Tentativa adicional com JavaScript
                    script = f"""
                    var campo = document.evaluate('//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (campo) {{
                        campo.focus();
                        campo.value = '{numero_relatorio}';
                        campo.dispatchEvent(new Event('input'));
                        campo.dispatchEvent(new Event('change'));
                        return 'CORRECTED';
                    }} else {{
                        return 'FIELD_NOT_FOUND';
                    }}
                    """
                    result = self.driver.execute_script(script)
                    if result == 'CORRECTED':
                        print(f"✓ Campo relatório corrigido via JavaScript com: {numero_relatorio}")
                
                # Clica fora do campo para processar
                print("Clicando fora do campo para atualizar a página...")
                ActionChains(self.driver).move_to_element(campo_relatorio_novo).click().perform()
                time.sleep(0.5)
                # Simula Tab para sair do campo
                campo_relatorio_novo.send_keys(Keys.TAB)
                print("Aguardando página processar a mudança...")
                time.sleep(1)
                print("✓ Campo relatório processado e página atualizada")
                
            except Exception as e:
                print(f"✗ Erro ao preencher campo relatório: {e}")
                # Estratégia JavaScript como fallback
                try:
                    print("Tentando estratégia JavaScript para campo relatório...")
                    script = f"""
                    var campo = document.evaluate('//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (campo) {{
                        campo.focus();
                        campo.value = '';
                        campo.value = '{numero_relatorio}';
                        campo.dispatchEvent(new Event('input'));
                        campo.dispatchEvent(new Event('change'));
                        campo.dispatchEvent(new Event('blur'));
                        return 'SUCCESS';
                    }} else {{
                        return 'FIELD_NOT_FOUND';
                    }}
                    """
                    result = self.driver.execute_script(script)
                    if result == 'SUCCESS':
                        print(f"✓ Campo relatório preenchido via JavaScript com: {numero_relatorio}")
                        
                        # Executa clique fora via JavaScript também
                        click_script = """
                        document.body.click();
                        """
                        self.driver.execute_script(click_script)
                        print("✓ Clique fora executado via JavaScript")
                        time.sleep(1)
                    else:
                        print(f"✗ Erro JavaScript: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript: {e2}")
                    return False
            
            # 4º - Clicar no botão "Seleciona Colaborador"
            print("4º Passo: Clicando no botão 'Seleciona Colaborador'...")
            try:
                botao_seleciona = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[1]/td/input'))
                )
                botao_seleciona.click()
                print("✓ Botão 'Seleciona Colaborador' clicado com sucesso!")
                
                # Aguarda a nova página/modal carregar
                time.sleep(1)
                
            except Exception as e:
                print(f"✗ Erro ao clicar no botão 'Seleciona Colaborador': {e}")
                print("Tentando estratégia JavaScript...")
                try:
                    script = """
                    var botao = document.evaluate('//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[1]/td/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (botao) {
                        botao.click();
                        return 'SUCCESS';
                    }
                    return 'BUTTON_NOT_FOUND';
                    """
                    result = self.driver.execute_script(script)
                    if result == 'SUCCESS':
                        print("✓ Botão 'Seleciona Colaborador' clicado via JavaScript!")
                        time.sleep(1)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão: {e2}")
                    return False
            
            # 5º - Preencher campo "Instrução de Seleção"
            print("5º Passo: Preenchendo campo 'Instrução de Seleção'...")
            try:
                campo_instrucao = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="idForm:sqlInf"]'))
                )
                campo_instrucao.click()
                time.sleep(0.2)
                campo_instrucao.clear()
                # Preenche com a instrução recebida via parâmetro ou gera padrão automático
                if instrucao_selecao is not None:
                    instrucao_sql = instrucao_selecao
                else:
                    # Gerar instrução padrão baseada no código do condomínio
                    instrucao_sql = f"empresa={codigo_condominio} AND tipo_mao_obra=1" if codigo_condominio else ''
                campo_instrucao.send_keys(instrucao_sql)
                print(f"✓ Campo 'Instrução de Seleção' preenchido com: {instrucao_sql}")
                time.sleep(0.5)
            except Exception as e:
                print(f"✗ Erro ao preencher campo 'Instrução de Seleção': {e}")
                print("Tentando estratégia JavaScript...")
                try:
                    # Gerar instrução SQL (mesma lógica do bloco anterior)
                    if instrucao_selecao is not None:
                        instrucao_sql = instrucao_selecao
                    else:
                        # Gerar instrução padrão baseada no código do condomínio
                        instrucao_sql = f"empresa={codigo_condominio} AND tipo_mao_obra=1" if codigo_condominio else ''
                    script = f"""
                    var campo = document.getElementById('idForm:sqlInf');
                    if (campo) {{
                        campo.focus();
                        campo.value = '';
                        campo.value = '{instrucao_sql}';
                        campo.dispatchEvent(new Event('input'));
                        campo.dispatchEvent(new Event('change'));
                        return 'SUCCESS';
                    }}
                    return 'FIELD_NOT_FOUND';
                    """
                    result = self.driver.execute_script(script)
                    if result == 'SUCCESS':
                        print(f"✓ Campo 'Instrução de Seleção' preenchido via JavaScript com: {instrucao_sql}")
                        time.sleep(0.5)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o campo: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para instrução: {e2}")
                    return False
            
            # 6º - Clicar no botão "Seleções OK"
            print("6º Passo: Clicando no botão 'Seleções OK'...")
            try:
                botao_selecoes_ok = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="idForm"]/center/table[1]/tfoot/tr/td/table/tbody/tr/td[6]/input'))
                )
                botao_selecoes_ok.click()
                print("✓ Botão 'Seleções OK' clicado com sucesso!")
                
                # Aguarda o processamento da seleção
                time.sleep(1)
                
            except Exception as e:
                print(f"✗ Erro ao clicar no botão 'Seleções OK': {e}")
                print("Tentando estratégia JavaScript...")
                try:
                    script = """
                    var botao = document.evaluate('//*[@id="idForm"]/center/table[1]/tfoot/tr/td/table/tbody/tr/td[6]/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (botao) {
                        botao.click();
                        return 'SUCCESS';
                    }
                    return 'BUTTON_NOT_FOUND';
                    """
                    result = self.driver.execute_script(script)
                    if result == 'SUCCESS':
                        print("✓ Botão 'Seleções OK' clicado via JavaScript!")
                        time.sleep(1)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão 'Seleções OK': {e2}")
                    return False
            
            # 7º - Clicar no botão "Inicia Relatório"
            print("7º Passo: Clicando no botão 'Inicia Relatório'...")
            try:
                botao_inicia_relatorio = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[6]/td/input'))
                )
                botao_inicia_relatorio.click()
                print("✓ Botão 'Inicia Relatório' clicado com sucesso!")
                
                # Aguarda o processamento do relatório
                time.sleep(2)
                
            except Exception as e:
                print(f"✗ Erro ao clicar no botão 'Inicia Relatório': {e}")
                # Estratégia JavaScript como fallback
                try:
                    print("Tentando estratégia JavaScript para botão 'Inicia Relatório'...")
                    script = """
                    var botao = document.evaluate('//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[6]/td/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (botao) {
                        botao.click();
                        return 'CLICKED';
                    } else {
                        return 'NOT_FOUND';
                    }
                    """
                    result = self.driver.execute_script(script)
                    if result == 'CLICKED':
                        print("✓ Botão 'Inicia Relatório' clicado via JavaScript!")
                        time.sleep(2)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão 'Inicia Relatório': {e2}")
                    return False
            
            # 8º - Aguardar e clicar no botão de download (imagem)
            print("8º Passo: Aguardando botão de download aparecer...")
            try:
                # Aguarda o botão de download aparecer (pode demorar)
                botao_download = self.wait_long.until(
                    EC.element_to_be_clickable((By.XPATH, '/html/body/center/table/tbody/tr[1]/td/form/center/table[4]/tbody/tr/td[2]/table/tbody/tr[7]/td/a/img'))
                )
                print("✓ Botão de download encontrado!")
                
                botao_download.click()
                print("✓ Botão de download clicado - iniciando download do arquivo...")
                
                # Aguarda o download começar
                time.sleep(3)
                
            except Exception as e:
                print(f"✗ Erro ao clicar no botão de download: {e}")
                # Estratégia JavaScript como fallback
                try:
                    print("Tentando estratégia JavaScript para botão de download...")
                    script = """
                    var botao = document.evaluate('/html/body/center/table/tbody/tr[1]/td/form/center/table[4]/tbody/tr/td[2]/table/tbody/tr[7]/td/a/img', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (botao) {
                        botao.click();
                        return 'CLICKED';
                    } else {
                        return 'NOT_FOUND';
                    }
                    """
                    result = self.driver.execute_script(script)
                    if result == 'CLICKED':
                        print("✓ Botão de download clicado via JavaScript!")
                        time.sleep(3)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão de download: {e2}")
                    return False
            
            print("✅ AUTOMAÇÃO COMPLETA COM DOWNLOAD!")
            print("✓ Campo mês preenchido!")
            print("✓ Campo ano preenchido!")
            print("✓ Campo relatório preenchido!")
            print("✓ Botão 'Seleciona Colaborador' clicado!")
            print("✓ Instrução de seleção configurada!")
            print("✓ Botão 'Seleções OK' clicado!")
            print("✓ Botão 'Inicia Relatório' clicado!")
            print("✓ Download do arquivo iniciado!")
            print(f"Valores preenchidos: Relatório ({numero_relatorio}), Mês ({mes_para_usar}), Ano ({ano_para_usar})")
            print(f"Instrução SQL: {instrucao_sql}")
            print("Automação finalizada - arquivo sendo baixado...")
            return True
            
        except Exception as e:
            print(f"✗ Erro ao preencher campos do relatório: {e}")
            return False
    
    def encontrar_arquivo_baixado(self):
        """Encontra arquivos baixados recentemente na pasta de downloads"""
        try:
            # Procura por arquivos PDF, HTML ou outros formatos comuns de relatório
            # Inclui também arquivos .crdownload (downloads incompletos do Chrome)
            padroes = ['*.pdf', '*.html', '*.htm', '*.xls', '*.xlsx', '*.crdownload', '*']
            arquivos_encontrados = []
            
            for padrao in padroes:
                arquivos = glob.glob(os.path.join(self.pasta_arquivos, padrao))
                arquivos_encontrados.extend(arquivos)
            
            if arquivos_encontrados:
                # Filtra arquivos dos últimos 5 minutos
                agora = time.time()
                arquivos_recentes = [f for f in arquivos_encontrados if agora - os.path.getmtime(f) < 300]
                
                if arquivos_recentes:
                    # Ordena por data de modificação (mais recente primeiro)
                    arquivos_recentes.sort(key=os.path.getmtime, reverse=True)
                    print(f"✓ Arquivo encontrado: {os.path.basename(arquivos_recentes[0])}")
                    return arquivos_recentes
            
            # Procura também na pasta Downloads do usuário como fallback
            pasta_downloads = os.path.join(os.path.expanduser("~"), "Downloads")
            for padrao in padroes:
                arquivos = glob.glob(os.path.join(pasta_downloads, padrao))
                if arquivos:
                    # Filtra arquivos dos últimos 5 minutos
                    agora = time.time()
                    arquivos_recentes = [f for f in arquivos if agora - os.path.getmtime(f) < 300]
                    if arquivos_recentes:
                        arquivos_recentes.sort(key=os.path.getmtime, reverse=True)
                        # Move o arquivo para a pasta arquivos
                        arquivo_origem = arquivos_recentes[0]
                        arquivo_destino = os.path.join(self.pasta_arquivos, os.path.basename(arquivo_origem))
                        shutil.move(arquivo_origem, arquivo_destino)
                        return [arquivo_destino]
            
            return []
                
        except Exception as e:
            print(f"✗ Erro ao procurar arquivo baixado: {e}")
            return []
    
    def gerenciar_arquivo_baixado(self, codigo_condominio=None, mes=None, ano=None, base_folder_name='RELATORIOS-FINANCEIROS', autonomo=False, drive_compartilhado_id_upload=None):
        """Gerencia o arquivo baixado, movendo para a pasta correta, verificando se está em branco e fazendo upload para Google Drive."""
        try:
            # CORREÇÃO GLOBAL: Garantir que base_folder_name sempre existe
            if 'base_folder_name' not in locals():
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] gerenciar_arquivo_baixado analítico: base_folder_name não estava definido, usando padrão")
            elif base_folder_name is None:
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] gerenciar_arquivo_baixado analítico: base_folder_name era None, usando padrão")
            
            print("📁 Procurando arquivo baixado...")
            arquivos_encontrados = self.encontrar_arquivo_baixado()
            if not arquivos_encontrados:
                print("✗ Nenhum arquivo foi baixado ou download não completou.")
                return False

            arquivo_origem = arquivos_encontrados[0]
            tamanho_arquivo = os.path.getsize(arquivo_origem)
            print(f"ℹ️ Arquivo encontrado: {os.path.basename(arquivo_origem)}, Tamanho: {tamanho_arquivo} bytes")

            nome_arquivo_final = self.obter_nome_arquivo(codigo_condominio, autonomo) if codigo_condominio else "analitico_19.pdf"

            # VERIFICA SE O ARQUIVO ESTÁ EM BRANCO
            if tamanho_arquivo <= 1024:
                print("⚠️ ARQUIVO PARECE ESTAR EM BRANCO (<= 1KB).")
                print(f"[ANALITICO] Arquivo em branco detectado: {nome_arquivo_final}")

                pasta_destino = os.path.join(self.pasta_arquivos, "arquivos_em_branco")
                if not os.path.exists(pasta_destino):
                    os.makedirs(pasta_destino)

                # Adiciona prefixo para diferenciar a origem do arquivo em branco
                caminho_final = os.path.join(pasta_destino, f"ANALITICO_{nome_arquivo_final}")
                print(f"↪️  Movendo para revisão em: {caminho_final}")
                if os.path.exists(caminho_final):
                    os.remove(caminho_final)
                shutil.move(arquivo_origem, caminho_final)

                # Adiciona à lista de limpeza para remover após fechamento
                self.arquivos_para_limpeza.append(caminho_final)
                print(f"📋 Arquivo em branco adicionado para limpeza: {os.path.basename(caminho_final)}")

                return False # Indica falha, pois o arquivo principal não é válido
            else:
                # ARQUIVO VÁLIDO
                print("✓ Arquivo válido (> 1KB).")
                pasta_destino = os.path.join(self.pasta_arquivos, "analitico")
                if not os.path.exists(pasta_destino):
                    os.makedirs(pasta_destino)

                caminho_final = os.path.join(pasta_destino, nome_arquivo_final)
                print(f"↪️  Movendo para: {caminho_final}")
                if os.path.exists(caminho_final):
                    os.remove(caminho_final)
                shutil.move(arquivo_origem, caminho_final)

                # Log arquivo processado
                tamanho_kb = tamanho_arquivo / 1024
                print(f"[ANALITICO] Arquivo processado: {nome_arquivo_final} ({tamanho_kb:.2f} KB)")

                # UPLOAD PARA GOOGLE DRIVE
                print("☁️  Iniciando upload para Google Drive...")
                try:
                    from .google_drive_upload import upload_arquivo_wise
                    from datetime import datetime

                    # Usar parâmetros recebidos ou valores padrão
                    if mes and ano:
                        # Garantir que mes e ano sejam inteiros
                        try:
                            mes_int = int(mes) if isinstance(mes, str) else mes
                            ano_int = int(ano) if isinstance(ano, str) else ano
                            date_string = f"{mes_int:02d}/{ano_int}"
                        except (ValueError, TypeError):
                            # Se falhar conversão, usar data atual
                            now = datetime.now()
                            date_string = f"{now.month:02d}/{now.year}"
                            print(f"[INFO] Erro ao converter mes/ano, usando data atual: {date_string}")
                    else:
                        # Usa mês/ano atual se não fornecido
                        now = datetime.now()
                        date_string = f"{now.month:02d}/{now.year}"

                    upload_resultado = upload_arquivo_wise(
                        file_path=caminho_final,
                        condominio_code=codigo_condominio,
                        file_type="analitico",
                        date_string=date_string,
                        base_folder_name=base_folder_name,
                        drive_compartilhado_id=drive_compartilhado_id_upload
                    )

                    if upload_resultado and upload_resultado.get('success'):
                        print("✅ Upload Google Drive concluído com sucesso!")
                        print(f"[ANALITICO] Upload Google Drive: {nome_arquivo_final} - ✓ Sucesso")
                        # Adiciona arquivo à lista de limpeza para ser removido após fechar automação
                        if upload_resultado.get('file_path'):
                            self.arquivos_para_limpeza.append(upload_resultado.get('file_path'))
                            print(f"📋 Arquivo adicionado para limpeza posterior: {os.path.basename(upload_resultado.get('file_path'))}")
                    else:
                        print("⚠️  Upload Google Drive falhou, mas arquivo local foi salvo")
                        print(f"[ANALITICO] Upload Google Drive: {nome_arquivo_final} - ✗ Falha")
                        
                except ImportError:
                    print("⚠️  Módulo Google Drive não disponível")
                except Exception as e:
                    print(f"⚠️  Erro no upload Google Drive: {e}")
                
                return True # Indica sucesso

        except Exception as e:
            print(f"✗ Erro ao gerenciar arquivo baixado: {e}")
            return False
    
    def encontrar_arquivo_baixado(self):
        """Encontra arquivos baixados recentemente em múltiplas pastas"""
        try:
            padroes = ['*.pdf', '*.html', '*.htm', '*.xls', '*.xlsx', '*.crdownload']
            arquivos_encontrados = []
            
            # Lista de pastas para procurar
            pastas_busca = [
                self.pasta_arquivos,  # Pasta atual do projeto
                os.path.join(os.path.expanduser("~"), "Downloads"),  # Downloads do usuário
                os.path.join(os.path.expanduser("~"), "Desktop"),   # Desktop
                "C:\\Users\\Public\\Downloads"  # Downloads públicos
            ]
            
            print(f"🔍 Procurando arquivos baixados em {len(pastas_busca)} pastas...")
            
            for pasta in pastas_busca:
                if not os.path.exists(pasta):
                    continue
                    
                print(f"📁 Verificando: {pasta}")
                for padrao in padroes:
                    try:
                        arquivos = glob.glob(os.path.join(pasta, padrao))
                        if arquivos:
                            print(f"   Encontrados {len(arquivos)} arquivos {padrao}")
                        arquivos_encontrados.extend(arquivos)
                    except Exception as e:
                        print(f"   Erro ao buscar {padrao}: {e}")
            
            if arquivos_encontrados:
                # Filtra arquivos dos últimos 10 minutos
                agora = time.time()
                arquivos_recentes = [f for f in arquivos_encontrados if agora - os.path.getmtime(f) < 600]
                
                if arquivos_recentes:
                    # Ordena por data de modificação (mais recente primeiro)
                    arquivos_recentes.sort(key=os.path.getmtime, reverse=True)
                    print(f"✓ {len(arquivos_recentes)} arquivo(s) recente(s) encontrado(s)")
                    for i, arquivo in enumerate(arquivos_recentes[:3]):  # Mostra os 3 mais recentes
                        tamanho = os.path.getsize(arquivo)
                        print(f"   {i+1}. {os.path.basename(arquivo)} ({tamanho:,} bytes)")
                    return arquivos_recentes
                else:
                    print("⚠️ Nenhum arquivo recente encontrado (últimos 10 minutos)")
            else:
                print("⚠️ Nenhum arquivo encontrado")
            
            return []
            
        except Exception as e:
            print(f"✗ Erro ao procurar arquivos baixados: {e}")
            return []
    
    def fechar_navegador(self):
        """Fecha o navegador sem realizar limpeza de arquivos"""
        try:
            if self.driver:
                self.driver.quit()
                print("✓ Navegador fechado")
        except Exception as e:
            print(f"⚠️ Erro ao fechar navegador: {e}")

    def limpar_arquivos_temporarios(self):
        """Realiza limpeza de arquivos temporários após upload - deve ser chamado manualmente"""
        if hasattr(self, 'arquivos_para_limpeza') and self.arquivos_para_limpeza:
            print(f"🧹 Iniciando limpeza de {len(self.arquivos_para_limpeza)} arquivo(s) temporário(s)...")

            # Importa o método de limpeza
            try:
                from .google_drive_upload import GoogleDriveUploader
                uploader = GoogleDriveUploader()

                for file_path in self.arquivos_para_limpeza:
                    if os.path.exists(file_path):
                        file_name = os.path.basename(file_path)
                        print(f"🗑️ Removendo arquivo temporário: {file_name}")
                        sucesso = uploader._safe_remove_file(file_path, file_name)
                        if sucesso:
                            print(f"✅ {file_name} removido com sucesso")
                        else:
                            print(f"⚠️ {file_name} não pôde ser removido (será limpo automaticamente)")
                    else:
                        print(f"ℹ️ Arquivo já foi removido: {os.path.basename(file_path)}")

                print("🎉 Processo de limpeza concluído!")
                # Limpa a lista
                self.arquivos_para_limpeza.clear()

            except ImportError:
                print("⚠️ Módulo de limpeza não disponível - arquivos permanecerão temporariamente")
            except Exception as e:
                print(f"⚠️ Erro durante limpeza: {e} - arquivos permanecerão temporariamente")
    
    def executar_automacao_completa(self, mes=None, ano=None, numero_relatorio=None, codigo_condominio=None, instrucao_selecao=None, base_folder_name='RELATORIOS-FINANCEIROS', autonomo=False, drive_compartilhado_id_upload=None):
        """
        Executa a automação completa do relatório analítico
        
        Args:
            mes: Mês desejado (padrão: "07")
            ano: Ano desejado (padrão: ano atual)
            numero_relatorio: Número do relatório (padrão: "1")
        """
        try:
            # 1. Iniciar navegador
            if not self.iniciar_navegador():
                return False
            
            # 2. Fazer login
            if not self.fazer_login():
                return False
            
            # 3. Navegar e aguardar página de relatórios de folha e elementos essenciais
            if not self.navegar_e_aguardar_relatorio_folha():
                return False
            
            # 4. Preencher campos do relatório
            if not self.preencher_campos_relatorio(mes, ano, numero_relatorio, codigo_condominio, instrucao_selecao=instrucao_selecao, base_folder_name=base_folder_name, drive_compartilhado_id_upload=drive_compartilhado_id_upload):
                return False
            
            # 5. Gerenciar arquivo baixado
            print("📥 Gerenciando arquivo baixado...")
            if not self.gerenciar_arquivo_baixado(codigo_condominio, mes, ano, base_folder_name, autonomo, drive_compartilhado_id_upload):
                print("⚠️ Arquivo pode não ter sido baixado corretamente")
            
            # *** ADICIONADO: Verificação robusta do arquivo final ***
            nome_arquivo = self.obter_nome_arquivo(codigo_condominio, autonomo) if codigo_condominio else "analitico_19.pdf"
            pasta_analitico = os.path.join(self.pasta_arquivos, "analitico")
            caminho_arquivo_final = os.path.join(pasta_analitico, nome_arquivo)
            
            # Só reporta sucesso se o arquivo existe e tem tamanho > 0
            if os.path.exists(caminho_arquivo_final) and os.path.getsize(caminho_arquivo_final) > 0:
                print("=== AUTOMAÇÃO ANALÍTICO CONCLUÍDA COM SUCESSO ===")
                print("Você completou toda a automação para relatórios analíticos!")
                print()
                print("📋 Resumo das ações executadas:")
                mes_usado = mes if mes else "07"
                ano_usado = ano if ano else str(datetime.now().year)
                
                # Definir instrução SQL para exibição no resumo
                if codigo_condominio:
                    instrucao_sql_resumo = f"empresa={codigo_condominio} AND tipo_mao_obra=1"
                else:
                    instrucao_sql_resumo = "empresa=19 AND tipo_mao_obra=1"
                
                print(f"  1º Campo Relatório: {numero_relatorio}")
                print(f"  2º Campo Mês: {mes_usado} ({'julho' if mes_usado == '07' else f'mês {mes_usado}'})")
                print(f"  3º Campo Ano: {ano_usado}")
                print(f"  4º Seleciona Colaborador: ✓ Clicado")
                print(f"  5º Instrução SQL: {instrucao_sql_resumo}")
                print(f"  6º Seleções OK: ✓ Clicado")
                print(f"  7º Inicia Relatório: ✓ Clicado")
                print(f"  8º Download: ✓ Concluído")
                print(f"  📁 Arquivo salvo em: arquivos/analitico/{nome_arquivo}")
                tamanho_arquivo = os.path.getsize(caminho_arquivo_final)
                print(f"  📊 Tamanho do arquivo: {tamanho_arquivo:,} bytes")
                print()
                print("🔄 Fechando navegador automaticamente...")
                
                return True
            else:
                print("❌ ERRO NA AUTOMAÇÃO ANALÍTICA!")
                print("✓ Todos os campos foram preenchidos com sucesso!")
                print("✓ Processo de automação executado!")
                print("❌ Falha no processamento final do arquivo!")
                print(f"⚠️ Arquivo esperado: {caminho_arquivo_final}")
                if os.path.exists(caminho_arquivo_final):
                    print(f"⚠️ Arquivo existe mas tem tamanho 0 bytes")
                else:
                    print("⚠️ Arquivo não foi criado")
                return False
                
        except Exception as e:
            print(f"✗ Erro na automação: {e}")
            return False
        finally:
            self.fechar_navegador()

def main():
    """Função principal"""
    automacao = FinancialAutomacaoAnalitico()
    
    # Você pode personalizar os valores aqui:
    # automacao.executar_automacao_completa(mes="07", ano="2025", numero_relatorio="1")
    
    # Ou usar os valores padrão:
    resultado = automacao.executar_automacao_completa()
    
    if resultado:
        print("🎉 Automação concluída com sucesso!")
    else:
        print("❌ Automação falhou!")
    
    print("🔄 Sistema finalizado automaticamente...")

def exemplo_condominio_individual():
    """Exemplo de como processar um condomínio específico"""
    automacao = FinancialAutomacaoAnalitico()
    
    # Processar condomínio específico (exemplo: código 25)
    resultado = automacao.processar_condominio_individual(
        codigo_condominio=25,
        mes=7,  # julho
        ano=2024
    )
    
    if resultado:
        print("✅ Condomínio processado com sucesso!")
    else:
        print("❌ Falha ao processar condomínio!")

def exemplo_todos_condominios():
    """Exemplo de como processar todos os condomínios ativos"""
    automacao = FinancialAutomacaoAnalitico()
    
    # Processar todos os condomínios ativos
    resultado = automacao.processar_todos_condominios(
        mes=7,  # julho
        ano=2024
    )
    
    if resultado:
        print("✅ Todos os condomínios processados com sucesso!")
    else:
        print("❌ Algumas falhas ocorreram no processamento!")

def exemplo_listar_condominios():
    """Exemplo de como listar condomínios disponíveis"""
    automacao = FinancialAutomacaoAnalitico()
    
    # Listar condomínios ativos
    condominios = automacao.condominios_api.obter_condominios_ativos()
    
    print(f"\n=== {len(condominios)} Condomínios Ativos ===")
    for condominio in condominios:
        codigo = condominio['codigo']
        nome = condominio['nome']
        print(f"{codigo:3} - {nome}")

if __name__ == "__main__":
    # Descomentar a função desejada:
    
    # Automação padrão (interface manual)
    main()
    
    # Processar condomínio específico
    # exemplo_condominio_individual()
    
    # Processar todos os condomínios
    # exemplo_todos_condominios()
    
    # Listar condomínios disponíveis
    # exemplo_listar_condominios()
