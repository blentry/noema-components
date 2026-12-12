# 工业智能设备

## 组合目标

把机电与信息物理系统、工业控制设备、软件与 AI、结构/热分析在同一个工程目标下组成一条可追踪路线。

## 组成路线

- [机电与信息物理系统](../components/route-02-mechatronic-cyberphysical-system.md)
- [工业控制设备](../components/route-05-industrial-control-device.md)
- [软件、AI、数据与数字服务](../components/route-12-software-ai-data-service.md)
- [结构、流体、热和多物理场设备](../components/route-06-structure-fluid-thermal-multiphysics.md)

## 主要交付物

物理装置、传感与执行、实时控制、故障响应、数据服务

## 路线

```mermaid
flowchart LR
    A[目标与边界] --> B[跨域系统分解]
    B --> C[接口与共享模型]
    C --> D[各域分析或实现]
    D --> E[联合验证]
    E --> F[证据分域归档]
    F --> G[集成决定]
```

具体顺序是：目标和危险 → 系统边界 → 机械/热模型 → 传感器与执行器 → 状态机和协议 → 控制仿真 → 故障注入 → 构建与调试 → 运行监测

## 关键接口

单位、采样周期、状态、故障安全和物理边界必须在每次连接处闭合。

## 直接引用的候选片段

- `fragment-01-intent-clarification`
- `fragment-02-system-boundary`
- `fragment-05-interface-closure`
- `fragment-04-design-trade-study`
- `fragment-24-evidence-package`
- 组合涉及领域路线中实际匹配的动态仿真、场求解、状态行为、风险分析和监测片段。

## 证据边界

每个领域保留自己的主张和证据。联合运行只能增加一个明确的集成主张，不能把机械、控制、软件或安全结论自动互相替代。

## Noema 中的组合方式

组合以一个目标为根，向各领域路线分派交付物。共享对象通过稳定概念、端口、单位、时间和状态关系连接。各领域路线可以独立返回 `pass`、`unknown`、`waiting` 或 `rejected`。只有满足目标要求的证据才能推进集成节点。

## 适用范围

适合具有真实跨域接口、可离线建模或仿真、并且可以把现实验证延后到明确节点的项目。只有一个领域的问题应直接使用更小的路线或片段。

## 后续实现问题

- 共享概念和领域词汇如何保持宽而稳定。
- 一个联合模型中的局部结果如何映射为各领域独立证据。
- 如何在搜索中避免把同一交付物重复生成多次。
