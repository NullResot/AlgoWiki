# AlgoWiki API 手册

本文面向需要调用 AlgoWiki 数据接口的开发者，说明当前项目已有 API 的访问方式、权限边界、分页格式和主要接口。

> 说明：本文依据当前代码中的 `backend/wiki/urls.py`、`backend/wiki/views.py` 和序列化字段整理。现阶段这些接口主要服务 AlgoWiki 前端和管理后台，本文不是正式对外开放 API 的承诺，也不包含任何服务器地址、密钥、账号、真实域名或隐私数据。对外长期开放前，建议先增加 `/api/v1/`、访问令牌管理、调用频率说明和兼容性策略。

## 1. 基础约定

### 1.1 请求地址

所有业务接口统一以 `/api/` 为前缀：

```text
https://<ALGOWIKI_DOMAIN>/api/<resource>/
```

示例：

```http
GET /api/competition-schedules/?year=2026&order=desc
```

### 1.2 数据格式

- 请求体：`application/json`，图片上传等接口使用 `multipart/form-data`。
- 返回体：JSON。
- 时间：ISO 8601 字符串，例如 `2026-06-18T18:53:06+08:00`。
- 日期：`YYYY-MM-DD`，例如 `2026-06-18`。

### 1.3 认证方式

需要登录的接口使用 Token 认证：

```http
Authorization: Token <token>
```

Token 由登录接口返回：

```http
POST /api/auth/login/
```

当前项目使用带过期时间的 Token 认证，默认有效期由服务端环境配置控制，当前配置默认值为 168 小时。

### 1.4 分页格式

列表接口默认每页 20 条。分页响应通常如下：

```json
{
  "count": 123,
  "next": "https://example.com/api/competition-schedules/?page=2",
  "previous": null,
  "results": []
}
```

常用参数：

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `page` | integer | 页码，从 1 开始 |

### 1.5 权限标记

本文使用以下权限标记：

| 标记 | 含义 |
| --- | --- |
| 公开 | 未登录也可读取 |
| 登录 | 需要登录且未被封禁 |
| 学校用户 | 学校用户、管理员或超级管理员可操作 |
| 管理员 | 管理员或超级管理员可操作 |
| 超级管理员 | 仅超级管理员可操作 |

### 1.6 常见错误

| HTTP 状态码 | 含义 |
| --- | --- |
| `400` | 请求参数格式错误或业务校验失败 |
| `401` | 未登录或 Token 无效 |
| `403` | 已登录但权限不足、账号被封禁或验证码不通过 |
| `404` | 资源不存在或当前用户不可见 |
| `429` | 请求过于频繁 |
| `500` | 服务端异常 |

错误响应通常包含 `detail` 字段：

```json
{
  "detail": "Authentication credentials were not provided."
}
```

表单校验错误可能按字段返回：

```json
{
  "title": ["This field is required."]
}
```

### 1.7 安全边界

本文只记录接口形态和权限边界，不应写入以下内容：

- 服务器 IP、SSH 用户名、数据库地址、镜像仓库真实地址。
- `.env` 中的任何配置值。
- AccessKey、Secret、Token、密码、短信服务密钥、对象存储密钥。
- 真实用户的手机号、邮箱、实名信息、身份证件信息。
- 删除内容归档、审核日志、安全日志中的真实内容。

对第三方开放时，只建议开放公开内容的只读接口，例如赛事日程、赛事公告、补题链接、Wiki 已发布文章、公告、友情链接和团队成员。账户、验证码、手机号验证、实名、管理后台、审计日志、删除归档、图片上传、AI 管理配置等接口默认不对第三方开放。

## 2. 赛事专区 API

赛事资料包括赛事公告、线下赛程、历年赛事、线上赛历和栏目菜单。

### 2.1 赛事公告列表

```http
GET /api/competition-notices/
```

游客可以阅读已公开的公告。普通账号登录后可以投稿或建议修订，由管理员审核。高校和管理账号可直接维护赛事内容。

列表提供 ICPC、CCPC、蓝桥杯、天梯赛等赛事公告。目录模式只传输公告编号、标题、赛事分类、年份、发布时间、状态和录入者。需要阅读或修改时，先取对应编号的完整详情。省略 `view` 仍返回原有完整数据。

请求参数：

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `series` | string | 否 | 赛事系列，例如 `icpc`、`ccpc`、`lanqiao`、`tianti` |
| `year` | integer | 否 | 年份 |
| `stage` | string | 否 | 阶段，例如 `regional`、`invitational`、`provincial`、`network`、`national`、`popular`、`standard`、`general` |
| `search` | string | 否 | 按标题和正文搜索 |
| `view` | string | 否 | `outline` 仅在列表请求生效，省略正文、审核批注和贡献明细 |
| `page_size` | integer | 否 | 每页条数，最多 100 |
| `order` | string | 否 | `oldest` 表示从旧到新，默认从新到旧 |
| `page` | integer | 否 | 页码 |

主要返回字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 公告 ID |
| `title` | string | 公告标题 |
| `content_md` | string | Markdown 正文 |
| `series` | string | 赛事系列 |
| `series_label` | string | 系列展示名 |
| `year` | integer | 年份 |
| `stage` | string | 阶段 |
| `stage_label` | string | 阶段展示名 |
| `is_visible` | boolean | 是否前台可见 |
| `status` | string | 审核状态，公开读取通常只返回 `approved` |
| `published_at` | string | 发布时间 |
| `created_by` | object | 创建者公开信息 |
| `updated_by` | object | 最近编辑者公开信息 |
| `contributors` | array | 贡献者信息 |
| `created_at` | string | 创建时间 |
| `updated_at` | string | 更新时间 |

示例：

```http
GET /api/competition-notices/?series=icpc&year=2026&stage=regional
```

### 2.2 赛事公告详情

```http
GET /api/competition-notices/{id}/
```

权限：公开读取。

用途：根据公告 ID 获取完整公告内容。

示例：

```http
GET /api/competition-notices/12/
```

### 2.3 赛事公告分类信息

```http
GET /api/competition-notices/taxonomy/
```

权限：公开读取。

用途：获取赛事公告的系列、年份和阶段聚合信息，适合生成筛选器。

返回结构：

```json
{
  "series": []
}
```

### 2.4 锦标赛日程列表

```http
GET /api/competition-schedules/
```

权限：公开读取。创建、修改、删除需要赛事内容编辑权限；审核需要管理员。

用途：获取锦标赛、区域赛、省赛、邀请赛等赛事日程。

请求参数：

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` 或 `schedule` | integer | 否 | 按日程 ID 精确查询 |
| `year` | integer | 否 | 按开始日期年份筛选 |
| `competition_type` | string | 否 | 按比赛类型模糊搜索 |
| `series` | string | 否 | 按关联公告系列筛选 |
| `order` | string | 否 | `desc` 表示从新到旧，默认从旧到新 |
| `page` | integer | 否 | 页码 |

主要返回字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 日程 ID |
| `event_date` | string | 开始日期 |
| `end_date` | string | 结束日期 |
| `competition_time_range` | string | 比赛时间段 |
| `competition_type` | string | 比赛类型或名称 |
| `location` | string | 地点 |
| `qq_group` | string | QQ 群信息 |
| `announcement` | integer | 关联公告 ID |
| `announcement_title` | string | 关联公告标题 |
| `announcement_series` | string | 关联公告系列 |
| `announcement_year` | integer | 关联公告年份 |
| `announcement_stage` | string | 关联公告阶段 |
| `status` | string | 审核状态 |
| `is_past` | boolean | 是否已经结束 |
| `contributors` | array | 贡献者信息 |
| `created_at` | string | 创建时间 |
| `updated_at` | string | 更新时间 |

示例：

```http
GET /api/competition-schedules/?year=2026&series=icpc&order=desc
```

### 2.5 锦标赛日程详情

```http
GET /api/competition-schedules/{id}/
```

权限：公开读取。

### 2.6 锦标赛日程年份

```http
GET /api/competition-schedules/years/
```

权限：公开读取。

用途：获取已有日程年份，适合前端年份筛选器。

### 2.7 历年赛事资料列表

```http
GET /api/competition-practice-links/
```

权限：公开读取。

获取历年赛事的来源、日期、成绩、校方报道与平台资料。

站内资料列表使用 `GET /api/competition-practice-links/?view=reader`。保留来源、原始编辑字段、展示补充和分页，省略 `series_label`、`stage_label`、`display_order`、`created_at`、`updated_at`、`created_by`、`updated_by` 和 `contributors`。读者展开录入者时单独读取 `GET /api/competition-practice-links/contributors/`。省略 `view`、使用其他值或读取详情均返回原来的完整字段。

主要返回字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 记录 ID |
| `source_key` | string | 来源键 |
| `year` | integer | 年份 |
| `series` | string | 赛事系列 |
| `series_label` | string | 系列展示名 |
| `stage` | string | 阶段 |
| `stage_label` | string | 阶段展示名 |
| `short_name` | string | 简称 |
| `official_name` | string | 官方名称 |
| `official_url` | string | 官方链接 |
| `event_date` | string | 比赛日期 |
| `event_date_text` | string | 日期文本 |
| `organizer` | string | 主办方 |
| `practice_links` | array | 结构化补题链接 |
| `practice_links_note` | string | 链接备注 |
| `practice_links_text` | string | 原始链接和备注，供编辑 |
| `practice_display` | object 或 null | 展示补充。存在时取 `links` 和 `note`，可选 `title` 为可读短标题，`source_url` 为补充题库的核对页 |
| `display_order` | integer | 展示顺序 |
| `contributors` | array | 贡献者 |

列表可组合 `search`、`year`、`series`、`stage`、`has_links=1`、`page` 和 `page_size`。筛选发生在分页前，`count` 按资料记录计数。用 `practice` 可只读指定 ID。客户端折叠同场资料不改变原始记录及其归属。登录后的 `GET /api/training/progress/` 保留原简称 `short_name`，另提供 `display_name` 供赛事收藏列表使用。返回的 `practice_display` 为空时使用原字段。不要将补充数据写回编辑表单。见[赛站、年份及入口核对说明](research/practice-sources.md)。

用 `reference=standings`、`report` 或 `review` 分别筛选成绩榜、报道和待核对记录。可与年份、赛站、系列、赛制和分页组合。一个场次可同时符合两种资料来源。`practice_display.reference` 可含 `kind`、`url`、`label`、`explanation` 和 `checked_on`，榜单的补充报道在 `report` 内。标为 `review` 的链接仅作核对依据。原有 `has_links=1` 仍只筛选平台链接。详见[出处与日期核对](research/contest-references.md)。

可用 `progress=saved` 筛选登录账号收藏的赛事资料。旧版进度接口继续保留原始数据，导入结果同时提供按编号的 `confirmed` 和带来源键的 `confirmed_items`，用户界面仅提供收藏和取消，不推断题目状态。

### 2.8 历年赛事资料详情

```http
GET /api/competition-practice-links/{id}/
```

权限：公开读取。

### 2.9 赛事资料投稿与审核

```http
GET /api/competition-practice-proposals/
POST /api/competition-practice-proposals/
```

登录用户可提交新场次或为已发布场次提出修改申请。修改使用原始投稿字段，`target_entry` 指向原记录。新增时该值为空。投稿人可以读取自己的申请。个人中心使用下列接口。

```http
GET /api/me/competition-practice-proposals/
GET /api/me/competition-history/
```

第二个接口按本人账号返回 `practice`、`notices` 和 `schedules`。资料已通过且场次仍存在时，`practice[].published_entry` 包含 `id` 和 `source_key`，否则为 `null`。站内通知的 `/profile/learning?proposal=<申请编号>` 只在自己的投稿中定位，不会读取其他人的申请。

```http
GET /api/competition-practice-proposals/?view=review&status=pending&page=1
POST /api/competition-practice-proposals/{id}/approve/
POST /api/competition-practice-proposals/{id}/reject/
```

管理员按页看待审记录。仅管理员申请 `view=review` 列表时附带当前资料 `current_entry` 和版本标识 `review_version`。对照的是打开列表时的已发布内容，不能据此推断历史审批时的原文。没有对应已发布记录时，通过操作将新增一条资料。

审核请求按原样回传 `review_version` 和可选的 `review_note`。处理时锁定投稿和目标资料。若已更新或原目标已移除，版本不符会返回 HTTP 409，未作出审核决定。重新读取后由审核人再次确认。旧客户端省略版本标识时沿用原有行为，仍需审核权限且申请必须处于待审状态。

### 2.10 比赛日历

```http
GET /api/competition-calendar/
GET /api/competition-calendar/{id}/
```

权限：公开读取。

用途：获取日历事件，适合外部日历页或聚合展示。

### 2.11 赛事专区菜单

```http
GET /api/competition-zone-sections/
GET /api/competition-zone-sections/{id}/
```

权限：公开读取。管理操作需要管理员。

用途：获取赛事专区的子页面、菜单显示顺序和可见性。

## 3. 公告 API

### 3.1 公告列表

```http
GET /api/announcements/
```

权限：公开读取。创建、编辑、删除、发布、撤回、归档需要管理员。

请求参数：

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `page` | integer | 页码 |
| `all` | string | 管理员传 `1` 可查看草稿、撤回和归档公告 |

主要返回字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 公告 ID |
| `title` | string | 标题 |
| `summary` | string | 摘要 |
| `content_md` | string | Markdown 正文 |
| `level` | string | `emergency`、`important`、`normal`、`low` |
| `target_audience` | string | `all`、`logged_in`、`school`、`admin` |
| `priority` | integer | 优先级 |
| `show_on_home` | boolean | 是否显示在首页 |
| `show_in_list` | boolean | 是否显示在公告页 |
| `show_as_popup` | boolean | 是否弹窗 |
| `show_as_banner` | boolean | 是否顶部横幅 |
| `requires_ack` | boolean | 是否要求用户确认 |
| `status` | string | `published`、`scheduled`、`draft`、`withdrawn`、`expired`、`archived` |

### 3.2 公告辅助接口

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/api/announcements/published-history/` | 公开 | 首页公告历史 |
| `GET` | `/api/announcements/banner/` | 公开 | 当前顶部横幅公告 |
| `GET` | `/api/announcements/popup-candidate/` | 公开 | 当前弹窗候选公告 |
| `GET` | `/api/announcements/unread/` | 登录 | 当前用户未读弹窗公告 |
| `POST` | `/api/announcements/{id}/acknowledge/` | 登录 | 标记已读或已确认 |
| `POST` | `/api/announcements/{id}/publish/` | 管理员 | 发布公告 |
| `POST` | `/api/announcements/{id}/withdraw/` | 管理员 | 撤回公告 |
| `POST` | `/api/announcements/{id}/archive/` | 管理员 | 归档公告 |
| `POST` | `/api/announcements/{id}/restore-archive/` | 管理员 | 恢复归档公告 |
| `GET` | `/api/announcements/stats/` | 管理员 | 公告统计 |

## 4. 竞赛 Wiki API

### 4.1 分类

```http
GET /api/categories/
GET /api/categories/{id}/
```

权限：公开读取。创建、修改、删除、移动需要管理员。

常用参数：

| 参数 | 说明 |
| --- | --- |
| `top_level=1` | 仅获取顶级分类 |
| `parent=<id>` | 获取某个父分类下的子分类 |
| `include_hidden=1` | 管理员查看隐藏分类 |

### 4.2 文章

```http
GET /api/articles/
GET /api/articles/{id}/
```

已发布文章支持公开阅读。创建和编辑需要登录，发布和批量审核需要相应权限。

文章详情中的 `can_share` 表示文章已发布且所在分类可见。客户端据此显示复制按钮。链接预览会按匿名访问条件重新核对。术语链接只携带文章编号和来自公开原文的词条。参见[分享与公开收录](research/public-sharing.md)。

常用参数：

| 参数 | 说明 |
| --- | --- |
| `category=<id 或 slug>` | 按分类筛选 |
| `search=<keyword>` | 搜索标题和摘要 |
| `featured=1` | 仅精选文章 |
| `order=created_newest` | 按创建时间倒序 |
| `order=updated_newest` | 按更新时间倒序 |

相关接口：

| 路径 | 说明 |
| --- | --- |
| `/api/comments/` | 文章评论 |
| `/api/revisions/` | 文章修订提案 |
| `/api/issues/` | 工单或反馈 |

## 5. Trick API

```http
GET /api/tricks/
GET /api/tricks/{id}/
GET /api/trick-terms/
GET /api/trick-terms/{id}/
```

权限：Trick 列表和详情公开读取；创建、点赞、点踩、编辑、删除需要登录；审核需要管理员。

常用参数：

| 参数 | 说明 |
| --- | --- |
| `status=approved` | 状态筛选，非管理员只能查看自己有权限的状态 |
| `search=<keyword>` | 搜索标题、正文和关键词 |
| `term=<id>` | 按术语 ID 筛选 |
| `term_slug=<slug>` | 按术语 slug 筛选 |
| `order=likes_desc` | 按点赞数排序 |
| `order=created_newest` | 按创建时间倒序 |

相关动作：

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| `POST` | `/api/tricks/{id}/like/` | 登录 | 点赞 |
| `POST` | `/api/tricks/{id}/unlike/` | 登录 | 取消点赞 |
| `POST` | `/api/tricks/{id}/downvote/` | 登录 | 点踩 |
| `POST` | `/api/tricks/{id}/undownvote/` | 登录 | 取消点踩 |

## 6. 高校问卷调研 API

### 6.1 学校列表

```http
GET /api/school-survey-schools/
```

权限：公开读取。管理员可新增学校。

请求参数：

| 参数 | 说明 |
| --- | --- |
| `search=<keyword>` | 搜索学校名称、缩写、省份或城市 |

主要返回字段：

| 字段 | 说明 |
| --- | --- |
| `id` | 学校 ID |
| `name` | 学校名称 |
| `abbreviation` | 缩写 |
| `province` | 省份 |
| `city` | 城市 |
| `school_type` | 学校类型 |
| `logo_url` | 校徽链接 |
| `submissions_count` | 已提交问卷数 |
| `latest_submitted_at` | 最近提交时间 |

排序规则：默认先按已提交问卷数从大到小，再按缩写、学校名称和 ID 排序。

### 6.2 问卷提交

```http
GET /api/school-survey-submissions/
POST /api/school-survey-submissions/
GET /api/school-survey-submissions/{id}/
PATCH /api/school-survey-submissions/{id}/
DELETE /api/school-survey-submissions/{id}/
```

权限：需要登录。普通用户可查看已提交问卷和自己的草稿；管理员可查看全部。

常用参数：

| 参数 | 说明 |
| --- | --- |
| `school=<id>` | 按学校筛选 |
| `status=draft` 或 `submitted` | 按状态筛选 |
| `mine=1` | 只看当前用户自己的问卷 |

隐私说明：公开或普通登录用户读取已提交问卷时，私密字段会脱敏；只有提交者本人和管理员可查看完整私密信息。

## 7. 动态社区 API

动态社区接口主要服务站内朋友圈功能，不建议作为公开数据源直接开放。

| 路径 | 权限 | 说明 |
| --- | --- | --- |
| `/api/moments/` | 登录 | 动态列表、发布、删除、恢复、精选等 |
| `/api/moment-images/` | 登录 | 动态图片 |
| `/api/moment-comments/` | 登录 | 动态评论 |
| `/api/moment-reports/` | 登录 | 举报 |
| `/api/moment-settings/` | 管理员 | 动态功能开关和限制 |
| `/api/moment-restrictions/` | 管理员 | 用户限制 |
| `/api/moment-audit-logs/` | 管理员 | 审计日志 |
| `/api/moments/overview/` | 管理员 | 动态管理概览 |

## 8. AI 助手 API

```http
GET /api/assistant/config/
POST /api/assistant/chat/
```

权限：配置接口公开读取；对话接口按服务端配置进行限流。当前 AI 助手对话不走 Cloudflare Turnstile 验证。

请求示例：

```http
POST /api/assistant/chat/
Content-Type: application/json

{
  "message": "如何学习动态规划？",
  "session_id": "optional-session-id"
}
```

## 9. 账户与个人中心内部 API

本节接口涉及账号、邮箱、手机号、登录态或个人安全信息，仅供站内前端使用，不建议作为第三方开放 API。

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register-email-code/` | 公开 | 注册邮箱验证码 |
| `POST` | `/api/auth/register/` | 公开 | 注册 |
| `POST` | `/api/auth/login/` | 公开 | 登录，支持用户名、邮箱、手机号 |
| `POST` | `/api/auth/logout/` | 登录 | 登出 |
| `GET` | `/api/me/` | 登录 | 当前用户信息 |
| `PATCH` | `/api/me/` | 登录 | 修改个人资料 |
| `POST` | `/api/me/cancel-account/` | 登录 | 注销账户 |
| `GET` | `/api/me/tricks/` | 登录 | 我的 Trick |
| `GET` | `/api/me/trick-contribution/` | 登录 | Trick 贡献统计 |
| `GET` | `/api/me/competition-notices/` | 登录 | 我的赛事公告 |
| `GET` | `/api/me/events/` | 登录 | 我的操作事件 |
| `GET` | `/api/me/security-events/` | 登录 | 我的安全事件 |
| `GET` | `/api/me/security-summary/` | 登录 | 安全摘要 |

手机号验证内部接口：

```http
GET /api/phone-verifications/
POST /api/phone-verifications/start/
POST /api/phone-verifications/check/
```

## 10. 搜索、首页和通用内容 API

| 路径 | 权限 | 说明 |
| --- | --- | --- |
| `/api/search/` | 公开 | 全站搜索 |
| `/api/announcements/reader/` | 按受众 | 当前横幅和弹窗候选。首页附带 `home=1`，额外返回最多三条首页新闻摘要。 |
| `/api/home/summary/` | 公开 | 首页摘要 |
| `/api/friendly-links/` | 公开 | 友情链接 |
| `/api/team-members/` | 公开 | 贡献者和团队成员 |
| `/api/pages/` | 按页面访问级别 | 文档扩展页 |
| `/api/document-page-sections/` | 公开 | 文档页侧边栏结构 |
| `/api/header-nav/` | 公开 | 顶部导航 |
| `/api/uploads/image/` | 登录 | 通用图片上传 |
| `/api/health/` | 公开 | 健康检查 |
| `/api/captcha/config/` | 公开 | 验证码公开配置 |

### 10.1 全站搜索与分类翻页

`GET /api/search/?q=VP&limit=8` 返回 `groups` 和可空的 `quick_answer`。术语释义来自可见分类内已发布的文章。站内指引提供固定的站内入口。两者都含 `kind`、`title`、`text`、`url`，术语另含文章来源 `source`。受限分类只能由有相应权限的用户检索。

明确询问线上比赛时间时，`quick_answer.kind` 可为 `calendar`。例如 `ABC491`、`今晚 ABC 几点开始` 和 `CF Round 1145`。答案含 `title`、`text`、`url`、`notice` 和最多三条 `events`。每场有站内编号、完整赛名、平台标识、时区明确的 `start_time` 与 `end_time`、站内定位地址 `url` 和外部来源 `official_url`。只有一个结果时，答案链接直接定位到这场比赛。未收录时以空数组和提示说明，不把相似编号当成结果。

时间问句和缺失编号可只返回快捷答复和空的 `groups`。普通检索的 `competition_calendar` 项在 `meta` 中给出起止时间。页面统一显示北京时间。用户在赛历上选择参考当前比赛时，助手的 `current_path` 可以携带站内 `event` 编号。公开资料助手会重新读取可见赛程，并返回单场链接。详见[赛程问答](research/calendar-answers.md)。

每组每次最多返回 12 条记录。继续查看时，保留原查询词，指定 `scope` 为该组的 `key`，传入上一批返回的 `next_cursor` 作为 `cursor`。游标必须按查询参数编码。只向对应分类追加结果，收到空游标时结束。更换搜索词后丢弃之前的游标。

当 `count_is_lower_bound` 或 `total_is_lower_bound` 为真时，数量仅为下界。翻页可能与内容发布同时发生，客户端按 `type` 和 `id` 联合去重。错误游标或过于复杂的检索返回 HTTP 400。超过普通关键词限制的口语问句若能精确命中公开词条，只返回 `quick_answer` 和空的 `groups`，不将长句送入各分类检索。频率受限时依据 HTTP 429 的 `Retry-After` 提示重试。

### 10.2 公告读取

公告整合接口返回 `candidate` 和 `banner`。未命中时字段值为 `null`。带 `home=1` 时另有 `news` 数组，只包含编号、标题、级别和发布时间。沿用当前账号的受众范围、发布时间窗口、撤回、归档和已读规则。响应禁止共享缓存，读取不会写入确认记录。既有分项读取和确认接口继续可用。

## 11. 管理与审计 API

以下接口不建议对第三方开放，仅供站内后台使用。

| 路径 | 权限 | 说明 |
| --- | --- | --- |
| `/api/users/` | 管理员 | 用户管理 |
| `/api/notifications/` | 登录 | 站内通知 |
| `/api/deleted-content-archives/` | 管理员 | 删除内容归档 |
| `/api/events/` | 管理员 | 操作日志 |
| `/api/security-logs/` | 管理员 | 安全日志 |
| `/api/captcha-audit-logs/` | 管理员 | 验证码审计日志 |
| `/api/admin/overview/` | 管理员 | 管理概览 |
| `/api/site-visits/stats/` | 超级管理员 | 访问量统计 |
| `/api/assistant-configs/` | 管理员 | AI 助手配置 |
| `/api/ai-moderation-configs/` | 管理员 | AI 审核配置 |
| `/api/ai-moderation-records/` | 管理员 | AI 审核记录 |
| `/api/gallery-folders/` | 管理员 | 图库文件夹 |
| `/api/gallery-images/` | 管理员 | 图库图片 |

## 12. 对外开放成本与风险

开放 API 不一定立刻产生固定费用，但会增加服务器、带宽、数据库、缓存、日志和运维成本。成本大小取决于调用量、缓存策略和是否允许批量抓取。

可能增加的开销：

| 类型 | 说明 |
| --- | --- |
| 带宽 | 高频读取赛事列表、Wiki 正文、图片链接会消耗公网流量。 |
| 服务器 CPU 和内存 | 搜索、分页、复杂筛选会增加 Django 和数据库负载。 |
| 数据库 | 大量列表查询会增加 MySQL 连接数和查询压力。 |
| 日志存储 | API 访问日志、安全日志、限流日志会占用磁盘。 |
| CDN | 如果 API 或静态资源经 CDN，访问量上升会增加流量费用。 |
| 安全运维 | 需要处理爬虫、滥用、撞库、刷接口和异常流量。 |

降低成本的建议：

1. 优先只开放只读公开数据。
2. 对外 API 单独加 `/api/v1/`，不要直接承诺内部接口长期兼容。
3. 增加独立只读 Token，不复用站内登录 Token。
4. 对第三方调用设置按 IP 和 Token 的频率限制。
5. 对赛事公告、日程、补题链接等低频变化数据使用缓存。
6. 禁止第三方调用上传、验证码、登录、手机号验证、实名、管理和审计接口。
7. 对大列表限制最大分页深度，必要时提供增量同步字段。
8. 明确版权、缓存周期、署名要求和禁止批量抓取条款。

如果要把 AlgoWiki API 正式提供给他人，建议先完成以下工程工作：

1. 增加 `/api/v1/` 版本前缀，避免未来内部接口调整影响第三方。
2. 为外部调用方提供独立只读 Token，不复用站内用户登录 Token。
3. 为公开数据接口增加稳定字段说明和废弃策略。
4. 为第三方调用设置独立限流，例如按 IP 或 Token 限制 QPS 和每日总量。
5. 提供 OpenAPI JSON 或 Swagger 页面。
6. 明确版权、缓存周期、署名要求和禁止批量抓取条款。
7. 对手机号、邮箱、实名、问卷私密字段、删除归档等接口保持默认不可开放。

## 13. 变更记录

| 日期 | 说明 |
| --- | --- |
| 2026-06-18 | 初版 API 手册，整理当前站内路由、权限和赛事专区主要接口。 |

## 社区签到和旧入口

- 登录后调用 `POST /api/pulse/check-in/` 记录北京时间当天的签到。请求无需用户标识，不增加做题积分。重复请求不改变首次签到时间。
- `GET /api/pulse/today/` 的个人进度来自当天讨论、投票和签到。原 `challenge_completed` 字段继续反映历史记录，不根据签到推断。
- 已停止新增代码验证绑定、分配编程题和换题。对应的 `/api/pulse/codeforces/bind/start/`、`/api/pulse/challenges/choose/` 与 `/api/pulse/challenges/reroll/` 对已认证用户返回 410。历史绑定可以解除，未到期的存量记录仍能由本人核对。个人数据的 `pending_makeups` 列出本人有效的待核对项，`pending_makeup` 兼容旧客户端。
- `POST /api/pulse/makeups/` 在核对补签卡余额后直接恢复所选日期的签到。普通补签不产生额外积分，超级补签保留原有积分。旧记录和余额没有批量改写。
