# Extrator de Informações para Auditoria (Web)

Aplicação web em Python com interface **Streamlit** desenvolvida para analisar documentos institucionais e normativos de auditoria do Poder Judiciário, extrair informações relevantes e subsidiar a elaboração de seções técnicas (como a seção **Metodologia** do documento **Entendimento do Objeto**) utilizando a API do **Google Gemini**.

Além da extração automatizada em formato JSON, o sistema oferece um fluxo interativo de **revisão humana (curadoria)** das frases geradas pela IA, download do JSON revisado/histórico e persistência em banco de dados **PostgreSQL**.

---

## Funcionalidades

- **Interface web interativa (Streamlit):** seleção do tipo de documento institucional, upload de múltiplos arquivos (`.docx` e `.pdf`) e visualização lado a lado da revisão e do JSON gerado.
- **Leitura de múltiplos documentos (`.docx` e `.pdf`):**
  - Arquivos `.docx` têm parágrafos e tabelas extraídos localmente via `python-docx`.
  - Arquivos `.pdf` são enviados diretamente pela File API do Google Gemini para leitura nativa pela IA.
- **Integração com Google Gemini:** envio do prompt estruturado e dos PDFs com retorno estrito em JSON e retentativa automática em caso de indisponibilidade temporária (`429`/`503`).
- **Curadoria e revisão manual das frases:** permite manter (`✓`), retirar (`✕`) ou adicionar (`+`) frases manualmente em cada campo editável, com atualização em tempo real dos contadores e da pré-visualização do JSON.
- **Exportação e persistência:** download do **JSON Revisado** e do **Histórico Completo de Alterações**, além de salvamento direto na tabela `revisoes_auditoria` no **PostgreSQL** (ex.: Supabase).

---

## Tecnologias utilizadas

- **Linguagem e Interface Web:**
  - Python 3.12+
  - `streamlit` — interface web interativa
- **Processamento de Documentos:**
  - `python-docx` — extração de parágrafos e tabelas em arquivos `.docx`
- **Inteligência Artificial:**
  - `google-genai` — cliente oficial da API do Google Gemini (leitura nativa de PDFs e geração estruturada em JSON)
- **Banco de Dados e Configuração:**
  - `psycopg2` — conexão e persistência no PostgreSQL
  - `python-dotenv` — carregamento de variáveis de ambiente a partir do `.env`
- **Infraestrutura e Containerização:**
  - Docker e Docker Compose

---

## Pré-requisitos

### Para Execução Nativa
- **Python 3.12** ou superior
- Dependências listadas em `requirements.txt` instaladas no ambiente virtual (`.venv`)
- Arquivo `.env` na raiz do projeto contendo:
  - `GEMINI_API_KEY` (obrigatória para consultar a API do Gemini)
  - `DATABASE_URL` (necessária caso utilize o botão de salvar no PostgreSQL)

### Para Execução via Docker
- **Docker** (e **Docker Compose**, se optar por `docker compose`) instalados
- Arquivo `.env` configurado na raiz do projeto

---

## Instalação e execução

### 1. Execução Nativa (Ambiente Virtual Python)

```bash
# 1. Ativar o ambiente virtual (Linux)
source .venv/bin/activate

# 2. Instalar dependências (se ainda não estiverem instaladas)
pip install -r requirements.txt

# 3. Executar a aplicação web
streamlit run app.py
```

Acesse no navegador: `http://localhost:8501`

---

### 2. Execução via Docker

A partir da **raiz do projeto**:

```bash
# (Opcional) Parar qualquer contêiner que esteja ocupando a porta 8501
docker ps -q --filter "publish=8501" | xargs -r docker stop

# 1. Construir a imagem
docker build -f docker/Dockerfile -t projeto-auditoria-web .

# 2. Executar o contêiner
docker run --rm -p 8501:8501 --env-file .env projeto-auditoria-web
```

Acesse no navegador: `http://localhost:8501`

---

## Configurações

As configurações centrais estão em `config.py` e no arquivo `.env` na raiz do projeto.

### Parâmetros Padrão de IA (`config.py`)

| Parâmetro | Valor Padrão | Descrição |
|---|---|---|
| `MODELO_FIXO` | `gemini-3.1-flash-lite` | Modelo do Google Gemini utilizado nas requisições |
| `TEMPERATURA_PADRAO` | `0.0` | Temperatura `0.0` para respostas determinísticas |
| `TOP_K_PADRAO` | `1` | Limita a escolha ao token mais provável |
| `TOP_P_PADRAO` | `0.10` | Nucleus sampling restrito para maior precisão |
| `TIMEOUT_REQUISICAO` | `300` | Tempo limite (em segundos) para a requisição |

### Variáveis de Ambiente (`.env`)

| Variável | Descrição |
|---|---|
| `GEMINI_API_KEY` | Chave de autenticação da API do Google Gemini |
| `DATABASE_URL` | String de conexão do PostgreSQL (ex.: Supabase) para salvar revisões |

---

## Estrutura do projeto

```text
projeto_auditoria_web/
├── app.py                              # Ponto de entrada da aplicação Streamlit
├── config.py                           # Configurações centrais e carregamento do .env
├── requirements.txt                    # Dependências Python do projeto
├── .env                                # Variáveis de ambiente (não versionado)
├── README.md                           # Documentação do projeto
├── docker/                             # Arquivos de configuração do Docker
│   ├── Dockerfile                      # Definição da imagem Docker (Python 3.12 + Streamlit)
│   ├── docker-compose.yml              # Orquestração do contêiner (Linux)
│   └── docker-compose.windows.yml      # Sobrescrita de volumes/variáveis para Windows
├── docs/                               # Documentos normativos de referência em PDF
│   ├── Manual de auditoria Poder Judiciario.pdf
│   └── Resolucao CNJ 309-2020.pdf
├── prompts/                            # Mapeamento de tipos documentais e templates de prompt
│   ├── __init__.py                     # Enum TipoDocumento e funções de montagem de prompt
│   └── entendimento_objeto.txt         # Prompt específico para Entendimento do Objeto
└── src/                                # Código-fonte organizado por responsabilidade
    ├── __init__.py
    ├── dados/
    │   ├── __init__.py
    │   └── banco_dados.py              # Persistência das revisões no PostgreSQL
    ├── ia/
    │   ├── __init__.py
    │   └── cliente_gemini.py           # Comunicação com a API do Google Gemini
    ├── processamento/
    │   ├── __init__.py
    │   ├── leitor_documentos.py        # Extração de texto de .docx e marcação de .pdf
    │   ├── orquestrador.py             # Orquestração do fluxo de extração e criação da sessão
    │   └── revisao_json.py             # Controle da sessão de revisão e geração de histórico
    └── ui/
        ├── __init__.py
        └── interface.py                # Interface web completa em Streamlit
```

---

## Documentação e utilização

### Fluxo principal da aplicação

1. **Entrada (`src/ui/interface.py`):** o usuário escolhe o **Tipo de Documento** e faz upload de um ou mais arquivos (`.docx` ou `.pdf`).
2. **Orquestração (`src/processamento/orquestrador.py`):** os arquivos são gravados em diretório temporário; textos de `.docx` são extraídos por `leitor_documentos.py` e `.pdf`s são separados para envio nativo.
3. **Montagem do Prompt e IA (`prompts/__init__.py` + `src/ia/cliente_gemini.py`):** o prompt correspondente ao tipo documental é montado e enviado ao Gemini junto aos PDFs, retornando um dicionário JSON.
4. **Revisão Interativa (`src/processamento/revisao_json.py` + `src/ui/interface.py`):** a resposta é carregada em uma `SessaoRevisao` no `st.session_state`, permitindo ao usuário manter (`✓`), retirar (`✕`) ou adicionar (`+`) frases enquanto visualiza o JSON atualizado em tempo real.
5. **Exportação e Persistência (`src/ui/interface.py` + `src/dados/banco_dados.py`):** o usuário pode baixar o JSON revisado, baixar o histórico completo de alterações ou salvar a revisão diretamente no PostgreSQL.
