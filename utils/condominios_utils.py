def expandir_range_condominios(codigo_input: str) -> list:
    """
    Expande formato de range de condomínios.

    Exemplos:
    - "160-200" -> [160, 161, 162, ..., 200]
    - "160 -" ou "160-" -> [160, 161, 162, ..., até o final disponível]
    - "160" -> [160]
    - "150,160,170" -> [150, 160, 170]

    Args:
        codigo_input: String com código(s) do condomínio

    Returns:
        Lista de códigos de condomínios para processar
    """
    try:
        # Se contém "-", pode ser range com final especificado ou range até o final
        if "-" in codigo_input:
            # Remover espaços extras
            codigo_input_clean = codigo_input.strip()

            # Verificar se é "160 -" (com espaço) ou se termina com "-" mas não tem número depois
            # Exemplos: "160 -", "160-" (range até o final)
            # Não deve pegar: "160-200" (range específico)
            partes = codigo_input_clean.split("-")
            eh_range_ate_final = (codigo_input_clean.endswith(" -") or
                                 (codigo_input_clean.endswith("-") and len(partes) == 2 and not partes[1].strip()))

            if eh_range_ate_final:
                codigo_inicial = int(codigo_input_clean.replace(" -", "").replace("-", "").strip())
                print(f"[RANGE] Expansao de range: do condominio {codigo_inicial} ate o final")

                # Tentar obter lista de condomínios da API
                try:
                    from financial_automations.consulta_api import CondominiosAPI
                    api = CondominiosAPI()
                    resultado = api.consultar_todos()

                    if resultado.get("success", False):
                        condominios_api = resultado.get("condominios", [])
                        codigos_disponiveis = [int(c.get("codigo", 0)) for c in condominios_api if c.get("codigo")]
                        codigos_disponiveis.sort()

                        # Filtrar códigos >= código inicial (garantir comparação inteira)
                        codigos_range = [c for c in codigos_disponiveis if int(c) >= int(codigo_inicial)]

                        print(f"[RANGE]  Código inicial solicitado: {codigo_inicial}")
                        print(f"[RANGE]  Total de condomínios na base: {len(codigos_disponiveis)}")
                        print(f"[RANGE]  Encontrados {len(codigos_range)} condomínios no range: {codigos_range[:5]}{'...' if len(codigos_range) > 5 else ''}")
                        return codigos_range
                    else:
                        print(f"[RANGE]  API não disponível, gerando range numérico aproximado")
                        # Fallback: gerar range numérico do inicial até um máximo estimado
                        return list(range(codigo_inicial, codigo_inicial + 100))  # Aproximação

                except ImportError:
                    print(f"[RANGE]  API não disponível, gerando range numérico")
                    # Fallback: gerar range numérico
                    return list(range(codigo_inicial, codigo_inicial + 100))

            # Range com início e fim especificados: "160-200"
            else:
                partes = codigo_input_clean.split("-")
                if len(partes) == 2:
                    try:
                        codigo_inicial = int(partes[0].strip())
                        codigo_final = int(partes[1].strip())

                        print(f"[RANGE] Expansao de range: do condominio {codigo_inicial} ate {codigo_final}")

                        # Tentar obter lista de condomínios da API
                        try:
                            from financial_automations.consulta_api import CondominiosAPI
                            api = CondominiosAPI()
                            resultado = api.consultar_todos()

                            if resultado.get("success", False):
                                condominios_api = resultado.get("condominios", [])
                                codigos_disponiveis = [int(c.get("codigo", 0)) for c in condominios_api if c.get("codigo")]
                                codigos_disponiveis.sort()

                                # Filtrar códigos dentro do range especificado
                                codigos_range = [c for c in codigos_disponiveis if int(codigo_inicial) <= int(c) <= int(codigo_final)]

                                print(f"[RANGE]  Código inicial: {codigo_inicial}, Código final: {codigo_final}")
                                print(f"[RANGE]  Total de condomínios na base: {len(codigos_disponiveis)}")
                                print(f"[RANGE]  Encontrados {len(codigos_range)} condomínios no range: {codigos_range[:5]}{'...' if len(codigos_range) > 5 else ''}")
                                return codigos_range
                            else:
                                print(f"[RANGE]  API não disponível, gerando range numérico completo")
                                # Fallback: gerar range numérico completo
                                return list(range(codigo_inicial, codigo_final + 1))

                        except ImportError:
                            print(f"[RANGE]  API não disponível, gerando range numérico completo")
                            # Fallback: gerar range numérico completo
                            return list(range(codigo_inicial, codigo_final + 1))

                    except ValueError as e:
                        print(f"[RANGE]  Erro ao processar range '{codigo_input}': {e}")
                        return []
                else:
                    print(f"[RANGE]  Formato de range inválido: '{codigo_input}'")
                    return []
        
        # Se contém vírgulas, é uma lista de códigos específicos
        elif "," in codigo_input:
            codigos = [int(c.strip()) for c in codigo_input.split(",")]
            print(f"[RANGE]  Lista específica: {codigos}")
            return codigos
            
        # Se é um número simples
        else:
            codigo = int(codigo_input.strip())
            print(f"[RANGE]  Código único: {codigo}")
            return [codigo]
            
    except Exception as e:
        print(f"[RANGE]  Erro ao processar range '{codigo_input}': {e}")
        # Fallback: tentar retornar como código único
        try:
            return [int(codigo_input.strip().replace(" -", ""))]
        except:
            return []