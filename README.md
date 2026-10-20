# DentalGuard 项目交付

老年犬口腔观察、健康记录、导诊与就诊沟通工具。不提供诊断、分期、处方、麻醉判断或治疗决策。

本目录可作为 GitHub 仓库根目录上传。它不是网页静态压缩包，启动需要 Docker Desktop（Windows/macOS）或 Docker Engine + Compose 插件（Linux），首次构建还需要能访问镜像仓库及依赖仓库。无需预先购买模型 API，也不需要把个人 API 密钥交给评委。

## 1. 首次启动

解压到新目录，不要覆盖正在使用的 DentalGuard 目录。在包含 docker-compose.yml 的目录打开终端。

有 Python 3 时：

```powershell
python scripts/start_delivery.py
```

只有 Docker 时，先复制配置模板（不要覆盖已有 .env）：

Windows PowerShell：

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
docker compose up -d --build
```

Linux/macOS：

```sh
test -f .env || cp .env.example .env
docker compose up -d --build
```

网页：http://localhost:28080 。同一网络其他设备使用运行电脑的 IP:28080，并按需开放该端口。API 文档：http://localhost:28000/docs （默认仅本机可访问），健康检查：http://localhost:28080/api/v1/health 。

交付版项目名为 dentalguard-delivery，使用独立命名数据卷，默认不占用原项目18080/18000，不修改原项目账号、API或上传目录。端口冲突时在 .env 增加 DELIVERY_WEB_PORT 与 DELIVERY_API_PORT 后重新启动；使用 start_delivery.py 时查看日志中实际映射。

## 2. 测试账号与数据

空交付数据库第一次启动时，init 服务只创建以下三人：

| 用户名 | 权限 | 初始合成资料 |
| --- | --- | --- |
| delivery_admin | 管理员，可配置API和管理测试账号 | 无私人宠物 |
| demo_owner_a | 普通用户 | 安安常规观察、豆豆咀嚼变化，各一份合成记录 |
| demo_owner_b | 普通用户 | 可可局部肿块设定，一份合成记录 |

密码首次启动时随机生成，每个部署不同，不公开写在仓库。查看本机密码：

```sh
docker compose exec -T backend python -c "from pathlib import Path; print(Path('/app/runtime/delivery-accounts.json').read_text())"
```

或者 `python scripts/start_delivery.py --accounts`。只在自己电脑看，不把输出提交GitHub或投屏。重复启动保留原密码和记录。对非空、非本程序初始化的数据库，init 会拒绝操作，不会删除旧账号或重置密码。已配置模型前先用默认离线模式验收账号隔离。

图片、每组填写说明、提问和对照预期位于 data/demo/user-test-kits-v2。共3组9张合成图片，另有症状对照案例。所有素材仅用于软件交互、上传和规则测试；不是临床数据、训练集、诊断金标准，也未经兽医解剖审核。当前Mock下预期为灰、橙、红，不强制无症状组为绿色。见 [交付测试清单](docs/交付测试清单.md)。

程序不复制原系统的任何用户、会话、真实病史、密钥或数据库；因此交付环境没有原来的试玩账号。当前部署仍然保留原资料用于录视频。不要对原部署执行删除数据卷、清空数据库等命令。

## 3. 日常启动、停止与故障排查

```sh
docker compose up -d
docker compose stop
docker compose ps -a
docker compose logs --tail=80 init backend nginx
```

init 正常结束显示 Exited (0)，不是故障；backend/frontend/nginx 应运行。只有源码有改动时才需 `docker compose up -d --build`，更新后浏览器 Ctrl+F5。命令报 no configuration file 时，先进入解压目录。镜像拉取失败需检查 Docker 网络，不要靠删除账号解决。init 拒绝非空库时，保留现状检查是否错误复用了其他部署，不执行强制重置。

命名卷保存本机数据库、上传图片及运行配置；它们不属于源代码包。仅删容器不一定删除资料。需要重置演示环境时先备份并确认项目范围，此指南不提供一键清空操作。

## 4. API 如何部署

前端通过同源 /api 请求 Nginx，再由 Nginx 转给 FastAPI backend。导诊和图片模型密钥由后端读取，高德 Web 服务由后端调用。无需在前端写密钥、改 API IP 或把模型供应商运行在自己电脑上。

默认 AGENT_PROVIDER=offline、VISION_PROVIDER=mock，可完成规则和界面演示。接真实服务时，以 delivery_admin 登录 → 项目管理 → API 配置：

- 导诊：选择 Responses 或 Chat Completions 兼容接口，填写供应商提供的 HTTPS 基础地址、准确模型名与 Key。基础地址通常以 /v1 结束，不重复填写 /responses 或 /chat/completions，具体以供应商文档为准。
- 照片识别：单独配置支持图片输入、Chat Completions 和 JSON 对象输出的视觉模型。导诊模型能聊天不代表能识图；不支持该协议的服务不能直接接入。
- 高德：填写 Web 服务 Key，确认可用额度、调用权限和实际部署出口IP限制。地图评分不是牙科能力认证。

页面显示“已配置”仅说明参数已保存，不表示请求成功。配置后各做一次非红旗问答、图片分析和指定地区医院查询，记录成功、失败或降级。红旗问题在调用模型前固定转介，不能用于检验模型是否接通。真实服务可能计费，初始化和自动回归不需要私人Key。

后台配置保存在运行卷 /app/runtime/integrations.json。也可在服务端 .env 设置导诊和视觉环境变量；后台保存的同名设置会优先于 .env，地图Key目前使用后台配置。留空Key保留旧值，不等于删除。修改 .env 后重建/重建容器使环境生效，已有数据库不会因此清空。

交付时提交空 .env.example，不提交 .env 或运行卷。若比赛要求在线演示，由团队控制的后端使用专用、限额、可撤销Key；评委独立部署时使用自己的Key。不要上传自己的长期API凭据。

## 5. 上传 GitHub 与线上演示

可将解压目录中的文件作为仓库根目录提交，务必包含 .env.example、.gitignore、backend、frontend、nginx、scripts、docs、data/demo 和 compose 文件，不必上传外层ZIP。建议用Git工具提交，上传前查看待提交清单，不能把新生成的运行配置、数据库或密码文件一同加入。私有研究行级表和BP已不在交付包中。

GitHub 仓库托管源代码，不自动运行 FastAPI；GitHub Pages 只能托管静态前端，不能直接运行本项目后端。线上演示需另备支持 Docker 的服务器，把同一源码部署到服务器，再在服务器填写API配置。

公网使用前设置域名与HTTPS、限制后台暴露、审核账户与登录安全、数据备份及删除流程。默认交付管理员用于隔离演示，不代表已完成生产安全审计。不要直接向公网开放28000后端端口；可经HTTPS反向代理访问网页与 /api，并保留流式连接、请求体大小和超时配置。域名、证书和服务器费用不在源码包中。

## 6. 数据与验证边界

公开包仅含合成体验素材及应用内科普摘要。原始研究数据和CSV/Parquet行级衍生表、私人上传、旧测试库均不分发。研究统计接口返回 available=false 的明确占位，不伪造规模；档案、导诊、规则及护理流程不依赖这些表。如后来获得可再分发授权，应另行审核再添加。

本轮后端129项、前端16项测试通过，真实API、临床性能、安全审计、负载及Word/WPS分页不因此获得验证。交付版新增初始化和压缩包审计检查，并已通过独立解压、构建与三账号接口验收，结果见交付测试清单。

## 7. 重建交付包

```sh
python scripts/build_submission.py
```

脚本按白名单收集源码、必要文档与最新版合成数据，排除BP、旧图、私人状态及构建缓存；文件清单与SHA256写入 DELIVERY_MANIFEST.json。再次打包不会覆盖旧包，也不清理正在运行的系统。
