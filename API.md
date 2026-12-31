# HME Manager HTTP API

本文档描述当前 `web_app.py` 提供的后台接口。前端页面和 API 由同一个 Python 服务提供。

## 基本信息

- 基础地址示例 `http://127.0.0.1:8000`
- JSON 接口前缀 `/v1`
- 所有 `/v1/*` 请求都需要在请求头中携带 `X-API-Key`
- `/health` 不需要 API Key
- POST 请求使用 `Content-Type: application/json`
- 路径参数需要进行 URL 编码

```http
X-API-Key: <HME_API_KEY>
```

## 统一响应格式

成功响应示例

```json
{
  "ok": true,
  "data": {},
  "error": null,
  "meta": {
    "service": "hme-manager",
    "version": "1",
    "requestId": "req_0123456789abcdef",
    "server_time": "2026-12-31T00:00:00Z",
    "request_id": "req_0123456789abcdef",
    "next_cursor": null
  }
}
```

失败响应示例

```json
{
  "ok": false,
  "data": null,
  "error": {
    "code": "BAD_REQUEST",
    "message": "label is required"
  },
  "meta": {
    "service": "hme-manager",
    "version": "1",
    "requestId": "req_0123456789abcdef",
    "server_time": "2026-12-31T00:00:00Z",
    "request_id": "req_0123456789abcdef",
    "next_cursor": null
  }
}
```

### 常见 HTTP 状态码

| HTTP 状态码 | 含义 |
| --- | --- |
| `200` | 请求处理完成，业务结果由 `ok` 表示 |
| `400` | JSON 无效或参数校验失败，错误码通常为 `BAD_REQUEST` |
| `401` | API Key 缺失或不正确，错误码为 `UNAUTHORIZED` |
| `404` | 路由或资源不存在，错误码为 `NOT_FOUND` |
| `403` | iCloud 权限不足，错误码为 `PERMISSION_DENIED` |
| `409` | Session 缺失或过期，错误码可能为 `SESSION_MISSING` 或 `SESSION_EXPIRED` |
| `422` | 配置格式无效，错误码为 `CONFIG_INVALID` |
| `502` | iCloud 上游请求失败，错误码为 `ICLOUD_ERROR` |
| `500` | 服务内部或存储错误，错误码可能为 `STORAGE_ERROR` 或 `INTERNAL_ERROR` |

常见错误码还包括 `CONFIG_UNREADABLE`、`SESSION_INVALID`、`TASK_RESULT_MISSING`。

## 健康检查

### GET `/health`

用途是确认 HTTP 服务正在运行。无需鉴权，也不访问 iCloud。

成功响应中的 `data.status` 固定为 `ok`。

```bash
curl http://127.0.0.1:8000/health
```

## Session

### GET `/v1/session/status`

用途是读取当前 iCloud Session、账号区域和最近一次校验状态。

请求参数没有 Query、Path 或 JSON body。

成功响应的 `data` 常见字段如下

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `account_id` | string | 当前账号标识 |
| `account_name` | string | 当前账号名称，通常与 `account_id` 相同 |
| `server_time` | string | 服务端 UTC 时间 |
| `metadataDetected` | boolean | 是否已读取导入的 Session 元数据 |
| `metadata` | object/null | Session 元数据，未导入时为 `null` |
| `region` | string/null | `global` 或 `china` 等区域值 |
| `sessionValid` | boolean | 当前 Session 是否有效 |
| `needsReauth` | boolean | 是否需要重新导入 Session |
| `lastError` | string/null | 最近一次错误信息 |
| `lastErrorCode` | string/null | 最近一次错误码 |
| `management` | object | HME 管理通道状态 |
| `web` | object | Web Session 状态 |
| `overall_status` | string | `available`、`needs_action` 或 `unavailable` |

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/session/status
```

### POST `/v1/session/refresh`

用途是使用当前 Session 做一次低风险校验。请求参数没有 Query、Path 或 JSON body。

成功响应与 `GET /v1/session/status` 相同，并可能包含本次校验得到的 `hme` 信息。

```bash
curl -X POST -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/session/refresh
```

### POST `/v1/session/import`

用途是导入 iCloud 网页请求的 cURL 或 HAR 内容。服务不会接收 Apple ID、密码或 2FA。

请求 JSON 至少提供以下字段中的一个，字段值必须非空

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `curl_text` | string | Copy as cURL 导出的文本 |
| `curlText` | string | `curl_text` 的兼容写法 |
| `har_text` | string | HAR 文本 |
| `text` | string | 通用文本字段 |
| `har` | string/object | HAR 文本或可序列化的 HAR 对象 |

成功响应

```json
{
  "ok": true,
  "data": {"imported": true, "region": "global"},
  "error": null,
  "meta": {}
}
```

```bash
curl -X POST "http://127.0.0.1:8000/v1/session/import" \
  -H "X-API-Key: $HME_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"curl_text":"<从浏览器复制的 cURL>"}'
```

## 自动刷新

### GET `/v1/auto-refresh`

用途是读取自动刷新配置。请求参数没有 Query、Path 或 JSON body。

`data` 常见字段包括 `accountId`、`enabled`、`intervalSeconds`、`lastRunAt`、`lastSuccessAt`、`lastError`、`lastErrorCode`、`failureCount`、`retryAfter`、`refreshAfter`、`nextRefreshAt`、`workerRunning`、`remainingSeconds`、`nextRunAt` 和 `storageWarning`。

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/auto-refresh
```

### POST `/v1/auto-refresh`

用途是更新自动刷新配置。请求 JSON 字段都是可选的。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `enabled` | boolean | 是否启用自动刷新 |
| `intervalSeconds` | integer | 刷新间隔，服务端最小值为 `300` 秒 |

成功响应返回保存后的完整配置，字段与 `GET /v1/auto-refresh` 相同。

```bash
curl -X POST "http://127.0.0.1:8000/v1/auto-refresh" \
  -H "X-API-Key: $HME_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"enabled":true,"intervalSeconds":600}'
```

### POST `/v1/auto-refresh/run`

用途是立即执行一次 Session 刷新。请求参数没有 Query、Path 或 JSON body。

成功响应的 `data` 包含

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `autoRefresh` | object | 执行后的自动刷新状态 |
| `session` | object/null | 本次 Session 校验结果 |
| `task` | object/null | 持久化任务信息 |
| `skipped` | boolean | 另一个刷新任务占用资源时为 `true` |

```bash
curl -X POST -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/auto-refresh/run
```

### GET `/v1/auto-refresh/status`

用途是读取适合前端展示的自动刷新状态。请求参数没有 Query、Path 或 JSON body。响应字段与 `GET /v1/auto-refresh` 相同，另外包含稳定的 UTC 字符串字段 `server_time`、`next_run_at`、`next_refresh_at`、`refresh_after`、`last_success_at` 和 `last_error_at`。

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/auto-refresh/status
```

## 隐私邮箱别名

### GET `/v1/aliases`

用途是列出当前账号的别名。支持缓存读取和按条件筛选。

Query 参数

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `limit` | integer | `50` | 每页数量，范围 `1` 到 `100` |
| `offset` | integer | `0` | 偏移量，最小为 `0` |
| `cursor` | string | 无 | 使用上一页响应 `meta.next_cursor` 继续翻页 |
| `search` / `q` | string | 无 | 搜索地址、标签或备注 |
| `status` | string | 无 | `active`、`enabled`、`inactive` 或 `disabled` |
| `sort` | string | `created` | `created`、`createdAt`、`lastReceived`、`updated` 或 `address` |
| `order` / `direction` | string | `desc` | `asc` 或 `desc` |
| `sync` / `refresh` | boolean | `false` | 为真时强制从 iCloud 同步 |

正常启用持久化存储时，`data` 结构如下

```json
{
  "aliases": [
    {
      "anonymousId": "abc123",
      "hme": "example@icloud.com",
      "label": "注册邮箱",
      "note": "备注",
      "isActive": true,
      "lastReceivedAt": "2026-12-30T10:20:30Z",
      "lastSyncedAt": "2026-12-31T00:00:00Z"
    }
  ],
  "items": [],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

```bash
curl -G "http://127.0.0.1:8000/v1/aliases" \
  -H "X-API-Key: $HME_API_KEY" \
  --data-urlencode "limit=50" \
  --data-urlencode "status=active" \
  --data-urlencode "search=注册"
```

### GET `/v1/aliases/export.csv`

用途是导出当前账号的全部别名。请求参数没有 Query、Path 或 JSON body。

成功时 `data` 是 CSV 文本字符串，包含 `hme`、`label`、`note`、`forwardToEmail`、`origin`、`isActive` 等列。

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/aliases/export.csv
```

### POST `/v1/aliases`

用途是创建一个新的隐私邮箱别名。

请求 JSON

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `label` | string | 是 | 别名显示名称，去除首尾空白后不能为空 |
| `note` | string | 否 | 备注，默认空字符串 |
| `idempotency_key` / `idempotencyKey` | string | 否 | 幂等键，用于避免重复创建上游别名 |

成功时 `data` 为创建出的别名对象，使用幂等键时可能额外包含 `task_id`。存储写入失败但上游已成功时会带 `storageWarning`。

```bash
curl -X POST "http://127.0.0.1:8000/v1/aliases" \
  -H "X-API-Key: $HME_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"label":"注册邮箱","note":"用于测试","idempotency_key":"create-demo-001"}'
```

### POST `/v1/aliases/batch`

用途是批量启用、停用或删除别名。

请求 JSON

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `ids` / `anonymousIds` / `anonymous_ids` | array[string] 或逗号分隔字符串 | 是 | 别名的 `anonymousId` 列表，不能为空 |
| `action` | string | 是 | `enable`、`disable` 或 `delete` |

成功响应中的 `data` 包含 `action`、`results`、`failed`、`succeeded` 和 `failedCount`。单个别名失败会记录在 `failed`，不会阻止其他别名继续处理。

```bash
curl -X POST "http://127.0.0.1:8000/v1/aliases/batch" \
  -H "X-API-Key: $HME_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"ids":["abc123","def456"],"action":"disable"}'
```

### GET `/v1/aliases/{anonymousId}/summary`

用途是读取一个别名的摘要。

Path 参数 `anonymousId` 是别名唯一标识。

成功响应的 `data` 常见字段包括 `anonymousId`、`accountId`、`hme`、`label`、`note`、`isActive`、`createdAt`、`lastReceivedAt`、`lastSyncedAt` 和 `updatedAt`。

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  "http://127.0.0.1:8000/v1/aliases/abc123/summary"
```

### POST `/v1/aliases/{anonymousId}/disable`

用途是停用一个别名。Path 参数为 `anonymousId`，请求没有 Query 和 JSON body。

成功响应的 `data` 是 iCloud 返回的别名结果对象。若本地存储写入失败，会增加 `storageWarning`。

```bash
curl -X POST -H "X-API-Key: $HME_API_KEY" \
  "http://127.0.0.1:8000/v1/aliases/abc123/disable"
```

### POST `/v1/aliases/{anonymousId}/enable`

用途是启用一个别名。Path 参数为 `anonymousId`，请求没有 Query 和 JSON body。成功响应字段与停用接口相同。

```bash
curl -X POST -H "X-API-Key: $HME_API_KEY" \
  "http://127.0.0.1:8000/v1/aliases/abc123/enable"
```

### POST `/v1/aliases/{anonymousId}/delete`

用途是删除一个别名。Path 参数为 `anonymousId`，请求没有 Query 和 JSON body。成功响应的 `data` 是 iCloud 返回的删除结果对象。

```bash
curl -X POST -H "X-API-Key: $HME_API_KEY" \
  "http://127.0.0.1:8000/v1/aliases/abc123/delete"
```

## 任务

### GET `/v1/tasks`

用途是读取当前账号的后台任务。

Query 参数

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `limit` | integer | `50` | 数量范围 `1` 到 `100` |
| `status` | string | 无 | 按任务状态筛选 |
| `type` / `task_type` | string | 无 | 按任务类型筛选，例如 `alias_create` 或 `session_refresh` |

成功时 `data` 是任务数组。任务对象通常包含 `task_id`、`account_id`、`task_type`、`status`、`idempotency_key`、`attempts`、`created_at`、`updated_at`、`started_at`、`finished_at`、`next_action_at`、`error_code`、`error_message`、`payload` 和 `result`。出于安全考虑不会返回 `claim_token` 和 `lease_expires_at`。

```bash
curl -G "http://127.0.0.1:8000/v1/tasks" \
  -H "X-API-Key: $HME_API_KEY" \
  --data-urlencode "limit=50" \
  --data-urlencode "status=success"
```

### GET `/v1/tasks/{taskId}`

用途是读取单个后台任务。Path 参数 `taskId` 是任务 ID，响应字段与任务列表中的单个任务对象相同。

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  "http://127.0.0.1:8000/v1/tasks/task_0123456789abcdef"
```

## 邮件

### GET `/v1/mail/folders`

用途是读取 iCloud Mail 文件夹列表。请求参数没有 Query、Path 或 JSON body。

成功时 `data` 是数组，每个文件夹对象包含 `guid`、`name`、`role`、`unreadCount` 和 `totalCount`。

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/mail/folders
```

### GET `/v1/mail/messages`

用途是读取文件夹中的邮件摘要。未提供 `folder` 时服务会自动检测收件箱。

Query 参数

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `folder` | string | 自动检测收件箱 | 文件夹 GUID |
| `limit` | integer | `20` | 每页数量，最大 `100` |
| `offset` | integer | `0` | 偏移量 |
| `to` | string | 无 | 按收件地址过滤，服务端最多扫描最近 `300` 封 |

成功响应的 `data` 至少包含 `folder`、`offset`、`total` 和 `messages`。每条邮件摘要包含 `guid`、`from`、`to`、`subject`、`date`、`snippet` 和 `isRead`。使用 `to` 过滤时还会返回 `filteredTo`、`matchedCount`、`scannedCount` 和 `scanComplete`。

```bash
curl -G "http://127.0.0.1:8000/v1/mail/messages" \
  -H "X-API-Key: $HME_API_KEY" \
  --data-urlencode "limit=20" \
  --data-urlencode "folder=folder-guid" \
  --data-urlencode "to=example@icloud.com"
```

### GET `/v1/mail/messages/{guid}`

用途是读取单封邮件的正文和附件元数据。Path 参数 `guid` 是邮件唯一标识。

成功时 `data` 包含邮件摘要字段以及 `textBody`、`htmlBody` 和 `attachments`。附件数组中的字段由 iCloud 返回内容决定，通常包含名称、大小和 MIME 类型等元数据。

```bash
curl -H "X-API-Key: $HME_API_KEY" \
  "http://127.0.0.1:8000/v1/mail/messages/message-guid"
```

## 分页说明

`/v1/aliases` 支持 `offset` 和 `cursor`。当还有下一页时，响应 `meta.next_cursor` 会返回不透明游标。客户端应原样传回该值，不要自行解析。

邮件列表使用 `offset`。任务列表当前只返回最多 `100` 条，不返回 `next_cursor`。

## 调用建议

- 首次使用前先调用 `POST /v1/session/import` 导入浏览器导出的 Session。
- 遇到 `SESSION_MISSING`、`SESSION_EXPIRED` 或 `SESSION_INVALID` 时，需要重新导入 Session。
- `POST /v1/aliases` 建议设置稳定的 `idempotency_key`，这样网络超时后可以安全重试。
- 不要把 cURL、HAR、Cookie 或 API Key 写入日志和前端持久化存储。
