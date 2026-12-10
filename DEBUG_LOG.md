# 调试日志 (DEBUG_LOG)

## 问题 1：去重逻辑错误导致多商品订单被误删

| 项 | 内容 |
|---|---|
| 现象 | 初始评测时，部分涉及销量的指标题M01、M02、M03、M06得分低。 |
| 假设 | 前同事交接文档说是四舍五入，但通过阅读 KB-001 口径手册，怀疑是清洗代码把同订单的多商品行误当成了重复行。 |
| 验证 | 在 cleaning.py 中发现代码只按 order_id 作为 set 的 key，导致同订单的第二件商品直接被丢弃。 |
| 根因 | starter/kbqa/cleaning.py 第 97 行 `if order_id in seen:`，去重依据错误。 |
| 修复 | 改为 `if key in seen:` 和 `seen.add(key)`，按 KB-001 要求对 7 个字段完全一致才去重。 |
| 回归测试 | 执行 `run_eval.py` 后，指标类题目得分从 7 分提升至 9 分。M03=0至M03=1，M06=0至M06=0 ||

## AI 用法
- deepseek 网页版
- 开始给我写现象时候是部分涉及销量的指标题M02、M03得分低。修改完错误去重后，是M03和M06得分变化。

## 问题 2：健康检查返回的文档数不符（N01 题）

| 项 | 内容 |
|---|---|
| 现象 | 评测 N01 题得分为 0，`/api/health` 返回的 `kb_docs` 数量不对。 |
| 假设 | 前同事的代码可能把非文档文件（如 README.md）算进去了，导致统计数量偏大。 |
| 验证 | 检查 `service.py` 中的 `health` 函数，发现用的是 `rglob("*")` 遍历所有文件。改为只统计 `KB-` 开头的文件后，`curl` 返回 `35`，符合契约。 |
| 根因 | `starter/kbqa/service.py` 中的 `health` 方法，`kb_docs` 的计算逻辑有误。 |
| 修复 | 将统计逻辑修改为：`len([p for p in self.settings.kb_dir.rglob("*") if p.is_file() and p.name.startswith("KB-")])`。 |
| 回归测试 | `curl http://localhost:8000/api/health` 返回 `kb_docs: 35`；重新跑评测，N01 从 0.00 变为 1.00，总分 10.00。 |