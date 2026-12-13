# PAQMON 时间留出与不确定度案例

数据集以 CC BY 4.0 发布。保留原始 CSV 和 Zenodo 随附说明文件，作者、DOI、文件摘要及归属文本见 `manifest.json`。原数据包含 831 条小时级观测，B1 为 309 条，B2 为 522 条。数据单位与设备列解释见原 README。

案例只在 B1 时段拟合，然后把 B1 得到的固定系数应用到时间上分离的 B2。两段中间的空缺不进入任何一组。PM2.5 案例训练 M1、参考为 GRIMM PM25_SEPA。PM10 案例训练 N48、参考为 GRIMM PM10_SEPA。B2 的传感器读数作为预测输入，GRIMM 的 B2 值只用于运行后的偏差、绝对误差、均方根误差和区间覆盖统计。

`result.model` 可以单独交付。`object` 和 `variables` 标明站点、设备、粒径、数据列和单位。对同一粒径的小时读数 `x`，按 `relation` 和 `coefficients` 计算参考浓度 `intercept + slope * x`。`source` 标明原始数据 DOI、CSV 摘要、拟合方法及实际训练时段和条数。`applicability.sensor_range` 是训练读数的闭区间。留出评分包含所有留出点，仪器回放仅在原始读数和解码读数都落在区间内时报告校准浓度。

`uncertainty.coefficient_covariance` 给出 Newey-West HAC 对称协方差矩阵的三个独立元素，Bartlett 窗口为 24 个小时滞后，有限样本修正为 `n/(n-2)`。均值响应方差为 `intercept_intercept + 2*x*intercept_slope + x²*slope_slope`。预测带把该方差与训练残差方差相加，开方后乘以 1.96 形成近似 95% 个体预测区间。它是有限样本近似和固定滞后选择，不是覆盖率保证。独立时间窗能检验跨时段误差，却不能证明跨季节或新地点的性能。

集成时按清单中的 SHA-256 pin CSV 与上游说明。运行和独立检查均在组件自己的 resources/ 中校验 CSV 摘要，不下载任何文件。
