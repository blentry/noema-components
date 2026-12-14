<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 componentes &nbsp; / &nbsp; 136 casos fixos &nbsp; / &nbsp; formato da biblioteca 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.pt-BR.md">Núcleo</a> &nbsp; / &nbsp; <strong>Componentes</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.pt-BR.md">Visualizador para o terminal</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <a href="../../docs/i18n/README.fr.md">Français</a> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <strong>Português</strong> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**Métodos de engenharia reutilizáveis, implementações executáveis e verificações independentes.**

Esta é a biblioteca local oficial do Noema. Cada revisão descreve suas entradas, saídas, premissas e método de verificação. Para pesquisar a coleção, clone o repositório e configure o servidor para apontar para o diretório raiz desse repositório.

## Início rápido

Configure primeiro o núcleo. Execute estes comandos no diretório que contém `noema/`. Se o servidor já usa esta biblioteca, pule a etapa de registro. [Núcleo](https://github.com/blentry/noema/blob/main/docs/i18n/README.pt-BR.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

Abra uma nova sessão do Codex em um projeto de engenharia e faça a pergunta a seguir.

> Use o Noema para comparar a energia fornecida pela bateria no mesmo ciclo de condução com e sem uma carga auxiliar de 500 W. Quais parâmetros do veículo ainda faltam?

`explore` distingue os dados que faltam das entradas que outros componentes podem fornecer. `discover` mostra os esquemas e `usage.examples`. Obtenha um exemplo usando o IRI completo do `blob` correspondente. O Noema mantém os dados de exemplo separados dos dados reais do projeto. [Ciclo de condução](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> A busca lê `library.json` e `components/`. A execução requer o ambiente declarado pela implementação selecionada. Para reproduzir todo o processo offline, também é preciso preparar um kit com antecedência. [Configuração offline](../../docs/qualification/offline.md)

## O armazenamento de energia reduz a conta de luz?

Nesta simulação, um atraso de um passo desloca a recarga da bateria para um intervalo mais caro. As duas alternativas usam o mesmo alimentador, a mesma carga e os mesmos preços de liquidação. A comparação usa a potência no medidor após a aplicação dos limites operacionais e a contabilização das perdas.

| Caso | Com armazenamento | Sem armazenamento | Economia |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

Neste caso, a conta com armazenamento fica cerca de 64 acima da conta sem armazenamento. O cálculo inclui apenas as cobranças pelo consumo de energia. Ficam de fora o custo de capital, a degradação e as cobranças por demanda.

[Com armazenamento](../../authoring/earth/storage-inverter-grid/) · [Sem armazenamento](../../authoring/earth/storage-disabled-baseline/) · [Comparação com e sem armazenamento](../../authoring/earth/storage-economic-comparison/) · [Verificação do orçamento](../../authoring/earth/storage-cost-ceiling/)

## Métodos de diferentes áreas

| Exemplo | O que precisa ser verificado novamente |
| --- | --- |
| [Transporte rodoviário e ferroviário](../../authoring/transport/longitudinal-balance/) | Com massa constante, o mesmo balanço de forças permite fazer o cálculo nos dois sentidos. A descarga contínua de material muda o modelo. |
| [Instrumentos](../../authoring/integration/scientific-instrument/) | Verifique a identidade do sensor, a janela de observação e a faixa de calibração antes de reutilizar um modelo ajustado. |
| [Bombas de calor](../../authoring/building/boptest-building-energy-closed-loop/) | Compare a potência e o conforto térmico nas mesmas condições meteorológicas e de funcionamento do relógio. |
| [Alocação de água](../../authoring/earth/water-exchange-certificate/) | Um único contraexemplo basta para refutar a afirmação de que uma solução é ótima em todo um intervalo de preços. O preço real pode continuar desconhecido. |
| [Controle de movimento](../../authoring/motion/motion-verify/USAGE.md) | Execute novamente o mesmo controlador, sem modificações, em cada planta especificada e verifique de forma independente a resposta do lado da carga. |
| [Programação de lotes](../../authoring/earth/factory-batch-model/) | Reutilize o solucionador linear e o método de prova da alocação de água. Arredonde um limite inferior para cima somente se os custos forem inteiros. |

## Verificação das evidências

Na raiz do repositório, liste os grupos de qualificação e os identificadores dos casos sem iniciar um solucionador.

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [Índice de casos](../../docs/qualification/basis.md) · [Configuração offline](../../docs/qualification/offline.md)

`spec.json` declara o método, `cases.json` fixa os exemplos, `check.py` verifica uma execução e `oracle.py` compara o resultado com uma referência. Consulte os estudos abaixo para examinar as chamadas realizadas, o trabalho reutilizado e as evidências.

[Comparação com e sem armazenamento](../../tools/campaign/natural_studies.py) · [Alocação de água](../../tools/campaign/water_study.py) · [Programação de lotes](../../tools/campaign/factory_study.py) · [Bombas de calor](../../tools/compare_policies.py) · [Controle de movimento](../../tools/motion_study.py) · [Produtos](../../tools/accept_products.py)

Separe os métodos quando for preciso usá-los, substituí-los ou verificá-los de forma independente. `publish` registra uma revisão no projeto. `admit` registra uma decisão de admissão em separado após comparar a revisão com o conhecimento existente. [Guia de autoria](../../tools/campaign/README.md)

[Arquitetura](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [Referência do MCP](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [Guia de autoria](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [Evidências](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
