# Estatísticas de monitoramento (AV2): manual de uso

Scripts Python que calculam, a partir de pedidos reais ao `POST /extrair`:

1. as estatísticas **não paramétricas do tempo de resposta** (p25, mediana, p75, p90, p95, p99, IQR, IC por bootstrap,
   boxplot e violino) e o SLA sobre o p95;
2. a comparação entre um conjunto de **referência** e um de **produção**, com 150 inputs válidos cada: distância de
   **Kolmogorov-Smirnov** numa variável de entrada contínua (`entrada.media_l`) e **PSI** numa variável de saída discreta
   (`saida.confianca_geral`), com a relação PSI = KL(p‖q) + KL(q‖p);
3. extra: um **dashboard Streamlit** com tudo isso.

O relatório com os resultados está em [`RELATORIO.md`](RELATORIO.md); a bibliografia, em [`REFERENCIAS.md`](REFERENCIAS.md).

## Mapa: item do enunciado → onde está

| item | onde |
|---|---|
| ≥ 100 pedidos a um endpoint, tempo de resposta registrado | [`coletar.py`](coletar.py) → [`coletas/referencia.csv`](coletas/referencia.csv) e [`coletas/producao.csv`](coletas/producao.csv) (300 pedidos reais) |
| p99, p95, p90, mediana, boxplot, violino + explicação | [`relatorio_latencia.py`](relatorio_latencia.py) → [`resultados/latencia.md`](resultados/latencia.md); explicação no [`RELATORIO.md`](RELATORIO.md#1-tempo-de-resposta) |
| conjunto de referência (curado) e de produção (realista), ≥ 100 inputs válidos cada | [`montar_conjuntos.py`](montar_conjuntos.py) → [`coletas/manifesto.csv`](coletas/manifesto.csv) |
| submeter os dois e registrar as respostas | [`coletar.py`](coletar.py) (junta o tempo do cliente com o rastro do servidor) |
| KS na variável contínua, PSI na discreta, PSI ↔ KL simetrizada | [`relatorio_drift.py`](relatorio_drift.py) e [`estatisticas.py`](estatisticas.py) → [`resultados/drift.md`](resultados/drift.md) |
| relatório breve | [`RELATORIO.md`](RELATORIO.md) |
| scripts + manual detalhado | esta página |
| extra: dashboard | [`dashboard.py`](dashboard.py) (`just dashboard`) |
| referências bibliográficas | [`REFERENCIAS.md`](REFERENCIAS.md) |

## Arquivos

| arquivo | o que faz |
|---|---|
| [`estatisticas.py`](estatisticas.py) | as contas, sem E/S: percentis (tipo 7), IC bootstrap, SLA, ECDF, KS, valor crítico, massas por categoria, PSI (com ε e com Jeffreys), KL, ruído do PSI e a regra contínua/discreta |
| [`comum.py`](comum.py) | leitura dos CSVs de coleta, estilo dos gráficos, SVG reproduzível |
| [`montar_conjuntos.py`](montar_conjuntos.py) | sorteia referência e produção das fotos reais; grava as listas (fora do git) e o manifesto anônimo |
| [`coletar.py`](coletar.py) | submete os conjuntos ao `/extrair` em série, mede o tempo no cliente e junta o rastro do servidor |
| [`relatorio_latencia.py`](relatorio_latencia.py) | parte 1: percentis, IC, SLA, boxplot, violino |
| [`relatorio_drift.py`](relatorio_drift.py) | partes 2 e 3: KS, PSI, KL, ECDF, barras, anexo com todas as variáveis |
| [`dashboard.py`](dashboard.py) | painel Streamlit |
| `coletas/` | **versionado**: `manifesto.csv`, `referencia.csv`, `producao.csv` (dados anônimos da coleta real) e `maquina.txt` |
| `resultados/` | **versionado**: relatórios e gráficos gerados de `coletas/` (os números do `RELATORIO.md`) |
| `saida/` | fora do git: o que você gerar por conta própria |
| `../../dados/estatisticas/` | fora do git: as listas com o caminho de cada foto real |

Testes em [`tests/test_estatisticas.py`](../../tests/test_estatisticas.py).

## Instalação

Precisa de [uv](https://docs.astral.sh/uv/) (instala o Python 3.12 sozinho). `just` é opcional: toda receita tem o
comando equivalente sem `just` abaixo.

```bash
git clone https://github.com/DaviMelooficial/triagem-fotos-medidor.git
cd triagem-fotos-medidor
uv sync          # versões travadas no uv.lock, inclusive numpy, scipy, matplotlib e streamlit
```

**Três caminhos, do mais simples ao completo:**

| caminho | precisa de | o que reproduz |
|---|---|---|
| A. relatórios e dashboard sobre as coletas versionadas | só `uv sync` | todos os números e gráficos do `RELATORIO.md` |
| B. tudo de novo, 100 % reproduzível, sem fotos reais | `uv sync` (modo simulado, sem Ollama nem GPU) | o processo inteiro (coleta → relatórios → dashboard), com fotos de `exemplos/` |
| C. a coleta real | Ollama + `qwen3-vl:4b` + GPU + as fotos de campo (não versionadas) | as coletas de `coletas/` |

## Caminho A: relatórios e dashboard sobre as coletas versionadas

```bash
just latencia                     # ou: uv run python monitoring/estatisticas/relatorio_latencia.py
just drift                        # ou: uv run python monitoring/estatisticas/relatorio_drift.py
just dashboard                    # ou: uv run streamlit run monitoring/estatisticas/dashboard.py --server.headless true
```

Os dois relatórios leem `coletas/` e gravam em `monitoring/estatisticas/saida/` (fora do git), sem tocar nos resultados
da entrega. Para regenerar exatamente os arquivos versionados: `just latencia --saida monitoring/estatisticas/resultados`
e `just drift --saida monitoring/estatisticas/resultados` (os SVG saem idênticos: sem data nem ids aleatórios).

O dashboard abre em http://localhost:8501 (porta ocupada: `just dashboard 8502`; sem just: `--server.port 8502`).

**Windows (PowerShell)**, sem just: os mesmos comandos `uv run ...`, com `\` ou `/` no caminho
(`uv run python monitoring\estatisticas\relatorio_latencia.py`). Nada aqui depende de `sh`.

## Caminho B: processo inteiro sem fotos reais (modo simulado)

Referência = as 4 fotos de `exemplos/` com variações **leves** feitas em memória (brilho e contraste ±10 %, giro até 3°,
recorte até 8 %, escala 80–100 %, JPEG 80–95; [`monitoring/variacoes.py`](../variacoes.py)). Produção = 70 % de
variações leves e 30 % de drift (escura, estourada, borrada, P&B, pequena 360×480, girada 90°). Seed fixa, 150 de cada,
todas JPEG válidas. O serviço roda com `BACKEND=simulado`: mesmo código, mesmo log, só a chamada ao modelo é trocada
por uma resposta derivada da foto (ver [monitoring/README.md](../README.md#modo-simulado-e-modo-real)).
**Os números do RELATORIO.md não vêm daqui**: vêm do caminho C (modo real, fotos reais).

Terminal 1:

```bash
just serve-simulado               # ou: BACKEND=simulado uv run bentoml serve service:TriagemMedidor --port 3000
```

Terminal 2:

```bash
just estatisticas-publico         # 150 + 150 pedidos intercalados (~5 min) e os dois relatórios em saida/publico/
```

Sem just (Mac/Linux; no PowerShell troque `\` por `` ` `` no fim das linhas e use `$env:BACKEND="simulado"`):

```bash
uv run python monitoring/estatisticas/coletar.py --fonte publico --n 150 --url http://localhost:3000
uv run python monitoring/estatisticas/relatorio_latencia.py --entrada monitoring/estatisticas/saida --prefixo publico_ \
    --saida monitoring/estatisticas/saida/publico --sla-ms 400 --sla-ms 1500
uv run python monitoring/estatisticas/relatorio_drift.py --entrada monitoring/estatisticas/saida --prefixo publico_ \
    --saida monitoring/estatisticas/saida/publico
```

Dashboard sobre essa coleta: `just dashboard` e, na barra lateral, pasta `monitoring/estatisticas/saida` e prefixo `publico_`.
Porta 3000 ocupada: `export PORTA_API=3001` (PowerShell: `$env:PORTA_API=3001`) antes de tudo, ou `--url` com a porta.

## Caminho C: a coleta real

Precisa do serviço no modo real (`just serve`, Ollama aberto, `qwen3-vl:4b` baixado, GPU) e das fotos de campo, que
**não estão no repositório** nem podem estar (privacidade). O CSV de rótulos é o consolidado da rotulagem humana do
grupo (colunas `nome_arquivo`, `lote`, `cena`, `legivel`, `leitura`, `motivo`).

```bash
# 1) sorteia os conjuntos (seed 2026): listas em dados/estatisticas/ (fora do git) e coletas/manifesto.csv
just conjuntos "<pasta com as pastas de lote>" "<consolidado da rotulagem>.csv"
# 2) com "just serve" aberto em outro terminal: 2 pedidos de aquecimento descartados e os 300 intercalados
just coletar real --aquecer 2 --vigiar
# 3) relatórios e dashboard, como no caminho A
```

Sem just: `uv run python monitoring/estatisticas/montar_conjuntos.py --base "<pasta>" --rotulos "<csv>"` e
`uv run python monitoring/estatisticas/coletar.py --url http://localhost:3000 --aquecer 2 --vigiar`.

Cuidados que valeram nesta coleta: rodar na tomada e sem modo de pouca energia (na bateria com o modo ligado a mesma foto
levou ~3× mais: ver [RELATORIO.md](RELATORIO.md#máquina-e-condições); `--vigiar` aborta se isso mudar no meio); não usar
o Ollama nem rodar testes pesados durante a coleta (disputam a GPU/CPU e entram na latência); `caffeinate -dis` no Mac
para a máquina não dormir.

## Referência de cada script

### `montar_conjuntos.py`

| argumento | padrão | o quê |
|---|---|---|
| `--base` | obrigatório | pasta que contém as pastas de lote (cada uma com nome contendo `_<lote>_`, ex. `_030726_`) |
| `--rotulos` | obrigatório | CSV da rotulagem humana |
| `--n` | 150 | fotos por conjunto |
| `--seed` | 2026 | semente do sorteio |
| `--lotes-referencia` | `200526,210526,220526` | lotes de maio |
| `--lote-producao` | `030726` | lote de julho |
| `--listas` | `dados/estatisticas/` | onde gravar `referencia.csv` e `producao.csv` com os caminhos (fora do git) |
| `--manifesto` | `monitoring/estatisticas/coletas/manifesto.csv` | CSV anônimo versionado |

Critério da referência (só rótulo humano, independente das variáveis monitoradas): `cena == "digital"`,
`legivel == "1"`, `motivo` vazio, `leitura` anotada. Produção: sorteio uniforme do lote de julho, sem filtro. As duas
listas são embaralhadas com a seed e percorridas em ordem; foto que não abre como JPEG inteiro, ou repetida (mesmo
sha256, inclusive entre os conjuntos), é pulada e a próxima entra no lugar; o total pulado é impresso. Saída esperada:

```
referência: 264 fotos elegíveis pelo rótulo humano, 264 achadas no disco
produção: 2992 fotos no lote mais novo
sorteadas 150 + 150 (seed 2026); substituídas por inválidas ou repetidas: referência 0, produção 0
```

Manifesto: `conjunto, ordem, sha256, largura, altura, periodo, categoria_rotulo` (`digital_legivel` na referência,
vazio na produção). Nenhum nome de arquivo, número de medidor ou leitura.

### `coletar.py`

| argumento | padrão | o quê |
|---|---|---|
| `--conjunto` | `ambos` | `ambos` (intercalados numa corrida só), `referencia` ou `producao` |
| `--fonte` | `real` | `real` (listas de `montar_conjuntos.py`) ou `publico` (exemplos/ + variações) |
| `--url` | `http://localhost:3000` | onde o serviço está |
| `--n` | 150 | só no `publico` |
| `--seed` | 2026 | fotos do `publico` e a ordem da corrida |
| `--listas` | `dados/estatisticas/` | só no `real` |
| `--pasta`, `--prefixo` | `coletas/` e vazio (real); `saida/` e `publico_` (público) | onde gravar `<prefixo>referencia.csv` e `<prefixo>producao.csv` |
| `--aquecer` | 0 | pedidos descartados antes (fotos de exemplos/; o primeiro carrega o modelo na GPU) |
| `--timeout` | 900 | segundos por pedido |
| `--vigiar` | desligado | (só macOS; em outro sistema recusa com "plataforma não suportada") aborta **sem gravar** se a máquina sair da tomada ou ligar o modo de pouca energia |
| `--sobrescrever` | desligado | permite gravar por cima de `coletas/referencia.csv` e `coletas/producao.csv` (os números do relatório); sem ele o script recusa e pede `--pasta` |
| `--fator` | 2 | alarme de latência: bloco de 10 pedidos com mediana acima de `fator` × a do primeiro bloco |

**Intercalação.** Os 300 pedidos (150 de cada conjunto) são embaralhados juntos com a seed e enviados **um por vez**
(o serviço atende um por vez: em paralelo, o tempo medido incluiria a fila). Assim os dois conjuntos são medidos sob o
mesmo estado da máquina: se ela esquenta e fica mais lenta ao longo da corrida, os dois sofrem igual, e a diferença de
latência entre eles é do conjunto, não da hora. Cada pedido leva no `X-Carga-Id` o rótulo do seu conjunto
(`est-<conjunto>-<fonte>-<data e hora>`).

**Medida.** Por pedido, o tempo **no cliente** com `time.perf_counter` (do envio ao último byte da resposta, em ms) e a
diferença para o relógio de parede (`parede_menos_cliente_ms`, que denuncia se a máquina dormiu no meio). No fim pede ao
servidor `GET /monitor/variaveis?carga_id=...` e junta, pelo `x-request-id`, a linha `resposta` do rastro:
`latencia_total_s` (vira `latencia_servidor_ms`) e todas as variáveis de entrada e saída. Confere que o sha256 que o
servidor viu é o da foto enviada. A resposta do serviço (que tem número e leitura) não é gravada.

**Vigia.** A energia **não** é lida a cada pedido: no início e no fim de cada bloco de 10 pedidos o script lê, pelo
`pmset` (sem sudo), a fonte de energia, o `lowpowermode` e o aviso térmico, e grava essa leitura em cada linha do bloco
(o último bloco pode ser menor que 10). Com `--vigiar`, energia fora de "AC" ou `lowpowermode` ≠ 0 aborta a coleta sem gravar nada.
A latência só **alarma** (coluna `alarme_latencia` e aviso na tela): ficar mais lento sob carga contínua é comportamento
real do servidor e vai para o relatório. A linha de base do alarme é o **primeiro** bloco: se ele for medido com a
máquina fria, quase todos os blocos seguintes alarmam (foi o caso da coleta versionada; ver Limitações no relatório).

**O que é gravado e quando.** Os tempos do cliente são gravados assim que o último pedido volta, **antes** de pedir o
rastro ao servidor: se juntar o rastro falhar (servidor caiu, sha256 divergente), os CSVs ficam com as colunas do
cliente e o script avisa. Com Ctrl+C no meio da corrida, o que já foi medido vai para `<prefixo><conjunto>.parcial.csv`.
Abortar pela vigia não grava nada. Rodar de novo sem `--pasta` apontaria para `coletas/`, que é versionado; por isso o
script recusa sobrescrever os CSVs que já estão lá sem `--sobrescrever`.

Colunas do CSV: `conjunto, ordem, ordem_corrida, segundos_desde_inicio, sha256, http_status, tempo_cliente_ms,
parede_menos_cliente_ms, request_id, carga_id, energia, pouca_energia, termico, alarme_latencia, latencia_servidor_ms`
+ as do rastro (`backend`, `modelo`, `n_respostas`, `status`, `latencia_total_s`, `entrada.*`, `saida.*`; dicionário em
[monitoring/README.md](../README.md#dicionário-de-variáveis)).

### `relatorio_latencia.py`

| argumento | padrão | o quê |
|---|---|---|
| `--entrada` | `coletas/` | pasta com `referencia.csv` e `producao.csv` |
| `--prefixo` | vazio | prefixo dos CSVs (`publico_`) |
| `--saida` | `saida/` | onde gravar |
| `--sla-ms` | 400 e 20000 | limite do SLA em ms; repita para vários |
| `--percentil-sla` | 95 | percentil do SLA |

Só pedidos com HTTP 200 (os outros são contados à parte). Grupos: referência, produção e total, cada um medido no
cliente e no servidor. Estatísticas: n, mín, p25, p50, p75, p90, p95, p99, máx, média, desvio-padrão amostral, IQR e
IC 95 % do p95 e do p99 (bootstrap, 10.000 reamostras, seed 0).
**Percentil**: `numpy.quantile(..., method="linear")`, tipo 7 de Hyndman e Fan (1996): posição h = (n − 1)q + 1 na
amostra ordenada, com interpolação linear (o mesmo do R e do PERCENTIL.INC do Excel). Saídas: `latencia.md`,
`latencia_resumo.csv`, `latencia_boxplot.svg` (hastes de 1,5 IQR, Tukey), `latencia_violino.svg` (densidade por
kernel, com traços em mín, mediana, p95, p99 e máx) e, se a coleta foi intercalada, `latencia_ordem.svg` (tempo de cada
pedido pela ordem da corrida, com a mediana móvel de 10) e a tabela por bloco de 10 pedidos (mediana, 1ª chamada ao
modelo e as demais, energia, aviso térmico, alarme). Os gráficos são SVG porque a regra de privacidade do repositório
não aceita `.png` fora de `exemplos/`.

### `relatorio_drift.py`

| argumento | padrão | o quê |
|---|---|---|
| `--entrada`, `--prefixo`, `--saida` | como acima | |
| `--variavel-entrada` | `entrada.media_l` | qualquer coluna do CSV |
| `--variavel-saida` | `saida.confianca_geral` | qualquer coluna do CSV |
| `--alfa` | 0,05 | nível do KS |
| `--sem-anexo` | desligado | não calcula as demais variáveis |

O teste sai da **regra do enunciado** (`estatisticas.tipo_variavel`), não do nome do argumento:

- texto ou booleano → discreta; códigos com zero à esquerda (`03`, `103` misturados) são texto, não número;
- só inteiros → contínua se máx − mín > 100 (ex.: `entrada.bytes`), senão discreta (ex.: `saida.leitura_n_digitos`);
- reais → contínua (reais não negativos, como a luminância 0–255), exceto quando têm no máximo 10 valores distintos, o
  que denuncia uma grade discreta: `saida.confianca_geral` só vale 1/3, 2/3 ou 1 (votos de 3 respostas).

**Contínua → KS.** D = maxₓ |F_ref(x) − F_prod(x)|, com F a ECDF; o relatório mostra D, o x onde ele acontece, F_ref e
F_prod nesse x, o p-valor de `scipy.stats.ks_2samp` (exato em amostras pequenas, assintótico nas grandes) e o valor
crítico c(α)·√((n + m)/(nm)), c(0,05) = √(−ln(0,025)/2) = 1,358. A coluna "rejeita H0" usa o p-valor do scipy; o
valor crítico é a aproximação assintótica e serve de referência (perto da fronteira os dois podem discordar). Também a regra didática da aula 003 (alerta se D ≥ 0,10).

**Discreta → PSI.** Faixas = as próprias categorias. Com p = massas da referência e q = da produção:

```
PSI = Σ (q_b − p_b) · ln(q_b / p_b)
    = Σ q_b ln(q_b/p_b) + Σ p_b ln(p_b/q_b)
    = KL(q‖p) + KL(p‖q)            (divergência de Kullback-Leibler simetrizada, J de Jeffreys)
```

Massa zero daria ln(0): como na aula 008, cada massa vira max(massa, ε), ε = 10⁻⁶, sem renormalizar (a identidade com
a KL continua exata, porque é algébrica). Ao lado sai o **PSI com Jeffreys**: soma 0,5 a cada contagem antes de
dividir (estimador de Krichevsky e Trofimov, 1981), o que mantém o termo de uma faixa vazia limitado pelo tamanho da
amostra em vez de depender do ε. A coluna `leitura` do anexo e o cartão do painel usam o PSI com Jeffreys. Leitura: < 0,10 estável; 0,10–0,25 moderado (investigar); > 0,25 mudança
forte (Siddiqi, 2006; a aula 008 calibra o corte forte em 0,50 para o painel dela). O relatório também traz o **PSI
esperado sem drift**, (k − 1)(1/n + 1/m), e o limite de ruído de 95 %, (1/n + 1/m)·χ²₉₅(k − 1) (aproximação
qui-quadrado; Yurdakul, 2018): PSI abaixo disso é indistinguível de acaso de amostragem. Saídas: `drift.md`,
`drift_entrada.svg` (ECDF com o segmento do D e histograma), `drift_saida.svg` (massas e contribuição de cada faixa) e
`drift_anexo.csv` (todas as variáveis, sem correção de multiplicidade).

**Diferença em relação à Parte 1.** Lá ([`drift.py`](../../drift.py)) as variáveis discretas usam **qui-quadrado de
homogeneidade** (ou Fisher), que dá um p-valor e entra na correção de Bonferroni com as outras 22; e o PSI das contínuas
usa decis. Aqui seguimos a regra do enunciado: contínua → KS, discreta → PSI, que é um índice de tamanho da mudança
(não um teste) com cortes convencionais.

### `dashboard.py`

`just dashboard` (ou `uv run streamlit run monitoring/estatisticas/dashboard.py`). Barra lateral: pasta e prefixo dos
CSVs; ponto de medida (cliente/servidor), percentil e limite do SLA (slider); variável extra para comparar. Corpo:
tabela de percentis com IC, cartão do SLA (verde/vermelho), boxplot, violino e o tempo por ordem do pedido; `entrada.media_l` com cartão do KS, D,
p-valor, valor crítico e a ECDF; `saida.confianca_geral` com cartão do PSI, KL nos dois sentidos, tabela por faixa e
barras; e a variável escolhida, com o teste que a regra indica. Cartões no estilo das aulas 003/008 (INCONCLUSIVO com
menos de 8 amostras). Lê só os CSVs: não precisa do serviço, das fotos nem de GPU.

## Testes

```bash
uv run pytest tests/test_estatisticas.py -v     # ou: just testar-monitoramento (inclui estes)
```

Conferem: percentis tipo 7 contra conta a mão; IC bootstrap reproduzível e mais largo no p99; SLA; D e p-valor iguais ao
`scipy.stats.ks_2samp` (com empates) e o valor crítico; PSI contra conta a mão e PSI = KL(p‖q) + KL(q‖p), inclusive com
faixa vazia; a regra contínua/discreta em 10 casos; que a montagem não deixa sair nome de arquivo, lote nem leitura e
pula JPEG quebrado; os dois relatórios sobre CSVs sintéticos; a coleta pública intercalada contra o serviço de
verdade no modo simulado (ordem reproduzível, rastro juntado, nada de leitura no CSV); a vigia (energia aborta, latência
só alarma); e o dashboard subindo (`streamlit.testing.v1.AppTest`) sobre CSVs sintéticos e sobre `coletas/`.
Nenhum precisa do Ollama.
