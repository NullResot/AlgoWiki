const DEMO_AUTHOR = {
  id: "demo-author-resot",
  username: "NullResot",
  role: "admin",
  school_name: "AlgoWiki Lab",
  avatar_url: "",
  bio: "Demo author for local theme verification.",
  date_joined: "2026-03-01T08:00:00+08:00",
};

export const DEMO_WIKI_CATEGORY = {
  id: "demo-theme-preview",
  name: "图论基础",
  slug: "theme-preview",
  description: "开发环境下用于验收 Markdown、表格、代码块与目录表现的演示分类。",
  parent: null,
  parent_name: "",
  order: 10,
  moderation_scope: "public",
  is_visible: true,
  created_at: "2026-03-25T09:00:00+08:00",
  updated_at: "2026-03-25T09:00:00+08:00",
};

const DEMO_ARTICLE_MARKDOWN = `
## 最短路径问题

给定一张带权图，求从起点到其他顶点的最小距离。首页的交互示例使用 Dijkstra 算法。

### 算法选择

| 算法 | 适用条件 | 时间复杂度 |
| --- | --- | --- |
| BFS | 每条边权重为 1 | O(V + E) |
| Dijkstra（索引堆） | 边权非负 | O((V + E) log V) |
| Bellman-Ford | 可含负权边 | O(VE) |

### 松弛操作

如果经过顶点 u 能得到更短的路线，就更新到 v 的距离。

\`\`\`cpp
if (dist[u] != INF && dist[u] + w < dist[v]) {
    dist[v] = dist[u] + w;
    prev[v] = u;
}
\`\`\`

## 手算示例

从 A 出发，先记录相邻顶点的距离，再依次处理距离最小的未确定顶点。

### 初始状态

起点 A 的距离是 0，其他顶点的距离是无穷大。处理 A 后，B 的距离为 2，C 的距离为 5。

### 更新距离

处理 B 后，到 D 的距离为 3。再处理 D，到 F 的距离为 5，到 E 的距离为 6。

### 还原路径

从 G 沿前驱回溯，依次得到 G、F、D、B、A。反转后得到最短路 A → B → D → F → G，总距离为 6。

## 常见错误

> Dijkstra 要求边权非负。遇到负权边时，应重新选择算法。
`.trim();

export function buildDemoWikiArticle(category = DEMO_WIKI_CATEGORY) {
  const normalizedCategory = category || DEMO_WIKI_CATEGORY;
  return {
    id: "demo-theme-article",
    slug: "demo-theme-article",
    title: "Dijkstra 最短路",
    summary: "从带权图出发，理解松弛操作和路径还原。",
    content_md: DEMO_ARTICLE_MARKDOWN,
    category: normalizedCategory.id,
    category_name: normalizedCategory.name,
    author: DEMO_AUTHOR,
    status: "published",
    is_featured: false,
    is_locked: false,
    allow_comments: true,
    view_count: 0,
    published_at: "2026-03-25T09:30:00+08:00",
    star_count: 12,
    comment_count: 2,
    is_starred: false,
    can_edit: false,
    created_at: "2026-03-25T09:30:00+08:00",
    updated_at: "2026-03-25T09:30:00+08:00",
    __demo: true,
    demo_comments: [
      {
        id: "demo-comment-1",
        article: "demo-theme-article",
        article_title: "Dijkstra 最短路",
        author: {
          id: "demo-reader-1",
          username: "FreshmanCoder",
          role: "normal",
          school_name: "",
          avatar_url: "",
          bio: "",
          date_joined: "2026-03-10T08:00:00+08:00",
        },
        parent: null,
        content: "这一版很好，表格边界都能一眼看清。",
        status: "visible",
        created_at: "2026-03-25T10:00:00+08:00",
        updated_at: "2026-03-25T10:00:00+08:00",
      },
      {
        id: "demo-comment-2",
        article: "demo-theme-article",
        article_title: "Dijkstra 最短路",
        author: {
          id: "demo-reader-2",
          username: "GraphTheory",
          role: "school",
          school_name: "Local Test University",
          avatar_url: "",
          bio: "",
          date_joined: "2026-03-12T08:00:00+08:00",
        },
        parent: null,
        content: "移动端下代码块的横向滚动也正常，能继续往这个方向打磨。",
        status: "visible",
        created_at: "2026-03-25T10:12:00+08:00",
        updated_at: "2026-03-25T10:12:00+08:00",
      },
    ],
  };
}

export const DEMO_QA_QUESTIONS = [
  {
    id: "demo-question-1",
    title: "如何为 AlgoWiki 制定一套适合新生阅读的 Markdown 规范？",
    content_md: `
我在整理一篇面向新生的入门文章，希望同一套内容能够同时兼顾：

- 长文阅读体验
- 表格和代码块的一致性
- 移动端的可读性

目前想采用如下规则：

| 模块 | 建议写法 | 目的 |
| --- | --- | --- |
| 标题 | 从 \`##\` 开始组织章节 | 方便目录结构稳定 |
| 代码 | 明确写语言名 | 提升高亮准确率 |
| 图片 | 用 Markdown 外链 | 保持内容可迁移 |

你们会怎么补充这套规范？
    `.trim(),
    author: {
      id: "demo-user-1",
      username: "CampusEditor",
      role: "school",
      school_name: "AlgoWiki Lab",
      avatar_url: "",
      bio: "",
      date_joined: "2026-03-11T09:00:00+08:00",
    },
    category: "demo-category-editorial",
    category_name: "编辑规范",
    status: "open",
    answers_count: 2,
    created_at: "2026-03-25T11:00:00+08:00",
    updated_at: "2026-03-25T11:35:00+08:00",
    __demo: true,
    demo_answers: [
      {
        id: "demo-answer-1",
        question: "demo-question-1",
        question_title: "如何为 AlgoWiki 制定一套适合新生阅读的 Markdown 规范？",
        question_status: "open",
        author: DEMO_AUTHOR,
        content_md: `
先把规则写得**少而硬**，不要一上来就做成写作教科书。第一版建议只固定四条：

1. 每段只表达一个核心意思。
2. 代码块必须显式写语言名。
3. 表格只保留真正需要横向对比的信息。
4. 图片外链必须可公开访问。

如果文章里经常出现公式、代码和表格混排，再慢慢补“示例模板”。
        `.trim(),
        is_accepted: true,
        status: "visible",
        created_at: "2026-03-25T11:18:00+08:00",
        updated_at: "2026-03-25T11:18:00+08:00",
        __demo: true,
      },
      {
        id: "demo-answer-2",
        question: "demo-question-1",
        question_title: "如何为 AlgoWiki 制定一套适合新生阅读的 Markdown 规范？",
        question_status: "open",
        author: {
          id: "demo-user-2",
          username: "TemplateMaker",
          role: "normal",
          school_name: "",
          avatar_url: "",
          bio: "",
          date_joined: "2026-03-07T09:00:00+08:00",
        },
        content_md: "还可以给投稿者提供一份模板，让大家默认就带上摘要、目录和参考链接。",
        is_accepted: false,
        status: "visible",
        created_at: "2026-03-25T11:26:00+08:00",
        updated_at: "2026-03-25T11:26:00+08:00",
        __demo: true,
      },
    ],
  },
  {
    id: "demo-question-2",
    title: "问答区的卡片式布局，应该优先展示标题还是回答摘要？",
    content_md: `
我准备把问答页改成更接近论坛流的结构，希望首页列表里就能看出：

- 这条问题属于什么主题
- 有没有被采纳的回答
- 最新讨论大概在说什么

你更倾向于卡片里优先显示**标题信息密度**，还是优先显示**回答摘要**？
    `.trim(),
    author: {
      id: "demo-user-3",
      username: "LayoutPilot",
      role: "normal",
      school_name: "",
      avatar_url: "",
      bio: "",
      date_joined: "2026-03-09T09:00:00+08:00",
    },
    category: "demo-category-product",
    category_name: "界面设计",
    status: "open",
    answers_count: 1,
    created_at: "2026-03-25T10:32:00+08:00",
    updated_at: "2026-03-25T11:10:00+08:00",
    __demo: true,
    demo_answers: [
      {
        id: "demo-answer-3",
        question: "demo-question-2",
        question_title: "问答区的卡片式布局，应该优先展示标题还是回答摘要？",
        question_status: "open",
        author: {
          id: "demo-user-4",
          username: "UIObserver",
          role: "normal",
          school_name: "",
          avatar_url: "",
          bio: "",
          date_joined: "2026-03-08T09:00:00+08:00",
        },
        content_md: "先把标题、标签、回答数和是否采纳做清楚，再给一段一到两行的摘要，信息层次会更稳定。",
        is_accepted: false,
        status: "visible",
        created_at: "2026-03-25T11:10:00+08:00",
        updated_at: "2026-03-25T11:10:00+08:00",
        __demo: true,
      },
    ],
  },
  {
    id: "demo-question-3",
    title: "普通用户提交的问题进入审核后，前台列表应该如何提示状态更稳妥？",
    content_md: `
为了避免未审核内容直接公开，我已经把普通用户提交的问题改成先进入审核。

现在还在考虑前端提示方式：

- 是直接显示“审核中”
- 还是在自己的视图里单独分组
- 又或者默认隐藏，只在个人中心查看

想听听大家对可理解性和安全性的取舍建议。
    `.trim(),
    author: {
      id: "demo-user-5",
      username: "ReviewGuard",
      role: "admin",
      school_name: "AlgoWiki Lab",
      avatar_url: "",
      bio: "",
      date_joined: "2026-03-06T09:00:00+08:00",
    },
    category: "demo-category-security",
    category_name: "审核流程",
    status: "closed",
    answers_count: 1,
    created_at: "2026-03-25T09:28:00+08:00",
    updated_at: "2026-03-25T10:08:00+08:00",
    __demo: true,
    demo_answers: [
      {
        id: "demo-answer-4",
        question: "demo-question-3",
        question_title: "普通用户提交的问题进入审核后，前台列表应该如何提示状态更稳妥？",
        question_status: "closed",
        author: {
          id: "demo-user-6",
          username: "ModerationOps",
          role: "admin",
          school_name: "AlgoWiki Lab",
          avatar_url: "",
          bio: "",
          date_joined: "2026-03-05T09:00:00+08:00",
        },
        content_md: "前台公开列表不要出现未审核内容，但作者自己的视图里可以明确显示“审核中”和最近更新时间。",
        is_accepted: true,
        status: "visible",
        created_at: "2026-03-25T10:08:00+08:00",
        updated_at: "2026-03-25T10:08:00+08:00",
        __demo: true,
      },
    ],
  },
];
