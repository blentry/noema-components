# 船舶装载静水力与吃水平衡

## 运行方式

入口为 `run(inputs, parameters)`，`inputs` 只含一个 `request` 对象。请求给出垂线间长 Lpp、型宽 B、设计吃水 T、目标排水质量、海水密度和 KG，单位分别是 m、m、m、kg、kg/m³ 和 m。组件以 1963 年 Series 60 母型 CB=0.60 的离散型线按比例缩放，沿站位和水线重建半宽，求静水中的平衡吃水。

输出包含排水体积与质量、方形系数 CB、浮心 KB/LCB、漂心 LCF、水线面面积、横/纵稳心半径、KM/GM、每厘米吃水吨数 TPC，以及每厘米纵倾力矩 MCT。LCB、LCF 的纵向位置以 AP 为零点。静水力由 25 个原始站位和最多 8 条水线间的分段线性型线得出，站间积分按分段线性表面进行。目标排水质量需处于型线表提供的 0 至 1.5T 范围。

## 使用边界

这是一个公开母型型线的真实静水力计算器，不是特定营运船舶的模型。需要实际船舶的排水量、纵倾、横倾、自由液面、压载舱液位、海水密度和船体变形时，应使用对应实船型线、舱容表及载荷数据。此组件只覆盖对称船体、静水、直立、无纵倾/横倾的初步计算，不作规范稳性或安全结论。

CSV 源文件标注 Series 60 母型、DTMB 4210W、CB=0.60，追溯至 F. H. Todd 的 DTMB Report 1712 Table 3。记录说明其偏移从两份扫描件转录，并对照页面图像逐项复核。源表的几个小数位和有限站线会让分段线性重建的设计水线排水系数与母型名义 `CB=0.60` 略有差别。用例特意区分名义目标质量和由离散几何算出的排水结果，不把名义系数说成逐点数据的精确数值。

`oracle.py` 从固定偏移 CSV 重新读入型线，使用 2 点 Gauss-Legendre 积分独立计算，并对目标排水量独立二分求解。`check.py` 不调用运行器或 oracle，只检查质量闭合、系数定义、GM/TPC/MCT 关系和材料摘要。两个 cases 是该公开母型的尺度化合成装载工况，不是实船测量值。

## 来源、许可和集成

- F. H. Todd, *Series 60: Methodical Experiments with Models of Single-Screw Merchant Ships*, David Taylor Model Basin Report 1712, July 1963, DTIC accession AD0419990. 原书由美国政府出版。
- 组件中 `resources/series60_cb060_offsets.csv` 是 OpenNAOE 发布的 CC0-1.0 转录文件。来源文件头注明来源表格、扫描件和转录校验方法。
- 材料 SHA-256 为 `721275d83a5b8ca15796027651361c5a332092932bcebc1aeb71d122bc61b586`。运行器和 oracle 在使用前检查该摘要。
- 自编 Python 代码按 MIT License 提供，无第三方 distribution。环境为 Python 3.10+ 标准库。

集成时请把 `resources/series60_cb060_offsets.csv` 作为材料 blob pin，摘要使用上面的 SHA-256。解包运行时将 CSV 放在三个 Python 文件旁的 `resources/` 子目录。
