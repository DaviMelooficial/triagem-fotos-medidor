# Relatório: estatísticas de monitoramento do POST /extrair (AV2)

**Grupo:** Davi Melo (dam3@cesar.school), Elizabete Albuquerque (eba@cesar.school) e Ivan Edward (iers@cesar.school).

Manual de uso dos scripts em [`README.md`](README.md); bibliografia em [`REFERENCIAS.md`](REFERENCIAS.md). Todos os
números abaixo saem de [`coletas/`](coletas/) (300 pedidos reais) pelos scripts desta pasta, e as tabelas completas
estão em [`resultados/latencia.md`](resultados/latencia.md) e [`resultados/drift.md`](resultados/drift.md).

## O que foi feito

1. **Dois conjuntos de 150 fotos reais de campo** (não versionadas), montados por [`montar_conjuntos.py`](montar_conjuntos.py)
   com seed fixa:
   - **referência (curada, "ideal")**: fotos dos lotes de maio que pessoas do grupo rotularam como display digital
     **legível**, sem nenhum motivo de problema (reflexo, foco, obstrução, enquadramento, display apagado) e com a leitura
     anotada: 264 elegíveis, 150 sorteadas. A curadoria usa **só o rótulo humano**, independente das variáveis
     monitoradas: não escolhemos fotos "boas" pela luminância ou pela confiança do modelo, o que tornaria a comparação
     circular;
   - **produção (realista)**: 150 fotos sorteadas uniformemente das 2.992 do lote de julho (o mais novo: "o que chega
     depois"), **sem filtro**: entra a mistura real de campo (sem display, eletromecânico, ilegível, borrado). Na amostra
     rotulada do lote de julho (243 fotos), só 91 (37 %) passariam no critério da referência.
   - Todas são JPEG válidos de 360×480 (nenhuma precisou ser substituída) e nenhuma se repete entre os conjuntos
     (sha256). O [`manifesto`](coletas/manifesto.csv) versionado tem só sha256, tamanho, período e categoria do rótulo.
2. **Coleta** ([`coletar.py`](coletar.py)): os 300 pedidos foram ao `POST /extrair` do serviço real (Ollama,
   `qwen3-vl:4b`, 3 respostas + votação, o padrão), **um por vez** e **com referência e produção intercaladas em ordem
   aleatória** (seed 2026), depois de 2 pedidos de aquecimento descartados. Para cada pedido: tempo no cliente
   (`perf_counter`, até o último byte), status HTTP, `x-request-id`, energia e aviso térmico da máquina a cada 10 pedidos;
   depois, pelo `request_id`, as variáveis de entrada e saída e a latência medida pelo servidor, tiradas do rastro da
   Parte 1. Resultado: **300 de 300 com HTTP 200**.
3. **Estatísticas** ([`relatorio_latencia.py`](relatorio_latencia.py), [`relatorio_drift.py`](relatorio_drift.py),
   [`estatisticas.py`](estatisticas.py)) e **dashboard Streamlit** ([`dashboard.py`](dashboard.py), `just dashboard`).

## Máquina e condições

| | |
|---|---|
| máquina | MacBook Air M5 (CPU 10 núcleos, GPU 10 núcleos), 24 GB, **sem ventoinha** |
| sistema e modelo | macOS 26.5.1; Ollama 0.32.7, `qwen3-vl:4b` (4,4 B parâmetros, Q4_K_M), 100 % na GPU |
| serviço | BentoML 1.4.39, `N_RESPOSTAS=3`, 1 worker; cliente e servidor na mesma máquina |
| coleta | 2/12/2026, 14:35:30 a 15:44:22 (69 min), 300 pedidos em série |
| energia | na tomada, `lowpowermode 0` e sem aviso térmico do `pmset` no início, a cada 10 pedidos e no fim |

Detalhes em [`coletas/maquina.txt`](coletas/maquina.txt). **Duas rodadas anteriores foram descartadas** e não entram em
nenhum número: a primeira começou na bateria com o modo de pouca energia ligado (~22 s por foto, contra ~6 s na tomada);
a segunda começou na tomada, mas a máquina voltou para a bateria no meio e ela não registrava a energia por pedido. Daí
duas regras do `coletar.py`: ele grava a energia em cada linha e, com `--vigiar`, aborta sem gravar se a máquina sair da
tomada ou ligar o modo de pouca energia.

## 1. Tempo de resposta

Percentis **não paramétricos** (método linear do numpy = tipo 7 de Hyndman e Fan, 1996), em segundos, medidos no
cliente. IC 95 % por bootstrap (10.000 reamostras).

| conjunto | n | mín | p25 | **mediana** | p75 | **p90** | **p95** [IC 95 %] | **p99** [IC 95 %] | máx | média | IQR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| referência | 150 | 6,08 | 13,38 | **14,17** | 14,90 | **15,82** | **16,69** [15,88; 18,84] | **19,93** [17,02; 24,93] | 24,93 | 13,79 | 1,52 |
| produção | 150 | 5,21 | 12,71 | **14,12** | 14,87 | **16,04** | **17,55** [16,10; 18,66] | **20,13** [17,89; 26,15] | 26,15 | 13,62 | 2,16 |
| total | 300 | 5,21 | 13,02 | **14,16** | 14,88 | **15,92** | **17,20** [16,17; 18,23] | **20,48** [18,67; 24,94] | 26,15 | 13,71 | 1,87 |

![boxplot](resultados/latencia_boxplot.svg)

![violino](resultados/latencia_violino.svg)

**Como ler.**

- **Metade dos pedidos leva até 14,2 s; 95 % até 17,2 s; 99 % até 20,5 s.** A distribuição é concentrada (IQR de 1,9 s
  em torno de 14 s) e assimétrica: a cauda longa à esquerda são os pedidos do começo da corrida (abaixo) e a à direita,
  alguns pedidos de 20 a 26 s. O violino mostra a massa em torno de 14 s e as duas caudas; o boxplot marca como pontos
  isolados os pedidos além de 1,5 IQR, que são justamente os do começo (5 a 11 s) e os mais lentos.
- **Média (13,7 s) < mediana (14,2 s)** por causa da cauda à esquerda: média e desvio-padrão descreveriam mal esta
  distribuição, e é por isso que SLA e monitoramento usam percentis.
- **Referência x produção: a mesma latência.** Medianas de 14,17 e 14,12 s; p95 de 16,7 e 17,5 s com ICs que se
  sobrepõem quase inteiros. A produção é um pouco mais dispersa (IQR 2,2 contra 1,5 s): fotos sem display ou ilegíveis
  fazem o modelo responder às vezes mais curto, às vezes mais longo. Como os pedidos foram intercalados em ordem
  aleatória, a hora da medida afeta os dois conjuntos igualmente **em expectativa**; nesta corrida, o período de
  aquecimento (52 primeiros pedidos) teve 30 de referência e 22 de produção, e depois dele as medianas ficam em 14,40 e
  14,37 s.
- **p99 é instável com esta amostra**: em 150 pedidos ele se apoia em ~1,5 observação (IC de 17 a 25 s na referência);
  no total (300), em ~3. O p95 (~15 observações acima em 300) tem IC de 16,2 a 18,2 s no total, cerca de ±1 s; por
  conjunto o IC é mais largo e assimétrico (referência: 15,9 a 18,8 s, isto é −0,8/+2,1 s em torno de 16,7). Para afirmar algo sobre o p99 seriam precisos
  milhares de pedidos.
- **Cliente x servidor: ~4 ms por pedido** (mediana das diferenças pareadas, 4,4 ms; a diferença entre as duas medianas
  é 3,3 ms; tabela completa em `resultados/latencia.md`). O tempo é quase todo
  do modelo: a mediana de `latencia_modelo_s` (só as 3 chamadas ao Ollama) é 14,13 s, e o resto (HTTP, upload de ~25 KB,
  validação, variáveis da foto, log) fica em ~33 ms. Medir no cliente ou no servidor dá a mesma conclusão aqui porque
  cliente e servidor estão na mesma máquina; numa rede de verdade o cliente veria também a latência da rede.

### A máquina fica mais lenta sob carga contínua

![tempo por ordem do pedido](resultados/latencia_ordem.svg)

| pedidos | minuto | mediana (s) | 1ª chamada ao modelo (s) | 2ª e 3ª (s) |
|---|---|---|---|---|
| 1-10 | 0 | 6,3 | 4,1 | 1,1 |
| 21-30 | 2,4 | 10,1 | 6,7 | 1,7 |
| 51-60 | 7,7 | 13,6 | 9,0 | 2,3 |
| 121-130 | 23,8 | 15,8 | 10,7 | 2,5 |
| 291-300 | 66,1 | 14,6 | 10,0 | 2,2 |

O tempo por pedido **subiu de 6,3 s para ~14 s nos primeiros 8 minutos e ficou nesse patamar** até o fim (tabela de
todos os 30 blocos em `resultados/latencia.md`). Nos primeiros 52 pedidos (até o minuto 8) a mediana foi 10,0 s e o p95
13,2 s; nos 248 seguintes, mediana de 14,4 s, p95 de 17,6 s e p99 de 20,5 s. A energia ficou o tempo todo na tomada,
sem modo de pouca energia e sem aviso térmico no `pmset`. A forma (subida rápida, depois patamar) e o fato de ser um
MacBook Air **sem ventoinha** sob GPU contínua apontam para **redução de frequência por temperatura**. **Não está
confirmado**: o `pmset` não dá a temperatura nem a frequência da GPU sem `sudo`, e ele não registrou aviso. Na mediana
de cada bloco, a primeira chamada de cada pedido (que processa a imagem) foi de 4,1 para ~10 s e a 2ª e a 3ª (que
reaproveitam o processamento da imagem) de 1,1 para ~2,3 s. Em termos relativos o crescimento é parecido (×2,3 na 1ª,
×2,2 nas demais, comparando o 1º bloco com os pedidos depois do minuto 8): é o que se espera de uma **redução global de
frequência**, e não de uma etapa específica que piorou. A segunda rodada descartada (sem registro de energia por pedido)
chegou ao mesmo patamar, ~13 s a partir do minuto 4, o que reforça que o efeito é da máquina sob carga e não desta
corrida.

Consequência para a leitura dos percentis: **o p95 e o p99 acima descrevem este servidor em carga contínua**, já aquecido.
É o caso relevante para a operação (lotes de milhares de fotos), mas não é o tempo de uma foto isolada com a máquina
fria (~6 s). A intercalação torna referência e produção equivalentes em expectativa quanto a esse efeito (ver acima:
30 contra 22 pedidos no aquecimento, medianas iguais depois dele).

### SLA

O exemplo da aula é **"p95 < 400 ms"**. Aqui o p95 é **17,2 s: 43 vezes acima**, e nenhum dos 300 pedidos ficou abaixo
de 400 ms (o mais rápido levou 5,2 s). O motivo está na arquitetura, não em código lento:

- cada foto faz **3 chamadas** em sequência a um modelo de visão e linguagem de 4,4 bilhões de parâmetros (a votação da
  confiança precisa das 3);
- em cada chamada o modelo processa a imagem e gera a resposta **um token por vez**; a 1ª chamada sozinha tem mediana
  de 9,5 s (medianas de bloco de 4,1 s no início a ~10 s depois do aquecimento), e as outras duas ~1 a 2,5 s cada;
- há **um** servidor de modelo numa GPU de notebook, atendendo um pedido por vez.

400 ms é um alvo para APIs que leem um banco ou rodam um modelo pequeno. Para chegar nessa ordem de grandeza seria
preciso mudar de categoria: OCR especializado ou um modelo pequeno treinado só para ler o display (dezenas de ms por
foto), recortar o display antes de mandar ao modelo e uma GPU de servidor com refrigeração ativa. Dentro da arquitetura
atual, as alavancas e o ganho esperado, medidos ou estimados com estes dados:

| alavanca | efeito esperado |
|---|---|
| `N_RESPOSTAS=1` (sem votação) | ~2/3 do tempo: a 1ª chamada é 67 % da mediana de `latencia_modelo_s` (9,5 de 14,1 s), p95 ~11,5-12 s; perde a confiança por campo, que decide a revisão |
| GPU de servidor, com ventoinha | elimina o patamar de aquecimento: ~6 s por foto, o tempo dos primeiros pedidos |
| fila e vários workers/GPUs | não reduz o tempo de cada foto, mas aumenta o número de fotos por hora |
| modelo menor ou OCR específico | o único caminho para a casa das centenas de ms |

Como a triagem não é interativa (o leiturista não espera a resposta na tela; as fotos chegam em lote e vão para a
revisão depois), o SLA que faz sentido aqui é de **vazão e de cauda**, não de 400 ms. Proposta para este serviço nesta
máquina: **p95 < 20 s por foto em carga contínua**. Ela é cumprida (17,2 s, IC 95 % até 18,2 s; 1,3 % dos pedidos acima
de 20 s) com margem para a variação entre corridas. O alerta de saúde do contrato da Parte 1 (p95 > 30 s por 2 min) fica
acima disso, para pegar degradação de verdade (sem GPU, fila) e não o aquecimento normal. Com 15 s, o p95 não cumpriria:
23 % dos pedidos passaram de 15 s, todos depois do aquecimento.

## 2 e 3. Referência x produção

**Por que estas variáveis.** Na análise CRISP-DM da Parte 1 ([monitoring/README.md](../README.md#por-que-estas-variáveis-crisp-dm)),
as variáveis existem para responder a duas perguntas: as fotos que chegam ainda são do tipo que o modelo lê bem (drift de
entrada)? O modelo continua decidindo do mesmo jeito (drift de saída)?

- **Entrada: `entrada.media_l`**, a luminância média da foto (0 a 255). Resume as condições de luz, que foram uma das
  causas de erro na avaliação do modelo: foto escura (noite, sombra) e foto estourada (sol na tampa). Pela regra do
  enunciado, intensidade de pixel conta como **contínua → KS**.
- **Saída: `saida.confianca_geral`**, a fração das 3 respostas que concordam. Ela decide se a foto vai para uma pessoa
  (o custo da operação) e é o sinal que existe em produção sem gabarito. Só assume 1/3, 2/3 e 1, então é **discreta → PSI**.

A regra está em `estatisticas.tipo_variavel` e o dashboard a aplica a qualquer variável. Inteiros com amplitude acima de
100 (bytes da foto) são contínuos; reais com até 10 valores distintos (as confianças) são discretos.

### Entrada: KS em `entrada.media_l`

| n ref | n prod | **D** | onde | F_ref | F_prod | p-valor | valor crítico (α = 0,05) |
|---|---|---|---|---|---|---|---|
| 150 | 150 | **0,073** | L = 130,0 | 0,573 | 0,500 | 0,82 | 0,157 |

![ECDF e histograma da luminância](resultados/drift_entrada.svg)

D = máx |F_ref(x) − F_prod(x)| é a maior distância vertical entre as duas distribuições acumuladas: em L = 130, 57 % das
fotos da referência e 50 % das da produção são mais escuras que isso. **D = 0,073 está bem abaixo do valor crítico 0,157**
(o D que, com 150 contra 150, teria 5 % de chance de aparecer sem diferença nenhuma), e o p-valor é 0,82. A decisão
"rejeita H0" usa o p-valor do `scipy.stats.ks_2samp` (exato nestes tamanhos); o valor crítico mostrado é a fórmula
assintótica c(α)·√((n+m)/(nm)), que serve de referência visual e pode diferir do exato bem perto da fronteira. Também fica
abaixo do limiar didático da aula 003 (D ≥ 0,10). **Não detectamos diferença de luminância entre a referência curada
e a produção.** Isso não prova que ela não existe: com 150 contra 150, o KS a 5 % só descarta diferenças de D ≳ 0,16, e
o desenho mistura dois fatores (período, maio x julho, e curadoria, display legível x sorteio), que este teste não
separa. As fotos vêm do mesmo aplicativo, com a mesma resolução e condições de luz parecidas. As duas ECDFs quase se sobrepõem; a referência tem
um pouco mais de fotos muito escuras (10 com L < 80, contra 3).

Isso não quer dizer que a entrada não mudou. No anexo, outras variáveis da foto **rejeitam H0**: croma (D = 0,23,
p = 0,0009), contraste (0,21; 0,002), nitidez (0,21; 0,003), frações de pixels escuros e estourados, bytes. É o que se
espera de uma produção que inclui fotos sem display e de medidores eletromecânicos: muda o **conteúdo** da cena, não o
brilho médio. A luminância, que era a variável pedida, sozinha não pega essa mudança; o monitoramento da Parte 1 olha as
13 variáveis da foto por isso.

### Saída: PSI em `saida.confianca_geral`

| confiança | n ref | n prod | p (ref) | q (prod) | (q − p) ln(q/p) |
|---|---|---|---|---|---|
| 1/3 | 60 | 81 | 0,400 | 0,540 | 0,0420 |
| 2/3 | 54 | 39 | 0,360 | 0,260 | 0,0325 |
| 1 | 36 | 30 | 0,240 | 0,200 | 0,0073 |
| **PSI** | | | | | **0,0818** |

![massas e contribuição por faixa](resultados/drift_saida.svg)

**Relação com a divergência de Kullback-Leibler simetrizada.** Com p = referência e q = produção:

```
PSI = Σ (q_b − p_b) ln(q_b/p_b)
    = Σ q_b ln(q_b/p_b) − Σ p_b ln(q_b/p_b)
    = Σ q_b ln(q_b/p_b) + Σ p_b ln(p_b/q_b)
    = KL(q‖p) + KL(p‖q)
```

Esta é a divergência J de Jeffreys (1946): a KL de Kullback e Leibler (1951) somada nos dois sentidos, o que a torna
simétrica (comparar produção com referência ou o contrário dá o mesmo número). Nos dados: **KL(ref‖prod) = 0,0409 e
KL(prod‖ref) = 0,0410; soma = 0,0818 = PSI**. O teste `test_psi_igual_kl_simetrizada` confere a igualdade também com
faixa vazia.

**Leitura.** PSI = 0,082 < 0,10: **estável** pelos cortes usuais (Siddiqi, 2006). Mas não é zero: a produção tem mais
respostas com só 1 de 3 votos (54 % contra 40 %), e 51 % do PSI vem dessa faixa. Para saber se 0,082 é mudança
ou acaso, comparamos com o **PSI esperado sem drift nenhum**, só pela amostragem, que é (k − 1)(1/n + 1/m) = 0,027,
com limite de 95 % em 0,080 (aproximação qui-quadrado; Yurdakul, 2018). **O observado (0,0818) fica ligeiramente acima
desse limite**: n_ef·PSI = 75 × 0,0818 = 6,1 contra χ²(2) dá p ≈ 0,046, e o qui-quadrado de homogeneidade na tabela
3×2 dá p = 0,048. Conclusão: estável pelo corte de 0,10, mas **marginalmente acima do ruído (p ≈ 0,05)**: uma mudança
pequena, concentrada na faixa 1/3, coerente com a produção ter fotos sem display e o modelo hesitar mais nelas. Como
olhamos ~12 variáveis de saída, um p de 0,05 numa delas não é conclusivo por si só (com Bonferroni não seria
significativo); vale como hipótese a acompanhar num lote maior.

**Suavização.** Com ε = 10⁻⁶ (o da aula 008) o PSI é 0,0818; com o estimador de **Jeffreys** (+0,5 em cada contagem
antes de dividir; Krichevsky e Trofimov, 1981, o usam para probabilidades de categorias) é **0,0803**. Aqui nenhuma
faixa está vazia e os dois quase coincidem. A diferença aparece quando uma faixa tem 0 de um lado: o termo dela vira
≈ q·ln(q/ε) e cresce sem limite à medida que ε diminui, enquanto o de Jeffreys fica limitado pelo tamanho da amostra.
Por isso a coluna `leitura` do anexo e o cartão do painel usam o PSI com Jeffreys. No anexo, `saida.funcao` (código da
função, lido como texto) tem 20 de 29 faixas vazias de um lado e o PSI vai de **1,92 (ε) para 0,65 (Jeffreys)**; no
caminho público, a referência não tem nenhuma confiança 1/3 e só essa faixa dá 0,66 do PSI com ε. As duas versões
acusam mudança forte em `funcao`, mas o tamanho do número com ε é efeito do ε, não da mudança.

**Observação que vale registrar.** Mesmo na referência "ideal" (display legível segundo pessoas), só 24 % das fotos
tiveram as 3 respostas concordando, e **76 % iriam para revisão** (83 % na produção). Nas fotos de campo de 360×480 o
modelo hesita muito; a avaliação do README principal já mostrava o acerto bem menor nessa resolução.

### Anexo: demais variáveis

Todas as variáveis do log, com o teste que a regra indica, estão em [`resultados/drift.md`](resultados/drift.md#anexo-todas-as-variáveis-do-log-com-o-teste-que-a-regra-indica)
e [`resultados/drift_anexo.csv`](resultados/drift_anexo.csv). Destaques: 7 das 12 variáveis contínuas da foto rejeitam
H0 a 5 % (croma, contraste, nitidez e fração de pixels estourados seguem significativas mesmo com Bonferroni nos
12 testes KS, α = 0,0042); na saída, `n_campos_nulos`
(12 fotos de produção com os 3 campos nulos, contra nenhuma na referência), `funcao`, `leitura_n_digitos` e
`confianca_leitura` mudam forte, e `precisa_revisao` é estável (PSI 0,03). **Diferença em relação à Parte 1:** lá
([`drift.py`](../../drift.py)) as discretas usam **qui-quadrado/Fisher**, que dá um p-valor e entra na correção de
Bonferroni; aqui, seguindo o enunciado, as discretas usam o **PSI**, que mede o tamanho da mudança com cortes
convencionais, mas não é um teste de hipótese. Por isso acrescentamos o PSI esperado sem drift e o limite de ruído.

## Limitações

- **n = 150 por conjunto**: suficiente para o p95 e para o KS detectar D acima de ~0,16, mas não para o p99 (IC de 17 a
  25 s na referência) nem para decidir se um PSI de 0,08, marginalmente acima do ruído (p ≈ 0,05), é mudança real.
- **Alarme de latência relativo ao 1º bloco**: o `coletar.py` compara cada bloco de 10 com o primeiro, que foi medido com
  a máquina fria (6,3 s). Por isso 25 dos 30 blocos acusaram alarme: ele mede o aquecimento, não uma degradação.
  Os dados gravados ficaram como estão; numa próxima coleta, a linha de base deveria ser um bloco já aquecido.
- **Energia lida a cada 10 pedidos**: o estado do `pmset` é lido no fim de cada bloco e vale para o bloco inteiro; uma
  troca rápida de energia dentro de um bloco e de volta não seria vista.
- **Uma máquina, um dia, uma corrida**: os tempos valem para um MacBook Air M5 em carga contínua, cliente e servidor no
  mesmo computador. Outra GPU, outra temperatura ambiente ou uma rede no meio mudam os números. O aquecimento é
  hipótese provável, não medida (sem acesso à temperatura).
- **GPU x CPU**: sem GPU, uma única chamada ao modelo leva 194 a 286 s nesta máquina (Parte 1), ou seja, ~10-14 min por
  foto com 3 chamadas. Nenhum SLA de segundos vale fora da GPU.
- **A referência é "ideal" pelo rótulo humano, não pelo modelo**: ela tem 76 % de revisão. É a referência certa para
  drift de dados (o que entra), mas não deve ser lida como "o modelo vai bem nela".
- **Produção = um lote** (julho), sorteado uniformemente; outro lote pode ter outra mistura de cenas. Só 10 das 150 fotos
  de produção têm rótulo humano, então não medimos o acerto, só a distribuição.
- Fotos de campo **não estão no repositório** (privacidade): os números são reproduzíveis a partir dos CSVs versionados,
  e o processo inteiro pelo caminho público (modo simulado, fotos de `exemplos/`), mas a coleta real só com as fotos.

## Como reproduzir

Sem fotos e sem GPU: `uv sync`, `just latencia`, `just drift`, `just dashboard` (caminho A do [manual](README.md)).
Processo inteiro sem fotos reais: `just serve-simulado` e `just estatisticas-publico` (caminho B). Coleta real: caminho C.

## Uso de IA

Feito com Claude Code (Claude Opus 5.5) a partir do desenho da equipe: conjuntos, variáveis, intercalação e SLA. O que a
execução corrigiu no caminho: a primeira coleta rodou com a máquina na bateria e em modo de pouca energia, e a segunda
mudou de estado no meio. As duas foram descartadas, e o script passou a gravar a energia por pedido e a abortar quando
ela muda. O aquecimento sob carga contínua só apareceu com a latência registrada por ordem do pedido; daí a intercalação
dos conjuntos. Na Parte 1 o PSI com ε saía inflado em variáveis com faixa vazia; daí a versão com Jeffreys ao lado. Todos
os números deste relatório saem dos CSVs de `coletas/` pelos scripts desta pasta.
