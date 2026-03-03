"""
Módulo para integração com a API de condomínios
"""
import requests
import json
from typing import List, Dict, Optional

class CondominiosAPI:
    """Classe para gerenciar a API de condomínios"""
    
    def __init__(self, base_url: str = "http://127.0.0.1:5333"):
        self.base_url = base_url
        
    def consultar_todos(self) -> Dict:
        """
        Consulta todos os condomínios
        
        Returns:
            Dict: Resposta da API com lista de condomínios
        """
        try:
            response = requests.get(f"{self.base_url}/consultatodos", timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Erro ao consultar API de condomínios: {e}")
            return {"success": False, "condominios": [], "message": str(e)}
    
    def consultar_individual(self, codigo: int) -> Dict:
        """
        Consulta um condomínio específico por código
        
        Args:
            codigo: Código do condomínio
            
        Returns:
            Dict: Dados do condomínio
        """
        try:
            response = requests.get(f"{self.base_url}/consulta/{codigo}", timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Erro ao consultar condomínio {codigo}: {e}")
            return {"success": False, "condominio": None, "message": str(e)}
    
    def obter_lista_condominios(self) -> List[Dict]:
        """
        Obtém lista simplificada de condomínios com código e nome
        
        Returns:
            List[Dict]: Lista de condomínios {codigo, nome}
        """
        dados = self.consultar_todos()
        
        if not dados.get("success", False):
            return []
        
        condominios = []
        for cond in dados.get("condominios", []):
            condominios.append({
                "codigo": cond.get("codigo"),
                "nome": cond.get("nome", "Nome não informado"),
                "cnpj": cond.get("cnpj", ""),
                "endereco": cond.get("endereco", ""),
                "bairro": cond.get("bairro", ""),
                "gerente": cond.get("gerente", ""),
                "unidades": cond.get("unidades", 0)
            })
        
        # Ordena por código
        condominios.sort(key=lambda x: x["codigo"] if x["codigo"] else 999999)
        return condominios
    
    def obter_condominios_ativos(self) -> List[Dict]:
        """
        Obtém todos os condomínios para processamento (removido filtro contem_folha)
        
        Returns:
            List[Dict]: Lista de todos os condomínios
        """
        dados = self.consultar_todos()
        
        if not dados.get("success", False):
            return []
        
        condominios_ativos = []
        for cond in dados.get("condominios", []):
            # Processa todos os condomínios, independente da folha
            condominios_ativos.append({
                "codigo": cond.get("codigo"),
                "nome": cond.get("nome", "Nome não informado"),
                "cnpj": cond.get("cnpj", ""),
                    "endereco": cond.get("endereco", ""),
                    "bairro": cond.get("bairro", ""),
                    "gerente": cond.get("gerente", ""),
                    "unidades": cond.get("unidades", 0)
                })
        
        # Ordena por código
        condominios_ativos.sort(key=lambda x: x["codigo"] if x["codigo"] else 999999)
        return condominios_ativos

def test_api():
    """Função para testar a API"""
    api = CondominiosAPI()
    
    print("🔄 Testando API de condomínios...")
    
    # Teste 1: Consultar todos
    todos = api.consultar_todos()
    print(f"✅ Total de condomínios: {todos.get('total', 0)}")
    
    # Teste 2: Lista simplificada
    lista = api.obter_lista_condominios()
    print(f"✅ Condomínios na lista: {len(lista)}")
    
    # Teste 3: Condomínios ativos
    ativos = api.obter_condominios_ativos()
    print(f"✅ Condomínios ativos (com folha): {len(ativos)}")
    
    # Mostra alguns exemplos
    if ativos:
        print("\n📋 Primeiros 5 condomínios ativos:")
        for i, cond in enumerate(ativos[:5]):
            print(f"  {i+1}. [{cond['codigo']}] {cond['nome']}")
    
    # Teste 4: Consulta individual
    if ativos:
        primeiro_codigo = ativos[0]['codigo']
        individual = api.consultar_individual(primeiro_codigo)
        if individual.get("success"):
            print(f"✅ Consulta individual do código {primeiro_codigo} funcionando")
        else:
            print(f"❌ Erro na consulta individual: {individual.get('message')}")

if __name__ == "__main__":
    test_api()
