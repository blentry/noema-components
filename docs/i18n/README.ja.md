<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 コンポーネント &nbsp; / &nbsp; 136 固定ケース &nbsp; / &nbsp; ライブラリ形式 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.ja.md">コア</a> &nbsp; / &nbsp; <strong>コンポーネント</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.ja.md">ターミナルビューア</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <strong>日本語</strong> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <a href="../../docs/i18n/README.fr.md">Français</a> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**再利用できる工学手法と、実行可能な実装、独立した検証手段を提供します。**

Noema 公式のローカルライブラリです。各リビジョンには、入力、出力、前提条件、検証方法が記載されています。リポジトリをクローンし、そのルートディレクトリをサーバーに指定すると、収録された手法を検索できます。

## クイックスタート

まずコアをセットアップします。`noema/` がある親ディレクトリで次のコマンドを実行してください。サーバーがすでにこのライブラリを使っている場合は、登録を省略できます。 [コア](https://github.com/blentry/noema/blob/main/docs/i18n/README.ja.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

工学プロジェクトのディレクトリで新しい Codex セッションを開始し、次のように質問します。

> Noema を使って、同じ走行サイクルで 500 W の補機負荷がある場合とない場合のバッテリー消費エネルギーを比較してください。どの車両パラメータがまだ不足していますか？

`explore` は、不足している事実と他のコンポーネントから取得できる入力を区別します。`discover` ではスキーマと `usage.examples` を確認できます。サンプルの取得には `blob` の完全な IRI を指定します。Noema はサンプルデータとプロジェクトの事実を分けて管理します。 [走行サイクル](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> 検索時には `library.json` と `components/` を読み取ります。実行には、選択した実装が指定する実行環境が必要です。すべてをオフラインで再現するには、事前にキットも準備してください。 [オフライン環境の構築](../../docs/qualification/offline.md)

## 蓄電で電気料金は下がるか？

このシミュレーションでは、一ステップの遅れにより、充電が単価の高い時間帯にずれ込みます。両案で配電線、負荷、精算単価は同じです。運転上の制約と損失を反映した計量点の電力を使って比較します。

| ケース | 蓄電あり | 蓄電なし | 削減額 |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

このケースでは、蓄電ありの料金が約 64 高くなります。計算の対象は電力量料金のみで、設備投資費、劣化に伴う費用、最大需要電力に応じた料金は含みません。

[蓄電あり](../../authoring/earth/storage-inverter-grid/) · [蓄電なし](../../authoring/earth/storage-disabled-baseline/) · [蓄電の有無による比較](../../authoring/earth/storage-economic-comparison/) · [予算の確認](../../authoring/earth/storage-cost-ceiling/)

## 分野を超えた手法の活用

| 例 | 改めて確認すべき点 |
| --- | --- |
| [自動車と鉄道](../../authoring/transport/longitudinal-balance/) | 質量が一定なら、同じ力のつり合いの式で加速度から力を、力から加速度を求められます。走行中に連続的に荷を降ろす場合はモデルが変わります。 |
| [計測機器](../../authoring/integration/scientific-instrument/) | 観測データに当てはめたモデルを再利用する前に、センサーの識別情報、観測期間、校正範囲を確認します。 |
| [ヒートポンプ](../../authoring/building/boptest-building-energy-closed-loop/) | 気象条件と時刻をそろえて、消費電力と快適性を比較します。 |
| [水の配分](../../authoring/earth/water-exchange-certificate/) | 反例が一つあれば、価格区間の全域で最適だという主張を否定できます。実際の価格は不明なままでも構いません。 |
| [モーション制御](../../authoring/motion/motion-verify/USAGE.md) | 同じ制御器を変更せずに、指定されたすべての制御対象でシミュレーションを再実行し、負荷側の応答を独立に検証します。 |
| [バッチスケジューリング](../../authoring/earth/factory-batch-model/) | 水の配分に使った線形ソルバーと証明手法を再利用します。下界を整数に切り上げるのは、費用が整数値を取る場合に限ります。 |

## 根拠を確認する

リポジトリのルートで次のコマンドを実行すると、ソルバーを起動せずに適格性評価のグループとケース ID を一覧表示できます。

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [ケース一覧](../../docs/qualification/basis.md) · [オフライン環境の構築](../../docs/qualification/offline.md)

`spec.json` で手法を宣言し、`cases.json` で例を固定します。`check.py` は実行結果を検査し、`oracle.py` はその結果を参照値と比較します。以下の検討例では、実際の呼び出し、再利用した作業、判定の根拠を確認できます。

[蓄電の有無による比較](../../tools/campaign/natural_studies.py) · [水の配分](../../tools/campaign/water_study.py) · [バッチスケジューリング](../../tools/campaign/factory_study.py) · [ヒートポンプ](../../tools/compare_policies.py) · [モーション制御](../../tools/motion_study.py) · [成果物](../../tools/accept_products.py)

個別に利用、置換、検証する必要がある手法は分けて定義します。`publish` はリビジョンをプロジェクトに登録します。`admit` は既存の知識と比較したうえで、ライブラリへの収録判断を別途記録します。 [作成ガイド](../../tools/campaign/README.md)

[アーキテクチャ](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [MCP リファレンス](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [作成ガイド](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [根拠](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
