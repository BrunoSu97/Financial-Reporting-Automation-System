"""
Leitor de configurações do robot_config.json
Gerencia exceções de condomínios para automações FINANCEIRO
"""

import json
import os
from typing import List, Optional, Dict
from datetime import datetime


class RobotConfigReader:
    """Lê configurações do robot_config.json"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(RobotConfigReader, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'):
            return

        self._initialized = True
        self.config_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'robot_config.json'
        )
        self.config = self._carregar_configuracao()

    def _carregar_configuracao(self) -> dict:
        """Carrega configuração do JSON"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            # print(f"[OK] Configuracao de robos carregada")  # Removido para evitar problemas de encoding
            return config
        except Exception as e:
            # print(f"[WARN] Erro ao carregar robot_config.json: {e}")  # Removido para evitar problemas de encoding
            return {}

    def obter_excecoes_wise(self, robot_name: str = 'financial_folhapagamento') -> dict:
        """Retorna exceções configuradas para um robo do sistema financeiro"""
        try:
            excecoes = self.config.get(robot_name, {}).get('excecoes', {})
            return {
                'usar_mes_atual': excecoes.get('usar_mes_atual', {}).get('condominios', []),
                'excluir_do_lote': excecoes.get('excluir_do_lote', {}).get('condominios', [])
            }
        except:
            return {'usar_mes_atual': [], 'excluir_do_lote': []}

    def deve_usar_mes_atual(self, codigo_condominio: str, condominios_usar_mes_atual: List[str] = None) -> bool:
        """
        Verifica se condomínio deve usar mês atual

        Args:
            codigo_condominio: Código do condomínio
            condominios_usar_mes_atual: Lista de condomínios que usam mês atual (do POST)
        """
        if condominios_usar_mes_atual is None:
            condominios_usar_mes_atual = []

        return str(codigo_condominio) in [str(c) for c in condominios_usar_mes_atual]

    def deve_excluir_do_lote(self, codigo_condominio: str, condominios_excluir: List[str] = None) -> bool:
        """
        Verifica se condomínio deve ser excluído do lote

        Args:
            codigo_condominio: Código do condomínio
            condominios_excluir: Lista de condomínios a excluir (do POST)
        """
        if condominios_excluir is None:
            condominios_excluir = []

        return str(codigo_condominio) in [str(c) for c in condominios_excluir]

    def filtrar_condominios_para_lote(self, lista_condominios: List, condominios_excluir: List[str] = None) -> tuple:
        """
        Remove condomínios excluídos de uma lista

        Args:
            lista_condominios: Lista de condomínios
            condominios_excluir: Lista de códigos a excluir (do POST)

        Returns:
            (lista_filtrada, lista_excluidos)
        """
        if condominios_excluir is None:
            condominios_excluir = []

        try:
            excluir_str = [str(c) for c in condominios_excluir]

            filtrados = []
            excluidos = []

            for cond in lista_condominios:
                codigo = str(cond.get('codigo', ''))
                if codigo in excluir_str:
                    excluidos.append(codigo)
                else:
                    filtrados.append(cond)

            if excluidos:
                print(f"[INFO] Condominios excluidos do lote: {', '.join(excluidos)}")
                print(f"       Motivo: Configurados como excecao (nao processar em lote)")

            return filtrados, excluidos

        except Exception as e:
            print(f"[WARN] Erro ao filtrar condominios: {e}")
            return lista_condominios, []

    def obter_mes_para_condominio(self, codigo_condominio: str, mes_parametro = None,
                                   condominios_usar_mes_atual: List[str] = None) -> str:
        """
        Retorna o mês correto considerando exceções

        Args:
            codigo_condominio: Código do condomínio
            mes_parametro: Mês fornecido no parâmetro (int ou str)
            condominios_usar_mes_atual: Lista de condomínios que usam mês atual (do POST)

        Returns:
            Mês a ser usado (formato: "01", "02", etc)
        """
        if condominios_usar_mes_atual is None:
            condominios_usar_mes_atual = []

        if self.deve_usar_mes_atual(codigo_condominio, condominios_usar_mes_atual):
            mes_atual = str(datetime.now().month).zfill(2)
            print(f"[INFO] Condominio {codigo_condominio}: Usando mes atual ({mes_atual}) - Excecao configurada")
            return mes_atual

        # Se mes_parametro foi fornecido, formata corretamente
        if mes_parametro is not None:
            return str(mes_parametro).zfill(2)

        # Se não foi fornecido, usa mês atual
        return str(datetime.now().month).zfill(2)


# Singleton global
robot_config = RobotConfigReader()
