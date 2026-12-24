# 2026 年度刷题回顾

首页首屏和顶部导航提供入口。Vite 单独构建 `/replay/`，Django 提供页面和 `/api/replay/`。不使用用户登录凭据，不读取提交源码，不需要新增数据表。

- 统计以北京时间为准。同一平台、同一题在年内首次通过时计一次。提交通过率包含重复提交，首投通过率按题统计。
- 计分赛按 Codeforces 积分更新时间和 AtCoder 算法赛结束时间归年。速度记录使用比赛开始到每题首次通过的间隔。重试记录使用该题赛中首次提交到首次通过的间隔。
- 只读取公开记录。缓存未命中时，接口返回 202。客户端稍后重查，避免上游限频阻塞站内页面。正常记录缓存 10 分钟，部分缺失时显示提示。
- 每页展示一个维度，缺少数据的项目自动跳过。最后一页按当前平台记录匹配一个年度称号。图鉴保留其他已获得的称号和三项隐藏挑战。
- 在浏览器本地生成长图。二维码和链接使用正式站点的回顾地址，包含分享者选中的平台和用户名。扫码时重新读取公开记录。可用构建变量 `VITE_PUBLIC_URL` 指定其他部署的回顾页绝对地址。

## 验证

在 frontend 目录使用 Node.js 22.18 或更新版本运行 `node --test replay/tests/*.ts` 和 `npm run build`。从仓库根目录使用项目的 Python 环境运行 `python backend/manage.py test wiki.test_replay --settings=config.test_settings`。

公开数据来自 [Codeforces](https://codeforces.com/apiHelp)、[AtCoder](https://atcoder.jp/) 和 [AtCoder Problems](https://github.com/kenkoooo/AtCoderProblems/blob/main/doc/api.md)。示例使用公开账号的固定快照。
