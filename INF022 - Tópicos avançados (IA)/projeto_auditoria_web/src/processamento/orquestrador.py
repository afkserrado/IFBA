"""Módulo orquestrador do fluxo de extração de documentos e criação da sessão de revisão."""

from pathlib import Path
import tempfile

from config import (
    MODELO_FIXO,
    TEMPERATURA_PADRAO,
    TOP_K_PADRAO,
    TOP_P_PADRAO,
)
from prompts import TipoDocumento, montar_prompt_extracao
from src.ia.cliente_gemini import consultar_gemini
from src.processamento.leitor_documentos import extrair_textos_multiplos_documentos
from src.processamento.revisao_json import SessaoRevisao


def processar_documentos(
    arquivos: list[tuple[str, bytes]],
    tipo_documento: TipoDocumento,
) -> SessaoRevisao:
    """Executa o pipeline completo de extração a partir dos arquivos enviados.

    Grava os arquivos em diretório temporário, extrai o conteúdo textual de arquivos `.docx`, anexa os `.pdf` para leitura nativa pelo Gemini, monta o prompt e retorna uma instância de `SessaoRevisao` pronta para curadoria.

    Args:
        arquivos: Lista de tuplas `(nome_arquivo, conteudo_bytes)` dos uploads.
        tipo_documento: Tipo documental selecionado pelo usuário.

    Returns:
        Instância de `SessaoRevisao` preenchida com a resposta original da IA.
    """
    with tempfile.TemporaryDirectory() as pasta_temp:
        caminhos_temp: list[Path] = []
        for nome_arquivo, conteudo in arquivos:
            caminho_destino = Path(pasta_temp) / nome_arquivo
            caminho_destino.write_bytes(conteudo)
            caminhos_temp.append(caminho_destino)

        # Extrai texto de .docx e marca .pdf para leitura nativa pelo Gemini
        texto_documento = extrair_textos_multiplos_documentos(caminhos_temp)
        prompt_final = montar_prompt_extracao(texto_documento, tipo_documento)
        caminhos_pdfs = [c for c in caminhos_temp if c.suffix.lower() == ".pdf"]

        dados_extraidos = consultar_gemini(
            prompt_completo=prompt_final,
            modelo=MODELO_FIXO,
            temperatura=TEMPERATURA_PADRAO,
            top_k=TOP_K_PADRAO,
            top_p=TOP_P_PADRAO,
            caminhos_pdfs=caminhos_pdfs,
        )

    return SessaoRevisao(
        resposta_original_ia=dados_extraidos,
        tipo_documento=tipo_documento.name.lower(),
        modelo=MODELO_FIXO,
        temperatura=TEMPERATURA_PADRAO,
        top_p=TOP_P_PADRAO,
        top_k=TOP_K_PADRAO,
        documentos_referencia=[nome for nome, _ in arquivos],
    )
