# Referências

Formato ABNT (NBR 6023). Os DOIs foram conferidos na Crossref (título, periódico, volume, número, páginas e ano) em 2 dez. 2026. Entre colchetes, onde cada uma é usada nesta entrega. Páginas web acessadas em 2 dez. 2026.

## Kolmogorov-Smirnov

KOLMOGOROV, A. N. Sulla determinazione empirica di una legge di distribuzione. **Giornale dell'Istituto Italiano
degli Attuari**, Roma, v. 4, p. 83-91, 1933. [origem do teste de uma amostra e da distribuição limite de D]

SMIRNOV, N. Table for estimating the goodness of fit of empirical distributions. **The Annals of Mathematical
Statistics**, v. 19, n. 2, p. 279-281, 1948. DOI: 10.1214/aoms/1177730256. [teste de duas amostras; valor crítico
c(alfa) sqrt((n+m)/(nm))]

MASSEY, F. J., Jr. The Kolmogorov-Smirnov test for goodness of fit. **Journal of the American Statistical
Association**, v. 46, n. 253, p. 68-78, 1951. DOI: 10.1080/01621459.1951.10500769. [tabelas e uso prático do KS]

WIKIPÉDIA. Teste Kolmogorov-Smirnov: teste Kolmogorov-Smirnov biamostral. Disponível em:
https://pt.wikipedia.org/wiki/Teste_Kolmogorov-Smirnov#Teste_Kolmogorov-Smirnov_biamostral. Acesso em: 2 dez. 2026.
[indicada no enunciado]

## PSI e divergência de Kullback-Leibler

KULLBACK, S.; LEIBLER, R. A. On information and sufficiency. **The Annals of Mathematical Statistics**, v. 22, n. 1,
p. 79-86, 1951. DOI: 10.1214/aoms/1177729694. [definição de KL(p||q) e da divergência J simétrica]

JEFFREYS, H. An invariant form for the prior probability in estimation problems. **Proceedings of the Royal Society
of London. Series A: Mathematical and Physical Sciences**, v. 186, n. 1007, p. 453-461, 1946.
DOI: 10.1098/rspa.1946.0056. [divergência simetrizada J = KL(p||q) + KL(q||p), que é o PSI]

WIKIPEDIA. Kullback-Leibler divergence: symmetrised divergence. Disponível em:
https://en.wikipedia.org/wiki/Kullback%E2%80%93Leibler_divergence#Symmetrised_divergence. Acesso em: 2 dez. 2026.
[indicada no enunciado]

COVER, T. M.; THOMAS, J. A. **Elements of information theory**. 2. ed. Hoboken: Wiley-Interscience, 2006.
[KL, entropia relativa e suas propriedades]

SIDDIQI, N. **Credit risk scorecards**: developing and implementing intelligent credit scoring. Hoboken: John Wiley
& Sons, 2006. [PSI e os cortes 0,10 / 0,25]

YURDAKUL, B. **Statistical properties of population stability index**. 2018. Tese (Doutorado em Estatística) -
Western Michigan University, Kalamazoo, 2018. [distribuição do PSI sob H0, aproximação qui-quadrado usada no
"PSI esperado sem drift" e no ruído de 95 %]

KRICHEVSKY, R.; TROFIMOV, V. The performance of universal encoding. **IEEE Transactions on Information Theory**,
v. 27, n. 2, p. 199-207, 1981. DOI: 10.1109/TIT.1981.1056331. [estimador +1/2 por contagem (Jeffreys), usado no PSI
com faixa vazia]

TAPLIN, R.; HUNT, C. The population accuracy index: a new measure of population stability for model monitoring.
**Risks**, v. 7, n. 2, art. 53, 2019. DOI: 10.3390/risks7020053. [limites do PSI; citado no material da aula 008]

GAMA, J.; ŽLIOBAITĖ, I.; BIFET, A.; PECHENIZKIY, M.; BOUCHACHIA, A. A survey on concept drift adaptation. **ACM
Computing Surveys**, v. 46, n. 4, art. 44, p. 1-37, 2014. DOI: 10.1145/2523813. [drift de dados; citado nas aulas 003 e 008]

## Percentis, bootstrap e gráficos

HYNDMAN, R. J.; FAN, Y. Sample quantiles in statistical packages. **The American Statistician**, v. 50, n. 4,
p. 361-365, 1996. DOI: 10.1080/00031305.1996.10473566. [definição do percentil tipo 7, o padrão do numpy]

EFRON, B. Bootstrap methods: another look at the jackknife. **The Annals of Statistics**, v. 7, n. 1, p. 1-26,
1979. DOI: 10.1214/aos/1176344552. [intervalo de confiança do p95 e do p99 por reamostragem]

EFRON, B.; TIBSHIRANI, R. J. **An introduction to the bootstrap**. New York: Chapman & Hall, 1993. [método percentil]

TUKEY, J. W. **Exploratory data analysis**. Reading: Addison-Wesley, 1977. [boxplot, hastes de 1,5 IQR]

HINTZE, J. L.; NELSON, R. D. Violin plots: a box plot-density trace synergism. **The American Statistician**, v. 52,
n. 2, p. 181-184, 1998. DOI: 10.1080/00031305.1998.10480559. [gráfico de violino]

## Latência e SLA

BEYER, B.; JONES, C.; PETOFF, J.; MURPHY, N. R. (org.). **Site reliability engineering**: how Google runs production
systems. Sebastopol: O'Reilly Media, 2016. [SLI/SLO/SLA sobre percentis, cap. 4 "Service Level Objectives"]

DEAN, J.; BARROSO, L. A. The tail at scale. **Communications of the ACM**, v. 56, n. 2, p. 74-80, 2013.
DOI: 10.1145/2408776.2408794. [por que olhar a cauda (p95, p99) e não a média]

## Metodologia

CHAPMAN, P. et al. **CRISP-DM 1.0**: step-by-step data mining guide. [S. l.]: SPSS, 2000. [escolha das variáveis
monitoradas, Parte 1]

## Software

VIRTANEN, P. et al. SciPy 1.0: fundamental algorithms for scientific computing in Python. **Nature Methods**, v. 17, n. 3,
p. 261-272, 2020. DOI: 10.1038/s41592-019-0686-2. [`scipy.stats.ks_2samp`, versão 1.18.1]

SCIPY. scipy.stats.ks_2samp. Disponível em: https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html.
Acesso em: 2 dez. 2026.

HARRIS, C. R. et al. Array programming with NumPy. **Nature**, v. 585, n. 7825, p. 357-362, 2020.
DOI: 10.1038/s41586-020-2649-2. [`numpy.quantile`, versão 2.5.3]

NUMPY. numpy.quantile. Disponível em: https://numpy.org/doc/stable/reference/generated/numpy.quantile.html.
Acesso em: 2 dez. 2026. [métodos de percentil; "linear" = tipo 7]

HUNTER, J. D. Matplotlib: a 2D graphics environment. **Computing in Science & Engineering**, v. 9, n. 3, p. 90-95,
2007. DOI: 10.1109/MCSE.2007.55. [boxplot, violino, ECDF; versão 3.11.2]

STREAMLIT. Streamlit documentation. Disponível em: https://docs.streamlit.io. Acesso em: 2 dez. 2026. [dashboard;
versão 1.68.0; `streamlit.testing.v1.AppTest` nos testes]

BENTOML. BentoML documentation. Disponível em: https://docs.bentoml.com. Acesso em: 2 dez. 2026. [o serviço;
versão 1.4.39]

OLLAMA. Ollama. Disponível em: https://ollama.com. Acesso em: 2 dez. 2026. [servidor do modelo `qwen3-vl:4b`]

## Material da disciplina

GALLINDO, L. **bentoML-processamento-imagens**: 003_ks_drift_alert_streamlit. GitHub, 2026. Disponível em:
https://github.com/lgallindo/bentoML-processamento-imagens/tree/main/003_ks_drift_alert_streamlit. Acesso em:
2 dez. 2026. [KS sobre luminância, alerta D >= 0,10, painel Streamlit]

GALLINDO, L. **bentoML-processamento-imagens**: 008_psi_drift_alert_streamlit. GitHub, 2026. Disponível em:
https://github.com/lgallindo/bentoML-processamento-imagens/tree/main/008_psi_drift_alert_streamlit. Acesso em:
2 dez. 2026. [PSI com faixas pelos quantis da referência, eps = 1e-6, cortes 0,10 / 0,25 (e 0,50 calibrado), painel]
