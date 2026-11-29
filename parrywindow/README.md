# parrywindow

## 题面（可直接粘贴）

格挡窗口（完美格挡 + 减伤）。约束：完美窗口与普通窗口嵌套且不重叠（区间代数校验）；完美格挡伤害乘子为 0（≤1e-12）而普通格挡与解析式 ≤1e-12；窗口外命中按全额；连续格挡叠加惩罚且单调；10 万次判定不超过 300 ms；非法窗口可区分报错。 工作目录为仓库内的 parrywindow/。 验收：cd parrywindow && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd parrywindow && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
