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

五個入口為 `open_project`、`discover`、`advance`、`inspect`、`operate`。`advance` 的 `action` 為 `start`、`resume` 或 `revise`，`mode` 為 `preview` 或 `run`。

`discover` 使用 `offset` 與 `limit` 傳回確定性排序的精簡 `components`、`leads` 陣列，分頁資訊位於 `pages`。可選的 `metadata.aliases` 提供多語言搜尋詞。明確選擇後，以 `inspect(component=ref, libraries=[...])` 讀取完整定義、具型別的 IR 與素材；元件、執行、操作三種檢視互斥。 每頁最多 100 項。`match` 說明正規化查詢、參與比對的描述欄位、排序等級及精確概念或關係篩選。

`advance` 預設傳回精簡顯示與完整紀錄的指標，小型純量可附原值，不會靜默截斷值。`detail=true` 傳回完整規範結果，顯示選項不計入冪等摘要。預覽採用執行時的繫結與控制語意，不執行科學計算，也不更改答案、快取或材料狀態；缺少的輸入與選擇、延後計算結果、錯誤分別呈現。僅所選分支按需使用輸入，明確無效的值會報錯，`None` 是須通過結構描述驗證的已提供值。

具型別的方法對應採用 `{"inputs":{slot:offered},"outputs":{slot:offered}}`，同名補全後必須為完整雙射，不推斷單位或協定轉換。`extract` 預設以 `invocation="root"` 選取實際完成的框架，也可選擇已記錄的巢狀呼叫，遞迴固定動態選擇與來源。開放輸入會同時移除預設值及其來源。 `open_methods` 使用精確區域路徑，可含巢狀呼叫路徑，不接受數字序號。

評估範圍為生命週期核驗與同源一般程式碼成本稽核，不包含付費模型研究，也不據此宣稱人或 AI 的效率提升。

程序狀態與主張結論分別記錄。結論可為 `pass`、`fail`、`conditional`、`unknown` 或 `conflict`。選擇答案記錄方法選擇，事實、假設與證據保留各自的來源及條件。

`operate` 提供 `define`、`qualify`、`publish`、`extract`、`deliver`、`export_bundle`、`import_bundle`、`material`、`configure_runtime`、`inspect_lead`、`select_lead`、`impact`、`withdraw`、`restore`、`withdrawals`、`delivery_records` 與 `recheck`。交付物須保留相依套件的授權及來源署名。

`operate` 的 `inspect_lead` 讀取已選來源，`select_lead` 按 `reference`、`method` 或 `evidence` 用途明確取用，`recheck` 不執行科學程式而複核已記錄證據。`impact` 定位精確引用但不作判斷。`withdraw` 與 `restore` 將撤回和恢復追加至 workspace 歷史，不修改原始判定。

## 延伸閱讀

[跨專案重用範例](../../examples/accumulation/README.md)：比較轉子、加熱與雙水箱專案中的一般檔案、方法套件與直接程式設計。範例與正式庫分開。

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
