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

`discover` の結果から `id` と `revision` を選び、`arguments.component` に指定して `operate` を `operation="qualify"` で呼び出します。各ケースの `run` ID を `inspect` に渡し、イベント、検証結果、実行環境を確認してください。 1ページは最大100件です。`match` は正規化した検索語、寄与した記述フィールド、順位、概念や関係の完全一致フィルターを示します。

## ローカルで使う

先にコアをインストールし、`noema/` があるディレクトリから実行します。

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

入口は `open_project`、`discover`、`advance`、`inspect`、`operate` の5つです。`advance` の `action` は `start`、`resume`、`revise`、`mode` は `preview` または `run` です。

`discover` は `offset` と `limit` で決定的な順序の簡潔な `components`、`leads` 配列を返し、ページ情報を `pages` に格納します。任意の `metadata.aliases` に多言語の検索語を指定できます。明示的に選択した定義は `inspect(component=ref, libraries=[...])` で全文、型付き IR、素材を確認できます。コンポーネント、実行、操作の検査は排他的です。

`advance` は既定で簡潔な表示と完全な記録へのポインターを返します。小さなスカラー値はそのまま含められ、値を黙って切り詰めません。`detail=true` は完全な正規結果を返し、表示指定は冪等性のダイジェストに含みません。プレビューは実行時と同じ束縛・制御の意味論を使い、科学計算や回答、キャッシュ、材料状態の変更を行いません。不足する入力や選択、計算待ちの結果、エラーを区別します。選択された分岐が必要とする入力だけを消費し、明示的な不正値はエラーになります。`None` はスキーマ検証を受ける指定済みの値です。

型付きメソッドの対応は `{"inputs":{slot:offered},"outputs":{slot:offered}}` で指定し、同名補完後に完全な全単射である必要があります。単位やプロトコルの変換は推論しません。`extract` は既定の `invocation="root"` または記録された入れ子の呼び出しから実際に完了したフレームを選び、動的な選択と出所を再帰的に固定します。入力を開くと既定値とその出所を同時に除きます。 `open_methods` は入れ子の呼び出しを含む正確なローカルパスを使い、数値位置は受け付けません。

評価範囲はライフサイクル検証と同一ソースを使う通常コードのコスト監査です。有料モデルの研究は含まず、人や AI の効率向上を実証するものではありません。

プロセスの状態と主張の判定は別々に記録します。判定は `pass`、`fail`、`conditional`、`unknown`、`conflict` です。選択への回答は手法の選択を記録し、事実・仮定・証拠にはそれぞれ出所と条件を残します。

`operate` は `define`、`qualify`、`publish`、`extract`、`deliver`、`export_bundle`、`import_bundle`、`material`、`configure_runtime`、`inspect_lead`、`select_lead`、`impact`、`withdraw`、`restore`、`withdrawals`、`delivery_records`、`recheck` を提供します。配布物には依存関係のライセンスと出所の表記を保持します。

`operate` の `inspect_lead` は選んだ出所を読み取り、`select_lead` は用途を `reference`、`method`、`evidence` から明示して取り込みます。`impact` は完全一致箇所を示し、判定は行いません。`withdraw` と `restore` は撤回履歴を workspace に追記し、元の判定は変更しません。

## 関連文書

[プロジェクト間の再利用例](../../examples/accumulation/README.md)：回転子、加熱装置、二つの水槽で、既存ファイル、手法パッケージ、Python の直接実行を比較します。例は公開カタログとは別です。

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
