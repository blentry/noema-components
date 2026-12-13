# 数据来源与固定方式

`foods.json` 抽取五种原料的营养记录，数值照录 USDA FoodData Central SR Legacy CSV。每种原料的 FDC ID、每 100 克数据、营养素 ID 及上游 `food_nutrient.csv` 行 ID 都在文件内。完整下载包摘要和派生文件摘要见 `manifest.json`。

FoodData Central 数据按 CC0 1.0 Universal 发布，USDA 请求注明 FoodData Central 来源。此组件采用 SR Legacy 2018-04 这一最终版本，保持离线结果固定。集成时按摘要 pin `foods.json`，运行时会核验摘要，不请求网络。

计算按每种原料输入克数乘以 USDA 每 100 克数值再除以 100，然后求和。输出钠用毫克，其他质量营养素用克，能量用千卡。所有输入质量原样作为配方质量相加，没有烹饪损耗或营养保留系数。
