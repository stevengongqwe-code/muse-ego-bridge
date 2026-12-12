# muse-ego-bridge

一个极小的文件桥：让 **Muse**——按设计在你的 Mac 上没有终端的远程
个人 AI Agent——接进本机 **ego lite** 浏览器，通过 `ego-browser`
命令行执行 JavaScript 任务，并以文件形式读回结构化结果。本地 Agent
本来就能驱动 ego lite，Muse 不能；这座桥补的就是这一段。

> **安全警告，先读这一条。这不是沙箱。** 任务以你的完整用户权限运行：
> Node 文件系统、子进程、以及你已登录的浏览器会话。任何能写
> `~/ego-bridge/inbox/*.js` 的主体都能以你的身份执行任意代码。本项目的
> 文件权限、静态风险扫描与脱敏只能减少事故，不能构成信任边界；给任意
> JS 加签名也改变不了这一点。只在收件箱所有写入者都完全可信的环境
> 使用，并把输出中回传的网页内容视为可能含提示词注入的不可信数据。
> 详见 SECURITY.md。

## 工作方式

1. Agent 原子投递任务：先写 `inbox/.tmp-<name>.js`，再改名为
   `inbox/<name>.js`。
2. LaunchAgent 拉起守护进程，每 2 秒轮询，原子领取到 `processing/`，
   用 `ego-browser nodejs` 串行执行。
3. 结果写入 `outbox/`：标准输出、错误输出，以及结构化回执
   `<name>.receipt.json`（任务哈希、时间、退出码、超时标记、输出哈希、
   风险信号、`untrusted_output: true`）。
4. 单任务超时（默认 600 秒）杀整个进程组；输出有上限且默认脱敏常见
   密钥格式；`done/` 与 `outbox/` 按保留期（默认 7 天）自动清理。

崩溃语义为 at-least-once（至少执行一次），有副作用的任务必须幂等。

## 前置条件

- macOS、Python 3.9+，并已自行安装
  [ego lite](https://github.com/CitroLabs/ego-lite) 完成首次引导，
  使 `ego-browser` 在 PATH 中（通常 `~/.local/bin`）。本项目不打包应用
  与官方 Skill，请从官方渠道安装。
- 一条能读写你主目录文件的远程 Agent 通道。

## 安装与运维

```bash
scripts/install.sh --check   # 只读状态检查
scripts/install.sh           # 安装 + LaunchAgent + 冒烟任务
scripts/doctor.sh            # 诊断（JSON）
scripts/pause.sh             # 暂停领取新任务
scripts/resume.sh            # 恢复
scripts/uninstall.sh         # 卸载；加 --purge 删除桥数据
```

配置走环境变量：`EGO_BRIDGE_HOME`、`EGO_BRIDGE_TIMEOUT`、
`EGO_BRIDGE_MAX_TASK_BYTES`、`EGO_BRIDGE_MAX_OUTPUT_BYTES`、
`EGO_BRIDGE_RETENTION_DAYS`、`EGO_BRIDGE_MAX_QUEUE`、
`EGO_BRIDGE_POLICY=warn|block-dangerous`、`EGO_BRIDGE_REDACT=0|1`、
`EGO_BRIDGE_EGO_BROWSER=/绝对路径`。

`block-dangerous` 会拒绝源码命中静态风险模式的任务（子进程、凭据路径、
环境变量、动态求值、网络调用）。它防的是事故与粗糙注入，决心绕过并不
难，绝不能宣传为隔离。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

测试使用模拟的 `ego-browser`，不碰浏览器、账号与网络。

## 起源

2026-11-17 建成：此前实测远程图形界面自动化无法驱动 ego lite 网页层；
2026-12 经 OPERATION NEXUS 加固。见 docs/TIMELINE.md 与
docs/ARCHITECTURE.md。桥代码为原创；ego lite / ego-browser 为
CitroLabs 的第三方组件，仅作外部依赖。本项目与其无隶属或背书关系。

## 许可证

MIT，见 LICENSE。
