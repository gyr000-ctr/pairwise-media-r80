# respawnshield

## 题面（可直接粘贴）

重生护盾（分通道吸收 + 一次性破盾）。约束：护盾时长按逻辑时间推进且与解析式 ≤1e-9；吸收按伤害类型分通道（各通道 absorb 独立），各通道剩余量与总量守恒（≤1e-12）；护盾与无敌帧共存时按优先级取更强效果（可测）；破盾事件恰好触发一次；主动取消不可恢复；10 万次更新不超过 400 ms；非法时长可区分报错。 工作目录为仓库内的 respawnshield/。 验收：cd respawnshield && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd respawnshield && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
