"""Módulo responsável pela renderização e interação da interface web (Streamlit)."""

from datetime import datetime
import json

# Streamlit é um framework em Python para criar aplicações web interativas rapidamente
import streamlit as st

from config import MODELO_FIXO
from prompts import TipoDocumento, listar_tipos_disponiveis
from src.dados.banco_dados import salvar_revisao_no_banco
from src.processamento.orquestrador import processar_documentos
from src.processamento.revisao_json import SessaoRevisao


def _renderizar_bloco_entrada(
    mapa_rotulo_para_tipo: dict[str, TipoDocumento],
) -> tuple[str, list, bool]:
    """Renderiza o formulário de seleção de tipo documental e upload de arquivos."""
    with st.container(border=True):
        rotulo_selecionado = st.selectbox(
            "Tipo de Documento:",
            options=list(mapa_rotulo_para_tipo.keys()),
        )

        arquivos_enviados = st.file_uploader(
            "Documentos de referência (.docx ou .pdf):",
            type=["docx", "pdf"],
            accept_multiple_files=True,
        )

        processar = st.button(
            "Processar Documentos",
            type="primary",
            disabled=not arquivos_enviados,
        )

    return rotulo_selecionado, arquivos_enviados, processar


def _renderizar_coluna_revisao(sessao: SessaoRevisao) -> None:
    """Renderiza a coluna de curadoria das frases geradas pela IA."""
    st.subheader("Revisão das Frases da IA")

    # Seletor do campo do JSON atualmente em curadoria
    if sessao.campos_disponiveis:
        campo_escolhido = st.selectbox(
            "Campo em revisão:",
            options=sessao.campos_disponiveis,
            index=sessao.campos_disponiveis.index(sessao.campo_ativo),
        )
        if campo_escolhido != sessao.campo_ativo:
            sessao.definir_campo_ativo(campo_escolhido)

    cont = sessao.obter_contadores()
    st.caption(
        f"Mantidas da IA: {cont['mantidas_ia']} | "
        f"Retiradas: {cont['removidas_ia']} | "
        f"Adicionadas: {cont['adicionadas']} | "
        f"Total no JSON: {cont['total_final']}"
    )

    # Exibe cada frase com botões de decisão (✓ manter / ✕ retirar)
    itens = sessao.obter_itens()
    if not itens:
        st.info("Nenhuma frase listada neste campo. Você pode adicionar uma frase abaixo.")
    else:
        for idx, item in enumerate(itens):
            c1, c2, c3 = st.columns([0.1, 0.1, 0.8])
            with c1:
                if st.button(
                    "✓",
                    key=f"manter_{sessao.campo_ativo}_{idx}",
                    type="primary" if item.mantida else "secondary",
                    help="Manter frase",
                ):
                    sessao.definir_decisao(idx, True)
                    st.rerun()
            with c2:
                if st.button(
                    "✕",
                    key=f"retirar_{sessao.campo_ativo}_{idx}",
                    type="primary" if not item.mantida else "secondary",
                    help="Retirar frase",
                ):
                    sessao.definir_decisao(idx, False)
                    st.rerun()
            with c3:
                prefixo = "**[+]**" if item.origem == "usuario" else "**[IA]**"
                texto_exibido = f"{prefixo} {item.texto}"
                if not item.mantida:
                    st.markdown(f"~~{texto_exibido}~~")
                else:
                    st.markdown(texto_exibido)

    # Formulário para o usuário incluir novas frases manualmente
    st.divider()
    with st.form("form_nova_frase", clear_on_submit=True):
        nova_frase = st.text_input("Adicionar nova frase:")
        if st.form_submit_button("+ Adicionar"):
            if nova_frase.strip():
                sessao.adicionar_frase(nova_frase.strip())
                st.rerun()
            else:
                st.warning("Digite uma frase antes de adicionar.")


def _renderizar_coluna_json(sessao: SessaoRevisao) -> None:
    """Renderiza a pré-visualização do JSON, downloads e salvamento no banco."""
    st.subheader("JSON Extraído (Pré-visualização)")
    json_revisado = sessao.gerar_json_revisado()
    texto_json_revisado = json.dumps(json_revisado, indent=2, ensure_ascii=False)
    st.code(texto_json_revisado, language="json")

    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
    nome_base = sessao.tipo_documento or "resultado"

    # Botões para download local do JSON revisado e do histórico completo
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        st.download_button(
            label="Baixar JSON Revisado",
            data=texto_json_revisado.encode("utf-8"),
            file_name=f"{nome_base}_{carimbo}_revisado.json",
            mime="application/json",
            type="primary",
            use_container_width=True,
        )
    with col_b2:
        registro_completo = json.dumps(
            sessao.gerar_registro_completo(), indent=2, ensure_ascii=False
        )
        st.download_button(
            label="Baixar Histórico de Alterações",
            data=registro_completo.encode("utf-8"),
            file_name=f"{nome_base}_{carimbo}_historico.json",
            mime="application/json",
            use_container_width=True,
        )

    # Persistência da revisão e do histórico no banco PostgreSQL
    st.divider()
    if st.button("Salvar Revisão no Banco de Dados", type="primary", use_container_width=True):
        try:
            salvar_revisao_no_banco(sessao.gerar_registro_completo())
            st.success("Revisão salva no banco de dados com sucesso!")
        except Exception as erro:
            st.error(f"Erro ao salvar no banco: {erro}")


def executar_interface() -> None:
    """Configura a página Streamlit e coordena os blocos da interface web."""
    st.set_page_config(
        page_title="Extrator de Informações para Auditoria",
        layout="wide",
    )

    st.title("Extrator de Informações para Auditoria")
    st.caption(f"Modelo: {MODELO_FIXO}")

    # Mapeia rótulos amigáveis para o Enum TipoDocumento
    mapa_rotulo_para_tipo: dict[str, TipoDocumento] = {
        tipo.value: tipo for tipo in listar_tipos_disponiveis()
    }

    # --- Bloco 1: Entrada de Dados ---
    rotulo_selecionado, arquivos_enviados, processar = _renderizar_bloco_entrada(
        mapa_rotulo_para_tipo
    )

    # --- Processamento dos Documentos Enviados ---
    if processar and arquivos_enviados:
        tipo_documento = mapa_rotulo_para_tipo[rotulo_selecionado]
        arquivos_para_processar = [
            (arquivo.name, arquivo.getvalue()) for arquivo in arquivos_enviados
        ]

        with st.spinner("Extraindo texto e analisando documentos com a IA..."):
            try:
                sessao_criada = processar_documentos(
                    arquivos=arquivos_para_processar,
                    tipo_documento=tipo_documento,
                )
                # Armazena a sessão de revisão no estado do Streamlit para sobreviver a reruns
                st.session_state["sessao_revisao"] = sessao_criada
                st.success("Extração concluída! Revise as frases abaixo ou baixe o JSON.")
            except Exception as erro:
                st.error(f"Erro na extração: {erro}")

    # --- Bloco 2: Visualização e Revisão Lado a Lado ---
    sessao: SessaoRevisao | None = st.session_state.get("sessao_revisao")

    if sessao is not None:
        col_json, col_revisao = st.columns(2, gap="large")
        with col_revisao:
            _renderizar_coluna_revisao(sessao)
        with col_json:
            _renderizar_coluna_json(sessao)
