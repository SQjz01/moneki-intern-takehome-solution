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

## 问题 3：指标计算错误导致营业额与退款对不上（M01/M02 题）

| 项 | 内容 |
|---|---|
| 现象 | 评测 M01 和 M02 题得分为 0.00。接口返回的退款金额 `refund_amount` 为 0.0，净营业额偏大，有效订单数偏多，销量偏大。 |
| 假设 | 前同事在 SQL 中排除了退款行（`is_refund = 0`），或者写死了退款金额。同时，客单价计算用了总行数而非去重后的订单数。 |
| 验证 | 1. 初始 `curl "http://localhost:8000/api/metrics/summary?start=2026-06-01&end=2026-06-30"` 返回 `"refund_amount": 0.0`，证实没有统计退款。
         2. 检查 `tools.py` 发现 SQL 写死了 `0` 且过滤了 `is_refund = 0`。
         3. 修改 SQL 后，执行 `curl` 验证，返回数据完全符合 `KB-001` 口径（`"net_revenue": 157717.0, "refund_amount": 711.0`）。 

| 根因 | `starter/kbqa/tools.py` 中`query_metrics` 的 SQL 查询语句错误。 |
| 修复 | 将 SQL 修改为：用 `CASE WHEN is_refund = 1 THEN amount_cents` 计算退款；用 `COUNT(DISTINCT CASE WHEN is_refund = 0 THEN order_id END)` 算有效订单；用 `CASE WHEN is_refund = 0 THEN qty ELSE -qty END` 算销量。 |
| 回归测试 | 终端 `curl` 接口返回数值完全匹配期望（营业额 157717，退款 711）。重跑 `python eval\run_eval.py`，M01-M06 全绿，总分从 10.00 提升至 12.00。 

## 问题 4：中文分词失效导致检索返回全量无关文档（R 系列题）

| 项 | 内容 |
|---|---|
| 现象 | 请求 `/api/retrieve` 接口时（如查询“外卖订单多久内可以申请退款”），期望返回 `KB-013`，实际却返回了 `["KB-001", "KB-003", "KB-020", ...]` 等完全不相关的文档。 |
| 假设 | 检索匹配逻辑彻底失效，导致系统全部判定为 0 分，随后为了满足 API 契约要求，用默认排序强制补位了 5 条数据。 |
| 验证 | 检查 `tokenizer.py`，发现使用了 `text.split()`。中文句子没有空格，整句被当成了一个长字符串，导致无法与知识库中切好的文本匹配。 |
| 根因 | `starter/kbqa/tokenizer.py` 中 `return normalise(text).split()` 无法处理中文。 |
| 修复 | 改写 `tokenize` 函数，通过正则提取英文单词，并生成中文双字（Bigram），使查询词能准确匹配文档索引。 |
| 回归测试 | 重新运行 `run_eval.py`，R02（牛肉poke含哪些过敏原）、R06 等能正确检索到 `KB-040`、`KB-026` 等目标文档，总分提升至 15.00。 |

## 问题 5：缓存未刷新导致新文档未进入索引（R 系列部分题）

| 项 | 内容 |
|---|---|
| 现象 | 执行 `rebuild` 后，终端始终提示“索引完成：25 篇文档”，但知识库实际有 35 篇。R01 等题依然搜不到 `KB-013`（得分为 0.0）。 |
| 假设 | 加载器读取文件失败，或者切块逻辑漏掉了这些文件。 |
| 验证 | 1. 直接用 Python 单独调用 `load_document` 读取 `KB-013`，返回正常（`doc_id: KB-013`）。<br>2. 检查 `.cache/index.json`，发现里面确实没有 `KB-013`。<br>3. 意识到 `load_index` 的缓存机制可能未生效，手动删除 `.cache/index.json` 后重新 `rebuild`，文档数从 25 暴增到 35，`KB-013` 成功进入索引。 |
| 根因 | `starter/kbqa/index.py` 的缓存读取逻辑，在判断重建时未能正确感知知识库的更新（或者 `rebuild` 参数未正确传递），导致读取了旧的 25 篇文档缓存。 |
| 修复 | 在 `rebuild` 时强制删除缓存文件（或确保缓存 key 能正确响应变更）。最终清空缓存后重建，索引恢复至 35 篇完整文档。 |
| 回归测试 | 重启服务后跑评测，R01、R04、R08 等因为缺少 `KB-013` 而报错的题目全部变绿，总分从 15.00 提升至 19.00。 |