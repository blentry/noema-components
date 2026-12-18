<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>Processos explícitos de engenharia &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.pt-BR.md">Núcleo</a> &nbsp; / &nbsp; <strong>Componentes</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.pt-BR.md">Visualizador para o terminal</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a><br>
  <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <strong>Português</strong> · <a href="README.ru.md">Русский</a>
</p>

---

**Processos de engenharia reutilizáveis com código, materiais e métodos de verificação.**

Esta biblioteca opcional contém 81 entradas com 154 casos declarados. São 69 componentes de domínio com 138 casos, oito estudos sem casos próprios e quatro métodos comuns com 16 casos. Cada definição `noema.component/1` declara entradas, saídas, etapas, casos e afirmações. O autor ou uma IA externa escolhe a raiz e os métodos chamados.

Abrange transporte, armazenamento e água, edifícios, controle de movimento, medição, fabricação, campos numéricos e ferramentas digitais. Solvers são componentes comuns. Estudos compostos declaram suas chamadas e verificações explicitamente.

Selecione `id` e `revision` nos resultados de `discover`. Passe esses campos em `arguments.component` para `operate` com `operation="qualify"`. Use `inspect` com o identificador `run` de cada caso para conferir os eventos, as verificações e o ambiente de execução.

## Uso local

Instale primeiro o núcleo e execute os comandos no diretório que contém `noema/`.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

As cinco entradas são `open_project`, `discover`, `advance`, `inspect` e `operate`. Em `advance`, `action` é `start`, `resume` ou `revise`, e `mode` é `preview` ou `run`.

`discover` usa `offset` e `limit` para retornar listas compactas `components` e `leads` em ordem determinística, com paginação em `pages`. O campo opcional `metadata.aliases` admite termos de busca multilíngues. Após a escolha explícita, `inspect(component=ref, libraries=[...])` retorna a definição completa, o IR tipado e os materiais. Inspeções de componente, execução e operação são mutuamente exclusivas. Cada página admite até 100 itens. `match` explica a consulta normalizada, os descritores que contribuem, a classificação e os filtros exatos de conceito ou relação.

`advance` retorna por padrão uma visão compacta com ponteiros para o registro completo. Escalares pequenos podem incluir seu valor exato, sem truncamento silencioso. `detail=true` retorna o resultado canônico completo sem alterar o resumo de idempotência. A prévia compartilha a semântica de vínculos e controle da execução, sem cálculo científico nem mudanças em respostas, caches ou estados de materiais. Separa entradas ou escolhas ausentes, resultados de cálculo adiados e erros. Apenas o ramo escolhido consome as entradas necessárias. Valores explícitos inválidos são erros, e `None` é um valor fornecido sujeito ao esquema.

Métodos tipados usam `{"inputs":{slot:offered},"outputs":{slot:offered}}`. Após completar nomes idênticos, os dois mapeamentos devem ser bijeções totais. Não se inferem conversões de unidades ou protocolos. `extract` escolhe um quadro realmente concluído com `invocation="root"` por padrão ou um caminho aninhado registrado, fixando recursivamente escolhas dinâmicas e fontes. Abrir uma entrada remove juntos seu valor padrão e sua fonte. `open_methods` usa caminhos locais exatos, incluindo chamadas aninhadas, e rejeita posições numéricas.

A avaliação cobre o ciclo de vida e uma auditoria de custos frente a código comum com as mesmas fontes. Não inclui estudo de modelos pagos nem demonstra ganhos de eficiência humana ou de IA.

O estado do processo e o julgamento de cada afirmação são registrados separadamente. Os veredictos são `pass`, `fail`, `conditional`, `unknown` e `conflict`. Uma resposta de seleção registra uma escolha. Fatos, hipóteses e evidências mantêm suas fontes e condições.

`operate` oferece `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead`, `impact`, `withdraw`, `restore`, `withdrawals`, `delivery_records` e `recheck`. As entregas preservam licenças e atribuições das dependências.

`operate` oferece `inspect_lead` para ler uma fonte escolhida, `select_lead` para selecioná-la explicitamente como `reference`, `method` ou `evidence`, e `recheck` para reavaliar evidências registradas sem execução científica. `impact` localiza referências exatas sem julgá-las. `withdraw` e `restore` acrescentam a retirada e sua restauração ao histórico do workspace, sem alterar os achados originais.

## Documentação

[Reutilização entre projetos](../../examples/accumulation/README.md): arquivos, pacotes de métodos e chamadas diretas em Python para um rotor, um aquecedor e dois tanques. Os exemplos ficam fora do catálogo publicado.

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
