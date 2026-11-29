# staminadrain

## 题面（可直接粘贴）

耐力消耗与恢复（分段曲线 + 欠账守恒）。约束：恢复速率随耐力比例分段且相邻段一阶连续（≤1e-6）；同帧同时消耗与恢复时结算顺序固定且两种顺序结果差 ≤1e-12；超量消耗转为欠账，欠账在后续恢复中优先偿还且总量守恒（≤1e-12）；上限钳制不溢出；10 万次更新后累计漂移 ≤1e-6；非法消耗量可区分报错。 工作目录为仓库内的 staminadrain/。 验收：cd staminadrain && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd staminadrain && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
