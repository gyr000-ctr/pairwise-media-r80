# hitlag

## 题面（可直接粘贴）

命中停顿（帧冻结 + 抖动）。约束：冻结帧数可配且逻辑时间在冻结期不推进（≤1e-12）；抖动位移幅度与冻结帧线性相关且返回原位（≤1e-12）；冻结期间输入缓冲不丢；连续命中冻结时长叠加但不超过上限；10 万次更新不超过 300 ms；非法冻结帧可区分报错。 工作目录为仓库内的 hitlag/。 验收：cd hitlag && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd hitlag && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
