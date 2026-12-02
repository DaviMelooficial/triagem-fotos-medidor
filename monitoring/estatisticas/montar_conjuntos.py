"""Monta os conjuntos de REFERÊNCIA e de PRODUÇÃO a partir das fotos reais de campo (que não vão para o git).

- referência (curada, "ideal"): N fotos dos lotes de maio que pessoas rotularam como display digital legível,
  sem motivo de problema e com a leitura anotada (critério do rótulo humano, independente das variáveis monitoradas);
- produção (realista): N fotos sorteadas uniformemente do lote de julho, SEM filtro nenhum (a mistura real de campo:
  sem display, ilegível, eletromecânico...), excluindo qualquer foto que já esteja na referência.

Toda foto escolhida precisa ser um input válido do /extrair (JPEG que abre e decodifica inteiro); a que não for é
pulada, a próxima do sorteio entra no lugar e o total de substituições é impresso.

Saídas:
- <listas>/referencia.csv e <listas>/producao.csv: ordem, caminho da foto, sha256. Ficam FORA do git
  (padrão: dados/estatisticas/, coberto pelo .gitignore), porque o caminho tem o nome do arquivo de campo;
- <manifesto> (versionado): só dados anônimos — conjunto, ordem, sha256 dos bytes, largura x altura, período e, na
  referência, a categoria do rótulo humano. Nenhum nome de arquivo, número de medidor ou leitura.

Uso:
  uv run python monitoring/estatisticas/montar_conjuntos.py --base <pasta com os lotes> --rotulos <consolidado.csv>
  (opções: --n 150 --seed 2026 --lotes-referencia 200526,210526,220526 --lote-producao 030726)
"""

import argparse
import csv
import hashlib
import io
import random
import sys
from pathlib import Path

from PIL import Image

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
LISTAS_PADRAO = RAIZ / "dados" / "estatisticas"  # dados/ está no .gitignore
MANIFESTO_PADRAO = AQUI / "coletas" / "manifesto.csv"
CATEGORIA_REFERENCIA = "digital_legivel"  # cena=digital, legivel=1, sem motivo, leitura anotada


def elegivel_referencia(linha: dict, lotes: set[str]) -> bool:
    """Critério da referência, só pelo rótulo humano."""
    return (
        linha.get("lote") in lotes
        and linha.get("cena") == "digital"
        and linha.get("legivel") == "1"
        and (linha.get("motivo") or "") == ""
        and (linha.get("leitura") or "") != ""
    )


def pastas_do_lote(base: Path, lote: str) -> list[Path]:
    """Pastas de lote cujo nome contém _<lote>_ (ex.: _030726_)."""
    return sorted(p for p in base.iterdir() if p.is_dir() and f"_{lote}_" in p.name)


def foto_valida(caminho: Path) -> tuple[bool, bytes, tuple[int, int]]:
    """JPEG que abre e decodifica inteiro, como o /extrair exige."""
    bruto = caminho.read_bytes()
    try:
        with Image.open(io.BytesIO(bruto)) as foto:
            formato = foto.format
            foto.load()
            tamanho = foto.size
    except Exception:  # noqa: BLE001 - qualquer falha ao decodificar = input inválido
        return False, bruto, (0, 0)
    return formato == "JPEG", bruto, tamanho


def sortear(candidatos: list[Path], n: int, rng: random.Random, excluir_sha: set[str]) -> tuple[list[dict], int]:
    """Embaralha com a seed e pega as n primeiras válidas e inéditas; devolve as escolhidas e quantas foram puladas."""
    ordem = sorted(candidatos)
    rng.shuffle(ordem)
    escolhidas, puladas, vistos = [], 0, set(excluir_sha)
    for caminho in ordem:
        if len(escolhidas) == n:
            break
        ok, bruto, (largura, altura) = foto_valida(caminho)
        sha = hashlib.sha256(bruto).hexdigest()
        if not ok or sha in vistos:
            puladas += 1
            continue
        vistos.add(sha)
        escolhidas.append({"caminho": caminho, "sha256": sha, "largura": largura, "altura": altura})
    if len(escolhidas) < n:
        sys.exit(f"Só {len(escolhidas)} fotos válidas para {n} pedidas.")
    return escolhidas, puladas


def gravar_lista(arquivo: Path, fotos: list[dict]) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("w", newline="", encoding="utf-8") as saida:
        escritor = csv.writer(saida)
        escritor.writerow(["ordem", "caminho", "sha256"])
        for i, foto in enumerate(fotos, start=1):
            escritor.writerow([i, str(foto["caminho"]), foto["sha256"]])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, required=True, help="pasta que contém as pastas de lote com as fotos")
    parser.add_argument("--rotulos", type=Path, required=True, help="CSV consolidado da rotulagem humana")
    parser.add_argument("--n", type=int, default=150, help="fotos por conjunto (padrão 150)")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--lotes-referencia", default="200526,210526,220526")
    parser.add_argument("--lote-producao", default="030726")
    parser.add_argument("--listas", type=Path, default=LISTAS_PADRAO, help="pasta das listas com caminhos (fora do git)")
    parser.add_argument("--manifesto", type=Path, default=MANIFESTO_PADRAO, help="CSV anônimo versionado")
    args = parser.parse_args(argv)

    lotes_ref = {x.strip() for x in args.lotes_referencia.split(",") if x.strip()}
    with args.rotulos.open(encoding="utf-8") as arquivo:
        rotulos = list(csv.DictReader(arquivo))
    nomes_ref = {linha["nome_arquivo"] for linha in rotulos if elegivel_referencia(linha, lotes_ref)}
    fotos_ref = [p for lote in sorted(lotes_ref) for pasta in pastas_do_lote(args.base, lote) for p in pasta.glob("*.jpg") if p.name in nomes_ref]
    fotos_prod = [p for pasta in pastas_do_lote(args.base, args.lote_producao) for p in pasta.glob("*.jpg")]
    print(f"referência: {len(nomes_ref)} fotos elegíveis pelo rótulo humano, {len(fotos_ref)} achadas no disco")
    print(f"produção: {len(fotos_prod)} fotos no lote mais novo")

    rng = random.Random(args.seed)
    referencia, pul_ref = sortear(fotos_ref, args.n, rng, set())
    producao, pul_prod = sortear(fotos_prod, args.n, rng, {f["sha256"] for f in referencia})
    print(f"sorteadas {len(referencia)} + {len(producao)} (seed {args.seed}); substituídas por inválidas ou repetidas: "
          f"referência {pul_ref}, produção {pul_prod}")

    gravar_lista(args.listas / "referencia.csv", referencia)
    gravar_lista(args.listas / "producao.csv", producao)
    args.manifesto.parent.mkdir(parents=True, exist_ok=True)
    with args.manifesto.open("w", newline="", encoding="utf-8") as saida:
        escritor = csv.writer(saida)
        escritor.writerow(["conjunto", "ordem", "sha256", "largura", "altura", "periodo", "categoria_rotulo"])
        for conjunto, fotos, periodo, categoria in (
            ("referencia", referencia, "maio", CATEGORIA_REFERENCIA),
            ("producao", producao, "julho", ""),
        ):
            for i, foto in enumerate(fotos, start=1):
                escritor.writerow([conjunto, i, foto["sha256"], foto["largura"], foto["altura"], periodo, categoria])
    print(f"listas (fora do git): {args.listas}")
    print(f"manifesto anônimo: {args.manifesto}")


if __name__ == "__main__":
    main()
