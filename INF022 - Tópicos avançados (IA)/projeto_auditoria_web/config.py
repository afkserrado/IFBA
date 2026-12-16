"""Configurações centrais do sistema de análise de documentos."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Carrega as variáveis de ambiente definidas no arquivo .env na raiz do projeto
load_dotenv()

# Chave de autenticação da API do Google Gemini
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()

# Modelo e parâmetros fixos de inferência (não editáveis pelo usuário na interface)
MODELO_FIXO: str = "gemini-3.1-flash-lite"  # Modelo utilizado nas chamadas à API Gemini
TEMPERATURA_PADRAO: float = 0.0             # Temperatura 0.0 para respostas determinísticas
TOP_K_PADRAO: int = 1                       # Limita a escolha ao token mais provável
TOP_P_PADRAO: float = 0.10                  # Nucleus sampling restrito para maior precisão
TIMEOUT_REQUISICAO: int = 300               # Tempo limite (em segundos) para a requisição HTTP


def obter_pasta_downloads() -> Path:
    """Retorna o caminho da pasta Downloads do usuário, criando-a se necessário.

    Mantida por compatibilidade com módulos existentes que salvam arquivos localmente.

    Returns:
        Objeto Path apontando para o diretório ~/Downloads.
    """
    pasta_downloads = Path.home() / "Downloads"
    pasta_downloads.mkdir(parents=True, exist_ok=True)
    return pasta_downloads