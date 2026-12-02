"""Parte 1 da AV2: estatísticas NÃO paramétricas do tempo de resposta do POST /extrair.

Lê os CSVs de coleta (coletar.py) e produz, por conjunto (referência, produção e os dois juntos) e por ponto de
medida (cliente: o que quem chama espera, de ponta a ponta; servidor: latencia_total_s do rastro, do primeiro byte
recebido ao último enviado):
- n, mín, p25, mediana (p50), p75, p90, p95, p99, máx, média, desvio-padrão e IQR, em ms;
- intervalo de confiança de 95 % do p95 e do p99 por bootstrap (10.000 reamostras, seed fixa);
- boxplot e gráfico de violino (SVG);
- o SLA "p95 < limite" para cada --sla-ms pedido.
Percentil = numpy.quantile, método linear (tipo 7 de Hyndman e Fan, 1996). Só entram pedidos com HTTP 200; os demais
são contados à parte.

Uso:
  uv run python monitoring/estatisticas/relatorio_latencia.py                       (lê coletas/, grava em saida/)
  uv run python monitoring/estatisticas/relatorio_latencia.py --saida monitoring/estatisticas/resultados
  uv run python monitoring/estatisticas/relatorio_latencia.py --entrada monitoring/estatisticas/saida --prefixo publico_ --sla-ms 400 --sla-ms 1500
Saídas: latencia.md, latencia_resumo.csv, latencia_boxplot.svg, latencia_violino.svg e, se a coleta tem a ordem da
corrida, latencia_ordem.svg (tempo por ordem do pedido) e a tabela por bloco de 10 pedidos.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

import comum  # noqa: E402
import estatisticas as est  # noqa: E402

MEDIDAS = {"cliente": "tempo_cliente_ms", "servidor": "latencia_servidor_ms"}
SLA_PADRAO = [400.0, 20000.0]  # o exemplo do professor e o SLA proposto para este serviço (ver RELATORIO.md)


def series(dados: dict[str, list[dict]]) -> dict[tuple[str, str], list[float]]:
    """{(conjunto, medida): [ms, ...]} com o total = referência + produção."""
    saida = {}
    for medida, coluna in MEDIDAS.items():
        for conjunto, linhas in dados.items():
            saida[(conjunto, medida)] = comum.numeros(linhas, coluna)
        saida[("total", medida)] = saida[("referencia", medida)] + saida[("producao", medida)]
    return saida


def calcular(dados: dict[str, list[dict]], slas: list[float], percentil_sla: float = 95, seed: int = 0) -> dict:
    resultado = {"grupos": {}, "slas": [], "fora_do_200": {}}
    for conjunto, linhas in dados.items():
        fora = [linha.get("http_status") for linha in linhas if str(linha.get("http_status")) != "200"]
        resultado["fora_do_200"][conjunto] = {"n_pedidos": len(linhas), "n_fora_do_200": len(fora), "status": sorted(set(fora))}
    for (conjunto, medida), x in series(dados).items():
        if not x:
            continue
        resumo = est.resumo_nao_parametrico(x)
        resumo["ic95_p95"] = est.ic_bootstrap_percentil(x, 95, seed=seed)
        resumo["ic95_p99"] = est.ic_bootstrap_percentil(x, 99, seed=seed)
        resumo["acima_do_p99"] = est.observacoes_acima(len(x), 99)
        resultado["grupos"][(conjunto, medida)] = resumo
        for limite in slas:
            resultado["slas"].append({"conjunto": conjunto, "medida": medida, **est.avaliar_sla(x, limite, percentil_sla)})
    resultado["blocos"] = blocos(por_ordem(dados))
    return resultado


def _caixas(eixo, dados, rotulos, cores):
    caixas = eixo.boxplot(dados, tick_labels=rotulos, patch_artist=True, widths=0.5, whis=1.5,
                          medianprops={"color": comum.TINTA, "linewidth": 2},
                          flierprops={"markersize": 3, "markeredgecolor": comum.TINTA_FRACA})
    for caixa, cor in zip(caixas["boxes"], cores):
        caixa.set_facecolor(cor)
        caixa.set_alpha(0.6)


def figura_latencia(dados: dict[str, list[dict]], tipo: str, slas: list[float], medidas: tuple[str, ...] = tuple(MEDIDAS)):
    """Boxplot ou violino ("boxplot" | "violino") por conjunto, um painel por ponto de medida."""
    plt = comum.preparar_matplotlib()
    s = series(dados)
    ordem = ["referencia", "producao", "total"]
    rotulos = [comum.NOME[c] for c in ordem]
    cores = [comum.COR[c] for c in ordem]
    figura, eixos = plt.subplots(1, len(medidas), figsize=(5.5 * len(medidas), 4.2), facecolor="white", sharey=True, squeeze=False)
    eixos = eixos[0]
    for eixo, medida in zip(eixos, medidas):
        grupo = [np.asarray(s[(c, medida)]) / 1000 for c in ordem]
        if tipo == "boxplot":
            _caixas(eixo, grupo, rotulos, cores)
        else:
            partes = eixo.violinplot(grupo, showmedians=True, showextrema=True, quantiles=[[0.95, 0.99]] * len(grupo))
            for corpo, cor in zip(partes["bodies"], cores):
                corpo.set_facecolor(cor)
                corpo.set_alpha(0.55)
            for chave in ("cmedians", "cmins", "cmaxes", "cbars", "cquantiles"):
                if chave in partes:
                    partes[chave].set_color(comum.TINTA)
                    partes[chave].set_linewidth(1)
            eixo.set_xticks(range(1, len(ordem) + 1), rotulos)
        for i, g in enumerate(grupo, start=1):
            p95 = float(np.quantile(g, 0.95))
            eixo.annotate(f"p95 {comum.br(p95, 1)} s", (i, p95), xytext=(14, 0), textcoords="offset points",
                          fontsize=7, color=comum.TINTA, va="center")
        for limite in slas:
            if limite / 1000 <= max(float(np.max(g)) for g in grupo) * 1.05:
                eixo.axhline(limite / 1000, color="#c62828", linewidth=0.8, linestyle="--")
                eixo.text(0.01, limite / 1000, f"SLA p95 < {comum.br(limite / 1000, 1)} s", fontsize=7, color="#c62828",
                          va="bottom", transform=eixo.get_yaxis_transform())
        comum.estilo(eixo, f"medido no {medida} (s)")
    eixos[0].set_ylabel("tempo de resposta (s)", fontsize=8, color=comum.TINTA_FRACA)
    if tipo == "boxplot":
        sub = "caixa = p25-p75, traço = mediana, hastes = 1,5 IQR, pontos = além das hastes"
    else:
        sub = "densidade estimada (kernel); traços: mín, mediana, p95, p99, máx"
    figura.suptitle(f"Tempo de resposta do POST /extrair ({sub})", fontsize=10, color=comum.TINTA, x=0.01, ha="left")
    figura.tight_layout()
    return figura


def por_ordem(dados: dict[str, list[dict]]) -> list[dict]:
    """Pedidos com HTTP 200 na ordem em que foram feitos (coluna ordem_corrida, se a coleta foi intercalada)."""
    linhas = [x for c in dados.values() for x in c if str(x.get("http_status")) == "200" and x.get("ordem_corrida")]
    return sorted(linhas, key=lambda x: int(x["ordem_corrida"]))


def blocos(linhas: list[dict], tamanho: int = 10) -> list[dict]:
    """Mediana do tempo (cliente) e das chamadas ao modelo por bloco de pedidos consecutivos da corrida."""
    saida = []
    for i in range(0, len(linhas), tamanho):
        b = linhas[i:i + tamanho]
        chamadas = [[float(v) for v in str(x.get("saida.latencias_chamadas_s", "")).split("|") if v] for x in b]
        saida.append({
            "pedidos": f"{b[0]['ordem_corrida']}-{b[-1]['ordem_corrida']}",
            "minuto": float(b[0].get("segundos_desde_inicio") or 0) / 60,
            "mediana_ms": float(np.median([float(x["tempo_cliente_ms"]) for x in b])),
            "chamada1_s": float(np.median([c[0] for c in chamadas if c])) if any(chamadas) else float("nan"),
            "demais_chamadas_s": float(np.median([v for c in chamadas for v in c[1:]])) if any(len(c) > 1 for c in chamadas) else float("nan"),
            "alarme": any(str(x.get("alarme_latencia")) == "1" for x in b),
            "energia": sorted({f"{x.get('energia')}/lpm {x.get('pouca_energia')}" for x in b}),
            "termico": sorted({str(x.get("termico")) for x in b}),
        })
    return saida


def figura_ordem(dados: dict[str, list[dict]]):
    """Tempo de cada pedido na ordem da corrida, por conjunto, com a mediana móvel de 10: mostra aquecimento ou deriva."""
    plt = comum.preparar_matplotlib()
    linhas = por_ordem(dados)
    figura, eixo = plt.subplots(figsize=(11, 3.8), facecolor="white")
    for conjunto in ("referencia", "producao"):
        sub = [x for x in linhas if x["conjunto"] == conjunto]
        eixo.scatter([int(x["ordem_corrida"]) for x in sub], [float(x["tempo_cliente_ms"]) / 1000 for x in sub], s=9,
                     color=comum.COR[conjunto], alpha=0.75, label=comum.NOME[conjunto])
    tempos = np.asarray([float(x["tempo_cliente_ms"]) / 1000 for x in linhas])
    if tempos.size >= 10:
        movel = [float(np.median(tempos[max(0, i - 9):i + 1])) for i in range(tempos.size)]
        eixo.plot([int(x["ordem_corrida"]) for x in linhas], movel, color=comum.TINTA, linewidth=1.5, label="mediana móvel (10)")
    eixo.set_xlabel("ordem do pedido na corrida", fontsize=8, color=comum.TINTA_FRACA)
    eixo.set_ylabel("tempo no cliente (s)", fontsize=8, color=comum.TINTA_FRACA)
    eixo.legend(fontsize=8, frameon=False)
    comum.estilo(eixo, "Tempo de resposta por ordem do pedido (referência e produção intercaladas)")
    figura.tight_layout()
    return figura


def graficos(dados: dict[str, list[dict]], saida: Path, slas: list[float]) -> list[Path]:
    caminhos = []
    for tipo in ("boxplot", "violino"):
        figura = figura_latencia(dados, tipo, slas)
        caminhos.append(comum.salvar_svg(figura, saida / f"latencia_{tipo}.svg"))
        comum.preparar_matplotlib().close(figura)
    if por_ordem(dados):
        figura = figura_ordem(dados)
        caminhos.append(comum.salvar_svg(figura, saida / "latencia_ordem.svg"))
        comum.preparar_matplotlib().close(figura)
    return caminhos


def _ms(v: float) -> str:
    return comum.br(v, 0)


def markdown(resultado: dict, slas: list[float], percentil_sla: float) -> str:
    linhas = ["# Tempo de resposta do POST /extrair", "",
              "Gerado por `relatorio_latencia.py`. Valores em **milissegundos**, só pedidos com HTTP 200. Percentil pelo "
              "método linear do numpy (tipo 7 de Hyndman e Fan). IC 95 % por bootstrap (10.000 reamostras).", ""]
    for conjunto, info in resultado["fora_do_200"].items():
        linhas.append(f"- {comum.NOME[conjunto]}: {info['n_pedidos']} pedidos, {info['n_fora_do_200']} fora do HTTP 200 {info['status'] or ''}")
    linhas.append("")
    cab = ["conjunto", "medida", "n", "mín", "p25", "p50", "p75", "p90", "p95 [IC 95 %]", "p99 [IC 95 %]", "máx", "média", "desvio", "IQR"]
    tabela = []
    for (conjunto, medida), r in resultado["grupos"].items():
        tabela.append([
            comum.NOME[conjunto], medida, r["n"], _ms(r["min"]), _ms(r["p25"]), _ms(r["p50"]), _ms(r["p75"]), _ms(r["p90"]),
            f"**{_ms(r['p95'])}** [{_ms(r['ic95_p95'][0])}; {_ms(r['ic95_p95'][1])}]",
            f"{_ms(r['p99'])} [{_ms(r['ic95_p99'][0])}; {_ms(r['ic95_p99'][1])}]",
            _ms(r["max"]), _ms(r["media"]), _ms(r["desvio"]), _ms(r["iqr"]),
        ])
    linhas += [comum.tabela_md(cab, tabela), ""]
    total = resultado["grupos"].get(("total", "cliente"))
    if total:
        linhas += [f"Com n = {total['n']}, só ~{comum.br(total['acima_do_p99'], 1)} pedidos ficam acima do p99: ele depende de "
                   "um ou dois pedidos e o intervalo de confiança dele é largo. O p95 se apoia em ~"
                   f"{comum.br(est.observacoes_acima(total['n'], 95), 1)} pedidos e é bem mais estável.", ""]
    linhas += [f"## SLA: p{percentil_sla:g} abaixo do limite", ""]
    tabela = [[comum.NOME[s["conjunto"]], s["medida"], _ms(s["limite_ms"]), _ms(s["valor_ms"]),
               "sim" if s["cumpre"] else "**não**", comum.br(100 * s["fracao_acima_do_limite"], 1) + " %"]
              for s in resultado["slas"]]
    linhas += [comum.tabela_md(["conjunto", "medida", "limite (ms)", f"p{percentil_sla:g} (ms)", "cumpre?", "pedidos acima do limite"], tabela), ""]
    linhas += ["![boxplot](latencia_boxplot.svg)", "", "![violino](latencia_violino.svg)", ""]
    if resultado.get("blocos"):
        linhas += ["## Ao longo da corrida (blocos de 10 pedidos consecutivos)", "",
                   "Mediana do tempo no cliente e das chamadas ao modelo (1ª chamada e as demais, em s), estado de energia e aviso "
                   "térmico do `pmset` lidos no fim do bloco, e o alarme (mediana acima de 2x a do primeiro bloco).", ""]
        tabela = [[b["pedidos"], comum.br(b["minuto"], 1), _ms(b["mediana_ms"]), comum.br(b["chamada1_s"], 2), comum.br(b["demais_chamadas_s"], 2),
                   ", ".join(b["energia"]), ", ".join(b["termico"]), "**sim**" if b["alarme"] else ""] for b in resultado["blocos"]]
        linhas += [comum.tabela_md(["pedidos", "minuto", "mediana (ms)", "1ª chamada (s)", "demais (s)", "energia", "térmico", "alarme"], tabela),
                   "", "![por ordem](latencia_ordem.svg)", ""]
    return "\n".join(linhas)


def gravar_csv(resultado: dict, caminho: Path) -> None:
    campos = ["conjunto", "medida", "n", "min", *(f"p{p}" for p in est.PERCENTIS), "max", "media", "desvio", "iqr",
              "ic95_p95_baixo", "ic95_p95_alto", "ic95_p99_baixo", "ic95_p99_alto"]
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escritor = csv.DictWriter(saida, fieldnames=campos)
        escritor.writeheader()
        for (conjunto, medida), r in resultado["grupos"].items():
            linha = {"conjunto": conjunto, "medida": medida, "n": r["n"]}
            linha.update({c: round(r[c], 2) for c in campos[3:] if c in r})
            linha.update({"ic95_p95_baixo": round(r["ic95_p95"][0], 2), "ic95_p95_alto": round(r["ic95_p95"][1], 2),
                          "ic95_p99_baixo": round(r["ic95_p99"][0], 2), "ic95_p99_alto": round(r["ic95_p99"][1], 2)})
            escritor.writerow(linha)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--entrada", type=Path, default=comum.COLETAS, help="pasta com referencia.csv e producao.csv")
    parser.add_argument("--prefixo", default="", help="prefixo dos CSVs (ex.: publico_)")
    parser.add_argument("--saida", type=Path, default=comum.SAIDA)
    parser.add_argument("--sla-ms", type=float, action="append", help=f"limite do SLA em ms; repita para vários (padrão {SLA_PADRAO})")
    parser.add_argument("--percentil-sla", type=float, default=95)
    args = parser.parse_args(argv)
    slas = args.sla_ms or SLA_PADRAO

    dados = comum.ler_coletas(args.entrada, args.prefixo)
    resultado = calcular(dados, slas, args.percentil_sla)
    args.saida.mkdir(parents=True, exist_ok=True)
    graficos(dados, args.saida, slas)
    gravar_csv(resultado, args.saida / "latencia_resumo.csv")
    texto = markdown(resultado, slas, args.percentil_sla)
    (args.saida / "latencia.md").write_text(texto, encoding="utf-8")
    print(texto)
    print(f"\ngravado em {args.saida}: latencia.md, latencia_resumo.csv e os SVG")


if __name__ == "__main__":
    main()
