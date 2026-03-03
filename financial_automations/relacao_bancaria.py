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
from selenium.webdriver.common.keys import Keys
from dotenv import load_dotenv
from utils.robot_config_reader import robot_config

def input(*args, **kwargs):
    """Versão modificada de input que não pausa"""
    if args:
        print(f"[AUTO] {args[0]} - Continuando automaticamente...")
    return ""

# Armazenar o input original caso seja necessário
_original_input = __builtins__['input'] if isinstance(__builtins__, dict) else __builtins__.input

class FinancialAutomation:
    def processar_ambos_relatorios(self, codigo_condominio, mes=None, ano=None, numero_relatorio_bancario=None, numero_relatorio_analitico=None, drive_compartilhado_id_upload=None):
        """Processa ambos os relatórios (bancário e analítico) para um condomínio específico, sem rodar CONTABIL."""
        print(f"=== Processando ambos relatórios para condomínio {codigo_condominio} ===")
        sucesso_bancario = self.processar_condominio_individual(
            codigo_condominio=codigo_condominio,
            mes=mes,
            ano=ano,
            numero_relatorio=numero_relatorio_bancario,
            executar_ahreas=False,
            drive_compartilhado_id_upload=drive_compartilhado_id_upload
        )
        # Se existir automação analítica, chame aqui:
        try:
            from financial_automations.analitico import WiseAnaliticoAutomation
            analitico_automation = WiseAnaliticoAutomation()
            sucesso_analitico = analitico_automation.processar_condominio_individual(
                codigo_condominio=codigo_condominio,
                mes=mes,
                ano=ano,
                numero_relatorio=numero_relatorio_analitico,
                executar_ahreas=False,
                drive_compartilhado_id_upload=drive_compartilhado_id_upload
            )
        except ImportError:
            print("✗ Automação analítica não encontrada ou erro ao importar.")
            sucesso_analitico = False
        except Exception as e:
            print(f"✗ Erro ao processar relatório analítico: {e}")
            sucesso_analitico = False
        print(f"✓ Bancário: {'Sucesso' if sucesso_bancario else 'Falha'} | Analítico: {'Sucesso' if sucesso_analitico else 'Falha'}")
        return sucesso_bancario and sucesso_analitico
    def __init__(self):
        """Inicializa a automação do FINANCEIRO"""
        # Carrega as variáveis de ambiente
        load_dotenv()
        
        # Credenciais do arquivo .env
        self.usuario = os.getenv('FINANCIAL_USUARIO')
        self.senha = os.getenv('FINANCIAL_SENHA')
        self.codigo_seguranca = os.getenv('FINANCIAL_CODIGO_SEGURANCA')
        
        # URLs do sistema
        self.url_login = "http://sistema-financeiro.empresa.com.br/"
        self.url_rel_banc = "http://sistema-financeiro.empresa.com.br/folha/rel_banc.jsf"
        
        # Configurar pasta de arquivos - aponta para a pasta raiz do projeto
        self.pasta_projeto = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Sobe um nível para sair de financial_automations/
        self.pasta_arquivos = os.path.join(self.pasta_projeto, "arquivos")
        
        # Criar pasta arquivos se não existir
        if not os.path.exists(self.pasta_arquivos):
            os.makedirs(self.pasta_arquivos)
            print(f"✓ Pasta 'arquivos' criada em: {self.pasta_arquivos}")
        
        # Criar subpasta bancaria se não existir
        self.pasta_bancaria = os.path.join(self.pasta_arquivos, "bancaria")
        if not os.path.exists(self.pasta_bancaria):
            os.makedirs(self.pasta_bancaria)
            print(f"✓ Pasta 'bancaria' criada em: {self.pasta_bancaria}")
        
        # Lista de arquivos para limpeza após fechamento da automação
        self.arquivos_para_limpeza = []
        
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
        
        self.driver = None
        self.wait = None
        self.condominios_api = CondominiosAPI()
        
    def processar_todos_condominios(self, mes=None, ano=None, numero_relatorio=None, drive_compartilhado_id_upload=None,
                                     condominios_usar_mes_atual=None, condominios_excluir=None, base_folder_name='RELATORIOS-FINANCEIROS'):
        """
        Processa relatórios bancários para todos os condomínios ativos

        Args:
            mes: Mês para processamento
            ano: Ano para processamento
            numero_relatorio: Número do relatório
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
    
    def processar_condominio_individual(self, codigo_condominio, mes=None, ano=None, numero_relatorio=None, instrucao_selecao=None, executar_ahreas=True, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id_upload=None):
        """Processa relatório bancário para um condomínio específico. Se executar_ahreas=False, não chama automação CONTABIL."""
        try:
            # Log início da automação
            print(f"[BANCARIO] INÍCIO - Condomínio {codigo_condominio} - Período: {mes}/{ano}")

            # Obter dados do condomínio
            condominio = self.condominios_api.consultar_individual(codigo_condominio)
            if not condominio:
                print(f"✗ Condomínio {codigo_condominio} não encontrado")
                return False

            nome_condominio = condominio.get('nome', f'Condominio_{codigo_condominio}')
            print(f"Processando: {nome_condominio} (Código: {codigo_condominio})")
            
            # Executar o relatório
            # Substitui {codigo_condominio} pelo valor real, se presente em instrucao_selecao
            instrucao_final = instrucao_selecao
            if instrucao_selecao and '{codigo_condominio}' in str(instrucao_selecao):
                instrucao_final = str(instrucao_selecao).replace('{codigo_condominio}', str(codigo_condominio))

            sucesso = self.executar_relatorio_completo(
                mes=mes,
                ano=ano,
                numero_relatorio=numero_relatorio,
                codigo_condominio=codigo_condominio,
                instrucao_selecao=instrucao_final,
                base_folder_name=base_folder_name,
                drive_compartilhado_id_upload=drive_compartilhado_id_upload
            )

            # Se não quiser rodar CONTABIL, retorna aqui
            if not executar_ahreas:
                print(f"[BANCARIO] FIM - Condomínio {codigo_condominio} - {'SUCESSO ✓' if sucesso else 'FALHA ✗'}")
                return sucesso

            # ...chamada para automação CONTABIL (mantida para compatibilidade)...
            # sucesso_ahreas = self.executar_ahreas(...)
            # return sucesso and sucesso_ahreas

            print(f"[BANCARIO] FIM - Condomínio {codigo_condominio} - {'SUCESSO ✓' if sucesso else 'FALHA ✗'}")
            return sucesso

        except Exception as e:
            print(f"✗ Erro ao processar condomínio {codigo_condominio}: {e}")
            print(f"[BANCARIO] FIM - Condomínio {codigo_condominio} - FALHA ✗")
            return False
    
    def obter_nome_arquivo(self, codigo_condominio):
        """Gera o nome do arquivo baseado no código do condomínio"""
        return f"relbanc_{codigo_condominio}.pdf"
        
    def iniciar_navegador(self):
        """Inicia o navegador Chrome"""
        try:
            self.driver = webdriver.Chrome(options=self.chrome_options)
            self.driver.maximize_window()
            self.wait = WebDriverWait(self.driver, 5)  # Reduzido de 10 para 5 segundos
            print("✓ Navegador iniciado com sucesso")
            return True
        except Exception as e:
            print(f"✗ Erro ao iniciar navegador: {e}")
            return False
    
    def acessar_site(self):
        """Acessa o site do FINANCEIRO"""
        try:
            print(f"Acessando: {self.url_login}")
            self.driver.get(self.url_login)
            
            # Aguarda a página carregar
            self.wait.until(EC.presence_of_element_located((By.XPATH, '//*[@id="idForm:NomeUsuario"]')))
            print("✓ Site carregado com sucesso")
            return True
        except Exception as e:
            print(f"✗ Erro ao acessar site: {e}")
            return False
    
    def realizar_login(self):
        """Realiza o login no sistema"""
        try:
            # Valida se as credenciais foram carregadas
            if not all([self.usuario, self.senha, self.codigo_seguranca]):
                print("✗ Credenciais não encontradas no arquivo .env")
                print("Por favor, configure FINANCIAL_USUARIO, FINANCIAL_SENHA e FINANCIAL_CODIGO_SEGURANCA no arquivo .env")
                return False
            
            # Localiza e preenche o campo usuário
            campo_usuario = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, '//*[@id="idForm:NomeUsuario"]'))
            )
            campo_usuario.clear()
            campo_usuario.send_keys(self.usuario)
            print("✓ Usuário preenchido")
            
            # Localiza e preenche o campo senha
            campo_senha = self.driver.find_element(By.XPATH, '//*[@id="idForm:Senha"]')
            campo_senha.clear()
            campo_senha.send_keys(self.senha)
            print("✓ Senha preenchida")
            
            # Localiza e preenche o código de segurança
            campo_codigo = self.driver.find_element(By.XPATH, '//*[@id="idForm:CodigoSeguranca"]')
            campo_codigo.clear()
            campo_codigo.send_keys(self.codigo_seguranca)
            print("✓ Código de segurança preenchido")
            
            # Aguarda um momento antes de clicar no botão - otimizado
            time.sleep(0.5)
            
            # Clica no botão de login
            botao_login = self.driver.find_element(
                By.XPATH, '//*[@id="idForm:j_id_jsp_1674443494_7_body"]/table[2]/tbody/tr/td[3]/input'
            )
            botao_login.click()
            print("✓ Botão de login clicado")
            
            # Aguarda o redirecionamento - otimizado para ser mais rápido
            print("Aguardando processamento do login...")
            time.sleep(2)
            
            # Verifica se o login foi bem-sucedido (ajuste conforme a página pós-login)
            current_url = self.driver.current_url
            if current_url != self.url_login:
                print("✓ Login realizado com sucesso!")
                return True
            else:
                print("✗ Possível erro no login - permaneceu na página inicial")
                return False
                
        except Exception as e:
            print(f"✗ Erro durante o login: {e}")
            return False
    
    def acessar_rel_banc(self):
        """Acessa a página de relatórios bancários"""
        try:
            print(f"Navegando para: {self.url_rel_banc}")
            self.driver.get(self.url_rel_banc)
            
            # Aguarda a página carregar - otimizado
            print("Aguardando página de relatórios carregar...")
            time.sleep(2)
            
            # Verifica se chegou na página correta
            current_url = self.driver.current_url
            if "rel_banc.jsf" in current_url:
                print("✓ Página de relatórios bancários carregada com sucesso!")
                print("Aguardando elementos da página ficarem prontos...")
                time.sleep(1)
                return True
            else:
                print(f"✗ Erro ao carregar página de relatórios. URL atual: {current_url}")
                return False
                
        except Exception as e:
            print(f"✗ Erro ao acessar página de relatórios: {e}")
            return False
    
    def preencher_campos_relatorio(self, mes=None, ano=None, numero_relatorio=None, instrucao_selecao=None, codigo_condominio=None, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id_upload=None):
        """Preenche os campos na página de relatórios bancários e configura seleção de colaboradores
        
        Args:
            mes: Mês desejado (formato MM). Se None, usa o mês 7 (julho)
            ano: Ano desejado (formato YYYY). Se None, usa o ano atual  
            numero_relatorio: Número do relatório (padrão: "1")
            instrucao_selecao: Instrução SQL personalizada. Se None, usa f"empresa={codigo_condominio} AND tipo_mao_obra=1"
            codigo_condominio: Código do condomínio para gerar instrução SQL automática
            base_folder_name: Nome da pasta base no Google Drive (padrão: 'RELATORIOS-FINANCEIROS')
        
        Funcionalidades:
            - Preenche campos: relatório, mês, ano
            - Clica no botão "Seleciona Colaborador"
            - Seleciona opção "empresa / estabelecimento / cresult / depart / setor / nome"
            - Clica no botão "Confirma Ordem"
            - Clica no botão "Inicia Relatório"
            - Aguarda e clica no botão "Carrega o relatório" (aguarda aparecer)
            - Faz download do arquivo e salva em "arquivos/bancaria/relbanc_{codigo_condominio}.pdf"
        """
        try:
            print("Preenchendo campos do relatório bancário...")
            print(f"[DEBUG] Parâmetro numero_relatorio recebido: {numero_relatorio} (tipo: {type(numero_relatorio).__name__})")

            # CORREÇÃO GLOBAL: Garantir que base_folder_name sempre existe
            # Verifica se existe nos locals() e se não existir, define
            if 'base_folder_name' not in locals():
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] base_folder_name não estava definido, usando padrão: {base_folder_name}")
            elif base_folder_name is None:
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] base_folder_name era None, usando padrão: {base_folder_name}")

            print(f"[INFO] Usando base_folder_name: {base_folder_name}")
            
            # Adiciona novo parâmetro instrucao
            instrucao = None
            import inspect
            frame = inspect.currentframe()
            args, _, _, values = inspect.getargvalues(frame)
            if 'instrucao' in args:
                instrucao = values['instrucao']
                # Adaptação: aceita placeholder {codigo_condominio} e substitui pelo valor real
                if instrucao is not None:
                    if "{codigo_condominio}" in str(instrucao) and codigo_condominio is not None:
                        instrucao = str(instrucao).replace("{codigo_condominio}", str(codigo_condominio))
                    elif str(instrucao).isdigit() or isinstance(instrucao, int):
                        instrucao = f"empresa={instrucao} AND tipo_mao_obra=1"

            # Garantir que numero_relatorio seja string (pode vir como int do JSON)
            if numero_relatorio is None:
                numero_relatorio = "1"  # Valor padrão
                print(f"[DEBUG] numero_relatorio era None, usando padrão: {numero_relatorio}")
            else:
                numero_relatorio = str(numero_relatorio)
                print(f"[DEBUG] numero_relatorio convertido para string: {numero_relatorio}")

            # Mês e ano sempre vêm dos parâmetros recebidos
            mes_para_usar = str(mes) if mes is not None else ''
            ano_para_usar = str(ano) if ano is not None else ''
            print(f"Valores a serem preenchidos - Relatório: {numero_relatorio}, Mês: {mes_para_usar}, Ano: {ano_para_usar}")
            # Aguarda a página carregar completamente antes de começar - otimizado
            print("Aguardando página carregar completamente...")
            time.sleep(2)
            
            # 1º - Campo do mês (primeiro passo da nova ordem)
            print("1º Passo: Preenchendo campo do mês...")
            try:
                # Tentativa com retry (até 3 vezes)
                mes_preenchido_com_sucesso = False
                for tentativa in range(3):
                    if tentativa > 0:
                        print(f"⚠️ Tentativa {tentativa + 1} de preencher campo mês...")

                    campo_mes = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, '//*[@id="form1:mesBase"]'))
                    )
                    # Clica, limpa
                    campo_mes.click()
                    time.sleep(0.3)
                    campo_mes.clear()
                    time.sleep(0.5)  # Reduzido de 1s para 0.5s

                    # Relocate o elemento após limpeza
                    campo_mes_novo = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, '//*[@id="form1:mesBase"]'))
                    )
                    campo_mes_novo.click()
                    time.sleep(0.3)

                    # Estratégia robusta: usar send_keys com Ctrl+A antes
                    campo_mes_novo.send_keys(Keys.CONTROL + "a")  # Seleciona tudo
                    time.sleep(0.2)
                    campo_mes_novo.send_keys(Keys.DELETE)  # Deleta
                    time.sleep(0.2)
                    campo_mes_novo.send_keys(mes_para_usar)  # Preenche
                    time.sleep(0.3)

                    # VERIFICAÇÃO: Confirma se o valor foi realmente preenchido
                    valor_atual = campo_mes_novo.get_attribute("value")
                    if valor_atual == mes_para_usar:
                        print(f"✓ Campo mês preenchido corretamente: {mes_para_usar}")

                        # Dispara eventos JavaScript para garantir que o site reconheça a mudança
                        self.driver.execute_script("""
                            var campo = document.getElementById('form1:mesBase');
                            if (campo) {
                                campo.dispatchEvent(new Event('input', { bubbles: true }));
                                campo.dispatchEvent(new Event('change', { bubbles: true }));
                                campo.dispatchEvent(new Event('blur', { bubbles: true }));
                            }
                        """)
                        print("✓ Eventos JavaScript disparados para campo mês")
                        mes_preenchido_com_sucesso = True
                        time.sleep(0.5)
                        break
                    else:
                        print(f"⚠️ Campo mês com valor incorreto: '{valor_atual}' (esperado: '{mes_para_usar}')")
                        if tentativa < 2:
                            time.sleep(0.5)  # Aguarda antes de tentar novamente

                if not mes_preenchido_com_sucesso:
                    print("⚠️ Selenium não conseguiu preencher após 3 tentativas. Tentando JavaScript...")
                    raise Exception("Fallback para JavaScript")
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
                        time.sleep(1)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar campo mês: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para mês: {e2}")
                    return False
            
            # 2º - Campo do ano (SIMPLIFICADO)
            print("2º Passo: Preenchendo campo do ano...")
            try:
                # Localiza o campo
                campo_ano = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr/td[4]/input'))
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
                    var campo = document.evaluate('//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr/td[4]/input',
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
                    var campo = document.evaluate('//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr/td[4]/input',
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
            
            # 3º - Campo de relatório (estratégia anti-stale: relocate após limpeza)
            print("3º Passo: Preenchendo campo de relatório...")
            try:
                # Localiza o campo de relatório (XPath absoluto fornecido pelo usuário)
                campo_relatorio = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '/html/body/center/table/tbody/tr[1]/td/form/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input'))
                )

                # Captura valor inicial do campo (antes de limpar)
                valor_inicial = campo_relatorio.get_attribute("value")
                print(f"[DEBUG] Valor INICIAL do campo relatório (antes de limpar): '{valor_inicial}'")

                # Clica no campo e limpa
                campo_relatorio.click()
                time.sleep(0.2)
                campo_relatorio.clear()
                print("✓ Campo relatório limpo")
                time.sleep(0.5)

                # RELOCATE o elemento após a limpeza (para evitar stale element)
                print("Relocalizando campo relatório após limpeza...")
                campo_relatorio_novo = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '/html/body/center/table/tbody/tr[1]/td/form/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input'))
                )
                
                # Preenche com o novo elemento usando estratégia robusta
                campo_relatorio_novo.click()
                time.sleep(0.2)

                # Estratégia robusta: usar Ctrl+A e depois preencher (igual ao analítico)
                print(f"[DEBUG] Valor que será enviado via send_keys: '{numero_relatorio}' (tipo: {type(numero_relatorio).__name__})")
                campo_relatorio_novo.send_keys(Keys.CONTROL + "a")  # Seleciona tudo
                time.sleep(0.2)
                campo_relatorio_novo.send_keys(Keys.DELETE)  # Deleta
                time.sleep(0.2)
                campo_relatorio_novo.send_keys(numero_relatorio)  # Preenche

                print(f"✓ Campo relatório preenchido com: {numero_relatorio}")

                # Verificação adicional: confirma se o valor foi realmente preenchido
                time.sleep(0.3)
                valor_atual = campo_relatorio_novo.get_attribute("value")
                print(f"[DEBUG] Valor do campo APÓS send_keys: '{valor_atual}'")

                if valor_atual == numero_relatorio:
                    print("✓ Verificação: Campo relatório confirmado com valor correto")
                else:
                    print(f"⚠️ Verificação: Campo relatório contém '{valor_atual}', esperado '{numero_relatorio}'. Tentando corrigir...")
                    # Tentativa adicional com JavaScript para forçar o valor
                    script = f"""
                    var campo = document.evaluate('/html/body/center/table/tbody/tr[1]/td/form/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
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
                
                # Clica "fora" do campo para atualizar a página
                print("Clicando fora do campo para atualizar a página...")
                try:
                    # Primeira tentativa: clicar no body
                    body = self.driver.find_element(By.TAG_NAME, "body")
                    body.click()
                except:
                    try:
                        # Segunda tentativa: clicar em uma área vazia usando coordenadas
                        actions = ActionChains(self.driver)
                        actions.move_by_offset(100, 100).click().perform()
                    except:
                        # Terceira tentativa: pressionar Tab para sair do campo
                        campo_relatorio_novo.send_keys(Keys.TAB)
                
                # Aguarda a página processar a mudança - otimizado
                print("Aguardando página processar a mudança...")
                time.sleep(2)
                
                print("✓ Campo relatório processado e página atualizada")
                
            except Exception as e:
                print(f"✗ Erro ao preencher campo relatório: {e}")
                print("Tentando estratégia alternativa com JavaScript...")
                
                # Estratégia alternativa usando JavaScript
                try:
                    print("Usando JavaScript como fallback...")
                    script = f"""
                    // Tenta encontrar o campo usando o XPath correto
                    var campo = document.evaluate('/html/body/center/table/tbody/tr[1]/td/form/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    
                    // Preenche o campo se encontrado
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
                        time.sleep(2)
                        
                        # Tenta clicar fora via JavaScript também
                        self.driver.execute_script("document.body.click();")
                        print("✓ Clique fora executado via JavaScript")
                        time.sleep(1)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o campo: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro também na estratégia JavaScript: {e2}")
                    return False
            time.sleep(1)

            # ========================================
            # VALIDAÇÃO FINAL - Verifica todos os campos antes de prosseguir
            # ========================================
            print("\n═══════════════════════════════════════════════════════════")
            print("🔍 VALIDAÇÃO FINAL: Verificando todos os campos preenchidos")
            print("═══════════════════════════════════════════════════════════")

            validacao_completa = True

            # Verifica campo MÊS
            try:
                campo_mes_validacao = self.driver.find_element(By.XPATH, '//*[@id="form1:mesBase"]')
                valor_mes_final = campo_mes_validacao.get_attribute("value")
                if valor_mes_final == mes_para_usar:
                    print(f"✅ Campo MÊS validado: '{valor_mes_final}' (esperado: '{mes_para_usar}')")
                else:
                    print(f"❌ Campo MÊS incorreto: '{valor_mes_final}' (esperado: '{mes_para_usar}')")
                    validacao_completa = False
                    # Tenta corrigir via JavaScript
                    self.driver.execute_script(f"""
                        var campo = document.getElementById('form1:mesBase');
                        if (campo) {{
                            campo.value = '{mes_para_usar}';
                            campo.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            campo.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            campo.dispatchEvent(new Event('blur', {{ bubbles: true }}));
                        }}
                    """)
                    time.sleep(0.5)
                    # Re-verifica após correção
                    valor_mes_final_corrigido = campo_mes_validacao.get_attribute("value")
                    if valor_mes_final_corrigido == mes_para_usar:
                        print(f"✅ Campo MÊS corrigido com sucesso: '{valor_mes_final_corrigido}'")
                        validacao_completa = True
                    else:
                        print(f"❌ FALHA CRÍTICA: Não foi possível corrigir campo MÊS")
                        return False
            except Exception as e:
                print(f"❌ Erro ao validar campo MÊS: {e}")
                return False

            # Verifica campo ANO
            try:
                campo_ano_validacao = self.driver.find_element(By.XPATH, '//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr/td[4]/input')
                valor_ano_final = campo_ano_validacao.get_attribute("value")
                if valor_ano_final == str(ano_para_usar):
                    print(f"✅ Campo ANO validado: '{valor_ano_final}' (esperado: '{ano_para_usar}')")
                else:
                    print(f"❌ Campo ANO incorreto: '{valor_ano_final}' (esperado: '{ano_para_usar}')")
                    validacao_completa = False
                    # Tenta corrigir via JavaScript
                    self.driver.execute_script(f"""
                        var campo = document.evaluate('//*[@id="form1"]/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[1]/td/table/tbody/tr/td[4]/input',
                                                       document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                        if (campo) {{
                            campo.value = '{ano_para_usar}';
                            campo.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            campo.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        }}
                    """)
                    time.sleep(0.5)
                    # Re-verifica após correção
                    valor_ano_final_corrigido = campo_ano_validacao.get_attribute("value")
                    if valor_ano_final_corrigido == str(ano_para_usar):
                        print(f"✅ Campo ANO corrigido com sucesso: '{valor_ano_final_corrigido}'")
                        validacao_completa = True
                    else:
                        print(f"❌ FALHA CRÍTICA: Não foi possível corrigir campo ANO")
                        return False
            except Exception as e:
                print(f"❌ Erro ao validar campo ANO: {e}")
                return False

            # Verifica campo RELATÓRIO
            try:
                campo_relatorio_validacao = self.driver.find_element(By.XPATH, '/html/body/center/table/tbody/tr[1]/td/form/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input')
                valor_relatorio_final = campo_relatorio_validacao.get_attribute("value")
                if valor_relatorio_final == numero_relatorio:
                    print(f"✅ Campo RELATÓRIO validado: '{valor_relatorio_final}' (esperado: '{numero_relatorio}')")
                else:
                    print(f"❌ Campo RELATÓRIO incorreto: '{valor_relatorio_final}' (esperado: '{numero_relatorio}')")
                    validacao_completa = False
                    # Tenta corrigir via JavaScript
                    self.driver.execute_script(f"""
                        var campo = document.evaluate('/html/body/center/table/tbody/tr[1]/td/form/center/table[3]/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td[1]/table/tbody/tr[2]/td/table/tbody/tr/td[1]/input',
                                                       document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                        if (campo) {{
                            campo.value = '{numero_relatorio}';
                            campo.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            campo.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        }}
                    """)
                    time.sleep(0.5)
                    # Re-verifica após correção
                    valor_relatorio_final_corrigido = campo_relatorio_validacao.get_attribute("value")
                    if valor_relatorio_final_corrigido == numero_relatorio:
                        print(f"✅ Campo RELATÓRIO corrigido com sucesso: '{valor_relatorio_final_corrigido}'")
                        validacao_completa = True
                    else:
                        print(f"❌ FALHA CRÍTICA: Não foi possível corrigir campo RELATÓRIO")
                        return False
            except Exception as e:
                print(f"❌ Erro ao validar campo RELATÓRIO: {e}")
                return False

            if validacao_completa:
                print("═══════════════════════════════════════════════════════════")
                print("✅ VALIDAÇÃO COMPLETA! Todos os campos estão corretos")
                print(f"   • MÊS: {mes_para_usar}")
                print(f"   • ANO: {ano_para_usar}")
                print(f"   • RELATÓRIO: {numero_relatorio}")
                print("═══════════════════════════════════════════════════════════\n")
                time.sleep(0.5)
            else:
                print("❌ VALIDAÇÃO FALHOU - Abortando processo")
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
                time.sleep(2)
                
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
                        time.sleep(2)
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
                time.sleep(0.5)
                campo_instrucao.clear()
                # Preenche com a instrução recebida via parâmetro ou gera padrão automático
                if instrucao_selecao is not None:
                    instrucao_sql = instrucao_selecao
                else:
                    # Gerar instrução padrão baseada no código do condomínio
                    instrucao_sql = f"empresa={codigo_condominio} AND tipo_mao_obra=1" if codigo_condominio else ''
                campo_instrucao.send_keys(instrucao_sql)
                print(f"✓ Campo 'Instrução de Seleção' preenchido com: {instrucao_sql}")
                time.sleep(1)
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
                        time.sleep(1)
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
                time.sleep(2)
                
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
                        time.sleep(2)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão 'Seleções OK': {e2}")
                    return False
            
            # 7º - Clicar no botão "Ordem Impressão"
            print("7º Passo: Clicando no botão 'Ordem Impressão'...")
            try:
                botao_ordem_impressao = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[2]/td/input'))
                )
                botao_ordem_impressao.click()
                print("✓ Botão 'Ordem Impressão' clicado com sucesso!")
                
                # Aguarda a página carregar
                time.sleep(2)
                
            except Exception as e:
                print(f"✗ Erro ao clicar no botão 'Ordem Impressão': {e}")
                # Estratégia JavaScript como fallback
                try:
                    print("Tentando estratégia JavaScript para botão 'Ordem Impressão'...")
                    script = """
                    var botao = document.evaluate('//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[2]/td/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (botao) {
                        botao.click();
                        return 'CLICKED';
                    } else {
                        return 'NOT_FOUND';
                    }
                    """
                    result = self.driver.execute_script(script)
                    if result == 'CLICKED':
                        print("✓ Botão 'Ordem Impressão' clicado via JavaScript!")
                        time.sleep(2)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão 'Ordem Impressão': {e2}")
                    return False
            
            # 8º - Selecionar opção "empresa / estabelecimento / cresult / depart / setor / nome"
            print("8º Passo: Selecionando opção de ordenação...")
            try:
                opcao_ordenacao = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="idForm:j_id_jsp_253037530_19:3"]'))
                )
                opcao_ordenacao.click()
                print("✓ Opção 'empresa / estabelecimento / cresult / depart / setor / nome' selecionada!")
                
                # Aguarda o processamento
                time.sleep(1)
                
            except Exception as e:
                print(f"✗ Erro ao selecionar opção de ordenação: {e}")
                # Estratégia JavaScript como fallback
                try:
                    print("Tentando estratégia JavaScript para seleção de ordenação...")
                    script = """
                    var opcao = document.evaluate('//*[@id="idForm:j_id_jsp_253037530_19:3"]', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (opcao) {
                        opcao.click();
                        return 'CLICKED';
                    } else {
                        return 'NOT_FOUND';
                    }
                    """
                    result = self.driver.execute_script(script)
                    if result == 'CLICKED':
                        print("✓ Opção de ordenação selecionada via JavaScript!")
                        time.sleep(1)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar a opção: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para seleção: {e2}")
                    return False
            
            # 9º - Clicar no botão "Confirma Ordem"
            print("9º Passo: Clicando no botão 'Confirma Ordem'...")
            try:
                botao_confirma_ordem = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="idForm"]/center/table/tfoot/tr/td/table/tbody/tr/td[2]/input'))
                )
                botao_confirma_ordem.click()
                print("✓ Botão 'Confirma Ordem' clicado com sucesso!")
                
                # Aguarda retornar à página anterior
                time.sleep(3)
                
            except Exception as e:
                print(f"✗ Erro ao clicar no botão 'Confirma Ordem': {e}")
                # Estratégia JavaScript como fallback
                try:
                    print("Tentando estratégia JavaScript para botão 'Confirma Ordem'...")
                    script = """
                    var botao = document.evaluate('//*[@id="idForm"]/center/table/tfoot/tr/td/table/tbody/tr/td[2]/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (botao) {
                        botao.click();
                        return 'CLICKED';
                    } else {
                        return 'NOT_FOUND';
                    }
                    """
                    result = self.driver.execute_script(script)
                    if result == 'CLICKED':
                        print("✓ Botão 'Confirma Ordem' clicado via JavaScript!")
                        time.sleep(3)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão 'Confirma Ordem': {e2}")
                    return False
            
            # 10º - Clicar no botão "Inicia Relatório"
            print("10º Passo: Clicando no botão 'Inicia Relatório'...")
            try:
                botao_inicia_relatorio = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, '//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[6]/td/input'))
                )
                botao_inicia_relatorio.click()
                print("✓ Botão 'Inicia Relatório' clicado com sucesso!")
                
                # Aguarda o processamento inicial
                time.sleep(2)
                
            except Exception as e:
                print(f"✗ Erro ao clicar no botão 'Inicia Relatório': {e}")
                print("Tentando estratégia JavaScript...")
                try:
                    script = """
                    var botao = document.evaluate('//*[@id="form1"]/center/table[4]/tbody/tr/td[2]/table/tbody/tr[6]/td/input', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (botao) {
                        botao.click();
                        return 'SUCCESS';
                    }
                    return 'BUTTON_NOT_FOUND';
                    """
                    result = self.driver.execute_script(script)
                    if result == 'SUCCESS':
                        print("✓ Botão 'Inicia Relatório' clicado via JavaScript!")
                        time.sleep(2)
                    else:
                        print(f"✗ JavaScript não conseguiu encontrar o botão: {result}")
                        return False
                except Exception as e2:
                    print(f"✗ Erro na estratégia JavaScript para botão 'Inicia Relatório': {e2}")
                    return False
            
            # 11º - Aguardar e clicar no botão "Carrega o relatório" (aguarda aparecer)
            print("11º Passo: Aguardando botão 'Carrega o relatório' aparecer...")
            
            # Estratégia JavaScript otimizada (única que funciona)
            try:
                print("⏳ Aguardando processamento... O botão 'Carrega o relatório' aparecerá quando pronto.")
                
                # Script JavaScript direto que funciona
                script_otimizado = """
                function encontrarEClicarBotao() {
                    var inputs = document.querySelectorAll('input[type="button"], input[type="submit"]');
                    for (var i = 0; i < inputs.length; i++) {
                        var input = inputs[i];
                        if (input.offsetParent !== null && input.value && input.value.includes('Carrega')) {
                            input.click();
                            return 'SUCCESS';
                        }
                    }
                    return 'NOT_FOUND';
                }
                return encontrarEClicarBotao();
                """
                
                # Tenta por até 2 minutos
                for tentativa in range(120):
                    result = self.driver.execute_script(script_otimizado)
                    if result == 'SUCCESS':
                        print("✓ Botão 'Carrega o relatório' clicado via JavaScript!")
                        time.sleep(3)
                        break
                    elif tentativa % 10 == 0:  # Mostra progresso a cada 10 segundos
                        print(f"⏳ Aguardando... ({tentativa} segundos)")
                    time.sleep(1)
                else:
                    print("⏰ Timeout: Botão 'Carrega o relatório' não encontrado após 2 minutos")
                    return False
                    
            except Exception as e:
                print(f"✗ Erro ao clicar no botão 'Carrega o relatório': {e}")
                return False
            
            # 12º Passo: Gerenciar o arquivo baixado
            print("12º Passo: Gerenciando o arquivo baixado...")
            if self.gerenciar_arquivo_baixado(codigo_condominio, mes, ano, base_folder_name, drive_compartilhado_id_upload):
                print("✅ AUTOMAÇÃO COMPLETA!")
                print("✓ Todos os campos foram preenchidos com sucesso!")
                print("✓ Botão 'Seleciona Colaborador' clicado!")
                print("✓ Instrução de seleção configurada!")
                print("✓ Botão 'Seleções OK' clicado!")
                print("✓ Botão 'Ordem Impressão' clicado!")
                print("✓ Opção de ordenação selecionada!")
                print("✓ Botão 'Confirma Ordem' clicado!")
                print("✓ Botão 'Inicia Relatório' clicado!")
                print("✓ Botão 'Carrega o relatório' aguardado e clicado!")
                
                nome_arquivo = self.obter_nome_arquivo(codigo_condominio) if codigo_condominio else "relbanc_19.pdf"
                print(f"✓ Arquivo baixado e salvo em 'arquivos/bancaria/{nome_arquivo}'!")
                print(f"Estratégia robusta aplicada: Selenium + JavaScript fallback para todos os campos")
                print(f"Valores finais: Relatório ({numero_relatorio}), Mês ({mes_para_usar}), Ano ({ano_para_usar})")
                
                # Re-check path for final confirmation message
                pasta_bancaria = os.path.join(self.pasta_arquivos, "bancaria")
                caminho_arquivo_final = os.path.join(pasta_bancaria, nome_arquivo)
                if os.path.exists(caminho_arquivo_final):
                    tamanho_arquivo = os.path.getsize(caminho_arquivo_final)
                    print(f"📁 Arquivo salvo em: {caminho_arquivo_final}")
                    print(f"📊 Tamanho do arquivo: {tamanho_arquivo:,} bytes")
                return True
            else:
                print("❌ ERRO NA AUTOMAÇÃO!")
                print("✓ Processo de automação executado, mas falhou na etapa de gerenciamento do arquivo.")
                print("⚠️ O arquivo pode não ter sido baixado, ou foi movido para a pasta 'arquivos_em_branco'.")
                return False
            
        except Exception as e:
            print(f"✗ Erro ao preencher campos do relatório: {e}")
            return False
    
    def encontrar_arquivo_baixado(self):
        """Encontra arquivos baixados recentemente na pasta de downloads"""
        try:
            # Procura por arquivos PDF, HTML ou outros formatos comuns de relatório
            # Inclui também arquivos .crdownload (downloads incompletos do Chrome)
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
                # Filtra arquivos dos últimos 10 minutos (aumentado de 5)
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

    def gerenciar_arquivo_baixado(self, codigo_condominio=None, mes=None, ano=None, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id_upload=None):
        """Gerencia o arquivo baixado, movendo para a pasta correta, verificando se está em branco e fazendo upload para Google Drive."""
        try:
            # CORREÇÃO GLOBAL: Garantir que base_folder_name sempre existe
            if 'base_folder_name' not in locals():
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] gerenciar_arquivo_baixado: base_folder_name não estava definido, usando padrão")
            elif base_folder_name is None:
                base_folder_name = 'RELATORIOS-FINANCEIROS'
                print(f"[INFO] gerenciar_arquivo_baixado: base_folder_name era None, usando padrão")
            
            print("📁 Procurando arquivo baixado...")
            arquivos_encontrados = self.encontrar_arquivo_baixado()
            if not arquivos_encontrados:
                print("✗ Nenhum arquivo foi baixado ou download não completou.")
                return False

            arquivo_origem = arquivos_encontrados[0]
            tamanho_arquivo = os.path.getsize(arquivo_origem)
            print(f"ℹ️ Arquivo encontrado: {os.path.basename(arquivo_origem)}, Tamanho: {tamanho_arquivo} bytes")

            nome_arquivo_final = self.obter_nome_arquivo(codigo_condominio) if codigo_condominio else "relbanc_19.pdf"

            # VERIFICA SE O ARQUIVO ESTÁ EM BRANCO
            if tamanho_arquivo <= 1024:
                print("⚠️ ARQUIVO PARECE ESTAR EM BRANCO (<= 1KB).")
                print(f"[BANCARIO] Arquivo em branco detectado: {nome_arquivo_final}")

                pasta_destino = os.path.join(self.pasta_arquivos, "arquivos_em_branco")
                if not os.path.exists(pasta_destino):
                    os.makedirs(pasta_destino)

                # Adiciona prefixo para diferenciar a origem do arquivo em branco
                caminho_final = os.path.join(pasta_destino, f"BANCARIO_{nome_arquivo_final}")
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
                pasta_destino = os.path.join(self.pasta_arquivos, "bancaria")
                if not os.path.exists(pasta_destino):
                    os.makedirs(pasta_destino)

                caminho_final = os.path.join(pasta_destino, nome_arquivo_final)
                print(f"↪️  Movendo para: {caminho_final}")
                if os.path.exists(caminho_final):
                    os.remove(caminho_final)
                shutil.move(arquivo_origem, caminho_final)

                # Log arquivo processado
                tamanho_kb = tamanho_arquivo / 1024
                print(f"[BANCARIO] Arquivo processado: {nome_arquivo_final} ({tamanho_kb:.2f} KB)")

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
                        file_type="bancario",
                        date_string=date_string,
                        base_folder_name=base_folder_name,
                        drive_compartilhado_id=drive_compartilhado_id_upload
                    )

                    if upload_resultado and upload_resultado.get('success'):
                        print("✅ Upload Google Drive concluído com sucesso!")
                        print(f"[BANCARIO] Upload Google Drive: {nome_arquivo_final} - ✓ Sucesso")
                        # Adiciona arquivo à lista de limpeza para ser removido após fechar automação
                        if upload_resultado.get('file_path'):
                            self.arquivos_para_limpeza.append(upload_resultado.get('file_path'))
                            print(f"📋 Arquivo adicionado para limpeza posterior: {os.path.basename(upload_resultado.get('file_path'))}")
                    else:
                        print("⚠️  Upload Google Drive falhou, mas arquivo local foi salvo")
                        print(f"[BANCARIO] Upload Google Drive: {nome_arquivo_final} - ✗ Falha")
                        
                except ImportError:
                    print("⚠️  Módulo Google Drive não disponível")
                except Exception as e:
                    print(f"⚠️  Erro no upload Google Drive: {e}")
                
                return True # Indica sucesso

        except Exception as e:
            print(f"✗ Erro ao gerenciar arquivo baixado: {e}")
            return False
    
    def aguardar_download_completo(self, timeout=30):
        """Aguarda o download completar verificando se não há mais arquivos .crdownload"""
        try:
            print("⏳ Aguardando download completar...")
            inicio = time.time()
            
            while time.time() - inicio < timeout:
                # Verifica se há arquivos .crdownload
                arquivos_crdownload = glob.glob(os.path.join(self.pasta_arquivos, "*.crdownload"))
                
                if not arquivos_crdownload:
                    print("✓ Download completado!")
                    return True
                
                time.sleep(2)
                print("⏳ Ainda baixando...")
            
            print("⏰ Timeout: Download pode não ter completado")
            return False
            
        except Exception as e:
            print(f"✗ Erro ao aguardar download: {e}")
            return False
    
    def corrigir_download_incompleto(self, codigo_condominio=None):
        """Corrige downloads incompletos renomeando arquivos .crdownload"""
        try:
            print("🔧 Corrigindo download incompleto...")
            
            # Gera o nome do arquivo baseado no código do condomínio
            nome_arquivo = self.obter_nome_arquivo(codigo_condominio) if codigo_condominio else "relbanc_19.pdf"
            
            # Procura arquivos .crdownload
            arquivos_crdownload = glob.glob(os.path.join(self.pasta_arquivos, "*.crdownload"))
            
            if arquivos_crdownload:
                for arquivo_cr in arquivos_crdownload:
                    # Remove a extensão .crdownload
                    arquivo_corrigido = arquivo_cr.replace(".crdownload", "")
                    
                    # Se não tem extensão, adiciona .pdf
                    if not arquivo_corrigido.endswith(('.pdf', '.html', '.htm', '.xls', '.xlsx')):
                        arquivo_corrigido += ".pdf"
                    
                    # Renomeia o arquivo
                    os.rename(arquivo_cr, arquivo_corrigido)
                    print(f"✓ Arquivo corrigido: {os.path.basename(arquivo_corrigido)}")
                    
                    # Agora renomeia para o nome final
                    caminho_final = os.path.join(self.pasta_arquivos, nome_arquivo)
                    
                    if os.path.exists(caminho_final):
                        os.remove(caminho_final)
                    
                    os.rename(arquivo_corrigido, caminho_final)
                    print(f"✓ Arquivo renomeado para: {nome_arquivo}")
                    return True
            
            # Se não há arquivos .crdownload, tenta renomear qualquer arquivo recente
            todos_arquivos = glob.glob(os.path.join(self.pasta_arquivos, "*"))
            if todos_arquivos:
                # Pega o arquivo mais recente
                arquivo_mais_recente = max(todos_arquivos, key=os.path.getmtime)
                
                caminho_final = os.path.join(self.pasta_arquivos, nome_arquivo)
                
                if arquivo_mais_recente != caminho_final:
                    if os.path.exists(caminho_final):
                        os.remove(caminho_final)
                    
                    os.rename(arquivo_mais_recente, caminho_final)
                    print(f"✓ Arquivo renomeado para: {nome_arquivo}")
                    return True
            
            return False
            
        except Exception as e:
            print(f"✗ Erro ao corrigir download: {e}")
            return False
    
    # FUNÇÃO REMOVIDA - processar_arquivo_baixado
    # Esta função estava sendo chamada múltiplas vezes e causando mensagens confusas
    # O processamento do arquivo agora é feito diretamente no aguardar_e_baixar_arquivo
    
    def download_via_javascript(self):
        """Método alternativo para download usando JavaScript"""
        try:
            print("🔄 Tentando download via JavaScript...")
            
            # Script para detectar e baixar conteúdo PDF/HTML
            script = """
            // Verifica se existe conteúdo PDF ou HTML para download
            var links = document.querySelectorAll('a[href*=".pdf"], a[href*="download"]');
            if (links.length > 0) {
                links[0].click();
                return 'DOWNLOAD_CLICKED';
            }
            
            // Se não há links, tenta salvar a página atual
            var url = window.location.href;
            if (url.includes('.pdf') || url.includes('download')) {
                // Força download via JavaScript
                var link = document.createElement('a');
                link.href = url;
                link.download = 'relatorio.pdf';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                return 'DOWNLOAD_FORCED';
            }
            
            return 'NO_DOWNLOAD_FOUND';
            """
            
            result = self.driver.execute_script(script)
            print(f"✓ JavaScript executado: {result}")
            
            if result in ['DOWNLOAD_CLICKED', 'DOWNLOAD_FORCED']:
                time.sleep(5)
                # Procura pelo arquivo baixado
                arquivos = self.encontrar_arquivo_baixado()
                if arquivos:
                    # Cria pasta bancaria se não existir
                    pasta_bancaria = os.path.join(self.pasta_arquivos, "bancaria")
                    if not os.path.exists(pasta_bancaria):
                        os.makedirs(pasta_bancaria)
                    
                    arquivo_original = arquivos[0]
                    novo_nome = "relbanc_19.pdf"
                    caminho_final = os.path.join(pasta_bancaria, novo_nome)
                    
                    if os.path.exists(caminho_final):
                        os.remove(caminho_final)
                    
                    shutil.move(arquivo_original, caminho_final)
                    print(f"✓ Arquivo baixado e movido para bancaria/ via JavaScript!")
                    return True
            
            return False
            
        except Exception as e:
            print(f"✗ Erro no download via JavaScript: {e}")
            return False
    
    def fechar_navegador(self):
        """Fecha o navegador sem realizar limpeza de arquivos"""
        if self.driver:
            self.driver.quit()
            print("✓ Navegador fechado")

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
    
    def executar_relatorio_completo(self, mes=None, ano=None, numero_relatorio=None, instrucao_selecao=None, codigo_condominio=None, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id_upload=None):
        """Executa todo o processo de automação incluindo download do relatório"""
        print("=== INICIANDO AUTOMAÇÃO FINANCEIRO - RELATÓRIO COMPLETO ===")
        
        try:
            # Inicia o navegador
            if not self.iniciar_navegador():
                return False
            
            # Acessa o site
            if not self.acessar_site():
                return False
            
            # Realiza o login
            if not self.realizar_login():
                return False
            
            # Acessa a página de relatórios bancários
            if not self.acessar_rel_banc():
                return False
            
            # Preenche os campos do relatório e faz download
            sucesso = self.preencher_campos_relatorio(
                mes=mes,
                ano=ano,
                numero_relatorio=numero_relatorio,
                instrucao_selecao=instrucao_selecao,
                codigo_condominio=codigo_condominio,
                base_folder_name=base_folder_name,
                drive_compartilhado_id_upload=drive_compartilhado_id_upload
            )
            
            if sucesso:
                print("=== AUTOMAÇÃO CONCLUÍDA COM SUCESSO ===")
                nome_arquivo = self.obter_nome_arquivo(codigo_condominio) if codigo_condominio else "relbanc_19.pdf"
                pasta_bancaria = os.path.join(self.pasta_arquivos, "bancaria")
                caminho_final = os.path.join(pasta_bancaria, nome_arquivo)
                
                if os.path.exists(caminho_final):
                    tamanho = os.path.getsize(caminho_final)
                    print(f"✓ Arquivo salvo como: arquivos/bancaria/{nome_arquivo}")
                    print(f"📊 Tamanho do arquivo: {tamanho:,} bytes")
                else:
                    print(f"⚠️ Arquivo não encontrado: {caminho_final}")
                
                return True
            else:
                print("=== AUTOMAÇÃO FALHOU ===")
                print("✗ Erro no preenchimento dos campos")
                return False
            
        except Exception as e:
            print(f"✗ Erro na automação: {e}")
            return False
        finally:
            if self.driver:
                self.fechar_navegador()
    
    def executar_automacao(self, mes=None, ano=None, numero_relatorio=None, instrucao_selecao=None, codigo_condominio=None, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id_upload=None):
        """Executa todo o processo de automação"""
        print("=== INICIANDO AUTOMAÇÃO FINANCEIRO ===")
        
        try:
            # Inicia o navegador
            if not self.iniciar_navegador():
                return False
            
            # Acessa o site
            if not self.acessar_site():
                return False
            
            # Realiza o login
            if not self.realizar_login():
                return False
            
            # Acessa a página de relatórios bancários
            if not self.acessar_rel_banc():
                return False
            
            # Preenche os campos do relatório
            if not self.preencher_campos_relatorio(mes, ano, numero_relatorio, instrucao_selecao, codigo_condominio, base_folder_name, drive_compartilhado_id_upload=drive_compartilhado_id_upload):
                return False
            
            print("=== AUTOMAÇÃO CONCLUÍDA COM SUCESSO ===")
            print("Você está agora na página de relatórios bancários com os campos preenchidos!")
            print("\n📋 Resumo dos campos preenchidos:")
            data_atual = datetime.now()
            ano_usado = str(data_atual.year)
            print(f"  1º Campo Relatório: 3")
            print(f"  2º Campo Mês: 07 (julho)")
            print(f"  3º Campo Ano: {ano_usado}")
            
            print("\n🔄 Fechando navegador automaticamente...")
            
            return True
            
        except Exception as e:
            print(f"✗ Erro geral na automação: {e}")
            return False
        finally:
            self.fechar_navegador()

def main():
    """Função principal"""
    automacao = FinancialAutomation()
    resultado = automacao.executar_automacao()
    
    if resultado:
        print("🎉 Automação concluída com sucesso!")
    else:
        print("❌ Automação falhou!")
    
    print("🔄 Sistema finalizado automaticamente...")

def exemplo_condominio_individual():
    """Exemplo de como processar um condomínio específico"""
    automacao = FinancialAutomation()
    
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
    automacao = FinancialAutomation()
    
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
    automacao = FinancialAutomation()
    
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