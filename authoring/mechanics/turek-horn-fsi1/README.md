# Turek–Hron FSI1 流固耦合基准

## 运行

本组件用独立 Python 子进程调用上游有限元模型。组件必须能导入 Nutils 9.1 及其依赖，并在 PATH 中找到 Gmsh 4.12.1。默认请求使用 4 mm 网格和 10 倍远场粗化。求解及 Gmsh 输出只写入名称含输入和材料 SHA-256 的临时目录。

结果包含单位跨度阻力和升力、弹性梁尖端 x/y 位移、流体和固体三角形单元数、请求参数及材料摘要。数值量单位分别为 N/m 和 mm。

## 方法、数据和许可

模型及 Gmsh 几何文件完整副本保存在 resources/。resources/UPSTREAM.md 记录 Nutils v9.1 的 Git 提交、逐文件 SHA-256 和来源。上游程序及几何采用 MIT License，许可全文在 resources/NUTILS-LICENSE.txt。Gmsh 按其官方许可分发。本组件不捆绑网格，网格由 Gmsh 在运行时从已固定的几何脚本生成。

测试环境为 CPython 3.12.3、Nutils 9.1、NumPy 2.5.5、SciPy 1.18.1、Gmsh Python 依赖 meshio 5.3.5、Matplotlib 3.10.8 和 Gmsh CLI 4.12.1。spec.json 列出直接 Python 依赖。运行环境还需 Nutils 依赖 appdirs 1.4.4、nutils-poly 1.0.1、stringly 1.0b3 和 treelog 1.0。

FSI1 稳态基准量来源于 Turek–Hron 文献。它验证公开基准的数值复现，不代表真实设备资格或动态 FSI2/FSI3 结果。
