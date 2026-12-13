export const MCP_DOC_KEY = "mcp-api";
export const MCP_DOC_SLUG = "mcp-api";
export const MCP_DOC_LABEL = "MCP接口";
export const MCP_DOC_DESCRIPTION =
  "通过标准 Streamable HTTP MCP 协议，将 AlgoWiki 公开的算法竞赛知识、Trick、补题链接与线下赛事信息一键接入 AI 客户端。";

export const MCP_TOOL_CATALOG = Object.freeze([
  { name: "list_wiki_categories", summary: "Wiki 分类目录" },
  { name: "list_articles", summary: "筛选文章列表" },
  { name: "get_article", summary: "单篇文章全文" },
  { name: "list_trick_terms", summary: "Trick 算法词条" },
  { name: "list_tricks", summary: "筛选 Trick 技巧" },
  { name: "get_random_tricks", summary: "随机抽取 Trick" },
  { name: "list_practice_links", summary: "筛选补题链接" },
  { name: "list_upcoming_competition_schedules", summary: "未结束线下赛事时刻表" },
  { name: "list_competition_notices", summary: "筛选赛事公告" },
  { name: "get_competition_notice", summary: "赛事公告全文" },
  { name: "search_algowiki", summary: "全站统一检索" },
]);

export function resolveMcpEndpointUrl(origin) {
  const normalizedOrigin = String(origin || "").trim().replace(/\/+$/, "");
  if (normalizedOrigin && /^https?:\/\//i.test(normalizedOrigin)) {
    return `${normalizedOrigin}/api/mcp`;
  }
  return "/api/mcp";
}

export function buildMcpClientSnippets(endpointUrl) {
  const url = String(endpointUrl || "/api/mcp").trim() || "/api/mcp";

  const genericJson = JSON.stringify(
    {
      mcpServers: {
        algowiki: {
          url,
        },
      },
    },
    null,
    2,
  );

  const explicitHttpJson = JSON.stringify(
    {
      mcpServers: {
        algowiki: {
          type: "http",
          url,
        },
      },
    },
    null,
    2,
  );

  const curlCommand = [
    `curl -fsS -X POST "${url}" \\`,
    `  -H "Content-Type: application/json" \\`,
    `  -H "Accept: application/json, text/event-stream" \\`,
    `  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'`,
  ].join("\n");

  return [
    {
      id: "generic",
      label: "通用 JSON 配置",
      hint: "适用于 Cursor、Antigravity、Cherry Studio 等支持远程 Streamable HTTP 的客户端。",
      copyLabel: "复制配置",
      code: genericJson,
    },
    {
      id: "explicit-http",
      label: "显式 HTTP 配置",
      hint: "适用于需要显式声明 type 为 http 的 MCP 客户端配置文件。",
      copyLabel: "复制配置",
      code: explicitHttpJson,
    },
    {
      id: "curl",
      label: "curl 自检命令",
      hint: "在终端执行即可直接验证接口连通性并拉取全部 11 个工具定义。",
      copyLabel: "复制命令",
      code: curlCommand,
    },
  ];
}

export const MCP_DOC_FALLBACK_MARKDOWN = `## 接口说明

AlgoWiki 提供内置的**无状态 Streamable HTTP MCP** 公开只读接口（\`/api/mcp\`，同时兼容 \`/api/mcp/\`），可直接接入支持远程 HTTP MCP 的 AI 客户端（如 Cursor、Antigravity、Cherry Studio、Claude 等），无需安装本地脚本，也无需登录账号或申请 API Key。

> 上方卡片已自动识别当前站点域名并生成实时接口地址与客户端配置，点击按钮即可一键复制。

### 协议与安全特性

- **传输协议**：Streamable HTTP（JSON-RPC 2.0 over HTTP \`POST\`，直接返回 \`application/json\`）。
- **兼容版本**：\`2026-07-28\`（无状态 \`server/discover\` + \`_meta\`）及 \`2025-11-25\`、\`2025-06-18\`、\`2025-03-26\`、\`2024-11-05\`（\`initialize\`）。
- **只读公开**：仅暴露站内已发布、已通过审核的公开内容，绝不读取登录态，也不会返回草稿、待审、隐藏或私密数据。
- **无长连接开销**：不提供 SSE 长连接（\`GET\` / \`DELETE\` 按协议规范返回 \`405 Method Not Allowed\`），请求即查即返。
- **默认限流**：按来源 IP 默认限制为 **60 次/分钟**，单次请求体上限 **64 KiB**；列表工具默认分页且单页上限 **50 条**。

## 可用工具清单（11 个只读工具）

| 工具名 | 说明 | 常用筛选参数 |
|---|---|---|
| \`list_wiki_categories\` | 列出公开 Wiki 分类目录与已发布文章数 | \`parent_id\`、\`top_level\`、\`search\` |
| \`list_articles\` | 筛选已发布的 AlgoWiki 文章列表（仅返摘要与元信息） | \`category\`（ID/slug/名称）、\`include_subcategories\`、\`search\`、\`author\`、\`featured\`、\`order\`、\`limit\`、\`offset\` |
| \`get_article\` | 按 \`article_id\` 或 \`slug\` 获取单篇文章完整 Markdown 正文 | \`article_id\`、\`slug\`、\`include_comments\` |
| \`list_trick_terms\` | 列出 Trick 标准算法词条（数学、动态规划、图论等） | \`search\` |
| \`list_tricks\` | 筛选已通过审核的赛时 Trick 技巧 | \`term\`（ID/slug/中文名）、\`search\`、\`author\`、\`order\`、\`include_content\`、\`limit\`、\`offset\` |
| \`get_random_tricks\` | 随机抽取 1~10 条已通过的 Trick（支持先筛选与去重） | \`count\`、\`term\`、\`search\`、\`author\`、\`exclude_ids\` |
| \`list_practice_links\` | 筛选历年 ICPC / CCPC 补题链接 | \`year\`、\`series\`、\`stage\`、\`search\`、\`has_links_only\`、\`order\`、\`limit\`、\`offset\` |
| \`list_upcoming_competition_schedules\` | 获取**未结束**的线下锦标赛时刻表（进行中 + 即将开始） | \`year\`、\`series\`、\`competition_type\`、\`location\`、\`search\`、\`within_days\`、\`limit\`、\`offset\` |
| \`list_competition_notices\` | 筛选公开赛事公告（ICPC / CCPC / 蓝桥杯 / 天梯赛） | \`series\`、\`year\`、\`stage\`、\`search\`、\`order\`、\`limit\`、\`offset\` |
| \`get_competition_notice\` | 获取单篇赛事公告完整 Markdown 正文与关联线下时刻表 | \`notice_id\` |
| \`search_algowiki\` | 跨文章、Trick、赛事公告、线下时刻表、补题链接一次检索 | \`query\`、\`scopes\`、\`unfinished_schedules_only\`、\`limit_per_scope\` |

## 推荐提问示例

接入 AI 客户端后，可以直接这样向 AI 提问：

1. **刷随机 Trick**：「帮我从 AlgoWiki 随机抽 2 条动态规划相关的 Trick，并总结适用场景。」
2. **查补题入口**：「帮我查一下 2025 年 ICPC 区域赛有补题链接的场次。」
3. **查近期线下赛**：「最近 30 天内有哪些还没结束的线下锦标赛？顺便把对应赛事公告重点总结给我。」
4. **查 Wiki 知识**：「在 AlgoWiki 里搜一下 XCPC 赛制介绍相关的文章，读完正文后给我整理一份新手清单。」
`;
