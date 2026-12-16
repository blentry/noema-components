<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>Procesos de ingeniería explícitos &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.es.md">Núcleo</a> &nbsp; / &nbsp; <strong>Componentes</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.es.md">Visor para la terminal</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a><br>
  <strong>Español</strong> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.pt-BR.md">Português</a> · <a href="README.ru.md">Русский</a>
</p>

---

**Procesos de ingeniería reutilizables con código, materiales y métodos de verificación.**

Esta biblioteca opcional contiene 81 entradas con 154 casos declarados. Incluye 69 componentes de dominio con 138 casos, ocho estudios sin casos propios y cuatro métodos ordinarios con 16 casos. Cada definición `noema.component/1` declara entradas, salidas, pasos, casos y afirmaciones. El autor o una IA externa selecciona el componente raíz y los métodos llamados.

Incluye transporte, almacenamiento y agua, edificios, control de movimiento, medición, fabricación, campos numéricos y herramientas digitales. Los solucionadores son componentes ordinarios y los estudios compuestos declaran sus llamadas y verificaciones.

Selecciona `id` y `revision` en los resultados de `discover`. Pasa ambos campos como `arguments.component` a `operate` con `operation="qualify"`. Usa `inspect` con el identificador `run` de cada caso para revisar los eventos, las verificaciones y el entorno de ejecución.

## Uso local

Instala primero el núcleo y ejecuta esto desde el directorio que contiene `noema/`.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

Las cinco entradas son `open_project`, `discover`, `advance`, `inspect` y `operate`. En `advance`, `action` es `start`, `resume` o `revise`, y `mode` es `preview` o `run`. La vista previa no ejecuta cálculos científicos.

El estado del proceso y el juicio de cada afirmación se registran por separado. Los veredictos son `pass`, `fail`, `conditional`, `unknown` y `conflict`. Una respuesta de selección registra una elección. Los hechos, supuestos y evidencias conservan sus fuentes y condiciones.

`operate` ofrece `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead` y `recheck`. Las entregas conservan licencias y atribuciones de sus dependencias.

`operate` ofrece `inspect_lead` para leer una fuente elegida, `select_lead` para tomarla explícitamente como `reference`, `method` o `evidence`, y `recheck` para reevaluar evidencias registradas sin ejecutar cálculos científicos. Se conservan fuentes y condiciones. Las afirmaciones del proyecto receptor requieren su propia evaluación aplicable.

## Documentación

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
