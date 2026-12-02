"""Submete os conjuntos de referência e de produção ao POST /extrair, em série, e registra o tempo de resposta.

Com --conjunto ambos (o padrão), os pedidos dos dois conjuntos vão INTERCALADOS numa corrida só, em ordem aleatória com
seed fixa: os dois conjuntos são medidos sob o mesmo estado da máquina (aquecimento da GPU, energia, outras cargas), e
a diferença de latência entre eles passa a ser do conjunto, não da hora em que foi medido. Cada pedido leva no
cabeçalho X-Carga-Id o rótulo do seu conjunto.

Para cada pedido mede, no CLIENTE, o tempo entre mandar e receber a resposta inteira (time.perf_counter, em ms) e
guarda também o relógio de parede (time.time): se o computador dormir no meio, perf_counter no macOS não conta o sono
e as duas medidas se separam (a coluna parede_menos_cliente_ms denuncia). Depois busca no rastro do servidor
(GET /monitor/variaveis?carga_id=...) a linha "resposta" de cada pedido, pelo x-request-id, e junta as variáveis de
entrada e de saída e a latência medida pelo servidor (latencia_total_s).

Vigia da máquina (macOS, pelo pmset, sem sudo), a cada 10 pedidos da corrida, gravada em cada linha:
- energia (AC/bateria) e modo de pouca energia: com --vigiar, sair de AC ou ligar o modo ABORTA a coleta sem gravar
  nada (tempos de estados diferentes não são comparáveis);
- aviso térmico do pmset -g therm e o tempo desde o início da corrida;
- alarme de latência: mediana do bloco acima de --fator x a do primeiro bloco. Só registra e avisa (o aquecimento
  sob carga contínua é comportamento real do servidor e entra no relatório).

O CSV gravado é anônimo: sha256 da foto, ordens, status, tempos e as variáveis do log (que já não guarda nome de
arquivo, número do medidor nem leitura). A resposta do serviço (com número e leitura) é descartada.

Fontes das fotos (--fonte):
  real     (padrão) lê as listas montadas por montar_conjuntos.py (dados/estatisticas/<conjunto>.csv, fora do git);
  publico  100 % reproduzível, sem fotos reais: as 4 fotos de exemplos/ com variações feitas em memória
           (monitoring/variacoes.py). Referência = variações leves; produção = 70 % leves + 30 % de drift
           (escura, estourada, borrada, P&B, pequena, girada). Pensado para o modo simulado (BACKEND=simulado).

Uso:
  uv run python monitoring/estatisticas/coletar.py --url http://localhost:3000 --aquecer 2 --vigiar
  uv run python monitoring/estatisticas/coletar.py --fonte publico --n 150 --url http://localhost:3000
Saída: <pasta>/<prefixo>referencia.csv e <pasta>/<prefixo>producao.csv (padrão: coletas/ no real, saida/publico_ no público).
"""

import argparse
import csv
import hashlib
import random
import statistics
import subprocess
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
CONJUNTOS = ("referencia", "producao")
COLUNAS_CLIENTE = ["conjunto", "ordem", "ordem_corrida", "segundos_desde_inicio", "sha256", "http_status", "tempo_cliente_ms",
                   "parede_menos_cliente_ms", "request_id", "carga_id", "energia", "pouca_energia", "termico", "alarme_latencia"]
# Do rastro do servidor: tudo menos o que repete o que já temos ou não serve à análise.
IGNORAR_DO_LOG = {"ts_epoch", "evento", "versao_log", "endpoint", "request_id", "carga_id", "entrada.sha256", "erro_msg"}
BLOCO = 10  # a cada BLOCO pedidos da corrida: lê energia e estado térmico e compara a latência do bloco


class ColetaAbortada(RuntimeError):
    """A energia da máquina mudou no meio da coleta: os tempos deixariam de ser comparáveis."""


def _pmset(*argumentos: str) -> str:
    try:
        return subprocess.run(["pmset", *argumentos], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def estado_maquina() -> dict:
    """energia ("AC" | "bateria" | "?"), pouca_energia ("0" | "1" | "?") e termico ("sem_aviso", o aviso, ou "?")."""
    if sys.platform != "darwin":
        return {"energia": "?", "pouca_energia": "?", "termico": "?"}
    bateria, ajustes, termico = _pmset("-g", "batt"), _pmset("-g"), _pmset("-g", "therm")
    energia = "AC" if "AC Power" in bateria else "bateria" if "Battery Power" in bateria else "?"
    pouca = next((linha.split()[-1] for linha in ajustes.splitlines() if linha.strip().startswith("lowpowermode")), "?")
    avisos = [linha.strip() for linha in termico.splitlines() if linha.strip() and not linha.strip().startswith("Note: No ")]
    avisos = [a for a in avisos if not a.startswith("Note:")]
    return {"energia": energia, "pouca_energia": pouca, "termico": " / ".join(avisos)[:120] if avisos else ("sem_aviso" if termico else "?")}


def conferir_energia(estado: dict, ordem: int, vigiar: bool) -> None:
    if vigiar and (estado["energia"] != "AC" or estado["pouca_energia"] != "0"):
        raise ColetaAbortada(f"energia no pedido {ordem} da corrida: fonte={estado['energia']}, lowpowermode={estado['pouca_energia']} "
                             "(precisa de AC e 0)")


def alarme_latencia(linhas: list[dict], fator: float) -> float | None:
    """Mediana do último bloco quando ela passa de fator x a do primeiro bloco; None se não passa."""
    if len(linhas) < 2 * BLOCO or len(linhas) % BLOCO:
        return None
    primeiro = statistics.median(x["tempo_cliente_ms"] for x in linhas[:BLOCO])
    ultimo = statistics.median(x["tempo_cliente_ms"] for x in linhas[-BLOCO:])
    return ultimo if ultimo > fator * primeiro else None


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


def ordem_da_corrida(por_conjunto: dict[str, list[tuple[str, bytes]]], seed: int) -> list[tuple[str, int, str, bytes]]:
    """(conjunto, ordem no conjunto, sha256, bytes) de todos os conjuntos, embaralhados juntos com a seed."""
    itens = [(c, i, sha, bruto) for c, fotos in por_conjunto.items() for i, (sha, bruto) in enumerate(fotos, start=1)]
    random.Random(seed).shuffle(itens)
    return itens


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


def coletar(url: str, itens: list[tuple[str, int, str, bytes]], cargas: dict[str, str], aquecer: int, timeout: float,
            vigiar: bool = False, fator: float = 2.0, linhas: list[dict] | None = None) -> list[dict]:
    """Envia os pedidos e devolve as linhas do lado do cliente. Se `linhas` for passada, ela é preenchida durante a
    corrida: quem chamou continua com o que já foi medido mesmo se a coleta for interrompida no meio."""
    linhas = [] if linhas is None else linhas
    with httpx.Client(timeout=timeout) as cliente:
        estado = estado_maquina()
        print(f"  máquina no início: {estado}", flush=True)
        conferir_energia(estado, 0, vigiar)
        for i in range(aquecer):
            _, bruto = variacoes.fotos_base()[i % 4]
            status, ms, _, _ = enviar(cliente, url, bruto, "aquecimento-est")
            print(f"  aquecimento {i + 1}/{aquecer}: HTTP {status}, {ms:.0f} ms (descartado)", flush=True)
        inicio = time.perf_counter()
        for corrida, (conjunto, ordem, sha, bruto) in enumerate(itens, start=1):
            antes = time.perf_counter() - inicio
            status, ms, parede_ms, request_id = enviar(cliente, url, bruto, cargas[conjunto])
            linhas.append({
                "conjunto": conjunto, "ordem": ordem, "ordem_corrida": corrida, "segundos_desde_inicio": round(antes, 1),
                "sha256": sha, "http_status": status, "tempo_cliente_ms": round(ms, 2),
                "parede_menos_cliente_ms": round(parede_ms - ms, 2), "request_id": request_id, "carga_id": cargas[conjunto],
                **estado, "alarme_latencia": 0,
            })
            if corrida % BLOCO == 0 or corrida == len(itens):
                bloco = linhas[-(corrida % BLOCO or BLOCO):]  # o último bloco pode ser incompleto: não toca no anterior
                estado = estado_maquina()  # lido entre pedidos, fora da medida
                for linha in bloco:
                    linha.update(estado)  # o estado lido no fim do bloco vale para o bloco
                mediana = statistics.median(x["tempo_cliente_ms"] for x in bloco)
                print(f"  {corrida}/{len(itens)} ({time.perf_counter() - inicio:.0f} s; mediana do bloco {mediana:.0f} ms; "
                      f"{estado['energia']}, lowpowermode {estado['pouca_energia']}, térmico {estado['termico']})", flush=True)
                conferir_energia(estado, corrida, vigiar)
                lento = alarme_latencia(linhas, fator)
                if lento is not None:
                    for linha in bloco:
                        linha["alarme_latencia"] = 1
                    print(f"  ALARME: mediana do bloco {lento:.0f} ms > {fator:g}x a do primeiro bloco (segue; fica registrado)", flush=True)
    return linhas


def juntar_rastro(url: str, linhas: list[dict], cargas: dict[str, str], timeout: float = 60) -> None:
    """Acrescenta a cada linha as variáveis do rastro do servidor (linha "resposta" com o mesmo request_id)."""
    servidor = {}
    with httpx.Client(timeout=timeout) as cliente:
        for carga_id in set(cargas.values()):
            servidor.update(rastro_do_servidor(cliente, url, carga_id))
    sem_rastro = 0
    for linha in linhas:
        do_log = servidor.get(linha["request_id"])
        if do_log is None:
            sem_rastro += 1
            continue
        if do_log.get("entrada.sha256") not in (None, linha["sha256"]):
            raise ValueError(f"pedido {linha['ordem_corrida']}: sha256 do servidor difere do enviado")
        linha.update({k: v for k, v in do_log.items() if k not in IGNORAR_DO_LOG})
        if isinstance(do_log.get("latencia_total_s"), (int, float)):
            linha["latencia_servidor_ms"] = round(do_log["latencia_total_s"] * 1000, 2)
    if sem_rastro:
        print(f"ATENÇÃO: {sem_rastro} pedidos sem linha no rastro do servidor")


def gravar(arquivo: Path, linhas: list[dict]) -> None:
    colunas = list(dict.fromkeys([*COLUNAS_CLIENTE, "latencia_servidor_ms", *(c for linha in linhas for c in linha)]))
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("w", newline="", encoding="utf-8") as saida:
        escritor = csv.DictWriter(saida, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(sorted(linhas, key=lambda x: x["ordem"]))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--conjunto", choices=["ambos", *CONJUNTOS], default="ambos", help="ambos = intercalados numa corrida só")
    parser.add_argument("--fonte", choices=["real", "publico"], default="real")
    parser.add_argument("--url", default="http://localhost:3000")
    parser.add_argument("--n", type=int, default=150, help="só no --fonte publico (no real vale a lista inteira)")
    parser.add_argument("--seed", type=int, default=2026, help="fotos do --fonte publico e ordem da corrida")
    parser.add_argument("--listas", type=Path, default=LISTAS_PADRAO)
    parser.add_argument("--pasta", type=Path, help="onde gravar (padrão: coletas/ no real, saida/ no público)")
    parser.add_argument("--prefixo", help="prefixo dos CSVs (padrão: vazio no real, publico_ no público)")
    parser.add_argument("--aquecer", type=int, default=0, help="pedidos descartados antes da coleta (fotos de exemplos/)")
    parser.add_argument("--timeout", type=float, default=900)
    parser.add_argument("--vigiar", action="store_true", help="(macOS) aborta sem gravar se sair da tomada ou ligar o modo de pouca energia")
    parser.add_argument("--sobrescrever", action="store_true", help="permite trocar as coletas versionadas de coletas/")
    parser.add_argument("--fator", type=float, default=2.0, help="alarme de latência: bloco com mediana acima de fator x a do primeiro")
    args = parser.parse_args(argv)

    if args.vigiar and sys.platform != "darwin":
        sys.exit("--vigiar: plataforma não suportada (a leitura de energia usa o pmset do macOS). Rode sem --vigiar.")
    conjuntos = CONJUNTOS if args.conjunto == "ambos" else (args.conjunto,)
    por_conjunto = {c: fotos_reais(c, args.listas) if args.fonte == "real" else fotos_publicas(c, args.n, args.seed) for c in conjuntos}
    agora = f"{datetime.now():%Y%m%dT%H%M%S}"
    cargas = {c: f"est-{c}-{args.fonte}-{agora}" for c in conjuntos}
    pasta = args.pasta or (COLETAS_REAIS if args.fonte == "real" else SAIDA_LOCAL)
    prefixo = args.prefixo if args.prefixo is not None else ("" if args.fonte == "real" else "publico_")
    existentes = [pasta / f"{prefixo}{c}.csv" for c in conjuntos if (pasta / f"{prefixo}{c}.csv").is_file()]
    if existentes and pasta.resolve() == COLETAS_REAIS.resolve() and not args.sobrescrever:
        sys.exit(f"{', '.join(str(e) for e in existentes)} já existe(m): são as coletas versionadas da entrega. "
                 "Use --pasta para gravar em outro lugar, ou --sobrescrever para trocar de propósito.")
    itens = ordem_da_corrida(por_conjunto, args.seed)
    print(f"{len(itens)} pedidos em série para {args.url}/extrair ({', '.join(f'{c}: {len(f)}' for c, f in por_conjunto.items())}, "
          f"intercalados com seed {args.seed}); carga_id = {cargas}", flush=True)
    comeco = datetime.now().astimezone()
    arquivos = {c: pasta / f"{prefixo}{c}.csv" for c in conjuntos}
    linhas: list[dict] = []
    try:
        coletar(args.url, itens, cargas, args.aquecer, args.timeout, args.vigiar, args.fator, linhas)
    except ColetaAbortada as erro:
        sys.exit(f"ABORTADA: {erro}. Nada foi gravado.")
    except KeyboardInterrupt:
        for conjunto, arquivo in arquivos.items():
            gravar(arquivo.with_suffix(".parcial.csv"), [x for x in linhas if x["conjunto"] == conjunto])
        sys.exit(f"Interrompida no pedido {len(linhas)}: o que foi medido está em *.parcial.csv em {pasta} (sem o rastro do servidor).")
    # Grava já o lado do cliente: se juntar o rastro falhar, a coleta não se perde.
    for conjunto, arquivo in arquivos.items():
        gravar(arquivo, [x for x in linhas if x["conjunto"] == conjunto])
    try:
        juntar_rastro(args.url, linhas, cargas)
    except (httpx.HTTPError, ValueError) as erro:
        sys.exit(f"Os tempos do cliente foram gravados em {pasta}, mas juntar o rastro do servidor falhou: {erro}")
    for conjunto, arquivo in arquivos.items():
        gravar(arquivo, [x for x in linhas if x["conjunto"] == conjunto])
        status = {}
        for linha in linhas:
            if linha["conjunto"] == conjunto:
                status[linha["http_status"]] = status.get(linha["http_status"], 0) + 1
        print(f"{conjunto}: status HTTP {dict(sorted(status.items()))}; gravado em {arquivo}")
    alarmes = sum(x["alarme_latencia"] for x in linhas) // BLOCO
    print(f"início {comeco.isoformat(timespec='seconds')}, fim {datetime.now().astimezone().isoformat(timespec='seconds')}; "
          f"blocos com alarme de latência: {alarmes}")


if __name__ == "__main__":
    main()
