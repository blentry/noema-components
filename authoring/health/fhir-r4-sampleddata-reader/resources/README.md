# FHIR 示例与固定方式

`ekg-sample-data.json` 是 HL7 FHIR R4 Observation SampledData 官方示例的裁剪版本。文件只保留 Observation 标识、状态、测量代码、测量时间和三段 SampledData。为避免把示例中的 MDC/IEEE 术语代码当作组件自有术语，通道代码被替换为本地编写的纯文本标签。来源、转换说明和摘要见 `manifest.json`。

FHIR 规范内容依 CC0 1.0 Universal 提供，第三方术语遵循其自身条款。本组件数据副本移除了示例中的 MDC 代码，只保留 FHIR SampledData 数值和字段结构。集成时按 SHA-256 固定 JSON 文件。运行不联网，不依赖第三方包。

SampledData 按 R4 规则要求 `origin`、`period`、`dimensions` 和样本数据具有可解释结构。样本值必须用单个 ASCII 空格分隔，特殊标记 `E`、`L`、`U` 分别保留为错误、低于检测限和高于检测限状态。换算值为 `origin + raw × factor`，省略 factor 时按 1 处理。

这是规范中的说明性示例，不是硬件测量资格数据。它验证组件能否解析传输结构和转换 SampledData 数值。另一个构造案例用于检查多维交错和特殊值标记。
