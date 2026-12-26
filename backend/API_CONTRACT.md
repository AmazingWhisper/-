# 投诉建议智能工单系统接口约定

本地服务地址为 `http://127.0.0.1:5000`。以下路径均相对 `/api`。请求体使用 UTF-8 编码的 JSON 对象。除登录、注册和浏览器预检外，请求头应携带 `Authorization: Bearer <token>`。

成功示例

```json
{"code":0,"message":"ok","data":{"id":1}}
```

失败示例

```json
{"code":409,"message":"当前状态 pending 不允许执行 resolve","data":null}
```

- 普通成功返回 200，新建、注册和生成报告返回 201。CSV 下载成功时直接返回文件。
- 失败时 `code` 等于 HTTP 状态码。400 表示参数错误，401 表示身份无效，403 表示无权限，404 表示资源不存在，409 表示重复或状态冲突，413 表示超过 1 MiB，502、504 表示模型连接测试失败或超时。
- 时间使用北京时间，格式为 `YYYY-MM-DDTHH:mm:ss`。日期范围包含首尾两天。
- 工单和报告列表接受 `page`、`page_size`，默认 1、10，每页最多 100 条。分页数据为 `{items: [], total, page, page_size, pages}`，按创建时间倒序排列。用户列表直接返回数组。
- 下文的对象结构均指响应中的 `data`。路径中的 `{id}` 代表正整数主键。

## 1. 账号和用户

| 方法与路径 | 权限 | 请求与返回 |
| --- | --- | --- |
| POST `/auth/login` | 公开 | 必填 username、password，返回 `{token, user}` |
| POST `/auth/register` | 公开 | 必填 username、password，可选 real_name、email、department。创建普通用户并返回 `{token, user}` |
| GET `/auth/me` | 登录 | 当前用户对象 |
| GET `/users` | 管理员 | 支持 `?role=admin\|handler\|user`，返回用户数组 |
| GET `/users?role=handler` | 处理人也可查询 | 处理人调用时只返回启用的处理人，省略 email 和 created_at。管理员可看到停用账号 |
| POST `/users` | 管理员 | 必填 username、password，可选 real_name、role、email、department、is_active。返回用户对象 |
| PUT `/users/{id}` | 管理员 | 部分更新上述字段，省略 password 则保留。返回用户对象 |

用户名为 3 至 50 位文字、数字、下划线、点或短横线，密码为 6 至 128 位。real_name 默认取用户名。管理员不能停用自己或取消自身管理权限。仍有已分派、处理中工单的处理人须先完成处理才能停用或改角色。

```json
{"id":2,"username":"handler1","real_name":"张敏","role":"handler","department":"客服专员","email":"handler1@example.com","is_active":true,"created_at":"2026-12-01T09:00:00"}
```

## 2. 工单

普通用户仅能查看、导出和分析自己创建的工单。处理人及管理员可查看所有工单。普通用户不能执行状态流转，只有管理员可以编辑或删除工单。

| 方法与路径 | 请求 | 响应 |
| --- | --- | --- |
| GET `/tickets` | 分页和下列筛选条件 | 分页工单 |
| POST `/tickets` | 新建参数 | 工单及 logs |
| GET `/tickets/{id}` | 无 | 工单及 logs |
| PUT `/tickets/{id}` | 部分编辑 | 工单及 logs |
| DELETE `/tickets/{id}` | 无 | `{id}`，同时删除日志 |
| POST `/tickets/{id}/analyze` | 无 | 重新分析后的工单及 logs |
| POST `/tickets/preview-analyze` | content 必填，title、feedback_type 可选 | 分析结果，不入库 |
| POST `/tickets/batch-analyze` | `{"ids":[1,2]}`，也接受 ticket_ids | `{count, items}`，1 至 50 个 ID，去重并整体提交 |
| POST `/tickets/{id}/transition` | action 及流转参数 | 工单及 logs |
| GET `/tickets/export` | 与列表相同的筛选条件，忽略分页 | 带 UTF-8 BOM 的 `tickets.csv`，客户端按 Blob 接收 |

### 筛选与字段

| 字段 | 取值 |
| --- | --- |
| keyword | 匹配标题、正文、编号、反馈人、摘要、关键词中的文本 |
| category | 产品质量、物流配送、售后服务、账号与支付、功能建议、平台体验、价格与发票、其他 |
| sentiment | positive、neutral、negative |
| status | pending、assigned、processing、resolved、closed、rejected |
| priority | low、medium、high、urgent |
| feedback_type | complaint、suggestion、consult、praise |
| assignee_id | 处理人 ID |

新建时 title、content 必填，分别最多 150 和 10000 字。其余字段可选。source 默认 web，feedback_type 默认 complaint，reporter_name 默认为当前用户姓名。auto_analyze 默认 true。传 false 时可指定 category 和 priority，分析来源为 pending。

```json
{
  "title":"包裹还未送达",
  "content":"物流一直停留在中转站，请核实配送进度。",
  "feedback_type":"complaint",
  "source":"web",
  "reporter_name":"王芳",
  "reporter_contact":"wang@example.com",
  "auto_analyze":true
}
```

管理员可编辑上述基础字段及 category、sentiment、sentiment_score、priority。标题、正文、反馈类型变更时默认重新分析，显式传 false 则清空旧分析。手动指定的分类、情感、分值和优先级优先于本次分析结果。状态和处理人由流转接口维护。

工单对象示例（省略时间线）

```json
{
  "id":31,"ticket_no":"GD20261201ABCD12345678","title":"包裹还未送达",
  "content":"物流一直停留在中转站，请核实配送进度。","source":"web","feedback_type":"complaint",
  "reporter_name":"王芳","reporter_contact":"wang@example.com","category":"物流配送",
  "sentiment":"negative","sentiment_score":0.85,"priority":"high",
  "ai_summary":"物流一直停留在中转站，请核实配送进度。","ai_keywords":["物流","配送","包裹","送达","一直"],
  "ai_suggested_reply":"您好，很抱歉给您带来不便。我们会核对运单和配送记录，并向您反馈最新进度。",
  "analysis_source":"fallback","status":"pending","creator_id":4,"creator_name":"王芳",
  "assignee_id":null,"assignee_name":null,"resolution_note":"","created_at":"2026-12-01T12:00:00",
  "updated_at":"2026-12-01T12:00:00","resolved_at":null,"closed_at":null
}
```

预览返回 `{category, sentiment, sentiment_score, priority, summary, keywords, suggested_reply, analysis_source}`。入库后 summary、keywords、suggested_reply 加 `ai_` 前缀。关键词在 HTTP 接口始终为数组。sentiment_score 是 0 至 1 的置信度。analysis_source 为 llm、fallback 或 pending。

### 流转规则

处理人和管理员可以操作，start、resolve 及已有处理人的 reject 仅限当前处理人或管理员。所有动作均可附 comment。

| action | 原状态 | 新状态 | 其他参数及效果 |
| --- | --- | --- | --- |
| assign | pending | assigned | 必填 assignee_id，须为启用的 handler |
| start | assigned | processing | 开始处理 |
| resolve | processing | resolved | 必填 resolution_note 或 comment，记录解决时间 |
| close | resolved | closed | 记录关闭时间 |
| reject | pending、assigned、processing | rejected | comment 必填，记录驳回原因 |
| reopen | resolved、closed、rejected | pending | 清空处理人、处理结果及解决和关闭时间，历史日志保留 |

`logs` 按时间和日志 ID 升序排列，包含 create、update、analyze 及流转动作。单条日志示例

```json
{"id":91,"ticket_id":31,"action":"assign","from_status":"pending","to_status":"assigned","operator_id":1,"operator_name":"系统管理员","comment":"分派给张敏","created_at":"2026-12-01T12:10:00"}
```

## 3. 统计和报告

`GET /analytics/overview?days=30` 供已登录用户查询，普通用户仅统计本人的工单。按创建日期归入每日趋势，没有工单的日期补零。days 支持 1 至 366 天，默认含今天在内的 30 天。也可同时传 start_date 和 end_date 指定日期范围，格式为 YYYY-MM-DD。

```json
{
  "kpi":{"total":1,"pending":1,"assigned":0,"processing":0,"resolved":0,"closed":0,"rejected":0,
         "avg_resolve_hours":0,"negative_ratio":1,"ai_analyzed_ratio":1},
  "by_category":[{"name":"物流配送","value":1}],
  "by_sentiment":[{"name":"negative","value":1}],
  "by_status":[{"name":"pending","value":1}],
  "by_priority":[{"name":"high","value":1}],
  "trend":[{"date":"2026-12-01","total":1,"negative":1,"resolved":0}]
}
```

KPI 中状态数为各自当前状态。趋势中的 resolved 为当天创建且已解决或关闭的工单数。平均解决小时数使用有 resolved_at 的工单计算。两个比例均为 0 至 1，分别统计负面工单和已完成分析（含规则降级）的工单。

报告仅供管理员和处理人使用。

- `GET /reports` 返回分页报告，每项包含完整内容。
- `POST /reports/generate` 支持空请求体或 `{"days":30,"title":"本月服务报告"}`，也可按上面的 start_date 和 end_date 生成。统计范围内全部工单，空区间也会生成规则报告。

```json
{
  "id":2,"title":"本月服务报告","date_range":"2026-12-01 至 2026-12-26",
  "ticket_count":2,"content":"本期收到 2 条工单，主要集中在物流配送。",
  "top_issues":[{"category":"物流配送","count":2}],
  "recommendations":["对长时间未更新的运单设置预警。"],"source":"fallback",
  "operator_name":"张敏","created_at":"2026-12-26T16:00:00"
}
```

## 4. 大模型设置

以下接口仅管理员可用。

- `GET /settings/llm` 返回脱敏配置。
- `PUT /settings/llm` 接受部分更新，返回脱敏配置。可写字段为 enabled、base_url、model、api_key、timeout。timeout 为 1 至 120 秒。空字符串或省略 api_key 表示保留，明确传 `clear_api_key: true` 才清除。更换地址须重新提供或清除密钥。不要将 api_key_masked 作为密钥提交。
- `POST /settings/llm/test` 可传与 PUT 相同的临时参数，也可直接测试已保存的设置。此操作不保存配置，允许在 disabled 状态测试。成功返回 `{success: true, model, message}`。缺少密钥返回 400，连接失败或超时返回 502 或 504。

```json
{"enabled":true,"base_url":"https://example.com/v1","model":"example-model","timeout":20,"has_api_key":true,"api_key_masked":"********1234"}
```

服务端在 base_url 后拼接 `/chat/completions`。业务分析与阶段报告遇到模型不可用或响应不合格时，仍返回成功并标记 fallback。
