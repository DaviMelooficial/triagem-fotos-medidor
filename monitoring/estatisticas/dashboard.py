"""Painel Streamlit da AV2: percentis e SLA do tempo de resposta, KS da entrada e PSI da saída.

Lê só os CSVs de coleta (padrão: monitoring/estatisticas/coletas/, versionados): funciona sem o serviço rodando,
sem as fotos e sem GPU. Na barra lateral dá para apontar outra pasta (ex.: a coleta do caminho público em saida/,
com prefixo publico_).

Uso:
  uv run streamlit run monitoring/estatisticas/dashboard.py        (ou: just dashboard)
  abre em http://localhost:8501
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

import comum  # noqa: E402
import estatisticas as est  # noqa: E402
import relatorio_drift  # noqa: E402
import relatorio_latencia  # noqa: E402

CORES_ALERTA = {"ALERTA": "#c62828", "INVESTIGAR": "#ef6c00", "TRANQUILO": "#2e7d32", "INCONCLUSIVO": "#546e7a"}
MIN_AMOSTRAS = 8  # como nas aulas 003 e 008: com menos que isso o alerta é INCONCLUSIVO


def desenhar(figura) -> None:
    """Mostra a figura e a fecha: o Streamlit reroda o script a cada clique e o pyplot acumularia figuras abertas."""
    st.pyplot(figura)
    import matplotlib.pyplot as plt

    plt.close(figura)


def cartao(estado: str, texto: str) -> None:
    st.markdown(
        f"<div style='padding:0.8rem 1rem;border-radius:8px;background:{CORES_ALERTA[estado]};color:white'>"
        f"<b>{estado}</b> &nbsp; {texto}</div>",
        unsafe_allow_html=True,
    )


@st.cache_data
def carregar(pasta: str, prefixo: str) -> dict[str, list[dict]]:
    return comum.ler_coletas(Path(pasta), prefixo)


def secao_latencia(dados: dict[str, list[dict]]) -> None:
    st.header("1. Tempo de resposta do POST /extrair")
    st.markdown(
        "Percentis **não paramétricos** (numpy, método linear = tipo 7 de Hyndman e Fan) do tempo de cada pedido com "
        "HTTP 200. **Cliente**: medido por quem chama, de ponta a ponta. **Servidor**: `latencia_total_s` do rastro. "
        "O SLA é sobre um percentil (o p95, por padrão): \"95 % dos pedidos respondem em menos de X ms\"."
    )
    with st.sidebar:
        st.subheader("Tempo de resposta")
        medida = st.radio("ponto de medida", list(relatorio_latencia.MEDIDAS), horizontal=True)
        percentil = st.select_slider("percentil do SLA", options=[50, 90, 95, 99], value=95)
        limite = st.slider("limite do SLA (ms)", min_value=100, max_value=60_000, value=20_000, step=100)
    resultado = relatorio_latencia.calcular(dados, [float(limite)], percentil)
    linhas = []
    for (conjunto, med), r in resultado["grupos"].items():
        if med != medida:
            continue
        linhas.append({
            "conjunto": comum.NOME[conjunto], "n": r["n"], "mín": round(r["min"]), "p25": round(r["p25"]),
            "p50 (mediana)": round(r["p50"]), "p75": round(r["p75"]), "p90": round(r["p90"]), "p95": round(r["p95"]),
            "IC 95 % do p95": f"{r['ic95_p95'][0]:.0f} - {r['ic95_p95'][1]:.0f}", "p99": round(r["p99"]),
            "IC 95 % do p99": f"{r['ic95_p99'][0]:.0f} - {r['ic95_p99'][1]:.0f}", "máx": round(r["max"]),
            "média": round(r["media"]), "IQR": round(r["iqr"]),
        })
    st.dataframe(linhas, hide_index=True)
    total = next(s for s in resultado["slas"] if s["conjunto"] == "total" and s["medida"] == medida)
    estado = "TRANQUILO" if total["cumpre"] else "ALERTA"
    cartao(estado, f"p{percentil} = {total['valor_ms']:,.0f} ms contra o limite de {limite:,} ms "
                   f"({100 * total['fracao_acima_do_limite']:.1f} % dos pedidos acima do limite)".replace(",", "."))
    col1, col2 = st.columns(2)
    with col1:
        desenhar(relatorio_latencia.figura_latencia(dados, "boxplot", [float(limite)], (medida,)))
    with col2:
        desenhar(relatorio_latencia.figura_latencia(dados, "violino", [float(limite)], (medida,)))
    if relatorio_latencia.por_ordem(dados):
        st.subheader("Ao longo da corrida")
        desenhar(relatorio_latencia.figura_ordem(dados))
        st.caption("Referência e produção foram intercaladas numa corrida só: os dois conjuntos sofrem o mesmo aquecimento "
                   "da máquina. Uma mediana móvel que sobe indica que o servidor fica mais lento sob carga contínua.")


def mostrar_ks(dados: dict[str, list[dict]], r: dict) -> None:
    if min(r["n_ref"], r["n_prod"]) < MIN_AMOSTRAS:
        cartao("INCONCLUSIVO", f"menos de {MIN_AMOSTRAS} amostras em algum conjunto")
    else:
        estado = "ALERTA" if r["D"] >= est.D_ALERTA_AULA else "TRANQUILO"
        cartao(estado, f"D = {r['D']:.4f} (regra da aula 003: alerta se D >= {est.D_ALERTA_AULA:.2f})")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("D (Kolmogorov-Smirnov)", f"{r['D']:.4f}")
    c2.metric("p-valor", f"{r['p_valor']:.3g}")
    c3.metric(f"valor crítico (alfa = {r['alfa']:g})", f"{r['valor_critico']:.4f}")
    c4.metric("rejeita H0?", "sim" if r["rejeita_h0"] else "não")
    desenhar(relatorio_drift.figura_ks(dados, r))
    st.caption(f"D = max |F_ref(x) - F_prod(x)|, atingido em x = {r['x_do_D']:.2f} "
               f"(F_ref = {r['F_ref_no_x']:.3f}, F_prod = {r['F_prod_no_x']:.3f}).")


def mostrar_psi(r: dict) -> None:
    if min(r["n_ref"], r["n_prod"]) < MIN_AMOSTRAS:
        cartao("INCONCLUSIVO", f"menos de {MIN_AMOSTRAS} amostras em algum conjunto")
    else:
        # Mesmo critério do anexo: o alerta usa o PSI com Jeffreys, que não explode quando uma faixa fica vazia.
        psi = r["psi_jeffreys"]
        estado = "TRANQUILO" if psi < est.PSI_ESTAVEL else "INVESTIGAR" if psi < est.PSI_FORTE else "ALERTA"
        cartao(estado, f"PSI com Jeffreys = {psi:.4f}: {est.leitura_psi(psi)} (cortes {est.PSI_ESTAVEL:.2f} / {est.PSI_FORTE:.2f}; "
                       f"com eps da aula: {r['psi']:.4f})")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("PSI", f"{r['psi']:.4f}")
    c2.metric("KL(ref || prod)", f"{r['kl_ref_prod']:.4f}")
    c3.metric("KL(prod || ref)", f"{r['kl_prod_ref']:.4f}")
    c4.metric("PSI com Jeffreys (+0,5)", f"{r['psi_jeffreys']:.4f}")
    st.dataframe([
        {"faixa": f, "n ref": a, "n prod": b, "p (ref)": round(p, 4), "q (prod)": round(q, 4), "(q - p) ln(q/p)": round(t, 4),
         "idem com Jeffreys (+0,5)": round(tl, 4)}
        for f, a, b, p, q, t, tl in zip(r["faixas"], r["contagem_ref"], r["contagem_prod"], r["p_ref"], r["p_prod"], r["contribuicao"],
                                        r["contribuicao_jeffreys"])
    ], hide_index=True)
    desenhar(relatorio_drift.figura_psi(r))
    st.caption(f"PSI = KL(ref||prod) + KL(prod||ref) = {r['kl_ref_prod']:.4f} + {r['kl_prod_ref']:.4f} = "
               f"{r['kl_simetrizada']:.4f} (eps = {r['eps']:g}). Com Jeffreys (+0,5 por contagem) o PSI é {r['psi_jeffreys']:.4f}: "
               "difere muito do eps quando alguma faixa está vazia. PSI esperado sem drift: "
               f"{r['psi_esperado_sem_drift']:.4f}; ruído de amostragem (95 %): {r['psi_ruido_95']:.4f}.")


def secao_drift(dados: dict[str, list[dict]]) -> None:
    st.header("2. Referência x produção")
    st.markdown(
        "Regra do enunciado, aplicada automaticamente: variável **contínua** (reais não negativos, inteiros com "
        "amplitude > 100; a luminância 0-255 conta como contínua) -> **Kolmogorov-Smirnov**; **discreta** "
        "(texto, booleano, inteiro com amplitude <= 100, real com até 10 valores distintos) -> **PSI**."
    )
    variaveis = relatorio_drift.variaveis_do_log(dados["referencia"] + dados["producao"])
    padrao = [relatorio_drift.ENTRADA_PADRAO, relatorio_drift.SAIDA_PADRAO]
    with st.sidebar:
        st.subheader("Drift")
        escolhida = st.selectbox("variável", variaveis, index=variaveis.index(padrao[0]) if padrao[0] in variaveis else 0)
    for variavel in dict.fromkeys([*padrao, escolhida]):
        if variavel not in variaveis:
            continue
        r = relatorio_drift.analisar(dados, variavel)
        papel = "entrada pedida" if variavel == padrao[0] else "saída pedida" if variavel == padrao[1] else "escolhida na barra lateral"
        st.subheader(f"`{variavel}` ({papel}): {relatorio_drift.TIPO[r['tipo']]} -> {r['teste'].upper()}")
        if r["teste"] == "ks":
            mostrar_ks(dados, r)
        else:
            mostrar_psi(r)


def main() -> None:
    st.set_page_config(page_title="AV2: estatísticas de monitoramento", layout="wide")
    st.title("Estatísticas de monitoramento do /extrair")
    with st.sidebar:
        st.subheader("Dados")
        pasta = st.text_input("pasta dos CSVs", str(comum.COLETAS))
        prefixo = st.text_input("prefixo dos arquivos", "")
    try:
        dados = carregar(pasta, prefixo)
    except FileNotFoundError as erro:
        st.error(str(erro))
        st.stop()
    backend = {linha.get("backend") for linhas in dados.values() for linha in linhas} - {None, ""}
    st.caption(f"Fonte: {pasta} ({', '.join(f'{comum.NOME[c]} {len(v)} pedidos' for c, v in dados.items())}; backend: {', '.join(sorted(backend))}).")
    secao_latencia(dados)
    secao_drift(dados)


main()
