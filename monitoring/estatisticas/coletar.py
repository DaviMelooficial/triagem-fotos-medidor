"""Submete um conjunto (referência ou produção) ao POST /extrair, em série, e registra o tempo de resposta.

Para cada pedido mede, no CLIENTE, o tempo entre mandar e receber a resposta inteira (time.perf_counter, em ms) e
guarda também o relógio de parede (time.time): se o computador dormir no meio, perf_counter no macOS não conta o sono
e as duas medidas se separam (a coluna parede_menos_cliente_ms denuncia). Depois busca no rastro do servidor
(GET /monitor/variaveis?carga_id=...) a linha "resposta" de cada pedido, pelo x-request-id, e junta as variáveis de
entrada e de saída e a latência medida pelo servidor (latencia_total_s).

O CSV gravado é anônimo: sha256 da foto, ordem, status, tempos e as variáveis do log (que já não guarda nome de
arquivo, número do medidor nem leitura). A resposta do serviço (com número e leitura) é descartada.

Fontes das fotos (--fonte):
  real     (padrão) lê a lista montada por montar_conjuntos.py (dados/estatisticas/<conjunto>.csv, fora do git);
  publico  100 % reproduzível, sem fotos reais: as 4 fotos de exemplos/ com variações feitas em memória
           (monitoring/variacoes.py). Referência = variações leves; produção = 70 % leves + 30 % de drift
           (escura, estourada, borrada, P&B, pequena, girada). Pensado para o modo simulado (BACKEND=simulado).

Uso:
  uv run python monitoring/estatisticas/coletar.py --conjunto referencia --url http://localhost:3000
  uv run python monitoring/estatisticas/coletar.py --conjunto producao --fonte publico --n 150 --url http://localhost:3000
  (--aquecer 2 manda antes 2 pedidos descartados, com outro carga_id, para o modelo já estar carregado na GPU)
"""

import argparse
import csv
import hashlib
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(AQUI.parent))  # monitoring/, para importar variacoes

import variacoes  # noqa: E402

LISTAS_PADRAO = RAIZ / "dados" / "estatisticas"
COLETAS_REAIS = AQUI / "coletas"  # versionado: os números do relatório
SAIDA_LOCAL = AQUI / "saida"  # fora do git: coletas do caminho público ou de quem refizer
COLUNAS_CLIENTE = ["conjunto", "ordem", "sha256", "http_status", "tempo_cliente_ms", "parede_menos_cliente_ms", "request_id", "carga_id"]
# Do rastro do servidor: tudo menos o que repete o que já temos ou não serve à análise.
IGNORAR_DO_LOG = {"ts_epoch", "evento", "versao_log", "endpoint", "request_id", "carga_id", "entrada.sha256", "erro_msg"}


def fotos_reais(conjunto: str, listas: Path) -> list[tuple[str, bytes]]:
    arquivo = listas / f"{conjunto}.csv"
    if not arquivo.is_file():
        sys.exit(f"{arquivo} não existe: rode antes montar_conjuntos.py (ou use --fonte publico).")
    with arquivo.open(encoding="utf-8") as entrada:
        linhas = list(csv.DictReader(entrada))
    fotos = []
    for linha in linhas:
        bruto = Path(linha["caminho"]).read_bytes()
        sha = hashlib.sha256(bruto).hexdigest()
        if sha != linha["sha256"]:
            sys.exit(f"foto {linha['ordem']} mudou desde a montagem (sha256 diferente)")
        fotos.append((sha, bruto))
    return fotos


def fotos_publicas(conjunto: str, n: int, seed: int) -> list[tuple[str, bytes]]:
    """Mesmas regras de monitoring/gerar_carga.py, sem arquivos inválidos (o enunciado pede inputs válidos)."""
    rng = random.Random(seed + (0 if conjunto == "referencia" else 1))
    base = variacoes.fotos_base()
    fotos = []
    for i in range(n):
        _, original = base[i % len(base)]
        if conjunto == "producao" and rng.random() < 0.3:
            _, bruto = variacoes.drift(original, rng)
        else:
            bruto = variacoes.leve(original, rng)
        fotos.append((hashlib.sha256(bruto).hexdigest(), bruto))
    return fotos


def enviar(cliente: httpx.Client, url: str, bruto: bytes, carga_id: str) -> tuple[int, float, float, str]:
    """Devolve (status HTTP, ms no perf_counter, ms no relógio de parede, x-request-id)."""
    parede, inicio = time.time(), time.perf_counter()
    try:
        resposta = cliente.post(f"{url}/extrair", files={"foto": ("foto.jpg", bruto, "image/jpeg")}, headers={"X-Carga-Id": carga_id})
        resposta.read()  # o tempo vai até o último byte da resposta
        status, request_id = resposta.status_code, resposta.headers.get("x-request-id", "")
    except httpx.HTTPError:
        status, request_id = 0, ""  # sem resposta (timeout, conexão recusada)
    ms = (time.perf_counter() - inicio) * 1000
    return status, ms, (time.time() - parede) * 1000, request_id


def rastro_do_servidor(cliente: httpx.Client, url: str, carga_id: str) -> dict[str, dict]:
    resposta = cliente.get(f"{url}/monitor/variaveis", params={"carga_id": carga_id, "evento": "resposta"})
    resposta.raise_for_status()
    return {linha["request_id"]: linha for linha in resposta.json()["linhas"]}


def coletar(url: str, conjunto: str, fotos: list[tuple[str, bytes]], carga_id: str, aquecer: int, timeout: float) -> list[dict]:
    linhas = []
    with httpx.Client(timeout=timeout) as cliente:
        for i in range(aquecer):
            _, bruto = variacoes.fotos_base()[i % 4]
            status, ms, _, _ = enviar(cliente, url, bruto, f"aquecimento-{carga_id}"[:64])
            print(f"  aquecimento {i + 1}/{aquecer}: HTTP {status}, {ms:.0f} ms (descartado)", flush=True)
        inicio = time.perf_counter()
        for ordem, (sha, bruto) in enumerate(fotos, start=1):
            status, ms, parede_ms, request_id = enviar(cliente, url, bruto, carga_id)
            linhas.append({
                "conjunto": conjunto, "ordem": ordem, "sha256": sha, "http_status": status,
                "tempo_cliente_ms": round(ms, 2), "parede_menos_cliente_ms": round(parede_ms - ms, 2),
                "request_id": request_id, "carga_id": carga_id,
            })
            if ordem % 10 == 0 or ordem == len(fotos):
                print(f"  {ordem}/{len(fotos)} ({time.perf_counter() - inicio:.0f} s; último HTTP {status}, {ms:.0f} ms)", flush=True)
        servidor = rastro_do_servidor(cliente, url, carga_id)
    sem_rastro = 0
    for linha in linhas:
        do_log = servidor.get(linha["request_id"])
        if do_log is None:
            sem_rastro += 1
            continue
        if do_log.get("entrada.sha256") not in (None, linha["sha256"]):
            sys.exit(f"pedido {linha['ordem']}: sha256 do servidor difere do enviado")
        linha.update({k: v for k, v in do_log.items() if k not in IGNORAR_DO_LOG})
        if isinstance(do_log.get("latencia_total_s"), (int, float)):
            linha["latencia_servidor_ms"] = round(do_log["latencia_total_s"] * 1000, 2)
    if sem_rastro:
        print(f"ATENÇÃO: {sem_rastro} pedidos sem linha no rastro do servidor")
    return linhas


def gravar(arquivo: Path, linhas: list[dict]) -> None:
    colunas = list(dict.fromkeys([*COLUNAS_CLIENTE, "latencia_servidor_ms", *(c for linha in linhas for c in linha)]))
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("w", newline="", encoding="utf-8") as saida:
        escritor = csv.DictWriter(saida, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--conjunto", choices=["referencia", "producao"], required=True)
    parser.add_argument("--fonte", choices=["real", "publico"], default="real")
    parser.add_argument("--url", default="http://localhost:3000")
    parser.add_argument("--n", type=int, default=150, help="só no --fonte publico (no real vale a lista inteira)")
    parser.add_argument("--seed", type=int, default=2026, help="só no --fonte publico")
    parser.add_argument("--listas", type=Path, default=LISTAS_PADRAO)
    parser.add_argument("--saida", type=Path, help="CSV de saída (padrão: coletas/<conjunto>.csv no real, saida/publico_<conjunto>.csv no público)")
    parser.add_argument("--aquecer", type=int, default=0, help="pedidos descartados antes da coleta (fotos de exemplos/)")
    parser.add_argument("--timeout", type=float, default=900)
    parser.add_argument("--carga-id", help="padrão: est-<conjunto>-<fonte>-<AAAAMMDDTHHMMSS>")
    args = parser.parse_args(argv)

    fotos = fotos_reais(args.conjunto, args.listas) if args.fonte == "real" else fotos_publicas(args.conjunto, args.n, args.seed)
    carga_id = args.carga_id or f"est-{args.conjunto}-{args.fonte}-{datetime.now():%Y%m%dT%H%M%S}"
    saida = args.saida or (COLETAS_REAIS / f"{args.conjunto}.csv" if args.fonte == "real" else SAIDA_LOCAL / f"publico_{args.conjunto}.csv")
    print(f"{len(fotos)} pedidos em série para {args.url}/extrair; carga_id = {carga_id}", flush=True)
    comeco = datetime.now().astimezone()
    linhas = coletar(args.url, args.conjunto, fotos, carga_id, args.aquecer, args.timeout)
    gravar(saida, linhas)
    status = {}
    for linha in linhas:
        status[linha["http_status"]] = status.get(linha["http_status"], 0) + 1
    print(f"início {comeco.isoformat(timespec='seconds')}, fim {datetime.now().astimezone().isoformat(timespec='seconds')}")
    print(f"status HTTP: {dict(sorted(status.items()))}; gravado em {saida}")


if __name__ == "__main__":
    main()
