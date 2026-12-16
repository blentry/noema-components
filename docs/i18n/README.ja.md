<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>明示的なエンジニアリングプロセス &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.ja.md">コア</a> &nbsp; / &nbsp; <strong>コンポーネント</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.ja.md">ターミナルビューア</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.zh-TW.md">繁體中文</a> · <strong>日本語</strong> · <a href="README.ko.md">한국어</a><br>
  <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.pt-BR.md">Português</a> · <a href="README.ru.md">Русский</a>
</p>

---

**コード、材料、検証手法を備えた再利用可能なエンジニアリングプロセス。**

この任意のライブラリには81件のエントリと154件の宣言済みケースがあります。内訳は分野別コンポーネント69件と138ケース、独自ケースを持たない研究定義8件、通常の手法4件と16ケースです。各 `noema.component/1` 定義は入出力、手順、ケース、主張を明示します。作成者または外部 AI がルートと呼び出す手法を選択します。

交通、蓄電と配水、建築、動作制御、計測、製造、数値場、デジタルツールチェーンを扱います。ソルバーも通常のコンポーネントで、研究を組み合わせる際は呼び出しと検証を明示します。

`discover` の結果から `id` と `revision` を選び、`arguments.component` に指定して `operate` を `operation="qualify"` で呼び出します。各ケースの `run` ID を `inspect` に渡し、イベント、検証結果、実行環境を確認してください。

## ローカルで使う

先にコアをインストールし、`noema/` があるディレクトリから実行します。

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

入口は `open_project`、`discover`、`advance`、`inspect`、`operate` の5つです。`advance` の `action` は `start`、`resume`、`revise`、`mode` は `preview` または `run` です。プレビューでは科学計算を実行しません。

プロセスの状態と主張の判定は別々に記録します。判定は `pass`、`fail`、`conditional`、`unknown`、`conflict` です。選択への回答は手法の選択を記録し、事実・仮定・証拠にはそれぞれ出所と条件を残します。

`operate` は `define`、`qualify`、`publish`、`extract`、`deliver`、`export_bundle`、`import_bundle`、`material`、`configure_runtime`、`inspect_lead`、`select_lead`、`recheck` を提供します。配布物には依存関係のライセンスと出所の表記を保持します。

`operate` の `inspect_lead` は選んだ出所を読み取り、`select_lead` は用途を `reference`、`method`、`evidence` から明示して取り込みます。`recheck` は科学計算を実行せずに記録済み証拠を再評価します。出所と条件は保持されます。受信側プロジェクトの主張には、その主張に適用できる評価が別途必要です。

## 関連文書

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
