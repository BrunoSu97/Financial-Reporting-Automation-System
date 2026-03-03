# "Financial Reporting Automation System"

> Sistema automatizado de geracaoo, download e upload de relatorios financeiros para gestao condominial, integrando dois sistemas de plataformas distintas via automacao com Selenium.

**Nota:** Esta e uma versao sanitizada de um sistema em producao. Nomes de empresas, URLs, credenciais e dados identificadores foram substituidos por placeholders genericos.

---

## Arquitetura

```mermaid
graph TB
    Client[Cliente / API Request] --> GW[API Gateway :5571]
    GW --> Server[Servidor Principal :5569<br/>Flask + SocketIO]

    Server --> SF[Sistema Financeiro<br/>Selenium Automation]
    Server --> SC[Sistema Contabil<br/>Selenium Automation]
    Server --> GD[Google Drive API<br/>Upload & Organizacao]
    Server --> API[API Condominios :5333]

    SF --> |Download| Files[Relatorios PDF]
    Files --> GD
    Files --> SC

    Server --> |WebSocket| Client

    subgraph Automacoes Financeiras
        SF --> Bancario[Relatorio Bancario]
        SF --> Analitico[Relatorio Analitico]
        SF --> Folha[Folha de Pagamento]
    end

    subgraph Automacoes Contabeis
        SC --> UpBanc[Upload Bancario]
        SC --> UpAnal[Upload Analitico]
        SC --> UpAuto[Upload Autonomo]
        SC --> UpUnico[Upload Unico]
    end
```

---

## Tech Stack

| Tecnologia | Uso |
|---|---|
| **Python 3.11+** | Linguagem principal |
| **Flask** | Framework web + API REST |
| **Flask-SocketIO** | Comunicacao em tempo real (WebSocket) |
| **Selenium WebDriver** | Automacao de navegador (Chrome) |
| **Google Drive API** | Upload e organizacao de arquivos na nuvem |
| **PyJWT** | Autenticacao JWT no API Gateway |
| **python-dotenv** | Gerenciamento de variaveis de ambiente |
| **Eventlet** | Servidor async para SocketIO |

---

## Funcionalidades

### Automacao do Sistema Financeiro
- Login automatizado via Selenium
- Download de relatorios bancarios por condominio
- Download de relatorios analiticos por condominio
- Processamento de folha de pagamento
- Processamento em lote com filtros configuráveis por condominio

### Automacao do Sistema Contabil
- Upload automatizado de relatorios bancarios
- Upload automatizado de relatorios analiticos
- Processamento autonomo com parametros flexiveis
- Upload unico com deteccao automatica de localizacao

### Integracao Google Drive
- Criacao automatica de estrutura de pastas (Ano/Mes)
- Upload com suporte a resumable uploads
- Prevencao de duplicatas
- Validacao de pares de arquivos (bancario + analitico)
- Suporte a drives compartilhados

### API & Orquestracao
- API Gateway com roteamento automatico para microservicos
- Autenticacao JWT para endpoints protegidos
- Health check de todos os servicos
- Acompanhamento de execucao em tempo real via WebSocket
- Logging centralizado com rotacao, compressao e limpeza automatica (retencao de 30 dias)

---

## Estrutura do Projeto

```
.
├── server.py                          # Servidor principal Flask (API + WebSocket)
├── api_gateway.py                     # API Gateway com roteamento automatico
├── config.py                          # Configuracoes centralizadas
├── robot_config.json                  # Definicao dos robos de automacao
├── requirements.txt                   # Dependencias Python
├── .env.example                       # Template de variaveis de ambiente
│
├── financial_automations/             # Automacoes do Sistema Financeiro
│   ├── analitico.py                   # Download de relatorios analiticos
│   ├── relacao_bancaria.py            # Download de relatorios bancarios
│   ├── consulta_api.py                # Consulta API de condominios
│   └── google_drive_upload.py         # Upload e organizacao no Google Drive
│
├── accounting_automations/            # Automacoes do Sistema Contabil
│   ├── upload_analitico.py            # Upload de relatorios analiticos
│   ├── upload_bancario.py             # Upload de relatorios bancarios
│   ├── upload_autonomo.py             # Processamento autonomo
│   └── upload_unico.py               # Upload unificado com localizacao automatica
│
├── utils/                             # Utilitarios compartilhados
│   ├── robot_logger.py                # Logger centralizado com rotacao e compressao
│   ├── robot_config_reader.py         # Leitor de configuracao dos robos
│   └── condominios_utils.py           # Utilitarios para ranges de condominios
│
└── scripts/                           # Scripts de inicializacao
    ├── start_financial_reports.bat     # Iniciar servidor de relatorios
    └── start_upload_accounting.bat     # Iniciar servidor de uploads
```

---

## Como Funciona

### Fluxo Principal (Folha de Pagamento Integrada)

1. **Requisicao recebida** via `POST /api/financeiro/folhapagamento/executar`
2. **Consulta API de condominios** para obter lista ativa (com filtros/exclusoes)
3. **Para cada condominio:**
   - Selenium abre Chrome e faz login no Sistema Financeiro
   - Gera e baixa relatorio bancario (PDF)
   - Gera e baixa relatorio analitico (PDF)
   - Faz upload dos arquivos para o Google Drive (pasta Ano/Mes/Condominio)
   - Limpa arquivos temporarios
4. **Status em tempo real** enviado ao cliente via WebSocket
5. **Resultado agregado** retornado via API

### Endpoints Principais

| Metodo | Endpoint | Descricao |
|---|---|---|
| POST | `/api/financeiro/folhapagamento/executar` | Fluxo completo de folha de pagamento |
| POST | `/api/financeiro/bancario/executar` | Download de relatorios bancarios |
| POST | `/api/financeiro/analitico/executar` | Download de relatorios analiticos |
| POST | `/api/contabil/upload_folhapagamento/executar` | Upload de folha no sistema contabil |
| POST | `/api/contabil/upload_autonomo/executar` | Upload autonomo no sistema contabil |
| POST | `/api/contabil/upload_unico/executar` | Upload unico com localizacao automatica |
| POST | `/api/execute/validacao` | Validacao de pares bancario+analitico no Drive |
| GET | `/health` | Health check do servidor |
| GET | `/health/all` | Health check de todos os microservicos |

---

## Setup

### Pre-requisitos
- Python 3.11+
- Google Chrome + ChromeDriver
- Conta de servico Google Cloud com acesso a Google Drive API

### Instalacao

```bash
# Clonar repositorio
git clone https://github.com/seu-usuario/financial-reporting-automation.git
cd financial-reporting-automation

# Criar ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Instalar dependencias
pip install -r requirements.txt

# Configurar variaveis de ambiente
cp .env.example .env
# Editar .env com suas credenciais

# Colocar service_account.json na raiz do projeto

# Iniciar o servidor
python server.py
```

O servidor estara disponivel em `http://localhost:5569`

---

## Destaques Tecnicos

- **~15.000 linhas de codigo** Python em producao
- **Logging centralizado** com singleton pattern, rotacao automatica (10MB), compressao gzip e limpeza de logs antigos (30 dias)
- **Arquitetura de microservicos** com API Gateway e roteamento automatico
- **Processamento em lote** com suporte a excecoes por condominio e override de mes
- **Automacao robusta** com tratamento de erros, retries e validacao de downloads
- **Integracao Google Drive** com uploads resumable, prevencao de duplicatas e validacao de completude

---

## Disclaimer

Este repositorio e uma demonstracao de portfolio. Todos os nomes de empresas, URLs, credenciais e informacoes identificadoras foram substituidos por placeholders genericos. O codigo reflete a arquitetura e logica de um sistema real em producao.
