"""Partes 2 e 3 da AV2: referência x produção numa variável de ENTRADA e numa de SAÍDA.

O teste sai da regra do enunciado (estatisticas.tipo_variavel): variável contínua (reais não negativos, inteiros com
amplitude > 100; intensidade de pixel 0-255 conta como contínua) -> distância de Kolmogorov-Smirnov; caso contrário
-> PSI, com as próprias categorias como faixas. Padrões, justificados no RELATORIO.md:
- entrada: entrada.media_l (luminância média da foto, 0-255) -> contínua -> KS;
- saída:   saida.confianca_geral (fração de votos das 3 respostas: 1/3, 2/3 ou 1) -> discreta -> PSI.

Para o KS: D, onde ele acontece, F_ref e F_prod nesse ponto, p-valor (scipy.stats.ks_2samp), valor crítico com
alfa = 0,05 e o gráfico das duas ECDFs com o segmento do D. Para o PSI: tabela de contagens e massas, contribuição de
cada faixa, PSI, KL(ref||prod), KL(prod||ref) e a conferência PSI = KL(ref||prod) + KL(prod||ref); gráfico de barras.
Anexo (--anexo, ligado por padrão): todas as variáveis do log, cada uma com o teste que a regra indica.

Uso:
  uv run python monitoring/estatisticas/relatorio_drift.py                                   (lê coletas/, grava em saida/)
  uv run python monitoring/estatisticas/relatorio_drift.py --saida monitoring/estatisticas/resultados
  uv run python monitoring/estatisticas/relatorio_drift.py --variavel-entrada entrada.contraste_l --variavel-saida saida.precisa_revisao
  uv run python monitoring/estatisticas/relatorio_drift.py --entrada monitoring/estatisticas/saida --prefixo publico_
Saídas: drift.md, drift_entrada.svg, drift_saida.svg, drift_anexo.csv.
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

ENTRADA_PADRAO = "entrada.media_l"
SAIDA_PADRAO = "saida.confianca_geral"
# Fora do anexo: identificadores, tempos (são a parte 1), listas e o histograma de L em 16 colunas (é uma variável só).
FORA_DO_ANEXO = {"entrada.formato", "entrada.modo_cor", "saida.campos_nulos", "saida.latencias_chamadas_s"}


def variaveis_do_log(linhas: list[dict]) -> list[str]:
    colunas = list(dict.fromkeys(c for linha in linhas for c in linha))
    return [c for c in colunas if c.startswith(("entrada.", "saida.")) and not c.startswith("entrada.hist_l_")
            and c not in FORA_DO_ANEXO and "latencia" not in c]


def analisar(dados: dict[str, list[dict]], variavel: str, alfa: float = 0.05) -> dict:
    ref, prod = comum.valores(dados["referencia"], variavel), comum.valores(dados["producao"], variavel)
    if len(ref) < 2 or len(prod) < 2:
        raise ValueError(f"{variavel}: amostra insuficiente (referência {len(ref)}, produção {len(prod)})")
    resultado = est.comparar(ref, prod, alfa=alfa)
    resultado["variavel"] = variavel
    return resultado


def figura_ks(dados: dict[str, list[dict]], r: dict):
    plt = comum.preparar_matplotlib()
    ref = np.sort(np.asarray(comum.numeros(dados["referencia"], r["variavel"])))
    prod = np.sort(np.asarray(comum.numeros(dados["producao"], r["variavel"])))
    figura, (esq, dir_) = plt.subplots(1, 2, figsize=(11, 4), facecolor="white")
    for x, conjunto in ((ref, "referencia"), (prod, "producao")):
        esq.step(np.concatenate([[x[0]], x]), np.concatenate([[0], np.arange(1, x.size + 1) / x.size]), where="post",
                 color=comum.COR[conjunto], linewidth=1.8, label=f"{comum.NOME[conjunto]} (n={x.size})")
    esq.vlines(r["x_do_D"], r["F_ref_no_x"], r["F_prod_no_x"], color=comum.TINTA, linewidth=2.5)
    esq.annotate(f"D = {comum.br(r['D'], 3)}\nem x = {comum.br(r['x_do_D'], 1)}", (r["x_do_D"], (r["F_ref_no_x"] + r["F_prod_no_x"]) / 2),
                 xytext=(8, 0), textcoords="offset points", fontsize=8, color=comum.TINTA, va="center")
    esq.set_ylabel("F(x) = fração das fotos com valor <= x", fontsize=8, color=comum.TINTA_FRACA)
    esq.legend(fontsize=8, frameon=False, loc="upper left")
    comum.estilo(esq, f"ECDF de {r['variavel']} e a distância de Kolmogorov-Smirnov")
    limites = np.histogram_bin_edges(np.concatenate([ref, prod]), bins=20)
    dir_.hist(ref, bins=limites, density=True, color=comum.COR["referencia"], alpha=0.55, edgecolor="white", label=comum.NOME["referencia"])
    dir_.hist(prod, bins=limites, density=True, histtype="step", color=comum.COR["producao"], linewidth=2, label=comum.NOME["producao"])
    dir_.legend(fontsize=8, frameon=False)
    comum.estilo(dir_, f"histograma (densidade) de {r['variavel']}")
    figura.tight_layout()
    return figura


def grafico_ks(dados: dict[str, list[dict]], r: dict, caminho: Path) -> Path:
    figura = figura_ks(dados, r)
    comum.salvar_svg(figura, caminho)
    comum.preparar_matplotlib().close(figura)
    return caminho


def figura_psi(r: dict):
    plt = comum.preparar_matplotlib()
    figura, (esq, dir_) = plt.subplots(1, 2, figsize=(11, 3.8), facecolor="white")
    pos = np.arange(len(r["faixas"]))
    largura = 0.38
    esq.bar(pos - largura / 2, r["p_ref"], largura, color=comum.COR["referencia"], label=f"{comum.NOME['referencia']} (n={r['n_ref']})")
    esq.bar(pos + largura / 2, r["p_prod"], largura, color=comum.COR["producao"], label=f"{comum.NOME['producao']} (n={r['n_prod']})")
    for i, (a, b) in enumerate(zip(r["p_ref"], r["p_prod"])):
        esq.annotate(f"{100 * a:.0f}%", (i - largura / 2, a), ha="center", va="bottom", fontsize=7, color=comum.TINTA)
        esq.annotate(f"{100 * b:.0f}%", (i + largura / 2, b), ha="center", va="bottom", fontsize=7, color=comum.TINTA)
    esq.set_xticks(pos, [f.replace(".", ",") for f in r["faixas"]])
    esq.legend(fontsize=8, frameon=False)
    comum.estilo(esq, f"massas por faixa de {r['variavel']}")
    cores = [comum.COR["producao"] if c > 0 else comum.COR["referencia"] for c in r["contribuicao"]]
    dir_.bar(pos, r["contribuicao"], 0.5, color=cores)
    dir_.set_xticks(pos, [f.replace(".", ",") for f in r["faixas"]])
    comum.estilo(dir_, f"contribuição de cada faixa: (q - p) ln(q/p); soma = PSI = {comum.br(r['psi'], 4)}")
    figura.tight_layout()
    return figura


def grafico_psi(r: dict, caminho: Path) -> Path:
    figura = figura_psi(r)
    comum.salvar_svg(figura, caminho)
    comum.preparar_matplotlib().close(figura)
    return caminho


def _f(v: float, casas: int = 4) -> str:
    return comum.br(v, casas)


def _g(v: float) -> str:
    """3 algarismos significativos com vírgula (p-valores, que podem ser muito pequenos)."""
    return f"{v:.3g}".replace(".", ",")


TITULO = {"entrada": "Entrada", "saida": "Saída"}
TIPO = {"continua": "contínua", "discreta": "discreta"}


def secao_ks(r: dict, papel: str, figura: str) -> list[str]:
    alerta = "ALERTA" if r["D"] >= est.D_ALERTA_AULA else "TRANQUILO"
    return [
        f"## {TITULO[papel]}: `{r['variavel']}` ({TIPO[r['tipo']]} -> KS)", "",
        comum.tabela_md(["n ref", "n prod", "D", "onde (x)", "F_ref(x)", "F_prod(x)", "p-valor", f"valor crítico (alfa = {_g(r['alfa'])})", "rejeita H0?"],
                        [[r["n_ref"], r["n_prod"], f"**{_f(r['D'])}**", _f(r["x_do_D"], 2), _f(r["F_ref_no_x"]), _f(r["F_prod_no_x"]),
                          _g(r["p_valor"]), _f(r["valor_critico"]), "sim" if r["rejeita_h0"] else "não"]]),
        "",
        f"D calculado pelas ECDFs aqui e pelo `scipy.stats.ks_2samp`: {_f(r['D'])} e {_f(r['D_scipy'])}. "
        f"Regra didática da aula 003 (D >= {_f(est.D_ALERTA_AULA, 2)}): **{alerta}**.", "",
        f"![ECDF e histograma]({figura})", "",
    ]


def secao_psi(r: dict, papel: str, figura: str) -> list[str]:
    linhas = [[c.replace(".", ","), a, b, _f(p), _f(q), _f(t), _f(tl)] for c, a, b, p, q, t, tl in
              zip(r["faixas"], r["contagem_ref"], r["contagem_prod"], r["p_ref"], r["p_prod"], r["contribuicao"], r["contribuicao_jeffreys"])]
    linhas.append(["**soma**", r["n_ref"], r["n_prod"], "1", "1", f"**{_f(r['psi'])}**", f"**{_f(r['psi_jeffreys'])}**"])
    return [
        f"## {TITULO[papel]}: `{r['variavel']}` ({TIPO[r['tipo']]} -> PSI)", "",
        f"Faixas = as próprias categorias. p = massa na referência, q = na produção; eps = {r['eps']:g} (massa zero vira eps, como na aula 008).", "",
        comum.tabela_md(["faixa", "n ref", "n prod", "p (ref)", "q (prod)", "(q - p) ln(q/p)", "idem com Jeffreys (+0,5)"], linhas), "",
        comum.tabela_md(["PSI (eps)", "KL(ref || prod)", "KL(prod || ref)", "KL(ref||prod) + KL(prod||ref)", "leitura (0,10 / 0,25)",
                         "PSI esperado sem drift", "ruído 95 %"],
                        [[f"**{_f(r['psi'])}**", _f(r["kl_ref_prod"]), _f(r["kl_prod_ref"]), _f(r["kl_simetrizada"]), r["leitura"],
                          _f(r["psi_esperado_sem_drift"]), _f(r["psi_ruido_95"])]]), "",
        "PSI = soma (q - p) ln(q/p) = soma q ln(q/p) + soma p ln(p/q) = KL(prod||ref) + KL(ref||prod): a divergência de "
        "Kullback-Leibler simetrizada (J de Jeffreys). A coluna da soma das duas KL confere a igualdade.", "",
        f"**Sensibilidade à suavização.** Com eps = {r['eps']:g} (aula 008) o PSI é {_f(r['psi'])}; com Jeffreys (+0,5 em cada "
        f"contagem antes de virar massa) é **{_f(r['psi_jeffreys'])}** (KL simetrizada com as mesmas massas: "
        f"{_f(r['kl_simetrizada_jeffreys'])}). Quando nenhuma faixa está vazia os dois quase coincidem; quando uma faixa tem 0 "
        "num conjunto, o termo dela vira ~ q ln(q/eps) e cresce sem limite à medida que eps diminui, enquanto o de Jeffreys fica "
        "limitado pelo tamanho da amostra. "
        + ("Aqui há faixa vazia: " + ", ".join(f for f, a, b in zip(r["faixas"], r["contagem_ref"], r["contagem_prod"]) if a == 0 or b == 0)
           + "." if any(a == 0 or b == 0 for a, b in zip(r["contagem_ref"], r["contagem_prod"])) else "Aqui nenhuma faixa está vazia."), "",
        f"![massas e contribuição por faixa]({figura})", "",
    ]


def anexo(dados: dict[str, list[dict]], alfa: float) -> list[dict]:
    linhas = []
    for variavel in variaveis_do_log(dados["referencia"] + dados["producao"]):
        try:
            r = analisar(dados, variavel, alfa)
        except ValueError:
            continue
        linhas.append({
            "variavel": variavel, "tipo": r["tipo"], "teste": r["teste"], "n_ref": r["n_ref"], "n_prod": r["n_prod"],
            "estatistica": round(r["D"] if r["teste"] == "ks" else r["psi"], 4),
            "p_valor_ks": f"{r['p_valor']:.3g}" if r["teste"] == "ks" else "",
            "valor_critico_ks": round(r["valor_critico"], 4) if r["teste"] == "ks" else "",
            "psi_jeffreys": round(r["psi_jeffreys"], 4) if r["teste"] == "psi" else "",
            "faixas_vazias": sum(a == 0 or b == 0 for a, b in zip(r["contagem_ref"], r["contagem_prod"])) if r["teste"] == "psi" else "",
            "leitura": ("rejeita H0" if r["rejeita_h0"] else "não rejeita H0") if r["teste"] == "ks" else est.leitura_psi(r["psi_jeffreys"]),
        })
    return linhas


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--entrada", type=Path, default=comum.COLETAS)
    parser.add_argument("--prefixo", default="")
    parser.add_argument("--saida", type=Path, default=comum.SAIDA)
    parser.add_argument("--variavel-entrada", default=ENTRADA_PADRAO)
    parser.add_argument("--variavel-saida", default=SAIDA_PADRAO)
    parser.add_argument("--alfa", type=float, default=0.05)
    parser.add_argument("--sem-anexo", action="store_true", help="não calcula as demais variáveis")
    args = parser.parse_args(argv)

    dados = comum.ler_coletas(args.entrada, args.prefixo)
    args.saida.mkdir(parents=True, exist_ok=True)
    texto = ["# Referência x produção: KS e PSI", "",
             "Gerado por `relatorio_drift.py`. Só pedidos com HTTP 200. O teste de cada variável sai da regra do enunciado: "
             "contínua -> Kolmogorov-Smirnov; discreta -> PSI.", ""]
    for papel, variavel in (("entrada", args.variavel_entrada), ("saida", args.variavel_saida)):
        r = analisar(dados, variavel, args.alfa)
        figura = f"drift_{papel}.svg"
        if r["teste"] == "ks":
            grafico_ks(dados, r, args.saida / figura)
            texto += secao_ks(r, papel, figura)
        else:
            grafico_psi(r, args.saida / figura)
            texto += secao_psi(r, papel, figura)
    if not args.sem_anexo:
        linhas = anexo(dados, args.alfa)
        with (args.saida / "drift_anexo.csv").open("w", newline="", encoding="utf-8") as saida:
            escritor = csv.DictWriter(saida, fieldnames=list(linhas[0]))
            escritor.writeheader()
            escritor.writerows(linhas)
        texto += ["## Anexo: todas as variáveis do log, com o teste que a regra indica", "",
                  "Sem correção de multiplicidade: com muitas variáveis a 5 %, algum p < 0,05 aparece por acaso. A leitura do PSI usa "
                  "o de Jeffreys: com faixa vazia o PSI com eps = 1e-6 é dominado pelo eps (ver a coluna de faixas vazias).", "",
                  comum.tabela_md(["variável", "tipo", "teste", "n ref", "n prod", "D ou PSI (eps)", "PSI (Jeffreys)", "faixas vazias",
                                   "p (KS)", "crítico (KS)", "leitura"],
                                  [[x["variavel"], TIPO[x["tipo"]], x["teste"].upper(), x["n_ref"], x["n_prod"], _f(x["estatistica"]),
                                    _f(x["psi_jeffreys"]) if x["teste"] == "psi" else "", x["faixas_vazias"],
                                    _g(float(x["p_valor_ks"])) if x["p_valor_ks"] else "", _f(x["valor_critico_ks"]) if x["teste"] == "ks" else "",
                                    x["leitura"]] for x in linhas]), ""]
    conteudo = "\n".join(texto)
    (args.saida / "drift.md").write_text(conteudo, encoding="utf-8")
    print(conteudo)
    print(f"\ngravado em {args.saida}: drift.md, drift_entrada.svg, drift_saida.svg" + ("" if args.sem_anexo else ", drift_anexo.csv"))


if __name__ == "__main__":
    main()
