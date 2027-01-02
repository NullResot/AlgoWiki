# 降低发布时重复下载量

发布成本会影响网站更新的可靠性。测试服务器从 GHCR 下载镜像偶尔超过 900 秒。先在镜像内分离更新频率不同的文件，再用有实际界面改动的后续构建比较。保留现有的镜像摘要校验、备份、审批、迁移与健康检查。

## 为什么要重新分层

1. 检查 4 个已批准的测试镜像。相邻版本仅调整 Wiki、公告或助手时，服务端静态文件与前端大资源也会进入变化的镜像层。最后两版这层内的 612 个文件内容逐一相同，其中 611 个是 Django 静态文件，另一个是更新过执行权限的启动脚本。它们所在镜像层的摘要仍然变化。
2. 结合 [BuildKit 的复制实现](https://github.com/moby/buildkit/blob/7cbc3e4490e7c2af6ec2d98ed549790687fa11fa/frontend/dockerfile/dockerfile2llb/convert_copy.go#L340)、[Docker 复制与缓存说明](https://docs.docker.com/reference/dockerfile/#copy---link)以及 [Docker 缓存失效条件](https://docs.docker.com/build/cache/invalidation/)检查依赖。复制缓存判断不使用文件修改时间。不要仅凭时间戳变化解释层摘要差异。
3. [Moby RootFS](https://github.com/moby/moby/blob/21e3f5ed3f80b7a60086050a725a130227d4bffc/daemon/internal/image/rootfs.go#L39)会根据层的序列计算链标识。将稳定资源前置，使更新末尾业务代码时有更长的公共前缀。实际拉取还受镜像存储、缓存、网络和并行下载影响。
4. [Django 静态文件后处理](https://github.com/django/django/blob/de3886e0126ca7eaec894471dce073b23ca791a0/django/contrib/staticfiles/storage.py)和 [WhiteNoise 压缩处理](https://github.com/evansd/whitenoise/blob/8d584bcbdcb558dd7cbd1ed88c8ed09c2cf07754/src/whitenoise/storage.py#L78)会产生一组配套文件。保留指纹、普通文件、压缩副本和清单。不要用手工维护的静态文件白名单。

## 历史样本

取相邻已批准的 Linux amd64 镜像，以清单中压缩内容摘要和每层声明的字节数计算变化的层。首个版本作为前序对照。提取实际文件，按新分组和相对路径排序，使用固定元数据的 tar 与 gzip 6 级压缩重打包。分别按组比较字节摘要，相同的组不计入增量。未包含替换基础镜像的情况。

| 版本 | 原变动层字节数 | 按新分组模拟的变化字节数 | 变化范围 |
| --- | ---: | ---: | --- |
| [7136f44](https://github.com/NullResot/AlgoWiki/commit/7136f44c90ef2318bc9134098fcc0101c2080793) | 13,920,925 | — | 后续比较的基准 |
| [535aadf](https://github.com/NullResot/AlgoWiki/commit/535aadf5128c7ece8d2403004e6d26353aa09584) | 13,943,496 | 4,162,747 | 服务端代码、前端应用 |
| [49dc8c3](https://github.com/NullResot/AlgoWiki/commit/49dc8c33f63dd6aa08e67b7e245acfffd3c445f9) | 14,090,989 | 5,645,915 | 新增分享图，同时更新两端代码 |
| [c40dacd](https://github.com/NullResot/AlgoWiki/commit/c40dacdc694ff19edbdc215427550dc306c64ae0) | 14,141,130 | 4,263,853 | 服务端代码、前端应用 |

这是分组估算。没有计入镜像清单、链标识变化引起的额外拉取或服务端重试流量。首次使用新分层需要下载新的层。正式收益应对比之后的实际镜像摘要和服务器记录，不能据此推断首页速度或并发人数。

## 构建与验证

- 先生成完整的 Vite 产物。Wiki 插图仍单独复制，年度回顾、公式和高亮资源、图片、其余应用文件按用途分别放置。压缩副本与源脚本同组。未知文件归入应用组。重叠路径、意外的链接或写入已有打包目录会触发错误。
- 以当前 Django 代码和已安装的应用运行 `collectstatic`。生成目录独立复制到运行镜像，既有应用用户仍使用 UID 与 GID 10001。
- 在容器构建的最后一步，用只读挂载逐项比对前端、Wiki 插图、Django 静态文件与原始构建产物。同时确认普通用户可读静态清单、可写上传与日志目录、可执行启动脚本、无法改写站点入口或 Django 启动源码。
- 从本地生产构建核对 664 个前端文件。98 份 Wiki 资源、20 份年度回顾相关文件、82 份依赖或字体、9 份图片和 455 份其余页面资源逐项保留。数量随网页开发变化，构建验证以当次原始文件为准。
- 复查两站运行镜像的代码版本和完整摘要。登录、Wiki、赛事和站点地图必须能从网站访问。若新构建缺少文件或权限错误，停止晋级并保留上一版。运行异常时按[既有发布与回退手册](../发布与更新操作手册.md)恢复前一份通过验证的镜像。
