"""Contas da AV2, sem gráfico e sem E/S: percentis, intervalo por bootstrap, KS, PSI, KL e a regra contínua/discreta.

Usado por relatorio_latencia.py, relatorio_drift.py, dashboard.py e pelos testes (tests/test_estatisticas.py).

Percentis: numpy.quantile com method="linear" (o padrão), que é o tipo 7 de Hyndman e Fan (1996): o percentil q de
n valores ordenados x_(1) <= ... <= x_(n) é a interpolação linear na posição h = (n - 1) q + 1. É o padrão do R, do
numpy e do Excel (PERCENTIL.INC).

KS de duas amostras: D = max_x |F_ref(x) - F_prod(x)|, com F a função de distribuição empírica (ECDF). O p-valor vem
de scipy.stats.ks_2samp (exato para amostras pequenas, assintótico nas grandes). O valor crítico com nível alfa é
c(alfa) * sqrt((n + m) / (n m)), c(alfa) = sqrt(-ln(alfa / 2) / 2) (1,358 para alfa = 0,05): D acima dele rejeita a
hipótese de mesma distribuição.

PSI (Population Stability Index) com massas p (referência) e q (produção) nas mesmas faixas:
    PSI = sum_b (q_b - p_b) ln(q_b / p_b)
        = sum_b q_b ln(q_b / p_b) + sum_b p_b ln(p_b / q_b) = KL(q || p) + KL(p || q),
a divergência de Kullback-Leibler simetrizada (divergência J de Jeffreys). A identidade é algébrica: vale para
quaisquer massas positivas, inclusive depois da suavização. Faixa vazia daria ln(0): como na aula 008, cada massa vira
max(massa, eps) com eps = 1e-6 antes da conta (sem renormalizar). Com faixa vazia num lado, o termo dela vale
~ q ln(q / 1e-6), ou seja, o PSI passa a depender do eps escolhido. Por isso também calculamos o PSI com suavização de
Laplace: soma-se 0,5 a cada CONTAGEM antes de dividir (massa = (c + 0,5) / (n + 0,5 k)), o que equivale a supor meia
observação em toda faixa; o termo da faixa vazia fica limitado pelo tamanho da amostra, não por um eps arbitrário.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

import numpy as np
from scipy import stats

PERCENTIS = (25, 50, 75, 90, 95, 99)
EPS_PSI = 1e-6  # o mesmo da aula 008 (psi.py: EPS_DEFAULT)
LAPLACE = 0.5  # alternativa: +0,5 em cada contagem antes de virar massa (suavização de Laplace/Jeffreys)
PSI_ESTAVEL, PSI_FORTE = 0.10, 0.25  # cortes clássicos de scorecard (Siddiqi 2006; Yurdakul 2018)
PSI_FORTE_AULA = 0.50  # corte calibrado no painel da aula 008 (alert_psi.py)
D_ALERTA_AULA = 0.10  # regra didática da aula 003 (alert_rule.py): alerta se D >= 0,10
MAX_CATEGORIAS_REAIS = 10  # real com até 10 valores distintos é uma grade discreta (ex.: confiança 1/3, 2/3, 1)
RANGE_INTEIRO_CONTINUO = 100  # inteiro com amplitude > 100 conta como contínuo (regra do enunciado)


# ---------- percentis e latência ----------

def resumo_nao_parametrico(valores: Sequence[float]) -> dict:
    """n, mín, p25, p50, p75, p90, p95, p99, máx, média, desvio-padrão (amostral) e IQR."""
    x = np.asarray(valores, dtype=float)
    if x.size == 0:
        raise ValueError("sem valores")
    q = np.quantile(x, [p / 100 for p in PERCENTIS], method="linear")
    resumo = {"n": int(x.size), "min": float(x.min())}
    resumo.update({f"p{p}": float(v) for p, v in zip(PERCENTIS, q)})
    resumo.update({
        "max": float(x.max()),
        "media": float(x.mean()),
        "desvio": float(x.std(ddof=1)) if x.size > 1 else 0.0,
        "iqr": float(q[PERCENTIS.index(75)] - q[PERCENTIS.index(25)]),
    })
    return resumo


def ic_bootstrap_percentil(valores: Sequence[float], percentil: float, n_reamostras: int = 10_000,
                           confianca: float = 0.95, seed: int = 0) -> tuple[float, float]:
    """Intervalo de confiança do percentil por bootstrap não paramétrico (método percentil, Efron)."""
    x = np.asarray(valores, dtype=float)
    rng = np.random.default_rng(seed)
    amostras = rng.choice(x, size=(n_reamostras, x.size), replace=True)
    estimativas = np.quantile(amostras, percentil / 100, axis=1, method="linear")
    alfa = (1 - confianca) / 2
    baixo, alto = np.quantile(estimativas, [alfa, 1 - alfa])
    return float(baixo), float(alto)


def observacoes_acima(n: int, percentil: float) -> float:
    """Quantas observações ficam acima do percentil: com n = 150, o p99 se apoia em ~1,5 pedido."""
    return n * (1 - percentil / 100)


def avaliar_sla(valores: Sequence[float], limite_ms: float, percentil: float = 95) -> dict:
    x = np.asarray(valores, dtype=float)
    valor = float(np.quantile(x, percentil / 100, method="linear"))
    return {
        "percentil": percentil,
        "limite_ms": float(limite_ms),
        "valor_ms": valor,
        "cumpre": bool(valor < limite_ms),
        "fracao_acima_do_limite": float((x >= limite_ms).mean()),
    }


# ---------- regra contínua x discreta ----------

def _numericos(valores: Iterable) -> list[float] | None:
    """Converte para float; devolve None se algum valor não for número (texto, booleano)."""
    saida = []
    for v in valores:
        if v is None or v == "":
            continue
        if isinstance(v, bool):
            return None
        if isinstance(v, str):
            if v.strip().lower() in ("true", "false"):
                return None
            try:
                v = float(v)
            except ValueError:
                return None
        saida.append(float(v))
    return saida


def tipo_variavel(valores: Iterable) -> str:
    """"continua" ou "discreta", pela regra do enunciado.

    - texto ou booleano: discreta;
    - só inteiros: contínua se a amplitude (máx - mín) passar de 100, senão discreta;
    - reais: contínua (inclui reais não negativos, como a luminância média 0-255), exceto quando assumem no
      máximo 10 valores distintos, o que denuncia uma grade discreta (a confiança de 3 votos só vale 1/3, 2/3 ou 1).
    """
    x = _numericos(valores)
    if x is None or not x:
        return "discreta"
    distintos = set(x)
    if all(float(v).is_integer() for v in distintos):
        return "continua" if max(distintos) - min(distintos) > RANGE_INTEIRO_CONTINUO else "discreta"
    return "discreta" if len(distintos) <= MAX_CATEGORIAS_REAIS else "continua"


def teste_indicado(tipo: str) -> str:
    return "ks" if tipo == "continua" else "psi"


# ---------- KS ----------

def ecdf(valores: Sequence[float], pontos: Sequence[float]) -> np.ndarray:
    """F(x) = fração dos valores <= x, avaliada em cada ponto."""
    x = np.sort(np.asarray(valores, dtype=float))
    return np.searchsorted(x, np.asarray(pontos, dtype=float), side="right") / x.size


def valor_critico_ks(n: int, m: int, alfa: float = 0.05) -> float:
    return math.sqrt(-math.log(alfa / 2) / 2) * math.sqrt((n + m) / (n * m))


def ks_duas_amostras(ref: Sequence[float], prod: Sequence[float], alfa: float = 0.05) -> dict:
    """D, ponto onde ele acontece, p-valor (scipy) e valor crítico."""
    a = np.asarray(ref, dtype=float)
    b = np.asarray(prod, dtype=float)
    pontos = np.unique(np.concatenate([a, b]))
    fa, fb = ecdf(a, pontos), ecdf(b, pontos)
    i = int(np.argmax(np.abs(fa - fb)))
    teste = stats.ks_2samp(a, b)
    critico = valor_critico_ks(a.size, b.size, alfa)
    return {
        "n_ref": int(a.size),
        "n_prod": int(b.size),
        "D": float(abs(fa[i] - fb[i])),
        "x_do_D": float(pontos[i]),
        "F_ref_no_x": float(fa[i]),
        "F_prod_no_x": float(fb[i]),
        "D_scipy": float(teste.statistic),
        "p_valor": float(teste.pvalue),
        "alfa": alfa,
        "valor_critico": critico,
        "rejeita_h0": bool(teste.pvalue < alfa),
    }


# ---------- PSI e KL ----------

def _rotulo(valor) -> str:
    """Categoria estável: 1, 1.0 e "1.0" viram "1"; 0.33 e 0.333 continuam diferentes."""
    if isinstance(valor, str):
        try:
            valor = float(valor)
        except ValueError:
            return valor
    if isinstance(valor, bool):
        return str(int(valor))
    return f"{float(valor):g}"


def massas_por_categoria(ref: Iterable, prod: Iterable) -> dict:
    """Contagens e massas nas categorias que aparecem em qualquer um dos dois conjuntos (ordenadas)."""
    r = [_rotulo(v) for v in ref if v is not None and v != ""]
    p = [_rotulo(v) for v in prod if v is not None and v != ""]

    def chave(c):
        try:
            return (0, float(c), c)
        except ValueError:
            return (1, 0.0, c)

    categorias = sorted(set(r) | set(p), key=chave)
    conta_ref = np.array([r.count(c) for c in categorias], dtype=float)
    conta_prod = np.array([p.count(c) for c in categorias], dtype=float)
    return {
        "faixas": categorias,
        "contagem_ref": conta_ref.astype(int).tolist(),
        "contagem_prod": conta_prod.astype(int).tolist(),
        "p_ref": (conta_ref / conta_ref.sum()).tolist(),
        "p_prod": (conta_prod / conta_prod.sum()).tolist(),
    }


def massas_por_quantis(ref: Sequence[float], prod: Sequence[float], n_faixas: int = 10) -> dict:
    """Faixas pelos quantis da referência (aula 008), abertas nas pontas para caber qualquer valor da produção."""
    a = np.asarray(ref, dtype=float)
    b = np.asarray(prod, dtype=float)
    internos = np.unique(np.quantile(a, np.linspace(0, 1, n_faixas + 1)[1:-1]))
    limites = [-math.inf, *internos.tolist(), math.inf]
    conta_ref = np.histogram(a, bins=limites)[0].astype(float)
    conta_prod = np.histogram(b, bins=limites)[0].astype(float)
    faixas = [f"[{lo:.4g}, {hi:.4g})" for lo, hi in zip(limites[:-1], limites[1:])]
    return {
        "faixas": faixas,
        "limites": limites,
        "contagem_ref": conta_ref.astype(int).tolist(),
        "contagem_prod": conta_prod.astype(int).tolist(),
        "p_ref": (conta_ref / conta_ref.sum()).tolist(),
        "p_prod": (conta_prod / conta_prod.sum()).tolist(),
    }


def _suavizar(massas: Sequence[float], eps: float) -> np.ndarray:
    return np.maximum(np.asarray(massas, dtype=float), eps)


def kl(p: Sequence[float], q: Sequence[float], eps: float = EPS_PSI) -> float:
    """KL(p || q) = sum p ln(p / q), com as massas suavizadas por max(massa, eps)."""
    a, b = _suavizar(p, eps), _suavizar(q, eps)
    return float((a * np.log(a / b)).sum())


def psi(p_ref: Sequence[float], p_prod: Sequence[float], eps: float = EPS_PSI) -> float:
    a, b = _suavizar(p_ref, eps), _suavizar(p_prod, eps)
    return float(((b - a) * np.log(b / a)).sum())


def leitura_psi(valor: float) -> str:
    if valor < PSI_ESTAVEL:
        return "estável"
    return "moderado (investigar)" if valor < PSI_FORTE else "mudança forte"


def psi_detalhado(massas: dict, eps: float = EPS_PSI) -> dict:
    """PSI, a contribuição de cada faixa e a conferência PSI = KL(p||q) + KL(q||p)."""
    a, b = _suavizar(massas["p_ref"], eps), _suavizar(massas["p_prod"], eps)
    termos = (b - a) * np.log(b / a)
    kl_ref_prod, kl_prod_ref = kl(massas["p_ref"], massas["p_prod"], eps), kl(massas["p_prod"], massas["p_ref"], eps)
    valor = float(termos.sum())
    laplace = None
    if "contagem_ref" in massas:
        cr = np.asarray(massas["contagem_ref"], dtype=float) + LAPLACE
        cp = np.asarray(massas["contagem_prod"], dtype=float) + LAPLACE
        pr, pp = cr / cr.sum(), cp / cp.sum()
        laplace = {"psi_laplace": float(((pp - pr) * np.log(pp / pr)).sum()),
                   "kl_simetrizada_laplace": float((pr * np.log(pr / pp)).sum() + (pp * np.log(pp / pr)).sum()),
                   "contribuicao_laplace": ((pp - pr) * np.log(pp / pr)).tolist()}
    return {
        **(laplace or {}),
        **massas,
        "eps": eps,
        "contribuicao": termos.tolist(),
        "psi": valor,
        "kl_ref_prod": kl_ref_prod,
        "kl_prod_ref": kl_prod_ref,
        "kl_simetrizada": kl_ref_prod + kl_prod_ref,
        "leitura": leitura_psi(valor),
    }


def ruido_psi(n_faixas: int, n_ref: int, n_prod: int) -> dict:
    """PSI esperado SEM drift nenhum, só pelo acaso da amostragem (aproximação qui-quadrado: n_eff x PSI ~ chi2(k-1)).

    Média (k - 1)(1/n + 1/m) e percentil 95 % (1/n + 1/m) chi2_95(k - 1): um PSI abaixo disso é indistinguível de ruído.
    """
    fator = 1 / n_ref + 1 / n_prod
    graus = max(n_faixas - 1, 1)
    return {"psi_esperado_sem_drift": graus * fator, "psi_ruido_95": fator * float(stats.chi2.ppf(0.95, graus))}


def comparar(ref: Sequence, prod: Sequence, tipo: str | None = None, alfa: float = 0.05, n_faixas: int = 10) -> dict:
    """Escolhe o teste pela regra (contínua -> KS; discreta -> PSI) e devolve o resultado."""
    tipo = tipo or tipo_variavel(list(ref) + list(prod))
    if tipo == "continua":
        a = _numericos(ref) or []
        b = _numericos(prod) or []
        return {"tipo": tipo, "teste": "ks", **ks_duas_amostras(a, b, alfa)}
    detalhe = psi_detalhado(massas_por_categoria(ref, prod))
    n_ref, n_prod = sum(detalhe["contagem_ref"]), sum(detalhe["contagem_prod"])
    return {"tipo": tipo, "teste": "psi", "n_ref": n_ref, "n_prod": n_prod, **detalhe,
            **ruido_psi(len(detalhe["faixas"]), n_ref, n_prod)}
