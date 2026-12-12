# 罗马数字可安装 Python 包

此组件从公开 Exercism Roman Numerals 规范数据构建纯 Python wheel。版本 1.0.0 编码 1..3999 的规范大写罗马数字。版本 2.0.0 加入严格规范解码。运行会用临时目录和 `pip --no-index --no-deps` 离线安装生成的 wheel，在独立解释器中测试 27 个公开案例，并返回 wheel 的 Base64、文件名和 SHA-256，调用者可直接保存交付。

运行环境需有 CPython 3.8+ 和 pip。构建本身只用标准库，没有 build-time Python 依赖。wheel 遵循 PyPA Binary Distribution Format，包含 WHEEL、METADATA、LICENSE 和逐成员摘要 RECORD。可安装 wheel 已随 `resources/` 交付，v1 和 v2 的 SHA-256 分别为 `68e285d9668bb2914c5b062cdcebfde52d88d5fec0f2034bcd1f7d64f403c0fb` 与 `00b3030dc23d8042bc0731daabf80f9eed9ce0cebd8b6ac2afb0de25c0ef9589`。包代码 MIT。规范测试数据来自 Exercism problem-specifications commit `81954f93026566a011560c8ae3a9a58f18c6b0fd`，原仓库许可随资源附带，固定 JSON 的 SHA-256 为 `27861b656f2add62bc13300a8e21dd82d27f176382f1acc86079ec2321f83c7f`。构建还读取 `resources/encoder.py`、`resources/decoder.py` 和 `resources/LICENSE.txt`，这些本地组件材料会随 wheel 的成员摘要固定。

`check.py` 独立检查 wheel 文件、成员、元数据、每项 RECORD 摘要和输出。`oracle.py` 按十进制千/百/十/个位的标准减法记数规则逐位推导参考输出，并核对已安装版本与解码往返。测试涉及真实离线 pip 安装。
