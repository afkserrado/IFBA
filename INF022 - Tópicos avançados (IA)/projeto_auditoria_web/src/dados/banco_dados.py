"""Módulo responsável por salvar o histórico de revisões no PostgreSQL (Supabase)."""

import json
import os
import psycopg2
from dotenv import load_dotenv

# Carrega as variáveis de ambiente do arquivo .env (como DATABASE_URL)
load_dotenv()


def _extrair_frases(alteracoes: dict, chaves_possiveis: list[str]) -> list[str]:
    """Extrai e normaliza frases de uma categoria específica (adicionadas ou apagadas).

    Args:
        alteracoes: Dicionário com o detalhamento das alterações da revisão.
        chaves_possiveis: Lista de chaves alternativas a serem buscadas no dicionário.

    Returns:
        Lista de strings com as frases extraídas (prefixadas pelo campo, quando aplicável).
    """
    frases: list[str] = []

    for chave in chaves_possiveis:
        valor = alteracoes.get(chave)
        if isinstance(valor, list):
            frases.extend(str(item) for item in valor)
        elif isinstance(valor, dict):
            for campo, itens in valor.items():
                if isinstance(itens, list):
                    frases.extend(f"[{campo}] {item}" for item in itens)

    return frases


def salvar_revisao_no_banco(registro: dict) -> None:
    """Persiste uma revisão de auditoria na tabela `revisoes_auditoria` do PostgreSQL.

    Salva o JSON original gerado pela IA, as frases adicionadas pelo usuário,
    as frases removidas e o JSON final revisado.

    Args:
        registro: Dicionário contendo os dados da revisão (tipo_documento, modelo,
            documentos_referencia, resumo_alteracoes, alteracoes,
            resposta_original_ia e resposta_revisada).

    Raises:
        RuntimeError: Se a variável de ambiente DATABASE_URL não estiver configurada.
    """
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "Variável DATABASE_URL não configurada. Adicione a URL do banco no .env."
        )

    alteracoes_brutas = registro.get("alteracoes", {}) or {}

    frases_adicionadas = _extrair_frases(
        alteracoes_brutas,
        ["frases_adicionadas_usuario", "frases_adicionadas", "adicionadas"],
    )
    frases_apagadas = _extrair_frases(
        alteracoes_brutas,
        ["frases_removidas_ia", "frases_retiradas_ia", "frases_removidas", "removidas"],
    )

    sql = """
        INSERT INTO revisoes_auditoria (
            tipo_documento,
            modelo,
            documentos_referencia,
            resumo_alteracoes,
            alteracoes,
            frases_apagadas,
            resposta_original_ia,
            resposta_revisada
        )
        VALUES (%s, %s, %s::jsonb, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb);
    """

    valores = (
        registro.get("tipo_documento", ""),
        registro.get("modelo", ""),
        json.dumps(registro.get("documentos_referencia", []), ensure_ascii=False),
        registro.get("resumo_alteracoes", ""),
        json.dumps(frases_adicionadas, ensure_ascii=False),
        json.dumps(frases_apagadas, ensure_ascii=False),
        json.dumps(registro.get("resposta_original_ia", {}), ensure_ascii=False),
        json.dumps(registro.get("resposta_revisada", {}), ensure_ascii=False),
    )

    with psycopg2.connect(database_url) as conexao:
        with conexao.cursor() as cursor:
            cursor.execute(sql, valores)
        conexao.commit()