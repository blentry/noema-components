# Software Carpentry 调查 SQLite 数据产品

从固定 revision 的四个公开 CSV 构建 `antarctic-survey.sqlite`，并把 SQLite 文件字节、SHA-256 和所选报告随结果返回。数据产品包含 `Person`、`Site`、`Visited` 和 `Survey` 四表、主外键约束和查询索引。输入空字段保留为 SQL NULL。可运行 `inventory` 查看行数、缺失值和各测量类型的汇总，或运行 `radiation_by_site` 查看站点连接查询。

四个 CSV 的摘要分别记录在 `run.py` 中，来源固定到 Software Carpentry `sql-novice-survey` commit `54132d71b4c0b42572999b8f7c839ff8c8a92feb`。person、site、survey、visited 的 SHA-256 依次为 `7dbcaa538cadc97184606584550bf0937d8755f55835f3a445af003c7257d488`、`f6a36635e49c4a1415427849887c465358841d1b6e4aba5aa2a358231516e46a`、`9a22b1b5265176b570d18f99763ba54c5b91aaa2354c6d95ff09e74bfb395b17`、`d29fa519099c31a912d765e16577164a9dcad5556e23ad62738139aa26d823b0`。数据集是课程中的南极调查教学数据，不应据此推导现实环境监测结论。上游教程内容按 CC BY 4.0，数据构建使用上游表格字段并保留其归属说明。许可文件随资源附带。代码由本组件编写，按 MIT 许可。组件仅使用 Python 标准库中的 csv、sqlite3、hashlib。

`resources/antarctic-survey.sqlite` 是实际生成并随组件交付的数据产品，SHA-256 为 `52764c2db95c0de5ba1e4ffcf12ae1db5f430c88cf2644854ae76f759939472b`。`check.py` 对结果里的 SQLite 文件做 integrity_check、foreign_key_check、结构计数和 SQL 报告复算。`oracle.py` 不打开 SQLite，而是从 pinned CSV 独立计算报告。该数据库由 CPython 3.12.3 与 SQLite 3.45.1 生成。版本变化时，若 SQLite 页格式导致生成摘要变化，需要重跑并更新资格数据。
