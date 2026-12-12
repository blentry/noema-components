# 资产来源与许可

- EnergyPlus 软件及上游 `5ZoneAirCooled.idf` 按 `ENERGYPLUS-LICENSE.txt` 随附的软件许可声明提供。EnergyPlus 许可证含有第 4 条名称使用限制。样例 IDF 原样取自 v26.2.0 的上游测试文件。
- Chicago O’Hare EPW 是 EnergyPlus v26.2.0 官方 WeatherData 子集。文件头记录 NREL TMY Data Set (2008)、WMO 725300 及通常为 1973–2005 的资料期。EnergyPlus 发布包没有为这个 EPW 单独附带许可声明。保留完整文件头和署名。若单独对外分发气象文件，应先核实适用的数据条款。
- `derived-reference.json` 是本组件对固定模型和天气输入实际运行得到的核对值，不是上游公布的 EnergyPlus 基准答案。
- 安装包 URL、版本、提交号、文件摘要及所有资产 SHA-256 见 `SOURCES.json` 和 `SHA256SUMS`。
