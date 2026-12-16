<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>Явные инженерные процессы &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.ru.md">Ядро</a> &nbsp; / &nbsp; <strong>Компоненты</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.ru.md">Просмотр в терминале</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a><br>
  <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.pt-BR.md">Português</a> · <strong>Русский</strong>
</p>

---

**Повторно используемые инженерные процессы с кодом, материалами и методами проверки.**

Эта необязательная библиотека содержит 81 запись и 154 заявленных случая. В неё входят 69 предметных компонентов со 138 случаями, восемь исследований без собственных случаев и четыре обычных метода с 16 случаями. Каждое определение `noema.component/1` явно задаёт входы, выходы, шаги, случаи и утверждения. Автор или внешний ИИ выбирает корень и вызываемые методы.

Охвачены транспорт, накопление энергии и вода, здания, управление движением, измерения, производство, численные поля и цифровые инструменты. Решатели являются обычными компонентами. Составные исследования явно задают вызовы и проверки.

Выберите `id` и `revision` в результатах `discover`. Передайте эту пару в `arguments.component` при вызове `operate` с `operation="qualify"`. Для каждого случая передайте идентификатор `run` в `inspect` и проверьте события, результаты проверок и среду выполнения.

## Локальное использование

Сначала установите ядро, затем выполните команды из каталога, содержащего `noema/`.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

Пять точек входа — `open_project`, `discover`, `advance`, `inspect`, `operate`. Для `advance` поле `action` принимает `start`, `resume` или `revise`, а `mode` — `preview` или `run`. Предпросмотр не выполняет научные вычисления.

Состояние процесса и оценка утверждения записываются отдельно. Вердикты — `pass`, `fail`, `conditional`, `unknown`, `conflict`. Ответ о выборе фиксирует решение. Факты, допущения и доказательства сохраняют свои источники и условия.

`operate` предоставляет `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead`, `recheck`. Поставки сохраняют лицензии зависимостей и сведения об авторах источников.

`operate` предоставляет `inspect_lead` для чтения выбранного источника, `select_lead` для его явного выбора как `reference`, `method` или `evidence` и `recheck` для переоценки записанных доказательств без научных вычислений. Источники и условия сохраняются. Утверждения принимающего проекта требуют собственной применимой оценки.

## Документация

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
