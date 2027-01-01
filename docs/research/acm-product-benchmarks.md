# AlgoWiki 的 ACM / ICPC 学生训练体验调研

> 下文保留前期方案和测试样本。当前产品以查阅资料、收藏和协作为主。最新入口与验收见[知识库首页](wiki-portal.md)。

2027 年 1 月 1 日核对，项目基线为 [AlgoWiki `aca2c62`](https://github.com/NullResot/AlgoWiki/commit/aca2c62eb87333b3643bb384a8da75675696f005)。对照 13 个 GitHub 项目，重点看新生如何入门、队员如何约赛和补题、卡题时如何获得提示，以及下次如何继续训练。

**建议先让学生完成一个具体动作。** 首访给出按基础选择的起点，回访直接回到上次的章节或待补场次。比赛日历处理将来的安排，补题列表处理过去的比赛。个人复盘由学生自己标记，判题结果留给有明确提交记录的场景。

## 一、从同类项目看到的做法

在 GitHub 上检索 `XCPC 补题`、`XCPC 训练`、`usaco-guide in:name`、`OI Wiki`、`Hydro online judge`、`atcoder problems`、`codeforces upsolve`、`codeforces hints license:mit`、`codeforces calendar ics` 等关键词，随后核对项目文档和源码。下表左侧是作者公开的实现或说明，右侧是对 AlgoWiki 的设计建议。链接固定到核对时的提交，另附两份站点原文供直接阅读。公开可读的仓库仅作功能对照，未复制第三方代码、题面或数据。

### 从初学到下一次训练

| 同类项目的可核查做法 | AlgoWiki 可借鉴的设计与取舍 |
| --- | --- |
| **OI Wiki** 的[学习路线](https://oi-wiki.org/contest/roadmap/)从语法和控制流起步，再把枚举、模拟等小节链接到对应正文。另有面向大学生的 ICPC、CCPC 介绍及训练资源。[路线源码](https://github.com/OI-wiki/OI-wiki/blob/f20789c1b594dc76073ccfe4e5ecf03d2df62067/docs/contest/roadmap.md#L4-L86)、[大学生比赛专题](https://github.com/OI-wiki/OI-wiki/blob/f20789c1b594dc76073ccfe4e5ecf03d2df62067/docs/contest/icpc.md#L3-L55) | 问学生会做什么，例如“刚会写循环”“准备第一次组队”“正在打区域赛”。每档只推荐一个下一步。保留直接浏览目录的入口，避免照搬中学生赛级。 |
| **USACO Guide** 在模块标题旁和页尾提供进度操作，区分建议优先完成的带星号的题目与加练题，允许跳过后再回来。仪表盘按复习、阅读、解题等状态排序。[使用说明](https://usaco.guide/general/using-this-guide)、[标记规则](https://github.com/cpinitiative/usaco-guide/blob/bd8b02269fe8eaa3bc722001e91c34c450889075/content/1_General/Using_This_Guide.mdx#L48-L72)、[任务排序](https://github.com/cpinitiative/usaco-guide/blob/bd8b02269fe8eaa3bc722001e91c34c450889075/src/components/Dashboard/ActiveItems.tsx#L5-L54) | 首页显示一个可继续的具体章节，正文结束处给下一步。最近打开只表示读到这里，别把浏览自动计为掌握。 |
| **Hydro** 通过训练节点的前置要求判断开放状态，从判题记录中分出已通过与尝试过的题，再按节点汇总。[前置条件](https://github.com/hydro-dev/Hydro/blob/9a0945160baee53efd77dc43083cc87d2f7244a7/packages/hydrooj/src/model/training.ts#L63-L81)、[完成度计算](https://github.com/hydro-dev/Hydro/blob/9a0945160baee53efd77dc43083cc87d2f7244a7/packages/hydrooj/src/handler/training.ts#L125-L156) | 可以把“建议先学什么”写在任务旁。若只有站外练习入口，采用软性建议，避免靠点击外链解锁内容。 |
| **AtCoder NoviSteps** 允许学生自己标记未尝试、尝试中、看题解后通过和 AC。后两种都计入通过，仍保留是否借助题解的区别。[功能说明](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/blob/806042fe220617e9a2e17545757ca7d044d4e44c/README.md#L48-L59)、[状态定义](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/blob/806042fe220617e9a2e17545757ca7d044d4e44c/src/lib/services/submission_status.ts#L5-L46) | 比赛层级先做可撤销的“待补、复盘中、已复盘”。以后若有逐题记录，另设“借助提示或题解”，方便找出适合独立重做的题。 |

### 约赛、补题和队内分享

| 同类项目的可核查做法 | AlgoWiki 可借鉴的设计与取舍 |
| --- | --- |
| **Contest Calendar** 在生成日历文件时优先按比赛网址生成 UID，用 UTC 表达起止时间，转义文本并按 UTF-8 字节折行。**CLIST** 的 Google Calendar 同步代码分别处理已有事件更新与新建。[日历文件生成](https://github.com/bharathselvas/Contest-Calender/blob/5fce7f9b4b128eb6db159f4f1cced55a2316d680/ics_generator.py#L11-L91)、[云日历同步](https://github.com/aropan/clist/blob/a05e773592632530c36d229bfb07c4aa360bb626/src/notification/management/commands/update_google_calendars.py#L73-L95) | 先支持单场下载，明示导入后赛程变化需重新核对。持续同步需要另行处理改期、取消和旧记录，不能把一次下载称为订阅。 |
| **hh2048/XCPC** 给出了区域赛别名、外榜、部分平台可能改题或换序的说明。**xcpc-archive** 按年度维护，区分赛程官网与练习平台，建议同一场保留多个入口。[原始资料规约](https://github.com/hh2048/XCPC/blob/cfdb12db6792eb2303798541fb5c760ed2bc618b/04%20-%20%E5%8E%86%E5%B9%B4XCPC%E8%B5%9B%E4%BA%8B%E8%A1%A5%E9%A2%98%E9%93%BE%E6%8E%A5%E6%95%B4%E7%90%86/README.md#L10-L17)、[归档与链接约定](https://github.com/Miaotofu01/xcpc-archive/blob/dca0f6a432623c88398c199c1a71498a44ef839e/README.md#L13-L27) | 搜索应兼顾简称、全名和赛季。并列展示各练习平台，明确区分榜单、赛程与补题入口。跨平台映射题号需要核实，不能只看字母编号。 |
| **XCPC Atlas** 把筛选、分页、选中题目和独立练习模式写进网址，独立练习可收起专题信息。项目说明还区分团队通过、账号记录和个人独立完成。[地址读写](https://github.com/zjjws/xcpc-atlas/blob/32e2dcd64e16153d13ad6ca02f8eac09be981aa8/src/app.ts#L148-L176)、[记录口径与练习模式](https://github.com/zjjws/xcpc-atlas/blob/32e2dcd64e16153d13ad6ca02f8eac09be981aa8/README.md#L5-L21) | 分享给队友时只带公开场次或筛选条件。个人进度与笔记留在本人设备或账号。独立练习默认隐藏提示性标签，专题复习允许展开。 |
| **CFTracker** 分别记录状态、求助类型、用时、主观难度和笔记。判题记录则按时间区间和题号聚合。其练习表最小宽度为 80rem。[复盘字段](https://github.com/mbashem/cftracker/blob/61a20ad63bd2f972415c70e51445cdc020b32b49/src/types/list.ts#L8-L41)、[提交统计](https://github.com/mbashem/cftracker/blob/61a20ad63bd2f972415c70e51445cdc020b32b49/src/data/hooks/problemSubmissionStatuses.ts#L4-L20)、[表格宽度](https://github.com/mbashem/cftracker/blob/61a20ad63bd2f972415c70e51445cdc020b32b49/src/components/list/individual-list/components/ListPracticeTable.css#L1-L6) | 手机上优先展示场次名、可用操作和状态，来源、贡献者与备注按需展开。初版只要求一次点选，避免学生为了记一场补题先填写表单。 |
| **AtCoder Problems** 可以隐藏已完成赛事。它在本地提交缓存中保留重抓窗口，核对更早记录的数量，数量不一致时从头获取。[列表开关](https://github.com/kenkoooo/AtCoderProblems/blob/1d4245e1ff810ebdc75aa06ce18ab9aae215711e/atcoder-problems-frontend/src/pages/TablePage/Options.tsx#L37-L46)、[缓存校验](https://github.com/kenkoooo/AtCoderProblems/blob/1d4245e1ff810ebdc75aa06ce18ab9aae215711e/atcoder-problems-frontend/src/database/SubmissionsDB.ts#L48-L88) | 提供“只看待补”和“清除筛选”，明确显示当前范围。只有在接入真实提交记录后才考虑增量同步，当前优先解决首屏等待。 |

### 卡题时的帮助与移动阅读

| 同类项目的可核查做法 | AlgoWiki 可借鉴的设计与取舍 |
| --- | --- |
| **CodeMentor** 的竞赛提示词引用题名、约束、题面与样例，要求依次给出观察、结构性质和算法方向。Codeforces 页面按每条提示的编号分别展开。[三层提示](https://github.com/BitMastermind/CodeMentor/blob/57ff1e85630327f89d790c76e41754656678b405/background/service-worker.js#L2774-L2814)、[上下文字段](https://github.com/BitMastermind/CodeMentor/blob/57ff1e85630327f89d790c76e41754656678b405/background/service-worker.js#L2895-L2918)、[逐条揭示](https://github.com/BitMastermind/CodeMentor/blob/57ff1e85630327f89d790c76e41754656678b405/content/codeforces.js#L1954-L1964) | 先请学生说出卡点。缺少题面时询问约束、样例或自己的尝试，避免凭场次名猜题。让学生决定何时看下一步。提示词只能表达意图，需另行检查输出是否泄题。 |
| **Algo Sensei** 把帮助拆成五档，最后才给伪代码骨架。**USACO Guide** 的折叠内容组件默认闭合。[分级教学规则](https://github.com/karanb192/algo-sensei/blob/25ea970f82c545d8a665f402da908af0ef9a72b9/modes/hint-mode.md#L13-L65)、[折叠组件](https://github.com/cpinitiative/usaco-guide/blob/bd8b02269fe8eaa3bc722001e91c34c450889075/src/components/markdown/Spoiler.tsx#L5-L30) | 初版三档足够。把“给一点提示”和“看完整讲解”分成不同请求。AI 关闭时，仍可给出站内章节、手工复盘问题和练习入口。 |
| **USACO Guide** 的窄屏工具栏固定在顶部，以有可访问名称的按钮展开目录。搜索弹窗将内部界面延迟加载，等待期间设置焦点目标。[移动目录](https://github.com/cpinitiative/usaco-guide/blob/bd8b02269fe8eaa3bc722001e91c34c450889075/src/components/MarkdownLayout/MobileAppBar.tsx#L4-L13)、[异步加载与焦点](https://github.com/cpinitiative/usaco-guide/blob/bd8b02269fe8eaa3bc722001e91c34c450889075/src/components/TopNavigationBar/SearchModal.tsx#L4-L50) | 手机读长文时保留回目录的短路径，弹层关闭后归还焦点。助手和复杂渲染器可按需加载，入口本身应立即可见且可操作。 |

## 二、AlgoWiki 改动前的证据与优先级

下表全部来自固定基线。右栏给出优先顺序和建议，不代表已经上线。实际使用走查与本地测试范围见[学生路径记录](student-journeys.md)。

| 基线观察 | 建议 |
| --- | --- |
| 首页顶部依次出现年度回顾、欢迎语、团队、项目支持和公告。Wiki 种子把“阶段任务”“关于训练”设为公开，“比赛介绍”是校内可见。Wiki 地址支持分类与文章，章节滚动位置存于组件内的 Map。[首页](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/pages/HomePage.vue#L4-L140)、[分类可见性](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/seed_content/xcpc_articles.py#L21-L32)、[阅读位置](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/pages/WikiPage.vue#L834-L856)、[章节地址](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/pages/WikiPage.vue#L1135-L1147) | **优先解决首访和回访。** 首页首屏给一个按基础选择的公开任务，优先复用 `xcpc-stages` 或 `xcpc-training`。有阅读记录时显示章节名和“继续阅读”。失效、不可见或更换账号时回到公共起点，保留原有活动与团队入口。 |
| 日历已有平台筛选、同步时间和比赛起止时间。后端对平台与来源 ID 的组合施加唯一约束，接口也返回这两个字段。[日历列表](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/pages/CompetitionCalendarPage.vue#L3-L89)、[事件唯一约束](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/models.py#L1076-L1106)、[日历接口字段](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/serializers.py#L3554-L3588) | **让学生能安排今晚。** 首页先展示正在进行或即将开始的少量线上赛，标注时区和平台。用平台与来源 ID 生成稳定的日历事件标识。没有近期比赛时直接引导补题。 |
| 竞赛专区按配置里的栏目键切换，无匹配时回到首项。静态兜底栏目里未列出补题。补题面板可以通过 `practice` 查询参数定位单场。[栏目解析](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/pages/CompetitionZonePage.vue#L781-L802)、[兜底配置](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/composables/useCompetitionZoneNav.js#L5-L57)、[单场定位](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L665-L689) | **确保分享可直达。** 按可见的 `builtin_view` 解析实际栏目键，再附上场次 ID。遇到栏目隐藏、未配置或已删除场次，给出明确提示与返回列表入口，避免悄悄跳到无关页面。 |
| 列表接口支持按年份、体系、阶段、简称、全名、承办方和备注等检索。面板只传分类筛选或单场 ID，并循环取完分页后才填入表格。单场模式还会为贡献者加载全表。[已有查询接口](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/views.py#L13998-L14049)、[列表与筛选](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L377-L443)、[全量贡献者请求](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L458-L478)、[挂载时机](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L681-L690) | **优先让学生看到查询结果。** 接通已有搜索参数，保留请求取消和过期结果保护。先展示第一页，贡献者可改成按需汇总。只看待补若依赖本机数据，应先按收藏的场次定位，或明确筛选范围，避免误报全站没有结果。 |
| 场次模型含唯一 `source_key`、赛制和链接数组。导入键包含站名、日期、阶段等可改字段。界面按链接打开外站，另有修改申请和管理员操作。[数据模型](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/models.py#L903-L946)、[导入键来源](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/competition_practice.py#L261-L284)、[现有操作](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L223-L274) | **自记进度与站点内容分开。** 场次 ID 用于定位，来源键用于交叉核验。换设备、重新导入和本机存储失效都要有明确边界。按用户隔离，支持撤销和清空。点击外链不改变复盘状态。 |
| 助手发送路径和标题，路径会去掉查询与锚点，管理和审核页标题置空。检索会给路径和标题匹配项加权。部分回答会执行追加调侃语的后处理。[页面信息](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/ChatAssistantLauncher.vue#L537-L568)、[发出请求](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/ChatAssistantLauncher.vue#L845-L864)、[检索加权](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/assistant.py#L1456-L1476)、[回复处理](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/views.py#L12915-L12925)、[语气处理](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/assistant.py#L224-L245) | **让提示认识当前学习任务。** 显示可移除的公开章节名或赛站名，允许预览并确认发送。切换章节后清掉旧引用，不传整页、账号、审核内容或完整网址。回答先给一个可执行的观察和站内出处，避免统一追加调侃。 |
| 路由对多个页面使用动态导入，但首页、应用根组件和助手仍有静态依赖链，公告摘要和助手用到的 Markdown 服务同时导入高亮、KaTeX 和净化库。补题表已有窄屏卡片布局。[路由入口](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/router/index.js#L3-L16)、[全局助手](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/App.vue#L42-L50)、[首页引入](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/pages/HomePage.vue#L199-L207)、[公告摘要](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/pages/HomePage.vue#L319-L331)、[助手引入](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/ChatAssistantLauncher.vue#L191-L198)、[渲染依赖](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/services/markdown.js#L1-L7)、[移动样式](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L888-L952) | **减少首次等待。** 摘要优先使用已有纯文本或按需处理，助手把富文本渲染推迟到展示时。保留净化与公式功能，检查所有静态引用。窄屏复用现有卡片，把站名、练习入口和状态放到前面。 |

## 三、用补题快照检验设计

在 `aca2c62` 的[比赛快照](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/data/competition_practice_links_snapshot.json)上按数组条目统计。以下数字只反映仓库样本，未读取线上数据库，也未逐站检查外链可用性。

| 统计口径 | 结果 | 设计含义 |
| --- | ---: | --- |
| 全部场次及其链接总数 | 231 场，269 个链接 | 场次数和链接数需分开显示。 |
| `practice_links` 长度为 0 | 23 场 | 无链接时保留场次和补充入口，避免空白按钮。 |
| `practice_links` 长度大于 1 | 51 场 | 同场多个平台都应可达，不要默选第一条。 |
| 有链接且备注恰为“待补充” | 152 场 | 不能用这段文案判断缺失。 |
| 有链接且备注含“无法” | 6 场 | “含链接”只代表有记录。保留风险说明，避免标成“已验证可用”。 |

导入函数在提取链接后，会将空白等占位备注统一改为“待补充”。这解释了有链接和占位备注为何能同时出现。[占位定义](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/competition_practice.py#L18-L29)、[备注处理](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/wiki/competition_practice.py#L90-L102)

按每页 20 条、无筛选且完整返回这份快照计算，现有循环需依次读取 12 页才更新列表。这个数字是基线代码与样本推算的列表请求数，未计分类等接口，也不等于实测加载耗时。[默认分页](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/backend/config/settings.py#L568-L569)、[翻页循环](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L377-L389)、[赋值时机](https://github.com/NullResot/AlgoWiki/blob/aca2c62eb87333b3643bb384a8da75675696f005/frontend/src/components/CompetitionPracticePanel.vue#L429-L435)

在仓库根目录运行以下只读命令可复核表格，要求本地 Git 历史包含该提交。

```sh
node -e "const a=JSON.parse(require('node:child_process').execFileSync('git',['show','aca2c62:backend/data/competition_practice_links_snapshot.json'],{encoding:'utf8'})); const n=r=>r.practice_links.length; const count=f=>a.filter(f).length; console.table({events:a.length,links:a.flatMap(r=>r.practice_links).length,empty:count(r=>n(r)===0),multiple:count(r=>n(r)>1),placeholder:count(r=>n(r)>0&&r.practice_links_note==='待补充'),warning:count(r=>n(r)>0&&r.practice_links_note.includes('无法'))})"
```

## 四、建议验收场景

以下是用于验证方案的操作，未在本次源码调研中执行。

1. **新生和回访者**　游客从首页选择基础，进入公开章节。换到另一节、关闭页面并重开，检查能否继续。再用无权限、文章已删和关闭存储三种条件重试。
2. **线上赛安排**　按平台筛选，分别检查将开始、进行中、已结束和跨日赛事。把含中文、逗号和换行的场次导入日历，核对时区、起止时间、入口和相同场次的 UID。
3. **区域赛补题**　用简称和年份定位同一场，分别检查无链接、多平台与失效备注。先加入待补，再改为复盘中、已复盘并撤销。队友打开分享地址应只得到公开场次。另一账号看不到前一账号的进度。
4. **卡题提示**　用“我知道能二分，但不知道怎么验证答案”测试第一档。合适的第一问可以是“把候选值放宽一格，原来可行的方案还成立吗？”再主动申请下一档。切换到另一篇文章，检查引用是否更新。模拟助手关闭、超时、缺题面和引用已失效。
5. **速度和手机操作**　在相同设备、网络、构建模式和数据下，对比冷启动与回访的首屏脚本传输量、第一条结果出现时间及可操作前的请求数。分别用 390 像素宽的手机视口和桌面键盘走完搜索、标记、打开目录和退出弹层。慢请求晚到时，结果应服从最后一次筛选。

**证据边界**　本篇开源对照使用 GitHub 固定版本、项目作者说明和站内基线代码。未运行第三方应用或访谈学生。源码能说明功能如何设计，无法证明实际使用率、学习效果或模型每次都遵守提示词。AlgoWiki 的站点走查、浏览器交互和回归数据另见[使用路径与验收](student-journeys.md)。
