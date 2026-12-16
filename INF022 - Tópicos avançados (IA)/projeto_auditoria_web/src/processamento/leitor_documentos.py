"""Módulo responsável pela extração de texto de documentos .docx e marcação de .pdf para leitura nativa pelo Gemini."""

from collections.abc import Sequence
from importlib import import_module
from pathlib import Path

# Importa python-docx dinamicamente para evitar falha imediata caso não esteja instalado
try:
    Document = import_module("docx").Document
    TEM_PYTHON_DOCX = True
except ImportError:
    TEM_PYTHON_DOCX = False


def ler_docx(caminho: Path) -> str:
    """Extrai texto de parágrafos e tabelas de um arquivo .docx.

    Args:
        caminho: Caminho para o arquivo .docx a ser lido.

    Returns:
        Texto consolidado de parágrafos e linhas de tabelas separadas por ' | '.

    Raises:
        RuntimeError: Se a biblioteca `python-docx` não estiver instalada.
    """
    if not TEM_PYTHON_DOCX:
        raise RuntimeError(
            "Para ler arquivos .docx, instale o python-docx: pip install python-docx"
        )

    partes_texto: list[str] = []
    doc = Document(str(caminho))

    for paragrafo in doc.paragraphs:
        if paragrafo.text.strip():
            partes_texto.append(paragrafo.text)

    for tabela in doc.tables:
        for linha in tabela.rows:
            celulas = [celula.text.strip() for celula in linha.cells if celula.text.strip()]
            if celulas:
                partes_texto.append(" | ".join(celulas))

    return "\n".join(partes_texto).strip()


def extrair_texto_documento(caminho_arquivo: str | Path) -> str:
    """Identifica a extensão (.docx ou .pdf) e retorna o texto ou a referência para o Gemini.

    Args:
        caminho_arquivo: Caminho do arquivo .docx ou .pdf.

    Returns:
        Texto extraído (para .docx) ou marcador indicando anexo nativo (para .pdf).

    Raises:
        FileNotFoundError: Se o arquivo não existir.
        ValueError: Se o formato não for suportado ou o .docx estiver vazio.
    """
    caminho = Path(caminho_arquivo)

    if not caminho.is_file():
        raise FileNotFoundError(f"O arquivo '{caminho}' não foi encontrado.")

    extensao = caminho.suffix.lower()

    if extensao == ".docx":
        conteudo = ler_docx(caminho)
        if not conteudo:
            raise ValueError(f"Não foi possível extrair texto do arquivo '{caminho.name}'.")
        return conteudo

    if extensao == ".pdf":
        return f"[Arquivo PDF '{caminho.name}' anexado diretamente para leitura nativa pela IA.]"

    raise ValueError(
        f"Formato '{extensao}' não suportado. Utilize apenas arquivos .docx ou .pdf."
    )


def extrair_textos_multiplos_documentos(caminhos: Sequence[str | Path]) -> str:
    """Consolida o texto de múltiplos documentos de referência com delimitadores.

    Args:
        caminhos: Sequência de caminhos de arquivos .docx e/ou .pdf.

    Returns:
        Texto único contendo todos os documentos delimitados por cabeçalho e rodapé.

    Raises:
        ValueError: Se a lista de caminhos estiver vazia.
    """
    if not caminhos:
        raise ValueError("Nenhum documento de referência foi informado para extração.")

    blocos: list[str] = []
    for idx, caminho_item in enumerate(caminhos, start=1):
        caminho = Path(caminho_item)
        texto = extrair_texto_documento(caminho)
        blocos.append(
            f"=== DOCUMENTO DE REFERÊNCIA {idx}: {caminho.name} ===\n"
            f"{texto}\n"
            f"=== FIM DO DOCUMENTO DE REFERÊNCIA {idx} ==="
        )

    return "\n\n".join(blocos)