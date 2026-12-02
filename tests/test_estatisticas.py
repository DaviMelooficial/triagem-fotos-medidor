"""Testes da AV2 (monitoring/estatisticas/): contas, regra contínua/discreta, montagem anônima, relatórios,
coleta pelo caminho público (contra o serviço no modo simulado) e o dashboard. Nenhum precisa do Ollama."""

import csv
import io
import math
import random
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from scipy import stats

PASTA = Path(__file__).resolve().parent.parent / "monitoring" / "estatisticas"
sys.path.insert(0, str(PASTA))

import coletar  # noqa: E402
import comum  # noqa: E402
import estatisticas as est  # noqa: E402
import montar_conjuntos  # noqa: E402
import relatorio_drift  # noqa: E402
import relatorio_latencia  # noqa: E402


# ---------- percentis e SLA ----------

def test_percentis_tipo_7_conferidos_a_mao():
    x = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    r = est.resumo_nao_parametrico(x)
    # tipo 7: posição h = (n - 1) q + 1; p90 -> h = 9,1 -> 90 + 0,1 x (100 - 90) = 91
    assert r["p90"] == pytest.approx(91)
    assert r["p50"] == pytest.approx(55)
    assert r["p95"] == pytest.approx(95.5)
    assert r["p99"] == pytest.approx(99.1)
    assert r["iqr"] == pytest.approx(r["p75"] - r["p25"]) == pytest.approx(45)
    assert (r["n"], r["min"], r["max"]) == (10, 10, 100)
    assert r["desvio"] == pytest.approx(np.std(x, ddof=1))


def test_ic_bootstrap_reproduzivel_e_contem_o_p95():
    rng = np.random.default_rng(1)
    x = rng.lognormal(3, 0.3, size=150)
    ic = est.ic_bootstrap_percentil(x, 95, n_reamostras=2000, seed=7)
    assert ic == est.ic_bootstrap_percentil(x, 95, n_reamostras=2000, seed=7)
    assert ic[0] <= np.quantile(x, 0.95) <= ic[1]
    # o p99 com n = 150 se apoia em ~1,5 observação: o IC dele é mais largo que o do p95
    ic99 = est.ic_bootstrap_percentil(x, 99, n_reamostras=2000, seed=7)
    assert ic99[1] - ic99[0] > ic[1] - ic[0]
    assert est.observacoes_acima(150, 99) == pytest.approx(1.5)


def test_sla_p95():
    x = list(range(1, 101))  # p95 = 95,05
    assert est.avaliar_sla(x, 96)["cumpre"] is True
    r = est.avaliar_sla(x, 95)
    assert r["cumpre"] is False and r["fracao_acima_do_limite"] == pytest.approx(0.06)


# ---------- KS ----------

@pytest.mark.parametrize("seed", [0, 1, 2])
def test_ks_igual_ao_scipy(seed):
    rng = np.random.default_rng(seed)
    a = rng.normal(120, 20, 150).round(1)  # arredondar cria empates, como na luminância real
    b = rng.normal(128, 25, 140).round(1)
    r = est.ks_duas_amostras(a, b)
    ref = stats.ks_2samp(a, b)
    assert r["D"] == pytest.approx(ref.statistic)
    assert r["p_valor"] == pytest.approx(ref.pvalue)
    assert abs(r["F_ref_no_x"] - r["F_prod_no_x"]) == pytest.approx(r["D"])
    assert r["F_ref_no_x"] == pytest.approx(np.mean(a <= r["x_do_D"]))


def test_valor_critico_ks():
    # c(0,05) = sqrt(-ln(0,025)/2) = 1,3581; n = m = 150 -> 1,3581 x sqrt(2/150)
    assert est.valor_critico_ks(150, 150) == pytest.approx(1.35810 * math.sqrt(2 / 150), rel=1e-4)


# ---------- PSI e KL ----------

def test_psi_conta_a_mao():
    p, q = [0.5, 0.3, 0.2], [0.3, 0.3, 0.4]
    esperado = (0.3 - 0.5) * math.log(0.3 / 0.5) + 0 + (0.4 - 0.2) * math.log(0.4 / 0.2)
    assert est.psi(p, q) == pytest.approx(esperado) == pytest.approx(0.24079, abs=1e-5)


@pytest.mark.parametrize("p,q", [([0.5, 0.3, 0.2], [0.3, 0.3, 0.4]), ([0.0, 0.4, 0.6], [0.2, 0.5, 0.3]), ([1.0, 0.0], [0.5, 0.5])])
def test_psi_igual_kl_simetrizada(p, q):
    """PSI = KL(p||q) + KL(q||p), inclusive com faixa vazia (eps)."""
    assert est.psi(p, q) == pytest.approx(est.kl(p, q) + est.kl(q, p))
    d = est.psi_detalhado({"faixas": list(range(len(p))), "p_ref": p, "p_prod": q})
    assert d["psi"] == pytest.approx(d["kl_simetrizada"]) == pytest.approx(sum(d["contribuicao"]))


def test_psi_por_categoria_da_confianca():
    ref = ["1.0"] * 80 + ["0.67"] * 15 + ["0.33"] * 5
    prod = [1.0] * 60 + [0.67] * 25 + [0.33] * 15
    r = est.comparar(ref, prod)
    assert (r["tipo"], r["teste"]) == ("discreta", "psi")
    assert r["faixas"] == ["0.33", "0.67", "1"]
    assert r["contagem_ref"] == [5, 15, 80] and r["contagem_prod"] == [15, 25, 60]
    p, q = [0.05, 0.15, 0.80], [0.15, 0.25, 0.60]
    assert r["psi"] == pytest.approx(sum((b - a) * math.log(b / a) for a, b in zip(p, q)))
    assert r["psi_esperado_sem_drift"] == pytest.approx(2 * (1 / 100 + 1 / 100))


def test_psi_identico_e_zero():
    assert est.psi([0.2, 0.8], [0.2, 0.8]) == 0


# ---------- regra contínua x discreta ----------

@pytest.mark.parametrize("valores,tipo", [
    ([round(x, 3) for x in np.random.default_rng(0).uniform(0, 255, 150)], "continua"),  # luminância média
    ([0.33, 0.67, 1.0] * 50, "discreta"),  # confiança de 3 votos
    (["0.33", "0.67", "1.0"], "discreta"),  # como vem do CSV
    (list(range(0, 300, 3)), "continua"),  # inteiro com amplitude > 100
    ([1, 2, 3, 4, 5, 101], "discreta"),  # inteiro com amplitude = 100: não passa de 100
    ([0, 1, 2, 3], "discreta"),
    ([True, False, True], "discreta"),
    (["True", "False"], "discreta"),
    (["kWh", "03"], "discreta"),
    ([0.1 * i for i in range(30)], "continua"),
])
def test_regra_continua_discreta(valores, tipo):
    assert est.tipo_variavel(valores) == tipo
    assert est.teste_indicado(tipo) == ("ks" if tipo == "continua" else "psi")


# ---------- montagem anônima ----------

def _jpeg(cor: int, tamanho=(36, 48)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", tamanho, (cor, cor, cor)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_montagem_nao_vaza_nome_nem_leitura(tmp_path):
    base = tmp_path / "base"
    rotulos = []
    for lote, n in (("200526", 6), ("030726", 8)):
        pasta = base / f"LOTE_X_{lote}_0001"
        pasta.mkdir(parents=True)
        for i in range(n):
            nome = f"CLIENTE_SECRETO_{lote}_{i:04d}.jpg"
            (pasta / nome).write_bytes(_jpeg(20 * i + (1 if lote == "030726" else 0)))
            rotulos.append({"nome_arquivo": nome, "lote": lote, "cena": "digital" if i % 2 == 0 else "sem_display",
                            "legivel": "1", "leitura": f"98765{i}", "motivo": ""})
    (base / "LOTE_X_030726_0001" / "CLIENTE_SECRETO_030726_quebrada.jpg").write_bytes(b"\xff\xd8 nao e jpeg")
    csv_rotulos = tmp_path / "rotulos.csv"
    with csv_rotulos.open("w", newline="") as saida:
        escritor = csv.DictWriter(saida, fieldnames=list(rotulos[0]))
        escritor.writeheader()
        escritor.writerows(rotulos)
    listas, manifesto = tmp_path / "listas", tmp_path / "manifesto.csv"
    montar_conjuntos.main(["--base", str(base), "--rotulos", str(csv_rotulos), "--n", "3", "--lotes-referencia", "200526",
                           "--lote-producao", "030726", "--listas", str(listas), "--manifesto", str(manifesto)])
    texto = manifesto.read_text()
    assert "CLIENTE" not in texto and "SECRETO" not in texto and "98765" not in texto and "LOTE_X" not in texto
    linhas = list(csv.DictReader(io.StringIO(texto)))
    assert [x["conjunto"] for x in linhas].count("referencia") == 3
    assert [x["conjunto"] for x in linhas].count("producao") == 3
    assert {x["categoria_rotulo"] for x in linhas if x["conjunto"] == "referencia"} == {"digital_legivel"}
    assert {x["categoria_rotulo"] for x in linhas if x["conjunto"] == "producao"} == {""}
    assert {(x["largura"], x["altura"]) for x in linhas} == {("36", "48")}
    # a referência só tem fotos com cena digital (i par) do lote de maio; a produção não repete foto da referência
    ref = list(csv.DictReader((listas / "referencia.csv").open()))
    prod = list(csv.DictReader((listas / "producao.csv").open()))
    assert all("_200526_" in Path(x["caminho"]).name and int(Path(x["caminho"]).stem[-4:]) % 2 == 0 for x in ref)
    assert all("_030726_" in Path(x["caminho"]).name and "quebrada" not in x["caminho"] for x in prod)
    assert not {x["sha256"] for x in ref} & {x["sha256"] for x in prod}


# ---------- relatórios sobre CSVs sintéticos ----------

def _coletas_sinteticas(pasta: Path, prefixo: str = "") -> None:
    rng = random.Random(3)
    for conjunto, deslocamento, confs in (("referencia", 0, ["1.0"] * 8 + ["0.67"] * 2), ("producao", 15, ["1.0"] * 5 + ["0.67"] * 3 + ["0.33"] * 2)):
        linhas = []
        for i in range(1, 121):
            ms = rng.lognormvariate(math.log(9000), 0.15)
            linhas.append({
                "conjunto": conjunto, "ordem": i, "sha256": f"{i:064x}", "http_status": 200 if i != 120 else 0,
                "tempo_cliente_ms": round(ms, 2), "parede_menos_cliente_ms": 0, "request_id": f"r{i}", "carga_id": "teste",
                "latencia_servidor_ms": round(ms - 4, 2), "backend": "simulado", "entrada.media_l": round(rng.gauss(110 + deslocamento, 20), 3),
                "entrada.largura": 360, "saida.confianca_geral": rng.choice(confs), "saida.funcao": rng.choice(["03", "103"]),
            })
        with (pasta / f"{prefixo}{conjunto}.csv").open("w", newline="") as saida:
            escritor = csv.DictWriter(saida, fieldnames=list(linhas[0]))
            escritor.writeheader()
            escritor.writerows(linhas)


def test_relatorio_latencia_gera_arquivos(tmp_path):
    _coletas_sinteticas(tmp_path, "x_")
    relatorio_latencia.main(["--entrada", str(tmp_path), "--prefixo", "x_", "--saida", str(tmp_path / "out"), "--sla-ms", "400", "--sla-ms", "20000"])
    texto = (tmp_path / "out" / "latencia.md").read_text()
    assert "1 fora do HTTP 200" in texto  # o pedido sem resposta não entra nos percentis
    with (tmp_path / "out" / "latencia_resumo.csv").open() as entrada:
        resumo = {(x["conjunto"], x["medida"]): x for x in csv.DictReader(entrada)}
    dados = comum.ler_coletas(tmp_path, "x_")
    esperado = np.quantile(comum.numeros(dados["referencia"], "tempo_cliente_ms"), 0.95)
    assert float(resumo[("referencia", "cliente")]["p95"]) == pytest.approx(esperado, abs=0.01)
    assert resumo[("total", "cliente")]["n"] == "238"
    for nome in ("latencia_boxplot.svg", "latencia_violino.svg"):
        assert (tmp_path / "out" / nome).read_text().lstrip().startswith("<?xml")


def test_relatorio_drift_ks_na_entrada_e_psi_na_saida(tmp_path):
    _coletas_sinteticas(tmp_path)
    relatorio_drift.main(["--entrada", str(tmp_path), "--saida", str(tmp_path / "out")])
    texto = (tmp_path / "out" / "drift.md").read_text()
    assert "`entrada.media_l` (contínua -> KS)" in texto
    assert "`saida.confianca_geral` (discreta -> PSI)" in texto
    dados = comum.ler_coletas(tmp_path)
    r = relatorio_drift.analisar(dados, "saida.confianca_geral")
    assert r["psi"] == pytest.approx(r["kl_ref_prod"] + r["kl_prod_ref"])
    with (tmp_path / "out" / "drift_anexo.csv").open() as entrada:
        anexo = {x["variavel"]: x for x in csv.DictReader(entrada)}
    assert anexo["entrada.largura"]["teste"] == "psi"  # constante 360: discreta
    assert anexo["saida.funcao"]["teste"] == "psi"
    assert (tmp_path / "out" / "drift_entrada.svg").is_file() and (tmp_path / "out" / "drift_saida.svg").is_file()


# ---------- coleta pelo caminho público (serviço no modo simulado) ----------

def test_fotos_publicas_validas_e_reproduziveis():
    a = coletar.fotos_publicas("producao", 12, seed=5)
    assert [s for s, _ in a] == [s for s, _ in coletar.fotos_publicas("producao", 12, seed=5)]
    assert {s for s, _ in a}.isdisjoint({s for s, _ in coletar.fotos_publicas("referencia", 12, seed=5)})
    for _, bruto in a:
        with Image.open(io.BytesIO(bruto)) as foto:
            foto.load()
            assert foto.format == "JPEG"


def test_coleta_publica_intercalada_junta_rastro_do_servidor(servico_simulado, tmp_path):
    base, _ = servico_simulado
    coletar.main(["--fonte", "publico", "--n", "6", "--url", base, "--pasta", str(tmp_path), "--prefixo", "x_"])
    por = {c: list(csv.DictReader((tmp_path / f"x_{c}.csv").open())) for c in ("referencia", "producao")}
    linhas = por["referencia"] + por["producao"]
    assert len(por["referencia"]) == len(por["producao"]) == 6
    assert [x["ordem"] for x in por["referencia"]] == [str(i) for i in range(1, 7)]
    # intercalados: a ordem da corrida mistura os dois conjuntos e cobre 1..12 sem repetir
    assert sorted(int(x["ordem_corrida"]) for x in linhas) == list(range(1, 13))
    corrida = [x["conjunto"] for x in sorted(linhas, key=lambda x: int(x["ordem_corrida"]))]
    assert corrida != sorted(corrida)
    assert {x["carga_id"] for x in por["referencia"]}.isdisjoint({x["carga_id"] for x in por["producao"]})
    assert all(x["http_status"] == "200" and x["status"] == "ok" and x["backend"] == "simulado" for x in linhas)
    assert all(float(x["tempo_cliente_ms"]) >= float(x["latencia_servidor_ms"]) > 0 for x in linhas)
    assert all(x["entrada.media_l"] and x["saida.confianca_geral"] and x["energia"] for x in linhas)
    colunas = set(linhas[0])
    permitidas = {"saida.leitura_n_digitos", "saida.leitura_suspeita", "saida.confianca_leitura", "saida.votos_distintos_leitura"}
    assert not {c for c in colunas if "leitura" in c} - permitidas
    assert "saida.numero_medidor" not in colunas and "nome_arquivo" not in colunas


def test_ordem_da_corrida_reproduzivel():
    fotos = {"referencia": [(f"r{i}", b"") for i in range(20)], "producao": [(f"p{i}", b"") for i in range(20)]}
    a, b = coletar.ordem_da_corrida(fotos, 7), coletar.ordem_da_corrida(fotos, 7)
    assert a == b and len(a) == 40 and a != coletar.ordem_da_corrida(fotos, 8)


# ---------- dashboard ----------

def test_dashboard_sobe_e_calcula(tmp_path):
    from streamlit.testing.v1 import AppTest

    _coletas_sinteticas(tmp_path)
    app = AppTest.from_file(str(PASTA / "dashboard.py"), default_timeout=120)
    app.run()
    app.text_input[0].set_value(str(tmp_path)).run()
    assert not app.exception and not app.error
    subtitulos = [s.value for s in app.subheader]
    assert any("entrada.media_l" in s and "KS" in s for s in subtitulos)
    assert any("saida.confianca_geral" in s and "PSI" in s for s in subtitulos)
    metricas = {m.label: m.value for m in app.metric}
    dados = comum.ler_coletas(tmp_path)
    assert float(metricas["PSI"]) == pytest.approx(relatorio_drift.analisar(dados, "saida.confianca_geral")["psi"], abs=1e-4)
    app.selectbox[0].set_value("saida.funcao").run()
    assert not app.exception and any("saida.funcao" in s.value for s in app.subheader)


def test_dashboard_com_as_coletas_versionadas():
    """Sem argumento nenhum, o painel abre sobre coletas/ (o que o professor vai rodar)."""
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(PASTA / "dashboard.py"), default_timeout=120)
    app.run()
    assert not app.exception and not app.error
    assert len(app.metric) >= 8


def test_vigia_aborta_por_energia_e_so_alarma_por_latencia():
    linhas = [{"tempo_cliente_ms": 6000.0} for _ in range(20)]
    assert coletar.alarme_latencia(linhas, 2) is None
    lento = linhas[:10] + [{"tempo_cliente_ms": 12500.0} for _ in range(10)]
    assert coletar.alarme_latencia(lento, 2) == 12500.0
    assert coletar.alarme_latencia(lento[:15], 2) is None  # só em bloco completo
    ok = {"energia": "AC", "pouca_energia": "0", "termico": "sem_aviso"}
    coletar.conferir_energia(ok, 10, vigiar=True)
    for mudanca in ({"energia": "bateria"}, {"pouca_energia": "1"}):
        with pytest.raises(coletar.ColetaAbortada, match="energia no pedido 10"):
            coletar.conferir_energia({**ok, **mudanca}, 10, vigiar=True)
        coletar.conferir_energia({**ok, **mudanca}, 10, vigiar=False)


def test_psi_jeffreys_conta_a_mao_e_limita_faixa_vazia():
    r = est.comparar(["1"] * 10 + ["0.67"] * 10, ["1"] * 10 + ["0.67"] * 5 + ["0.33"] * 5)
    # faixas 0.33, 0.67, 1: ref (0, 10, 10), prod (5, 5, 10); Jeffreys soma 0,5 em cada contagem
    p = np.array([0.5, 10.5, 10.5]) / 21.5
    q = np.array([5.5, 5.5, 10.5]) / 21.5
    assert r["psi_jeffreys"] == pytest.approx(float(((q - p) * np.log(q / p)).sum()))
    assert r["psi_jeffreys"] == pytest.approx(r["kl_simetrizada_jeffreys"])
    assert r["psi"] > 3 * r["psi_jeffreys"]  # com eps = 1e-6 a faixa vazia domina


def test_resumo_csv_tem_uma_coluna_por_campo_e_iqr_certo(tmp_path):
    _coletas_sinteticas(tmp_path)
    relatorio_latencia.main(["--entrada", str(tmp_path), "--saida", str(tmp_path / "out")])
    with (tmp_path / "out" / "latencia_resumo.csv").open() as entrada:
        linhas = list(csv.reader(entrada))
    cabecalho = linhas[0]
    assert all(len(linha) == len(cabecalho) for linha in linhas)
    for linha in map(dict, (zip(cabecalho, x) for x in linhas[1:])):
        assert all(v != "" for v in linha.values())
        assert float(linha["iqr"]) == pytest.approx(float(linha["p75"]) - float(linha["p25"]), abs=0.02)
        assert float(linha["ic95_p95_baixo"]) <= float(linha["p95"]) <= float(linha["ic95_p95_alto"])


# ---------- coleta: robustez (sem servidor: enviar e rastro simulados) ----------

@pytest.fixture
def coleta_falsa(monkeypatch):
    """Troca a rede e o pmset por versões falsas; cada leitura do estado da máquina devolve um número novo."""
    leituras = iter(range(1, 1000))
    monkeypatch.setattr(coletar, "estado_maquina",
                        lambda: {"energia": "AC", "pouca_energia": "0", "termico": f"leitura{next(leituras)}"})
    pedidos = iter(range(1, 1000))
    monkeypatch.setattr(coletar, "enviar", lambda cliente, url, bruto, carga: (200, 5.0, 6.0, f"id{next(pedidos)}"))
    monkeypatch.setattr(coletar, "rastro_do_servidor", lambda cliente, url, carga: {})
    return monkeypatch


def test_ultimo_bloco_incompleto_nao_sobrescreve_o_anterior(coleta_falsa, tmp_path):
    coletar.main(["--fonte", "publico", "--n", "6", "--pasta", str(tmp_path), "--prefixo", "x_"])
    linhas = [x for c in ("referencia", "producao") for x in csv.DictReader((tmp_path / f"x_{c}.csv").open())]
    termico = {int(x["ordem_corrida"]): x["termico"] for x in linhas}
    # leitura1 = início; leitura2 = fim do bloco 1..10; leitura3 = fim do bloco incompleto 11..12
    assert {termico[i] for i in range(1, 11)} == {"leitura2"}
    assert termico[11] == termico[12] == "leitura3"


def test_tempos_do_cliente_ficam_gravados_se_o_rastro_falhar(coleta_falsa, tmp_path):
    def falha(*_):
        raise ValueError("sha256 do servidor difere do enviado")

    coleta_falsa.setattr(coletar, "juntar_rastro", falha)
    with pytest.raises(SystemExit, match="tempos do cliente foram gravados"):
        coletar.main(["--fonte", "publico", "--n", "6", "--pasta", str(tmp_path), "--prefixo", "x_"])
    for conjunto in ("referencia", "producao"):
        linhas = list(csv.DictReader((tmp_path / f"x_{conjunto}.csv").open()))
        assert len(linhas) == 6 and all(float(x["tempo_cliente_ms"]) == 5.0 for x in linhas)


def test_ctrl_c_grava_parcial(coleta_falsa, tmp_path):
    pedidos = iter(range(1, 1000))

    def envia_ate_o_quinto(cliente, url, bruto, carga):
        n = next(pedidos)
        if n == 5:
            raise KeyboardInterrupt
        return 200, 5.0, 6.0, f"id{n}"

    coleta_falsa.setattr(coletar, "enviar", envia_ate_o_quinto)
    with pytest.raises(SystemExit, match="Interrompida no pedido 4"):
        coletar.main(["--fonte", "publico", "--n", "6", "--pasta", str(tmp_path), "--prefixo", "x_"])
    parciais = [x for c in ("referencia", "producao") for x in csv.DictReader((tmp_path / f"x_{c}.parcial.csv").open())]
    assert len(parciais) == 4 and not (tmp_path / "x_referencia.csv").exists()


def test_nao_sobrescreve_coletas_versionadas_sem_pedir(coleta_falsa, tmp_path):
    coleta_falsa.setattr(coletar, "COLETAS_REAIS", tmp_path)
    (tmp_path / "x_referencia.csv").write_text("dados que valem nota\n")
    with pytest.raises(SystemExit, match="--sobrescrever"):
        coletar.main(["--fonte", "publico", "--n", "6", "--pasta", str(tmp_path), "--prefixo", "x_"])
    assert (tmp_path / "x_referencia.csv").read_text() == "dados que valem nota\n"
    coletar.main(["--fonte", "publico", "--n", "6", "--pasta", str(tmp_path), "--prefixo", "x_", "--sobrescrever"])
    assert len(list(csv.DictReader((tmp_path / "x_referencia.csv").open()))) == 6


def test_vigiar_fora_do_macos_recusa_com_mensagem_clara(monkeypatch):
    monkeypatch.setattr(coletar.sys, "platform", "linux")
    with pytest.raises(SystemExit, match="plataforma não suportada"):
        coletar.main(["--fonte", "publico", "--n", "2", "--vigiar"])
