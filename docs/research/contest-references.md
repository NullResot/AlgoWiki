# 历年赛事的出处与日期核对

2027 年 1 月 2 日复核正式站的 277 条历史资料。271 条已有平台链接，另 6 条分开核对。成绩榜、校方报道、存疑记录的核对依据均独立展示，不会新增站内答题入口，也不计入平台链接数量。同场重复投稿仍分别计数。

## 6 条未附平台链接的资料

| 场次 | 核对结果与依据 | 页面处理 |
| --- | --- | --- |
| 2023 CCPC 河北省赛 | [XCPCIO 榜单](https://board.xcpcio.com/provincial-contest/2023/hebei)的赛事和日期与 5 月 21 日的记录一致。 | 直接展示已有榜单。 |
| 第 47 届 ICPC 合肥站 | [正式赛榜单](https://board.xcpcio.com/icpc/47th/hefei)对应 2022 年 11 月 20 日。 | 展示原榜单。赛名下的原作者附注可在详情查看。 |
| 2021 CCPC 河南省赛 | [正式赛榜单](https://board.xcpcio.com/provincial-contest/2021/henan)与 10 月 30 日的记录一致。 | 直接展示已有榜单。 |
| 2018 ICPC 香港区域赛 | [赛事档案](https://icpc-contest-archive.github.io/contests/contest/hong-kong-2018.html)记载比赛日为 11 月 18 日，并指向 [ICPC 官方成绩](https://icpc.global/regionals/finder/Hong-Kong-City-2019/standings)。官方页面标题标为 2018 年，网址用 2019 赛季编号。 | 补充官方成绩出处。 |
| 第四届 CCPC 秦皇岛站 | [东北大学报道](https://cxzx.neu.edu.cn/2018/1030/c1508a29728/pagem.htm)记载赛期为 2018 年 9 月 27 至 28 日，[北京航空航天大学报道](https://news.buaa.edu.cn/info/1005/45686.htm)也记载了 28 日的比赛。 | 补充校方报道，保留原始日期。 |
| 2017 香港预选赛 | [香港理工大学公布的区域赛说明](https://pclub.comp.polyu.edu.hk/acm/acmicpc2017.html)明确当届未设线上预选赛。同年[香港分会比赛](https://icpc-contest-archive.github.io/contests/contest/hong-kong-chapter-2017.html)是在 6 月举行。无法确认原记录中 9 月 10 日所指场次。 | 保留原始记录并标为「资料待核对」。链接只用于核对主办方说明，不能代作本场成绩。 |

## 94 个站外榜单

按 [XCPCIO 的数据目录生成方式](https://github.com/xcpcio/board-data/blob/41b2755ada9e0b2d5c43bb0bdc03ecdea3dc88d5/python/gen_contest_list.py)核对路径，逐条读取同一提交中的比赛标题与开赛时间。时间换算成北京时间后与站内日期对照。87 个地址可直接对应配置。旧地址中的 7 个 `icpc/2020` 路径在[第 45 届目录](https://github.com/xcpcio/board-data/tree/41b2755ada9e0b2d5c43bb0bdc03ecdea3dc88d5/data/icpc/45th)有对应项，如[上海站](https://board.xcpcio.com/icpc/2020/shanghai)和[昆明站](https://board.xcpcio.com/icpc/2020/kunming)。保留原地址。目录命中只能说明存在对应配置，无法保证所有外站访问实时可用。

91 条日期一致。以下 3 条在赛名、场次和原始来源匹配时补充说明。

| 原记录 | 交叉证据 | 采用的说明 |
| --- | --- | --- |
| 2023 河南省赛，5 月 5 日 | [榜单配置](https://github.com/xcpcio/board-data/blob/41b2755ada9e0b2d5c43bb0bdc03ecdea3dc88d5/data/provincial-contest/2023/henan/config.json)与[参赛高校报道](https://www.zbu.edu.cn/xgxy/2023/0510/c238a27455/pagem.htm) | 正式赛为 5 月 7 日。 |
| 2022 广东邀请赛，6 月 26 日 | [榜单配置](https://github.com/xcpcio/board-data/blob/41b2755ada9e0b2d5c43bb0bdc03ecdea3dc88d5/data/provincial-contest/2022/guangdong/config.json)、[承办方华南师大](https://news.scnu.edu.cn/51451)和[暨南大学](https://xxxy.jnu.edu.cn/2022/0608/c27467a704011/page.htm) | 该届正式赛为 6 月 5 日。 |
| 2022 昆明区域赛，4 月 16 日 | [榜单配置](https://github.com/xcpcio/board-data/blob/41b2755ada9e0b2d5c43bb0bdc03ecdea3dc88d5/data/icpc/46th/kunming/config.json)与[承办方昆明理工大学](https://www.kmust.edu.cn/info/1011/43287.htm) | 赛期为 4 月 16 至 17 日，榜单对应正式赛 17 日。两种日期的含义不同。 |

## 维护方式

[来源匹配逻辑](../../backend/wiki/contest_references.py)只在读取时补充资料，不发起站外请求，不更新原始投稿、贡献积分和个人收藏。核对来源键、年份、赛制、原名、原始日期、主办信息、备注、赛季和已有链接后才应用补充。相关字段修改后旧说明停止展示。与榜单无关的平台链接可独立更新。编辑仍使用原始字段。

成绩、报道和待核对三个类别可以在资料列表和只读 MCP 工具中筛选。一个场次可能既有榜单又有报道。综合搜索和助手也能识别「2018 香港榜单」「2022 昆明报道」等问法。未确认场次不链接到同名区域赛。
