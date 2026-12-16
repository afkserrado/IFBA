"""Módulo responsável pela revisão manual das frases geradas pela IA e pelo histórico de alterações."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
from typing import Any

from config import obter_pasta_downloads


NOME_ARQUIVO_HISTORICO: str = "historico_revisoes_ia.json"


@dataclass
class ItemRevisao:
    """Representa uma frase/item de uma lista gerada pela IA ou adicionada pelo usuário."""

    texto: str
    origem: str = "ia"  # "ia" ou "usuario"
    mantida: bool = True


def detectar_campos_editaveis(dados_json: dict[str, Any]) -> list[str]:
    """Identifica as chaves de topo do JSON que armazenam listas de frases (strings).

    Prioriza a chave 'Metodologia' quando presente para alinhar ao prompt principal.

    Args:
        dados_json: Dicionário JSON retornado pela IA.

    Returns:
        Lista com os nomes das chaves cujos valores são listas de strings.
    """
    campos_encontrados: list[str] = []

    for chave, valor in dados_json.items():
        if isinstance(valor, list) and all(isinstance(item, str) for item in valor):
            campos_encontrados.append(chave)

    if "Metodologia" in campos_encontrados:
        campos_encontrados.remove("Metodologia")
        campos_encontrados.insert(0, "Metodologia")

    return campos_encontrados


class SessaoRevisao:
    """Mantém a resposta original da IA, as decisões do usuário (✓/✕/+) e o relatório de alterações."""

    def __init__(
        self,
        resposta_original_ia: dict[str, Any],
        tipo_documento: str,
        modelo: str,
        temperatura: float,
        top_p: float,
        top_k: int,
        documentos_referencia: list[str],
        caminho_json_original: Path | None = None,
    ) -> None:
        self.resposta_original_ia: dict[str, Any] = copy.deepcopy(resposta_original_ia)
        self.tipo_documento: str = tipo_documento
        self.modelo: str = modelo
        self.temperatura: float = temperatura
        self.top_p: float = top_p
        self.top_k: int = top_k
        self.documentos_referencia: list[str] = list(documentos_referencia)
        self.caminho_json_original: str = str(caminho_json_original) if caminho_json_original else ""

        self.campos_disponiveis: list[str] = detectar_campos_editaveis(self.resposta_original_ia)
        self.campo_ativo: str = self.campos_disponiveis[0] if self.campos_disponiveis else ""

        # Mapeia cada campo editável à sua lista de ItemRevisao
        self._itens_por_campo: dict[str, list[ItemRevisao]] = {
            campo: [
                ItemRevisao(texto=frase, origem="ia", mantida=True)
                for frase in self.resposta_original_ia.get(campo, [])
            ]
            for campo in self.campos_disponiveis
        }

    def obter_itens(self, campo: str | None = None) -> list[ItemRevisao]:
        """Retorna a lista de itens em revisão para o campo informado (ou o campo ativo)."""
        alvo = campo or self.campo_ativo
        return self._itens_por_campo.get(alvo, [])

    def definir_campo_ativo(self, campo: str) -> None:
        """Altera o campo de lista atualmente selecionado para revisão."""
        if campo in self._itens_por_campo:
            self.campo_ativo = campo

    def definir_decisao(self, indice: int, mantida: bool, campo: str | None = None) -> None:
        """Marca uma frase como mantida (✓) ou removida (✕)."""
        itens = self.obter_itens(campo)
        if 0 <= indice < len(itens):
            itens[indice].mantida = mantida

    def adicionar_frase(self, texto: str, campo: str | None = None) -> ItemRevisao:
        """Adiciona uma nova frase escrita pelo usuário dentro do campo JSON selecionado."""
        texto_limpo = texto.strip()
        if not texto_limpo:
            raise ValueError("Digite uma frase válida antes de adicionar.")

        alvo = campo or self.campo_ativo
        if not alvo:
            # Se o JSON não tiver nenhum campo de lista, cria um campo padrão para receber frases
            alvo = "Itens_Adicionados"
            self.campos_disponiveis.append(alvo)
            self.campo_ativo = alvo
            self._itens_por_campo[alvo] = []

        novo_item = ItemRevisao(texto=texto_limpo, origem="usuario", mantida=True)
        self._itens_por_campo.setdefault(alvo, []).append(novo_item)
        return novo_item

    def gerar_json_revisado(self) -> dict[str, Any]:
        """Constrói o JSON final aplicando todas as frases mantidas e adicionadas."""
        resultado = copy.deepcopy(self.resposta_original_ia)
        for campo, itens in self._itens_por_campo.items():
            resultado[campo] = [item.texto for item in itens if item.mantida]
        return resultado

    def obter_alteracoes_por_campo(self) -> dict[str, dict[str, list[str]]]:
        """Retorna, por campo, quais frases da IA foram mantidas/removidas e quais foram adicionadas."""
        alteracoes: dict[str, dict[str, list[str]]] = {}
        for campo, itens in self._itens_por_campo.items():
            alteracoes[campo] = {
                "frases_mantidas_ia": [
                    item.texto for item in itens if item.origem == "ia" and item.mantida
                ],
                "frases_removidas_ia": [
                    item.texto for item in itens if item.origem == "ia" and not item.mantida
                ],
                "frases_adicionadas_usuario": [
                    item.texto for item in itens if item.origem == "usuario" and item.mantida
                ],
            }
        return alteracoes

    def obter_contadores(self, campo: str | None = None) -> dict[str, int]:
        """Retorna os totais de frases mantidas, removidas e adicionadas no campo atual."""
        itens = self.obter_itens(campo)
        return {
            "mantidas_ia": sum(1 for i in itens if i.origem == "ia" and i.mantida),
            "removidas_ia": sum(1 for i in itens if i.origem == "ia" and not i.mantida),
            "adicionadas": sum(1 for i in itens if i.origem == "usuario" and i.mantida),
            "total_final": sum(1 for i in itens if i.mantida),
        }

    def gerar_resumo_legivel(self) -> str:
        """Gera um texto descritivo indicando exatamente o que foi retirado e o que foi adicionado."""
        alteracoes = self.obter_alteracoes_por_campo()
        blocos_resumo: list[str] = []

        for campo, detalhes in alteracoes.items():
            removidas = detalhes["frases_removidas_ia"]
            adicionadas = detalhes["frases_adicionadas_usuario"]
            partes: list[str] = []

            if removidas:
                lista_rem = "; ".join(f'"{frase}"' for frase in removidas)
                partes.append(f"tirou: {lista_rem}")
            if adicionadas:
                lista_add = "; ".join(f'"{frase}"' for frase in adicionadas)
                partes.append(f"adicionou: {lista_add}")

            if partes:
                blocos_resumo.append(f"[{campo}] " + " | ".join(partes))

        if not blocos_resumo:
            return "Nenhuma alteração realizada em relação à resposta original da IA."

        return " || ".join(blocos_resumo)

    def gerar_registro_completo(self) -> dict[str, Any]:
        """Monta o registro completo contendo resposta original da IA, resposta revisada e diff."""
        alteracoes_por_campo = self.obter_alteracoes_por_campo()
        alteracoes_campo_ativo = alteracoes_por_campo.get(
            self.campo_ativo,
            {
                "frases_mantidas_ia": [],
                "frases_removidas_ia": [],
                "frases_adicionadas_usuario": [],
            },
        )

        return {
            "data_hora_revisao": datetime.now().isoformat(timespec="seconds"),
            "tipo_documento": self.tipo_documento,
            "modelo": self.modelo,
            "parametros_geracao": {
                "temperatura": self.temperatura,
                "top_p": self.top_p,
                "top_k": self.top_k,
            },
            "documentos_referencia": self.documentos_referencia,
            "arquivo_json_original_ia": self.caminho_json_original,
            "campo_principal_revisado": self.campo_ativo,
            "resumo_alteracoes": self.gerar_resumo_legivel(),
            "alteracoes": {
                "frases_mantidas_ia": alteracoes_campo_ativo["frases_mantidas_ia"],
                "frases_removidas_ia": alteracoes_campo_ativo["frases_removidas_ia"],
                "frases_adicionadas_usuario": alteracoes_campo_ativo["frases_adicionadas_usuario"],
                "detalhamento_por_campo": alteracoes_por_campo,
            },
            "resposta_original_ia": self.resposta_original_ia,
            "resposta_revisada": self.gerar_json_revisado(),
        }


def salvar_revisao_e_historico(
    sessao: SessaoRevisao,
    pasta_destino: Path | None = None,
) -> tuple[Path, Path]:
    """Salva o JSON revisado em arquivo próprio e registra a resposta da IA + alterações no histórico.

    Args:
        sessao: Instância de SessaoRevisao com o estado atual da curadoria do usuário.
        pasta_destino: Pasta opcional para salvamento (padrão: Downloads do usuário).

    Returns:
        Tupla (caminho_json_revisado, caminho_historico_revisoes).
    """
    pasta = pasta_destino or obter_pasta_downloads()
    pasta.mkdir(parents=True, exist_ok=True)

    nome_base = sessao.tipo_documento.strip() or "resultado"
    carimbo_tempo = datetime.now().strftime("%Y%m%d_%H%M%S")

    # 1. Salva o JSON final revisado pronto para uso
    caminho_revisado = pasta / f"{nome_base}_{carimbo_tempo}_revisado.json"
    json_revisado = sessao.gerar_json_revisado()
    caminho_revisado.write_text(
        json.dumps(json_revisado, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # 2. Monta o registro completo (original + revisado + o que tirou + o que adicionou)
    registro = sessao.gerar_registro_completo()
    registro["arquivo_json_revisado"] = str(caminho_revisado)

    # 3. Acrescenta ao histórico acumulado em Downloads/historico_revisoes_ia.json
    caminho_historico = pasta / NOME_ARQUIVO_HISTORICO
    historico_existente: list[dict[str, Any]] = []

    if caminho_historico.is_file():
        try:
            conteudo_atual = json.loads(caminho_historico.read_text(encoding="utf-8"))
            if isinstance(conteudo_atual, list):
                historico_existente = conteudo_atual
        except (json.JSONDecodeError, OSError):
            historico_existente = []

    historico_existente.append(registro)
    caminho_historico.write_text(
        json.dumps(historico_existente, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return caminho_revisado, caminho_historico
