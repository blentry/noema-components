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

As cinco entradas são `open_project`, `discover`, `advance`, `inspect` e `operate`. Em `advance`, `action` é `start`, `resume` ou `revise`, e `mode` é `preview` ou `run`. A prévia não executa cálculos científicos.

O estado do processo e o julgamento de cada afirmação são registrados separadamente. Os veredictos são `pass`, `fail`, `conditional`, `unknown` e `conflict`. Uma resposta de seleção registra uma escolha. Fatos, hipóteses e evidências mantêm suas fontes e condições.

`operate` oferece `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead` e `recheck`. As entregas preservam licenças e atribuições das dependências.

`operate` oferece `inspect_lead` para ler uma fonte escolhida, `select_lead` para selecioná-la explicitamente como `reference`, `method` ou `evidence`, e `recheck` para reavaliar evidências registradas sem execução científica. Fontes e condições são preservadas. As afirmações do projeto receptor precisam de sua própria avaliação aplicável.

## Documentação

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
