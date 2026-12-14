<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 個元件 &nbsp; / &nbsp; 136 個固定測試案例 &nbsp; / &nbsp; 元件庫格式 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.zh-TW.md">核心</a> &nbsp; / &nbsp; <strong>元件庫</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.zh-TW.md">終端機檢視器</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <strong>繁體中文</strong> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <a href="../../docs/i18n/README.fr.md">Français</a> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**可重複使用的工程方法、可執行的實作，以及獨立的檢核程序。**

這是 Noema 官方提供的本機元件庫。每個修訂版本都會說明輸入、輸出、假設與驗證方法。複製儲存庫後，將伺服器指向儲存庫的根目錄，即可搜尋庫中的元件。

## 快速入門

請先設定核心，再到 `noema/` 的上層目錄執行下列指令。若伺服器已使用這個元件庫，可略過註冊步驟。 [核心](https://github.com/blentry/noema/blob/main/docs/i18n/README.zh-TW.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

請在工程專案中啟動新的 Codex 工作階段，試著問以下問題。

> 請用 Noema 比較車輛在相同行車循環下，加上 500 W 輔助負載前後的電池耗能。還缺哪些車輛參數？

`explore` 會區分尚待補充的事實與其他元件可提供的輸入。`discover` 會列出資料結構定義和 `usage.examples`。使用範例的完整 `blob` IRI 即可取得範例資料。Noema 會將範例資料與專案事實分開保存。 [行車循環](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> 搜尋時會讀取 `library.json` 和 `components/`。執行時需要所選實作指定的執行環境。若要在離線環境完整重現結果，還需事先備妥離線套件。 [離線環境設定](../../docs/qualification/offline.md)

## 啟用儲能系統能省電費嗎？

在這次模擬中，充電延遲了一個時間步，因而落在電價較高的時段。兩個方案採用相同的饋線、負載與結算電價。比較時以考量運轉限制與損失後的電表端功率為準。

| 案例 | 啟用儲能 | 停用儲能 | 節省金額 |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

本例中，啟用儲能後的電費約多出 64。計算只涵蓋依用電量計收的電費，未計入資本成本、電池劣化成本與需量電費。

[啟用儲能](../../authoring/earth/storage-inverter-grid/) · [停用儲能](../../authoring/earth/storage-disabled-baseline/) · [儲能效益比較](../../authoring/earth/storage-economic-comparison/) · [預算檢核](../../authoring/earth/storage-cost-ceiling/)

## 跨領域應用

| 範例 | 需要重新查核的項目 |
| --- | --- |
| [公路與鐵路運輸](../../authoring/transport/longitudinal-balance/) | 質量恆定時，可用同一組力平衡關係由加速度求力，也可由力求加速度。若持續卸貨，就得調整模型。 |
| [量測儀器](../../authoring/integration/scientific-instrument/) | 沿用擬合模型前，請先確認感測器的識別資訊、觀測時段與校正範圍。 |
| [熱泵](../../authoring/building/boptest-building-energy-closed-loop/) | 在相同的天氣條件與時間基準下，比較功率與舒適度。 |
| [水量分配](../../authoring/earth/water-exchange-certificate/) | 只要一個反例，就能推翻「方案在整個價格區間內都是最佳解」的主張。實際價格仍可能未知。 |
| [運動控制](../../authoring/motion/motion-verify/USAGE.md) | 對每個指定的受控系統，使用同一個控制器重新模擬，保持控制器設定不變，並獨立檢核負載端的響應。 |
| [批次排程](../../authoring/earth/factory-batch-model/) | 沿用水量分配案例的線性求解器與證明方法。只有在成本必為整數時，才能將成本下界無條件進位至整數。 |

## 查核證據

在儲存庫根目錄執行下列指令，即可列出資格驗證群組與案例 ID，無須啟動求解器。

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [案例索引](../../docs/qualification/basis.md) · [離線環境設定](../../docs/qualification/offline.md)

`spec.json` 宣告方法，`cases.json` 固定範例資料，`check.py` 檢核執行結果，`oracle.py` 則將結果與參考值比對。請參閱下列研究，查看實際呼叫、沿用的成果與相關證據。

[儲能效益比較](../../tools/campaign/natural_studies.py) · [水量分配](../../tools/campaign/water_study.py) · [批次排程](../../tools/campaign/factory_study.py) · [熱泵](../../tools/compare_policies.py) · [運動控制](../../tools/motion_study.py) · [成品](../../tools/accept_products.py)

當方法需要獨立使用、替換或驗證時，再將它們拆開。`publish` 在專案中登錄修訂版本。比對既有知識後，`admit` 會另行記錄收錄決定。 [元件撰寫指南](../../tools/campaign/README.md)

[系統架構](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [MCP 參考手冊](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [元件撰寫指南](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [證據](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
