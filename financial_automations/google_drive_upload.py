"""
Google Drive Upload Integration para Automações FINANCEIRO
Integra o upload para Google Drive após geração dos relatórios
"""

import os
import json
from datetime import datetime
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2 import service_account


class GoogleDriveUploader:
    def __init__(self, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id=None):
        """Inicializa o uploader do Google Drive"""
        # Carrega credenciais do service account
        self.pasta_projeto = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.service_account_path = os.path.join(self.pasta_projeto, "service_account.json")
        
        # Configurações do Google Drive
        self.shared_drive_id = drive_compartilhado_id or 'YOUR_SHARED_DRIVE_ID_HERE'  # ID do Drive compartilhado (agora customizável)
        self.base_folder_name = base_folder_name  # Nome da pasta base (customizável)
        
        print(f"[GOOGLE_DRIVE] 🔧 Inicializando GoogleDriveUploader")
        print(f"[GOOGLE_DRIVE] 📁 Base folder: {self.base_folder_name}")
        print(f"[GOOGLE_DRIVE] ☁️ Drive compartilhado ID: {self.shared_drive_id}")
        
        # Inicializar serviço
        self.service = self._inicializar_servico()
        
    def _safe_remove_file(self, file_path, file_name, max_attempts=5, delay=2):
        """
        Remove arquivo de forma segura com múltiplas tentativas
        
        Args:
            file_path: Caminho completo do arquivo
            file_name: Nome do arquivo (para logs)
            max_attempts: Número máximo de tentativas
            delay: Delay entre tentativas em segundos
        """
        import time
        import gc
        
        print(f"[CLEANUP] 🗑️ Iniciando limpeza do arquivo: {file_name}")
        
        for attempt in range(1, max_attempts + 1):
            try:
                # Força garbage collection para fechar handles
                gc.collect()
                
                # Pequeno delay para o sistema liberar o arquivo
                if attempt > 1:
                    time.sleep(delay)
                    print(f"[CLEANUP] ⏳ Tentativa {attempt}/{max_attempts} após {delay}s de delay")
                
                # Tenta remover o arquivo
                os.remove(file_path)
                print(f"[CLEANUP] ✅ Arquivo removido com sucesso na tentativa {attempt}")
                print(f"[CLEANUP] 🎉 Limpeza temporária concluída")
                return True
                
            except PermissionError as e:
                print(f"[CLEANUP] ⚠️ Tentativa {attempt}: Arquivo em uso - {e}")
                
                # Tenta forçar liberação no Windows na penúltima tentativa
                if attempt == max_attempts - 1:
                    print(f"[CLEANUP] 🔧 Tentando forçar liberação do arquivo...")
                    try:
                        # Força garbage collection mais agressivo
                        import gc
                        gc.collect()
                        gc.collect()  # Duplo para garantir
                        
                        # No Windows, tenta usar system commands para liberar handles
                        import platform
                        if platform.system() == 'Windows':
                            import subprocess
                            try:
                                # Tenta fechar handles do arquivo específico
                                subprocess.run(f'handle -c {file_path} -y', shell=True, capture_output=True, timeout=5)
                            except:
                                pass
                    except Exception:
                        pass
                
                if attempt == max_attempts:
                    print(f"[CLEANUP] 💡 Dica: Feche o navegador ou aplicativos que possam estar usando o arquivo")
                    break
                    
            except FileNotFoundError:
                print(f"[CLEANUP] ✅ Arquivo já foi removido por outro processo")
                return True
                
            except Exception as e:
                print(f"[CLEANUP] ❌ Erro na tentativa {attempt}: {e}")
                if attempt == max_attempts:
                    break
        
        # Se chegou aqui, falhou em todas as tentativas
        print(f"[CLEANUP] ⚠️ Falha ao remover após {max_attempts} tentativas")
        print(f"[CLEANUP] 📁 Arquivo permanece temporariamente em: {file_path}")
        print(f"[CLEANUP] 🔄 Será removido automaticamente quando o processo liberar o handle")
        return False

    def _inicializar_servico(self):
        """Inicializa o serviço Google Drive API"""
        try:
            print("[UPLOAD] 🔧 Inicializando conexão Google Drive...")
            
            if not os.path.exists(self.service_account_path):
                print(f"[UPLOAD] ❌ Service account não encontrado: {self.service_account_path}")
                return None
                
            print(f"[UPLOAD] 🔑 Carregando credenciais: {os.path.basename(self.service_account_path)}")
            # Carrega as credenciais
            credentials = service_account.Credentials.from_service_account_file(
                self.service_account_path,
                scopes=['https://www.googleapis.com/auth/drive']
            )
            
            print("[UPLOAD] 🌐 Construindo serviço Google Drive API...")
            # Constrói o serviço
            service = build('drive', 'v3', credentials=credentials)
            print("[UPLOAD] ✅ Google Drive API inicializada com sucesso!")
            return service
            
        except Exception as e:
            print(f"[UPLOAD] ❌ Erro ao inicializar Google Drive API: {e}")
            return None
    
    def find_folder_by_name(self, folder_name, parent_folder_id=None):
        """
        Busca pasta por nome no drive compartilhado

        Args:
            folder_name: Nome da pasta a buscar
            parent_folder_id: ID da pasta pai. Se None, busca APENAS na raiz do drive
        """
        try:
            if not self.service:
                print("[UPLOAD] ❌ Serviço Google Drive não disponível")
                return None

            print(f"[UPLOAD] 🔍 Buscando pasta: {folder_name}")
            query = f"name='{folder_name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"

            if parent_folder_id:
                # Buscar dentro de uma pasta específica
                query += f" and '{parent_folder_id}' in parents"
                print(f"[UPLOAD] 📁 Buscando dentro da pasta pai ID: {parent_folder_id}")
            else:
                # Buscar na raiz do drive compartilhado
                # Em Shared Drives, pastas na raiz têm o drive como parent
                query += f" and '{self.shared_drive_id}' in parents"
                print(f"[UPLOAD] 📁 Buscando NA RAIZ do drive compartilhado (parent = drive ID)")

            print(f"[UPLOAD] 🔎 Query: {query}")
            print(f"[UPLOAD] 🔎 Drive ID: {self.shared_drive_id}")

            response = self.service.files().list(
                q=query,
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
                corpora='drive',
                driveId=self.shared_drive_id,
                fields='files(id, name, parents, createdTime, modifiedTime)'
            ).execute()

            files = response.get('files', [])
            if files:
                if len(files) > 1:
                    print(f"[UPLOAD] ⚠️  ALERTA: {len(files)} PASTAS DUPLICADAS encontradas com nome '{folder_name}'!")
                    print(f"[UPLOAD] 📋 Listando todas as pastas duplicadas:")
                    for i, file in enumerate(files, 1):
                        print(f"[UPLOAD]    {i}. ID: {file['id']}")
                        print(f"[UPLOAD]       Criado: {file.get('createdTime', 'N/A')}")
                        print(f"[UPLOAD]       Modificado: {file.get('modifiedTime', 'N/A')}")

                    # Usar a pasta MAIS ANTIGA (primeira criada) para evitar duplicatas
                    # Ordenar por data de criação (mais antiga primeiro)
                    files_sorted = sorted(files, key=lambda x: x.get('createdTime', ''))
                    selected_folder = files_sorted[0]
                    print(f"[UPLOAD] 🎯 Usando a pasta MAIS ANTIGA (primeira criada) ID: {selected_folder['id']}")
                    print(f"[UPLOAD] 💡 IMPORTANTE: Considere remover as pastas duplicadas manualmente!")
                    return selected_folder['id']
                else:
                    print(f"[UPLOAD] ✅ Pasta encontrada: {folder_name} (ID: {files[0]['id']})")
                    return files[0]['id']
            else:
                print(f"[UPLOAD] ⚠️  Pasta não encontrada: {folder_name} - será criada")
                return None
                
        except Exception as e:
            print(f"[UPLOAD] ❌ Erro ao buscar pasta {folder_name}: {e}")
            return None
    
    def create_folder_in_shared_drive(self, folder_name, parent_folder_id):
        """Cria pasta no drive compartilhado com verificação anti-duplicata"""
        try:
            if not self.service:
                print("[UPLOAD] ❌ Serviço Google Drive não disponível")
                return None

            # VERIFICAÇÃO ANTI-DUPLICATA: Buscar novamente antes de criar
            print(f"[UPLOAD] 🔍 Verificação anti-duplicata antes de criar '{folder_name}'...")
            existing_folder_id = self.find_folder_by_name(folder_name, parent_folder_id)

            if existing_folder_id:
                print(f"[UPLOAD] ⚠️  Pasta '{folder_name}' já existe! Usando existente ao invés de criar duplicata.")
                print(f"[UPLOAD] 🎯 ID da pasta existente: {existing_folder_id}")
                return existing_folder_id

            print(f"[UPLOAD] 📁 Criando pasta: {folder_name}")
            file_metadata = {
                'name': folder_name,
                'mimeType': 'application/vnd.google-apps.folder',
                'parents': [parent_folder_id]
            }

            folder = self.service.files().create(
                body=file_metadata,
                supportsAllDrives=True,
                fields='id'
            ).execute()

            print(f"[UPLOAD] ✅ Pasta criada: {folder_name} (ID: {folder['id']})")
            return folder['id']

        except Exception as e:
            print(f"[UPLOAD] ❌ Erro ao criar pasta {folder_name}: {e}")
            return None
    
    def get_upload_folder(self, date_string):
        """
        Obtém o ID da pasta de destino para upload
        Estrutura: BASE/ANO/MES
        
        Args:
            date_string: String no formato MM/YYYY (ex: "07/2025")
        
        Returns:
            str: ID da pasta de destino ou None se erro
        """
        try:
            if not self.service:
                print("[ERROR] Serviço Google Drive não disponível")
                return None
            
            # Parse da data
            mes, ano = date_string.split('/')
            print(f"[UPLOAD] 📅 Processando estrutura de pastas para {mes}/{ano}")
            print(f"[UPLOAD] 🎯 Estrutura: {self.base_folder_name}/{ano}/{mes}")
            
            # 1. Buscar pasta base (procura na raiz do drive compartilhado)
            print(f"[UPLOAD] 📂 Etapa 1/3: Localizando pasta base '{self.base_folder_name}'")
            # Buscar pasta base na RAIZ do drive compartilhado (sem parent_folder_id)
            base_folder_id = self.find_folder_by_name(self.base_folder_name, parent_folder_id=None)

            if not base_folder_id:
                print(f"[UPLOAD] ⚠️  Pasta base '{self.base_folder_name}' não encontrada na raiz do drive")
                print(f"[UPLOAD] 🔨 Criando pasta base '{self.base_folder_name}'...")
                base_folder_id = self.create_folder_in_shared_drive(self.base_folder_name, self.shared_drive_id)
                if not base_folder_id:
                    print("[UPLOAD] ❌ Não foi possível criar/encontrar pasta base")
                    return None
            else:
                print(f"[UPLOAD] ✅ Pasta base '{self.base_folder_name}' encontrada (ID: {base_folder_id})")
            
            # 2. Buscar/criar pasta do ano
            print(f"[UPLOAD] 📂 Etapa 2/3: Pasta do ano '{ano}'")
            year_folder_id = self.find_folder_by_name(ano, base_folder_id)
            if not year_folder_id:
                year_folder_id = self.create_folder_in_shared_drive(ano, base_folder_id)
                if not year_folder_id:
                    print(f"[UPLOAD] ❌ Não foi possível criar pasta do ano {ano}")
                    return None
            
            # 3. Buscar/criar pasta do mês
            print(f"[UPLOAD] 📂 Etapa 3/3: Pasta do mês '{mes}'")
            month_folder_id = self.find_folder_by_name(mes, year_folder_id)
            if not month_folder_id:
                month_folder_id = self.create_folder_in_shared_drive(mes, year_folder_id)
                if not month_folder_id:
                    print(f"[UPLOAD] ❌ Não foi possível criar pasta do mês {mes}")
                    return None
            
            print(f"[UPLOAD] ✅ Estrutura de pastas pronta: {self.base_folder_name}/{ano}/{mes}")
            print(f"[UPLOAD] 📍 ID da pasta destino: {month_folder_id}")
            return month_folder_id
            
        except Exception as e:
            print(f"[ERROR] Erro ao obter pasta de upload: {e}")
            return None
    
    def upload_file(self, file_path, date_string, condominio_code=None, file_type=None):
        """
        Faz upload de arquivo para Google Drive
        
        Args:
            file_path: Caminho completo do arquivo local
            date_string: Data no formato MM/YYYY
            condominio_code: Código do condomínio (para logs)
            file_type: Tipo do arquivo (bancario/analitico) (para logs)
        
        Returns:
            bool: True se sucesso, False se erro
        """
        try:
            if not self.service:
                print("[ERROR] Serviço Google Drive não disponível")
                return False
                
            if not os.path.exists(file_path):
                print(f"[UPLOAD] ❌ Arquivo não encontrado: {file_path}")
                return False
            
            # Informações do arquivo ANTES de obter pasta de destino
            file_name = os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            
            print(f"[UPLOAD] 📄 Preparando upload do arquivo:")
            print(f"[UPLOAD] 📄   Nome: {file_name}")
            print(f"[UPLOAD] 📄   Tamanho: {file_size:,} bytes ({file_size/1024:.2f} KB)")
            print(f"[UPLOAD] 📄   Condomínio: {condominio_code}")
            print(f"[UPLOAD] 📄   Tipo: {file_type}")
            print(f"[UPLOAD] 📄   Data: {date_string}")
            
            # Obtém pasta de destino
            print(f"[UPLOAD] 📁 Obtendo pasta de destino...")
            target_folder_id = self.get_upload_folder(date_string)
            if not target_folder_id:
                print("[UPLOAD] ❌ Não foi possível obter pasta de destino")
                return False
            
            # Metadados do arquivo (nome original, sem modificação)
            file_metadata = {
                'name': file_name,  # Nome original sem modificação
                'parents': [target_folder_id],
                'description': f'Upload FINANCEIRO - Condominio {condominio_code} - Tipo {file_type} - Data {date_string}'
            }
            
            # Media upload
            media = MediaFileUpload(file_path, resumable=True)
            
            # Executa upload
            print(f"[UPLOAD] 🚀 Iniciando transfer\u00eancia para Google Drive...")
            request = self.service.files().create(
                body=file_metadata,
                media_body=media,
                supportsAllDrives=True,
                fields='id,name,size'
            )
            
            print(f"[UPLOAD] ⏳ Aguardando conclusão do upload...")
            file_result = request.execute()
            
            if file_result:
                uploaded_size = file_result.get('size', 'N/A')
                print(f"[UPLOAD] ✅ UPLOAD CONCLUÍDO COM SUCESSO!")
                print(f"[UPLOAD] 📁 Arquivo ID no Drive: {file_result['id']}")
                print(f"[UPLOAD] 📄 Nome no Drive: {file_result['name']}")
                print(f"[UPLOAD] 📊 Tamanho confirmado: {uploaded_size} bytes")
                print(f"[UPLOAD] 🌐 Arquivo disponível no Google Drive")
                
                return True
            else:
                print("[UPLOAD] ❌ Upload falhou - resposta vazia do Google Drive")
                return False
                
        except Exception as e:
            print(f"[ERROR] Erro durante upload: {e}")
            return False
    
    def upload_wise_file(self, file_path, condominio_code, file_type, date_string=None):
        """
        Função simplificada para upload de arquivos FINANCEIRO
        
        Args:
            file_path: Caminho do arquivo local
            condominio_code: Código do condomínio
            file_type: "bancario" ou "analitico"
            date_string: Data no formato MM/YYYY (se None, usa mês/ano atual)
        
        Returns:
            dict: {'success': bool, 'file_path': str} - inclui caminho para limpeza posterior
        """
        try:
            # Se data não fornecida, usa mês/ano atual
            if not date_string:
                now = datetime.now()
                date_string = f"{now.month:02d}/{now.year}"
            
            print(f"[UPLOAD] " + "=" * 50)
            print(f"[UPLOAD] 🚀 INICIANDO UPLOAD GOOGLE DRIVE")
            print(f"[UPLOAD] " + "=" * 50)
            print(f"[UPLOAD] 📂 Pasta base: {self.base_folder_name}")
            print(f"[UPLOAD] 📄 Arquivo: {os.path.basename(file_path)}")
            print(f"[UPLOAD] 🏢 Condomínio: {condominio_code}")
            print(f"[UPLOAD] 📋 Tipo: {file_type}")
            print(f"[UPLOAD] 📅 Data: {date_string}")
            print(f"[UPLOAD] " + "-" * 50)
            
            resultado = self.upload_file(file_path, date_string, condominio_code, file_type)
            
            print(f"[UPLOAD] " + "=" * 50)
            if resultado:
                print(f"[UPLOAD] ✅ PROCESSO DE UPLOAD FINALIZADO COM SUCESSO!")
            else:
                print(f"[UPLOAD] ❌ PROCESSO DE UPLOAD FALHOU!")
            print(f"[UPLOAD] " + "=" * 50)
            
            return {
                'success': resultado,
                'file_path': file_path
            }
            
        except Exception as e:
            print(f"[ERROR] Erro no upload FINANCEIRO: {e}")
            return {
                'success': False,
                'file_path': file_path
            }


def validar_pares_arquivos(date_string, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id=None):
    """
    Valida se todos os condomínios têm pares completos de arquivos (analítico + bancário)

    Args:
        date_string: Data no formato MM/YYYY
        base_folder_name: Nome da pasta base no Google Drive
        drive_compartilhado_id: ID do drive compartilhado

    Returns:
        dict: {
            'success': bool,
            'total_condominios': int,
            'completos': int,
            'incompletos': int,
            'pares_completos': [cod1, cod2, ...],
            'pares_incompletos': {
                'codigo': {'analitico': bool, 'bancario': bool, 'arquivos': [nomes]}
            },
            'arquivos_orfaos': [lista de arquivos sem par]
        }
    """
    try:
        print(f"[VALIDAÇÃO] " + "=" * 60)
        print(f"[VALIDAÇÃO] 🔍 INICIANDO VALIDAÇÃO DE PARES DE ARQUIVOS")
        print(f"[VALIDAÇÃO] " + "=" * 60)
        print(f"[VALIDAÇÃO] 📅 Período: {date_string}")
        print(f"[VALIDAÇÃO] 📁 Pasta base: {base_folder_name}")

        uploader = GoogleDriveUploader(base_folder_name=base_folder_name, drive_compartilhado_id=drive_compartilhado_id)

        if not uploader.service:
            print("[VALIDAÇÃO] ❌ Serviço Google Drive não disponível")
            return {'success': False, 'error': 'Serviço Google Drive não disponível'}

        # Obter pasta de destino
        target_folder_id = uploader.get_upload_folder(date_string)
        if not target_folder_id:
            print("[VALIDAÇÃO] ❌ Pasta de destino não encontrada")
            return {'success': False, 'error': 'Pasta de destino não encontrada'}

        print(f"[VALIDAÇÃO] 📂 Analisando pasta ID: {target_folder_id}")

        # Listar todos os arquivos PDF na pasta
        query = f"'{target_folder_id}' in parents and mimeType != 'application/vnd.google-apps.folder' and trashed=false"

        response = uploader.service.files().list(
            q=query,
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
            corpora='drive',
            driveId=uploader.shared_drive_id,
            fields='files(id, name, size, createdTime)',
            pageSize=1000
        ).execute()

        arquivos = response.get('files', [])
        print(f"[VALIDAÇÃO] 📄 Total de arquivos encontrados: {len(arquivos)}")

        # Agrupar arquivos por condomínio
        import re
        condominios = {}

        for arquivo in arquivos:
            nome = arquivo['name']

            # Padrões para identificar tipo e código
            padroes = [
                (r'^relbanc_0*(\d+)(?:[_\-\s].*)?\.pdf$', 'bancario'),
                (r'^anal[ií]tico_0*(\d+)(?:[_\-\s].*)?\.pdf$', 'analitico'),
                (r'^bancario_0*(\d+)(?:[_\-\s].*)?\.pdf$', 'bancario'),
                (r'^0*(\d+)_(?:bancario|banc[aá]rio)(?:[_\-\s].*)?\.pdf$', 'bancario'),
                (r'^0*(\d+)_anal[ií]tico(?:[_\-\s].*)?\.pdf$', 'analitico'),
            ]

            codigo = None
            tipo = None

            for padrao, tipo_arquivo in padroes:
                match = re.search(padrao, nome, re.IGNORECASE)
                if match:
                    codigo = match.group(1)
                    tipo = tipo_arquivo
                    break

            if codigo:
                if codigo not in condominios:
                    condominios[codigo] = {
                        'analitico': False,
                        'bancario': False,
                        'arquivos': []
                    }

                condominios[codigo]['arquivos'].append({
                    'nome': nome,
                    'tipo': tipo,
                    'id': arquivo['id'],
                    'tamanho': arquivo.get('size', 0),
                    'criado': arquivo.get('createdTime', 'N/A')
                })

                if tipo == 'analitico':
                    condominios[codigo]['analitico'] = True
                elif tipo == 'bancario':
                    condominios[codigo]['bancario'] = True

        # Analisar completude dos pares
        pares_completos = []
        pares_incompletos = {}

        for codigo, info in condominios.items():
            if info['analitico'] and info['bancario']:
                pares_completos.append(codigo)
            else:
                pares_incompletos[codigo] = info

        # Relatório
        total = len(condominios)
        completos = len(pares_completos)
        incompletos = len(pares_incompletos)

        print(f"[VALIDAÇÃO] " + "-" * 60)
        print(f"[VALIDAÇÃO] 📊 RESULTADOS DA VALIDAÇÃO:")
        print(f"[VALIDAÇÃO] " + "-" * 60)
        print(f"[VALIDAÇÃO] 📋 Total de condomínios: {total}")
        print(f"[VALIDAÇÃO] ✅ Pares completos: {completos} ({(completos/total*100) if total > 0 else 0:.1f}%)")
        print(f"[VALIDAÇÃO] ⚠️  Pares incompletos: {incompletos} ({(incompletos/total*100) if total > 0 else 0:.1f}%)")

        if pares_completos:
            print(f"[VALIDAÇÃO] ")
            print(f"[VALIDAÇÃO] ✅ CONDOMÍNIOS COM PARES COMPLETOS:")
            pares_completos_sorted = sorted(pares_completos, key=lambda x: int(x))
            for cod in pares_completos_sorted[:10]:  # Mostrar primeiros 10
                print(f"[VALIDAÇÃO]    ✓ Condomínio {cod}")
            if len(pares_completos_sorted) > 10:
                print(f"[VALIDAÇÃO]    ... e mais {len(pares_completos_sorted) - 10} condomínios")

        if pares_incompletos:
            print(f"[VALIDAÇÃO] ")
            print(f"[VALIDAÇÃO] ⚠️  CONDOMÍNIOS COM PARES INCOMPLETOS:")
            for cod, info in sorted(pares_incompletos.items(), key=lambda x: int(x[0])):
                faltando = []
                if not info['analitico']:
                    faltando.append('ANALÍTICO')
                if not info['bancario']:
                    faltando.append('BANCÁRIO')

                print(f"[VALIDAÇÃO]    ❌ Condomínio {cod} - Faltando: {', '.join(faltando)}")
                for arq in info['arquivos']:
                    print(f"[VALIDAÇÃO]       📄 {arq['nome']} ({arq['tipo']})")

        print(f"[VALIDAÇÃO] " + "=" * 60)

        resultado = {
            'success': True,
            'total_condominios': total,
            'completos': completos,
            'incompletos': incompletos,
            'pares_completos': sorted(pares_completos, key=lambda x: int(x)),
            'pares_incompletos': pares_incompletos,
            'percentual_completo': (completos/total*100) if total > 0 else 0
        }

        if incompletos == 0:
            print(f"[VALIDAÇÃO] 🎉 VALIDAÇÃO CONCLUÍDA: 100% DOS PARES ESTÃO COMPLETOS!")
        else:
            print(f"[VALIDAÇÃO] ⚠️  VALIDAÇÃO CONCLUÍDA: {incompletos} condomínio(s) com pares incompletos")

        print(f"[VALIDAÇÃO] " + "=" * 60)

        return resultado

    except Exception as e:
        print(f"[VALIDAÇÃO] ❌ Erro durante validação: {e}")
        import traceback
        traceback.print_exc()
        return {'success': False, 'error': str(e)}


def upload_arquivo_wise(file_path, condominio_code, file_type, date_string=None, base_folder_name='RELATORIOS-FINANCEIROS', drive_compartilhado_id=None):
    """
    Função utilitária para upload de arquivos FINANCEIRO
    Pode ser importada e usada em outras automações

    Args:
        file_path: Caminho do arquivo local
        condominio_code: Código do condomínio
        file_type: "bancario" ou "analitico"
        date_string: Data no formato MM/YYYY (opcional)
        base_folder_name: Nome da pasta base no Google Drive (opcional)
        drive_compartilhado_id: ID do drive compartilhado (opcional)

    Returns:
        dict: {'success': bool, 'file_path': str, 'cleanup_files': list} - inclui arquivos para limpeza

    Note:
        A limpeza deve ser feita pelo chamador após fechar a automação
    """
    try:
        print(f"[UPLOAD] 🎯 CHAMADA DA FUNÇÃO UTILITÁRIA DE UPLOAD")
        print(f"[UPLOAD] 📁 Base folder: {base_folder_name}")
        print(f"[UPLOAD] ☁️ Drive compartilhado ID: {drive_compartilhado_id or 'Padrão'}")
        
        uploader = GoogleDriveUploader(base_folder_name=base_folder_name, drive_compartilhado_id=drive_compartilhado_id)
        resultado = uploader.upload_wise_file(file_path, condominio_code, file_type, date_string)
        
        if resultado:
            print(f"[UPLOAD] 🎉 FUNÇÃO UTILITÁRIA: Upload realizado com sucesso!")
        else:
            print(f"[UPLOAD] 😞 FUNÇÃO UTILITÁRIA: Upload falhou!")
            
        return resultado
    except Exception as e:
        print(f"[UPLOAD] ❌ FUNÇÃO UTILITÁRIA: Erro na execução: {e}")
        import traceback
        print(f"[UPLOAD] 🔍 Traceback completo:")
        traceback.print_exc()
        return False


# Função para testar upload
if __name__ == "__main__":
    # Teste da funcionalidade
    uploader = GoogleDriveUploader()
    
    # Arquivo de teste
    test_file = "C:\\Users\\bruno.su\\Desktop\\FINANCEIRO - CONTABIL\\arquivos\\bancaria\\relbanc_902.pdf"
    
    if os.path.exists(test_file):
        resultado = uploader.upload_wise_file(
            file_path=test_file,
            condominio_code=902,
            file_type="bancario",
            date_string="09/2025"
        )
        
        if resultado:
            print("[SUCCESS] Teste de upload concluído com sucesso!")
        else:
            print("[ERROR] Teste de upload falhou!")
    else:
        print(f"[ERROR] Arquivo de teste não encontrado: {test_file}")