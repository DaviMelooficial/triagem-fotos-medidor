"""Leitura dos CSVs de coleta e estilo dos gráficos, comuns aos relatórios e ao dashboard."""

from __future__ import annotations

import csv
from pathlib import Path

AQUI = Path(__file__).resolve().parent
COLETAS = AQUI / "coletas"  # versionado: as coletas reais que dão os números do RELATORIO.md
RESULTADOS = AQUI / "resultados"  # versionado: relatórios e gráficos gerados a partir de coletas/
SAIDA = AQUI / "saida"  # fora do git: o que cada um gerar por conta própria
CONJUNTOS = ("referencia", "producao")
NOME = {"referencia": "referência", "producao": "produção", "total": "total"}
COR = {"referencia": "#2a78d6", "producao": "#eb6834", "total": "#6b6a63"}
TINTA, TINTA_FRACA, GRADE, EIXO = "#1f1f1e", "#6b6a63", "#ecebe6", "#c9c8c1"


def arquivos_de_coleta(pasta: Path, prefixo: str = "") -> dict[str, Path]:
    return {c: pasta / f"{prefixo}{c}.csv" for c in CONJUNTOS}


def ler_coletas(pasta: Path = COLETAS, prefixo: str = "") -> dict[str, list[dict]]:
    """{"referencia": [linha, ...], "producao": [...]}; cada linha é o dict do CSV (valores em texto)."""
    dados = {}
    for conjunto, arquivo in arquivos_de_coleta(pasta, prefixo).items():
        if not arquivo.is_file():
            raise FileNotFoundError(f"{arquivo} não existe (rode coletar.py, ou aponte --entrada/--prefixo)")
        with arquivo.open(encoding="utf-8") as entrada:
            dados[conjunto] = list(csv.DictReader(entrada))
    return dados


def numeros(linhas: list[dict], coluna: str, so_ok: bool = True) -> list[float]:
    """Valores numéricos da coluna; com so_ok, só pedidos com HTTP 200."""
    saida = []
    for linha in linhas:
        if so_ok and str(linha.get("http_status")) != "200":
            continue
        valor = linha.get(coluna)
        if valor in (None, ""):
            continue
        saida.append(float(valor))
    return saida


def valores(linhas: list[dict], coluna: str) -> list[str]:
    """Valores em texto (para variáveis discretas), só pedidos com HTTP 200 e valor presente."""
    return [linha[coluna] for linha in linhas if str(linha.get("http_status")) == "200" and linha.get(coluna) not in (None, "")]


def estilo(eixo, titulo: str) -> None:
    eixo.set_title(titulo, fontsize=9, color=TINTA, loc="left")
    eixo.tick_params(labelsize=8, colors=TINTA_FRACA)
    for lado in ("top", "right"):
        eixo.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        eixo.spines[lado].set_color(EIXO)
    eixo.grid(axis="y", color=GRADE, linewidth=0.8)
    eixo.set_axisbelow(True)


def preparar_matplotlib():
    """Backend sem janela e SVG reproduzível (mesmos dados -> mesmo arquivo, sem data nem ids aleatórios)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["svg.hashsalt"] = "av2-estatisticas"
    plt.rcParams["font.family"] = "DejaVu Sans"
    return plt


def salvar_svg(figura, caminho: Path) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(caminho, format="svg", metadata={"Date": None})
    return caminho


def tabela_md(cabecalho: list[str], linhas: list[list]) -> str:
    saida = ["| " + " | ".join(cabecalho) + " |", "|" + "|".join("---" for _ in cabecalho) + "|"]
    saida += ["| " + " | ".join(str(c) for c in linha) + " |" for linha in linhas]
    return "\n".join(saida)


def br(valor: float, casas: int = 0) -> str:
    """Número no formato brasileiro: 1.234,5."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")
