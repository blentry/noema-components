# 医疗设备软件与硬件

## 组合目标

把电子产品、机电控制、软件 AI、医疗质量与风险在同一个工程目标下组成一条可追踪路线。

## 组成路线

- [电子产品与 PCB](../components/route-03-electronics-and-pcb.md)
- [机电与信息物理系统](../components/route-02-mechatronic-cyberphysical-system.md)
- [医疗、制药、食品与消费化学品](../components/route-10-health-pharma-food-chemicals.md)
- [软件、AI、数据与数字服务](../components/route-12-software-ai-data-service.md)

## 主要交付物

测量链、硬件接口、控制逻辑、用户交互、报警和证据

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

具体顺序是：用途和用户 → 风险与边界 → 电子/机械架构 → 测量和控制 → 模拟数据验证 → 变更影响 → 放行证据

## 关键接口

测量误差、报警状态、用户角色、软件版本和风险控制不能被单一“整体通过”结论覆盖。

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
