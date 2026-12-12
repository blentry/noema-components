# 建筑能源系统

## 组合目标

把建筑与基础设施、电网能源、环境地理、软件与数据在同一个工程目标下组成一条可追踪路线。

## 组成路线

- [建筑与基础设施](../components/route-08-building-infrastructure.md)
- [电网、储能与能源设备](../components/route-07-grid-storage-energy.md)
- [环境、农业、资源与地理信息](../components/route-11-environment-agriculture-geospatial.md)
- [软件、AI、数据与数字服务](../components/route-12-software-ai-data-service.md)

## 主要交付物

空间模型、设备网络、天气/占用、能耗模型、控制和运维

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

具体顺序是：场地和需求 → BIM/空间边界 → 设备和管网 → 能耗与电网分析 → 控制策略 → 运行窗口 → 监测反馈

## 关键接口

空间拓扑、单位、天气数据时间戳、占用假设和控制周期必须闭合。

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
