<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>顯式工程程序 &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.zh-TW.md">核心</a> &nbsp; / &nbsp; <strong>元件庫</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.zh-TW.md">終端機檢視器</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <strong>繁體中文</strong> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a><br>
  <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.pt-BR.md">Português</a> · <a href="README.ru.md">Русский</a>
</p>

---

**包含程式碼、材料與核查方法的可重用工程程序。**

這個選用庫包含 81 個條目、154 個已宣告案例，分別為 69 個領域元件及 138 個案例、8 個無獨立案例的研究定義，以及 4 個普通方法及 16 個案例。每份 `noema.component/1` 定義明確宣告輸入、輸出、步驟、案例與主張。取得候選後，由作者或外部 AI 選擇根元件及呼叫方法。

領域包含交通、儲能與配水、建築、運動控制、量測、製造、數值場與數位工具鏈。求解器是一般元件，組合研究明確宣告其呼叫和核查。

從 `discover` 結果中選取 `id` 和 `revision`，將兩者作為 `arguments.component`，透過 `operate` 呼叫 `operation="qualify"`。用每個案例回傳的 `run` ID 呼叫 `inspect`，核對事件、檢查結果與執行環境。

## 本機使用

先安裝核心，再從包含 `noema/` 的目錄執行以下命令。

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

五個入口為 `open_project`、`discover`、`advance`、`inspect`、`operate`。`advance` 的 `action` 為 `start`、`resume` 或 `revise`，`mode` 為 `preview` 或 `run`。預覽不執行科學計算。

程序狀態與主張結論分別記錄。結論可為 `pass`、`fail`、`conditional`、`unknown` 或 `conflict`。選擇答案記錄方法選擇，事實、假設與證據保留各自的來源及條件。

`operate` 提供 `define`、`qualify`、`publish`、`extract`、`deliver`、`export_bundle`、`import_bundle`、`material`、`configure_runtime`、`inspect_lead`、`select_lead` 與 `recheck`。交付物須保留相依套件的授權及來源署名。

`operate` 的 `inspect_lead` 讀取已選來源，`select_lead` 按 `reference`、`method` 或 `evidence` 用途明確取用，`recheck` 不執行科學程式而複核已記錄證據。來源與條件保持不變，接收工程的主張仍需自身適用性評估。

## 延伸閱讀

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
