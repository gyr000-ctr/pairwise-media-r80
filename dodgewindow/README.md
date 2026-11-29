# dodgewindow

## 题面（可直接粘贴）

闪避窗口（区间查询 + 冷却不重叠）。约束：无敌帧为半开区间且与解析式 ≤1e-12；命中事件必须用区间查询判定，窗口内全部命中一律免疫（逐事件可测）；无敌帧与冷却区间必须无交集（区间代数校验，重叠即报错）；提前 N 帧的输入缓冲按帧精确对齐（≤1e-12）；时间缩放后帧号重映射与未缩放一致（≤1e-12）；10 万次判定不超过 300 ms；非法帧数可区分报错。 工作目录为仓库内的 dodgewindow/。 验收：cd dodgewindow && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd dodgewindow && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
