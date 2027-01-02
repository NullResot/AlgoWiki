# AlgoWiki MCP 接入指南

AlgoWiki 提供内置的**无状态 Streamable HTTP MCP 服务端点**，面向公开只读知识与赛事数据，兼容支持 MCP Streamable HTTP 协议的客户端（Cursor、Claude、Antigravity、Cherry Studio 等）。

## 1. 接入地址与协议特点

- **端点地址**：`https://<WWW_DOMAIN>/api/mcp`（同时兼容末尾带斜杠的 `/api/mcp/`）
- **本地开发地址**：`http://127.0.0.1:8001/api/mcp`
- **传输方式**：无状态 Streamable HTTP（JSON-RPC 2.0 over HTTP `POST`，直接返回 `application/json`）
- **支持协议版本**：`2026-07-28`（无状态 `server/discover` + `_meta`）以及向后兼容 `2025-11-25`、`2025-06-18`、`2025-03-26`、`2024-11-05`（`initialize` 握手）
- **安全边界**：
  - 严格公开只读，不读取登录 Cookie/Token，不会泄露草稿、隐藏、待审、已驳回或私密数据；
  - 不保持 SSE 长连接（`GET` / `DELETE` 按规范返回 `405 Method Not Allowed`），避免占用同步 Gunicorn worker；
  - 响应头附带 `Cache-Control: no-store`，避免 CDN 误缓存 JSON-RPC 响应；
  - 默认应用层按 IP 限流 `THROTTLE_MCP=60/min`，Nginx 边缘层同步限制 `60r/m`（`burst=20`）与请求体大小上限（`128k` / 应用层 `64 KiB`）。

## 2. 可用工具清单（11 个只读工具）

| 工具名 | 作用 | 主要筛选参数 |
|---|---|---|
| `list_wiki_categories` | 获取公开 Wiki 分类目录与已发布文章数 | `parent_id`, `top_level`, `search` |
| `list_articles` | 筛选已发布的 AlgoWiki 文章列表（返回摘要与元信息，不含全文） | `category`（ID/slug/名称）, `include_subcategories`, `search`, `author`, `featured`, `order`, `limit`, `offset` |
| `get_article` | 获取单篇已发布文章的完整 Markdown 正文 | `article_id` 或 `slug`, `include_comments` |
| `list_trick_terms` | 获取 Trick 标准算法词条标签与已通过条数 | `search` |
| `list_tricks` | 筛选已通过审核的竞赛技巧 | `term`（ID/slug/中文名）, `search`, `author`, `order`, `include_content`, `limit`, `offset` |
| `get_random_tricks` | 随机抽取 1~10 条已通过的 Trick（支持先筛选、排除已读） | `count`, `term`, `search`, `author`, `exclude_ids` |
| `list_practice_links` | 筛选历年 ICPC / CCPC 赛事资料 | `year`, `series`, `stage`, `search`, `reference`, `has_links_only`, `order`, `limit`, `offset` |
| `list_upcoming_competition_schedules` | 获取**未结束**的线下赛程（进行中 + 即将开始） | `year`, `series`, `competition_type`, `location`, `search`, `within_days`, `limit`, `offset` |
| `list_competition_notices` | 筛选公开赛事公告列表（ICPC / CCPC / 蓝桥杯 / 天梯赛） | `series`, `year`, `stage`, `search`, `order`, `limit`, `offset` |
| `get_competition_notice` | 获取单篇公开赛事公告完整 Markdown 正文与关联时刻表 | `notice_id` |
| `search_algowiki` | 检索 Wiki、竞赛技巧、赛事公告、线下赛程和往届资料 | `query`, `scopes`, `unfinished_schedules_only`, `limit_per_scope` |

在 `list_practice_links` 中使用 `search`，或在 `search_algowiki` 中使用 `query` 并指定范围 `practice_links`，均可查找「2025 沈阳」等场次。`short_name` 保留原简称，`display_name` 适合显示。外部资料地址在 `practice_links` 中，有 `supplement_source` 时可据此核对来源。题库可能要求登录或加入团队。工具只读，不能代表使用者报名或加入团队。

`reference` 取值为 `standings`、`report`、`review`。返回的同名对象分别表示榜单、报道或待核对依据。榜单也可能包含 `report` 附加出处。这些内容与原有的 `practice_links` 分开，待核对记录不能用来证明某场比赛确实举办。

## 3. 客户端配置示例

### 通用 Streamable HTTP 配置（Cursor / Antigravity / Cherry Studio 等）

```json
{
  "mcpServers": {
    "algowiki": {
      "url": "https://<WWW_DOMAIN>/api/mcp"
    }
  }
}
```

部分客户端需要显式标注传输类型时，可填写 `"type": "http"` 或 `"transport": "streamable-http"`：

```json
{
  "mcpServers": {
    "algowiki": {
      "type": "http",
      "url": "https://<WWW_DOMAIN>/api/mcp"
    }
  }
}
```

## 4. 命令行自检（curl）

1. 初始化握手：

```bash
curl -fsS -X POST "https://<WWW_DOMAIN>/api/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl-check","version":"1.0.0"}}}'
```

2. 查看工具列表：

```bash
curl -fsS -X POST "https://<WWW_DOMAIN>/api/mcp" \
  -H "Content-Type: application/json" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

3. 随机抽取 1 条动态规划 Trick：

```bash
curl -fsS -X POST "https://<WWW_DOMAIN>/api/mcp" \
  -H "Content-Type: application/json" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_random_tricks","arguments":{"term":"动态规划","count":1}}}'
```

4. 查询未结束的线下赛事时刻表：

```bash
curl -fsS -X POST "https://<WWW_DOMAIN>/api/mcp" \
  -H "Content-Type: application/json" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  -d '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"list_upcoming_competition_schedules","arguments":{"limit":10}}}'
```

## 5. 上线与运维核对项

- 确认 `PUBLIC_SITE_URL=https://<WWW_DOMAIN>` 已配置，以便 MCP 返回的每条记录都带完整可点击链接；
- 确认 `deploy/nginx.algowiki.conf`（或 `deploy/nginx.test.algowiki.conf`）中的 `algowiki_mcp` 限流块已同步并执行 `nginx -t && systemctl reload nginx`；
- 确认 CDN 对 `/api/*`（包含 `/api/mcp`）不开启强缓存。
