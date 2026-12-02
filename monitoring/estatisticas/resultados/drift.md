# Referência x produção: KS e PSI

Gerado por `relatorio_drift.py`. Só pedidos com HTTP 200. O teste de cada variável sai da regra do enunciado: contínua -> Kolmogorov-Smirnov; discreta -> PSI.

## Entrada: `entrada.media_l` (contínua -> KS)

| n ref | n prod | D | onde (x) | F_ref(x) | F_prod(x) | p-valor | valor crítico (alfa = 0,05) | rejeita H0? |
|---|---|---|---|---|---|---|---|---|
| 150 | 150 | **0,0733** | 129,97 | 0,5733 | 0,5000 | 0,816 | 0,1568 | não |

D calculado pelas ECDFs aqui e pelo `scipy.stats.ks_2samp`: 0,0733 e 0,0733. Regra didática da aula 003 (D >= 0,10): **TRANQUILO**.

![ECDF e histograma](drift_entrada.svg)

## Saída: `saida.confianca_geral` (discreta -> PSI)

Faixas = as próprias categorias. p = massa na referência, q = na produção; eps = 1e-06 (massa zero vira eps, como na aula 008).

| faixa | n ref | n prod | p (ref) | q (prod) | (q - p) ln(q/p) | idem com Jeffreys (+0,5) |
|---|---|---|---|---|---|---|
| 0,33 | 60 | 81 | 0,4000 | 0,5400 | 0,0420 | 0,0413 |
| 0,67 | 54 | 39 | 0,3600 | 0,2600 | 0,0325 | 0,0319 |
| 1 | 36 | 30 | 0,2400 | 0,2000 | 0,0073 | 0,0071 |
| **soma** | 150 | 150 | 1 | 1 | **0,0818** | **0,0803** |

| PSI (eps) | KL(ref || prod) | KL(prod || ref) | KL(ref||prod) + KL(prod||ref) | leitura (0,10 / 0,25) | PSI esperado sem drift | ruído 95 % |
|---|---|---|---|---|---|---|
| **0,0818** | 0,0409 | 0,0410 | 0,0818 | estável | 0,0267 | 0,0799 |

PSI = soma (q - p) ln(q/p) = soma q ln(q/p) + soma p ln(p/q) = KL(prod||ref) + KL(ref||prod): a divergência de Kullback-Leibler simetrizada (J de Jeffreys). A coluna da soma das duas KL confere a igualdade.

**Sensibilidade à suavização.** Com eps = 1e-06 (aula 008) o PSI é 0,0818; com Jeffreys (+0,5 em cada contagem antes de virar massa) é **0,0803** (KL simetrizada com as mesmas massas: 0,0803). Quando nenhuma faixa está vazia os dois quase coincidem; quando uma faixa tem 0 num conjunto, o termo dela vira ~ q ln(q/eps) e cresce sem limite à medida que eps diminui, enquanto o de Jeffreys fica limitado pelo tamanho da amostra. Aqui nenhuma faixa está vazia.

![massas e contribuição por faixa](drift_saida.svg)

## Anexo: todas as variáveis do log, com o teste que a regra indica

Sem correção de multiplicidade: com muitas variáveis a 5 %, algum p < 0,05 aparece por acaso. A leitura do PSI usa o de Jeffreys: com faixa vazia o PSI com eps = 1e-6 é dominado pelo eps (ver a coluna de faixas vazias).

| variável | tipo | teste | n ref | n prod | D ou PSI (eps) | PSI (Jeffreys) | faixas vazias | p (KS) | crítico (KS) | leitura |
|---|---|---|---|---|---|---|---|---|---|---|
| entrada.bytes | contínua | KS | 150 | 150 | 0,1800 |  |  | 0,0153 | 0,1568 | rejeita H0 |
| entrada.largura | discreta | PSI | 150 | 150 | 0,0000 | 0,0000 | 0 |  |  | estável |
| entrada.altura | discreta | PSI | 150 | 150 | 0,0000 | 0,0000 | 0 |  |  | estável |
| entrada.megapixels | discreta | PSI | 150 | 150 | 0,0000 | 0,0000 | 0 |  |  | estável |
| entrada.razao_aspecto | discreta | PSI | 150 | 150 | 0,0000 | 0,0000 | 0 |  |  | estável |
| entrada.bytes_por_pixel | contínua | KS | 150 | 150 | 0,1733 |  |  | 0,0219 | 0,1568 | rejeita H0 |
| entrada.tem_exif | discreta | PSI | 150 | 150 | 0,0000 | 0,0000 | 0 |  |  | estável |
| entrada.media_l | contínua | KS | 150 | 150 | 0,0733 |  |  | 0,816 | 0,1568 | não rejeita H0 |
| entrada.media_r | contínua | KS | 150 | 150 | 0,0667 |  |  | 0,894 | 0,1568 | não rejeita H0 |
| entrada.media_g | contínua | KS | 150 | 150 | 0,0667 |  |  | 0,894 | 0,1568 | não rejeita H0 |
| entrada.media_b | contínua | KS | 150 | 150 | 0,0933 |  |  | 0,532 | 0,1568 | não rejeita H0 |
| entrada.contraste_l | contínua | KS | 150 | 150 | 0,2133 |  |  | 0,00211 | 0,1568 | rejeita H0 |
| entrada.croma_medio | contínua | KS | 150 | 150 | 0,2267 |  |  | 0,000863 | 0,1568 | rejeita H0 |
| entrada.nitidez_laplaciano | contínua | KS | 150 | 150 | 0,2067 |  |  | 0,00322 | 0,1568 | rejeita H0 |
| entrada.frac_escuros | contínua | KS | 150 | 150 | 0,1867 |  |  | 0,0106 | 0,1568 | rejeita H0 |
| entrada.frac_estourados | contínua | KS | 150 | 150 | 0,2067 |  |  | 0,00322 | 0,1568 | rejeita H0 |
| entrada.entropia_l | contínua | KS | 150 | 150 | 0,1533 |  |  | 0,0587 | 0,1568 | não rejeita H0 |
| saida.precisa_revisao | discreta | PSI | 150 | 150 | 0,0335 | 0,0328 | 0 |  |  | estável |
| saida.confianca_geral | discreta | PSI | 150 | 150 | 0,0818 | 0,0803 | 0 |  |  | estável |
| saida.confianca_numero_medidor | discreta | PSI | 150 | 150 | 0,0375 | 0,0366 | 0 |  |  | estável |
| saida.confianca_funcao | discreta | PSI | 150 | 150 | 0,0244 | 0,0238 | 0 |  |  | estável |
| saida.confianca_leitura | discreta | PSI | 150 | 150 | 0,2645 | 0,2583 | 0 |  |  | mudança forte |
| saida.n_campos_nulos | discreta | PSI | 150 | 150 | 1,0823 | 0,4097 | 1 |  |  | mudança forte |
| saida.respostas_identicas | discreta | PSI | 150 | 150 | 0,0093 | 0,0092 | 0 |  |  | estável |
| saida.votos_distintos_leitura | discreta | PSI | 150 | 150 | 0,2645 | 0,2583 | 0 |  |  | mudança forte |
| saida.funcao | discreta | PSI | 149 | 138 | 1,9211 | 0,6517 | 20 |  |  | mudança forte |
| saida.leitura_n_digitos | discreta | PSI | 150 | 150 | 1,6974 | 0,5402 | 2 |  |  | mudança forte |
| saida.numero_medidor_n_caracteres | discreta | PSI | 150 | 150 | 0,8170 | 0,5038 | 3 |  |  | mudança forte |
| saida.leitura_suspeita | discreta | PSI | 150 | 150 | 0,0751 | 0,0716 | 0 |  |  | estável |
