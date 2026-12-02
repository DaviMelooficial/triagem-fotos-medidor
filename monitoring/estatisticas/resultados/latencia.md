# Tempo de resposta do POST /extrair

Gerado por `relatorio_latencia.py`. Valores em **milissegundos**, só pedidos com HTTP 200. Percentil pelo método linear do numpy (tipo 7 de Hyndman e Fan). IC 95 % por bootstrap (10.000 reamostras).

- referência: 150 pedidos, 0 fora do HTTP 200 
- produção: 150 pedidos, 0 fora do HTTP 200 

| conjunto | medida | n | mín | p25 | p50 | p75 | p90 | p95 [IC 95 %] | p99 [IC 95 %] | máx | média | desvio | IQR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| referência | cliente | 150 | 6.084 | 13.380 | 14.167 | 14.901 | 15.820 | **16.690** [15.883; 18.836] | 19.933 [17.018; 24.928] | 24.928 | 13.793 | 2.554 | 1.520 |
| produção | cliente | 150 | 5.205 | 12.712 | 14.120 | 14.871 | 16.038 | **17.545** [16.096; 18.659] | 20.133 [17.885; 26.145] | 26.145 | 13.621 | 2.873 | 2.159 |
| total | cliente | 300 | 5.205 | 13.015 | 14.161 | 14.881 | 15.920 | **17.198** [16.168; 18.229] | 20.475 [18.669; 24.940] | 26.145 | 13.707 | 2.715 | 1.866 |
| referência | servidor | 150 | 6.082 | 13.376 | 14.164 | 14.872 | 15.744 | **16.687** [15.850; 18.824] | 19.929 [17.008; 24.908] | 24.908 | 13.787 | 2.552 | 1.496 |
| produção | servidor | 150 | 5.200 | 12.709 | 14.118 | 14.865 | 16.029 | **17.529** [16.085; 18.654] | 20.126 [17.866; 26.139] | 26.139 | 13.615 | 2.872 | 2.156 |
| total | servidor | 300 | 5.200 | 13.014 | 14.158 | 14.872 | 15.915 | **17.193** [16.161; 18.224] | 20.467 [18.668; 24.921] | 26.139 | 13.701 | 2.714 | 1.858 |

Com n = 300, só ~3,0 pedidos ficam acima do p99: ele depende de um ou dois pedidos e o intervalo de confiança dele é largo. O p95 se apoia em ~15,0 pedidos e é bem mais estável.

## SLA: p95 abaixo do limite

| conjunto | medida | limite (ms) | p95 (ms) | cumpre? | pedidos acima do limite |
|---|---|---|---|---|---|
| referência | cliente | 400 | 16.690 | **não** | 100,0 % |
| referência | cliente | 20.000 | 16.690 | sim | 1,3 % |
| produção | cliente | 400 | 17.545 | **não** | 100,0 % |
| produção | cliente | 20.000 | 17.545 | sim | 1,3 % |
| total | cliente | 400 | 17.198 | **não** | 100,0 % |
| total | cliente | 20.000 | 17.198 | sim | 1,3 % |
| referência | servidor | 400 | 16.687 | **não** | 100,0 % |
| referência | servidor | 20.000 | 16.687 | sim | 1,3 % |
| produção | servidor | 400 | 17.529 | **não** | 100,0 % |
| produção | servidor | 20.000 | 17.529 | sim | 1,3 % |
| total | servidor | 400 | 17.193 | **não** | 100,0 % |
| total | servidor | 20.000 | 17.193 | sim | 1,3 % |

![boxplot](latencia_boxplot.svg)

![violino](latencia_violino.svg)

## Ao longo da corrida (blocos de 10 pedidos consecutivos)

Mediana do tempo no cliente e das chamadas ao modelo (1ª chamada e as demais, em s), estado de energia e aviso térmico do `pmset` lidos no fim do bloco, e o alarme (mediana acima de 2x a do primeiro bloco).

| pedidos | minuto | mediana (ms) | 1ª chamada (s) | demais (s) | energia | térmico | alarme |
|---|---|---|---|---|---|---|---|
| 1-10 | 0,0 | 6.300 | 4,13 | 1,06 | AC/lpm 0 | sem_aviso |  |
| 11-20 | 1,0 | 7.995 | 5,10 | 1,32 | AC/lpm 0 | sem_aviso |  |
| 21-30 | 2,4 | 10.149 | 6,70 | 1,70 | AC/lpm 0 | sem_aviso |  |
| 31-40 | 4,0 | 10.175 | 6,85 | 1,72 | AC/lpm 0 | sem_aviso |  |
| 41-50 | 5,7 | 11.680 | 7,93 | 1,85 | AC/lpm 0 | sem_aviso |  |
| 51-60 | 7,7 | 13.633 | 9,01 | 2,27 | AC/lpm 0 | sem_aviso | **sim** |
| 61-70 | 10,0 | 13.398 | 9,04 | 2,26 | AC/lpm 0 | sem_aviso | **sim** |
| 71-80 | 12,2 | 14.216 | 9,40 | 2,34 | AC/lpm 0 | sem_aviso | **sim** |
| 81-90 | 14,5 | 13.783 | 9,35 | 2,22 | AC/lpm 0 | sem_aviso | **sim** |
| 91-100 | 16,8 | 13.821 | 9,53 | 2,21 | AC/lpm 0 | sem_aviso | **sim** |
| 101-110 | 19,2 | 14.057 | 9,51 | 2,17 | AC/lpm 0 | sem_aviso | **sim** |
| 111-120 | 21,5 | 13.697 | 9,39 | 2,18 | AC/lpm 0 | sem_aviso | **sim** |
| 121-130 | 23,8 | 15.837 | 10,65 | 2,51 | AC/lpm 0 | sem_aviso | **sim** |
| 131-140 | 26,8 | 14.811 | 10,00 | 2,30 | AC/lpm 0 | sem_aviso | **sim** |
| 141-150 | 29,2 | 14.478 | 9,98 | 2,31 | AC/lpm 0 | sem_aviso | **sim** |
| 151-160 | 31,8 | 15.078 | 10,55 | 2,32 | AC/lpm 0 | sem_aviso | **sim** |
| 161-170 | 34,4 | 15.345 | 10,26 | 2,47 | AC/lpm 0 | sem_aviso | **sim** |
| 171-180 | 37,1 | 13.829 | 9,31 | 2,35 | AC/lpm 0 | sem_aviso | **sim** |
| 181-190 | 39,4 | 14.060 | 9,48 | 2,17 | AC/lpm 0 | sem_aviso | **sim** |
| 191-200 | 41,7 | 14.109 | 9,76 | 2,12 | AC/lpm 0 | sem_aviso | **sim** |
| 201-210 | 44,1 | 14.092 | 9,30 | 2,26 | AC/lpm 0 | sem_aviso | **sim** |
| 211-220 | 46,4 | 14.508 | 9,95 | 2,23 | AC/lpm 0 | sem_aviso | **sim** |
| 221-230 | 48,8 | 15.101 | 10,30 | 2,22 | AC/lpm 0 | sem_aviso | **sim** |
| 231-240 | 51,3 | 14.559 | 9,59 | 2,46 | AC/lpm 0 | sem_aviso | **sim** |
| 241-250 | 53,7 | 14.107 | 9,50 | 2,32 | AC/lpm 0 | sem_aviso | **sim** |
| 251-260 | 56,0 | 14.798 | 10,23 | 2,23 | AC/lpm 0 | sem_aviso | **sim** |
| 261-270 | 58,5 | 15.090 | 10,52 | 2,27 | AC/lpm 0 | sem_aviso | **sim** |
| 271-280 | 61,1 | 15.017 | 10,11 | 2,35 | AC/lpm 0 | sem_aviso | **sim** |
| 281-290 | 63,6 | 14.952 | 9,95 | 2,30 | AC/lpm 0 | sem_aviso | **sim** |
| 291-300 | 66,1 | 14.636 | 9,98 | 2,24 | AC/lpm 0 | sem_aviso | **sim** |

![por ordem](latencia_ordem.svg)
