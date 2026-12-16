"""Módulo responsável pela comunicação com a API do Google Gemini e salvamento do JSON gerado."""

import json
from pathlib import Path
import re
import time

from google import genai
from google.genai import types
from google.genai.errors import APIError

from config import (
    GEMINI_API_KEY,
    TEMPERATURA_PADRAO,
    TOP_K_PADRAO,
    TOP_P_PADRAO,
)


def _limpar_resposta_json(texto_bruto: str) -> str:
    """Remove eventuais cercas Markdown (```json ... ```) da resposta do modelo.

    Args:
        texto_bruto: Texto retornado pela API do Gemini.

    Returns:
        String JSON limpa, pronta para ser convertida via `json.loads`.
    """
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", texto_bruto.strip()).strip()


def consultar_gemini(
    prompt_completo: str,
    modelo: str,
    temperatura: float = TEMPERATURA_PADRAO,
    top_k: int = TOP_K_PADRAO,
    top_p: float = TOP_P_PADRAO,
    caminhos_pdfs: list[Path] | None = None,
) -> dict:
    """Envia o prompt (e eventuais PDFs) à API do Google Gemini e retorna o JSON convertido.

    Realiza upload temporário dos PDFs na File API do Gemini, executa até 3 tentativas
    em caso de indisponibilidade temporária (códigos 429 ou 503) e garante a remoção
    dos arquivos enviados ao final da requisição.

    Args:
        prompt_completo: Prompt montado com as instruções e textos extraídos.
        modelo: Identificador do modelo Gemini a ser utilizado.
        temperatura: Grau de aleatoriedade da geração.
        top_k: Limite de tokens candidatos por passo.
        top_p: Limite de probabilidade acumulada (nucleus sampling).
        caminhos_pdfs: Lista opcional de caminhos para arquivos PDF a anexar.

    Returns:
        Dicionário Python resultante do parsing do JSON retornado pela IA.

    Raises:
        RuntimeError: Se a chave GEMINI_API_KEY estiver ausente, se a API falhar
            ou se a resposta não for um JSON válido.
    """
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "Chave GEMINI_API_KEY não encontrada.\n"
            "Crie um arquivo '.env' na raiz do projeto com: GEMINI_API_KEY=sua_chave"
        )

    cliente = genai.Client(api_key=GEMINI_API_KEY)

    configuracao = types.GenerateContentConfig(
        temperature=temperatura,
        top_p=top_p,
        top_k=top_k,
        response_mime_type="application/json",
    )

    arquivos_enviados = []
    try:
        if caminhos_pdfs:
            for caminho_pdf in caminhos_pdfs:
                print(f"Enviando PDF '{caminho_pdf.name}' para leitura nativa no Gemini...")
                arquivos_enviados.append(cliente.files.upload(file=str(caminho_pdf)))

        conteudo_envio = [*arquivos_enviados, prompt_completo] if arquivos_enviados else prompt_completo

        print(f"\nEnviando documento para '{modelo}' (Google Gemini)...")

        texto_bruto = ""
        ultimo_erro: Exception | None = None

        for tentativa in range(1, 4):
            try:
                resposta = cliente.models.generate_content(
                    model=modelo,
                    contents=conteudo_envio,
                    config=configuracao,
                )
                texto_bruto = resposta.text or ""
                ultimo_erro = None
                break
            except APIError as erro_api:
                ultimo_erro = erro_api
                if erro_api.code in (429, 503) and tentativa < 3:
                    espera = tentativa * 4
                    print(f"Servidor ocupado ({erro_api.code}). Tentando novamente em {espera}s...")
                    time.sleep(espera)
                    continue
                raise RuntimeError(
                    f"A API do Gemini retornou erro ({erro_api.code}): {erro_api.message}"
                ) from erro_api
            except Exception as erro:
                raise RuntimeError(f"Erro durante a comunicação com o Gemini: {erro}") from erro

        if ultimo_erro is not None:
            raise RuntimeError(f"Falha após 3 tentativas no Gemini: {ultimo_erro}")
    finally:
        for arq in arquivos_enviados:
            try:
                cliente.files.delete(name=arq.name)
            except Exception:
                pass

    texto_final = _limpar_resposta_json(texto_bruto)

    try:
        return json.loads(texto_final)
    except json.JSONDecodeError as erro_json:
        raise RuntimeError(
            f"A resposta do modelo '{modelo}' não pôde ser convertida em JSON válido.\n"
            f"Conteúdo recebido:\n{texto_final or '[vazio]'}"
        ) from erro_json