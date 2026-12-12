# UCI 手写数字最近类中心模型

运行 `run(inputs, parameters)` 时传入一个 `request`，其中 `queries` 是一个或多个 64 维整数数组，每个强度在 0 到 16 之间。组件从固定的 UCI Optical Recognition of Handwritten Digits 训练集计算 10 个逐类均值向量，使用平方欧氏距离分类。它会在固定的 1797 行官方测试划分上输出混淆矩阵和准确率，并返回可摘要固定的 JSON 模型文件 Base64。

训练和测试材料分别为 `resources/optdigits.tra` 与 `resources/optdigits.tes`。SHA-256 分别为 `e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd` 和 `6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8`。它们从 UCI 官方数据集 ZIP 中原样提取。`resources/optdigits-centroid-v1.json` 是由该训练集实际拟合的模型，SHA-256 为 `45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea`。`optdigits.names` 记录 3823 行训练、1797 行测试、64 个 0..16 特征和 0..9 标签，并报告 1-NN 文献基准 98%。本组件是均值分类基线，固定测试准确率约 89.37%，这个数字由 1606/1797 独立计算得出，不与 1-NN 基准混淆。

数据页将数据集许可标为 CC BY 4.0。归属信息为 E. Alpaydin 与 C. Kaynak, “Optical Recognition of Handwritten Digits”, UCI Machine Learning Repository, DOI `10.24432/C50P49`。原始材料来自 UCI 官方 ZIP `https://archive.ics.uci.edu/static/public/80/optical+recognition+of+handwritten+digits.zip`，SHA-256 为 `0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0`，组件中提取文件各自固定摘要，许可和引用信息保存在 `resources/optdigits.names`。本地组件代码单独按 MIT License。只用 Python 标准库，无额外包。

用例参考值由固定训练数据与算法确定。`check.py` 重新计算类中心、整个留出集混淆矩阵和请求预测。`oracle.py` 用另一种直接平方损失循环重新计算，二者都不调用 `run.py`。
