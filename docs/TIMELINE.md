# ego-bridge 原创开发时间线（脱敏）

所有时间均为 Asia/Shanghai（CST, UTC+8）。人名、账号、个人路径已脱敏；`$HOME` 指 Mac 用户主目录。

## 证据分级
- A：聊天原文 / Mac 文件时间戳 / 文件内容直接核验
- B：多条独立记录相互印证
- C：单一记录或推断

## 时间线

| 时间 | 事件 | 证据 |
|---|---|---|
| 2026-11-17 20:03 | 用户提出查看 ego lite 浏览器中某平台账号状态的需求 | A：侧聊原文 |
| 2026-11-17 20:04–20:07 | 经 Mac GUI 通道只读核查；实测 GUI 后台输入对 ego lite 网页层不生效（侧边栏点击 2 次、地址栏打字 3 次均未生效） | A：侧聊原文 + 当日记忆 |
| 2026-11-17 20:07 | 用户追问为何本地 Agent 能后台控制 ego lite、远程助手不能 | A：侧聊原文 |
| 2026-11-17 20:12 | 用户明确选择路线：给出 Mac 终端一次性配置命令，由远程助手直连 ego | A：侧聊原文 |
| 2026-11-17 20:13 | 助手交付一次性安装命令：建 inbox/outbox/done、写 run.sh 与 daemon.sh、写 LaunchAgent plist、launchctl bootstrap 加载、command -v ego-browser 自检（BRIDGE-OK） | A：侧聊原文含完整命令 |
| 2026-11-17 20:13 | 用户回复已完成配置 | A：侧聊原文 |
| 2026-11-17 20:13:27 | Mac 文件时间戳：daemon.sh、inbox/、outbox/、done/ 创建 | A：files.list 元数据 |
| 2026-11-17 20:13:48 | 首个任务 t001-test.js 执行并回传，输出 ego-browser ready、exit=0 | A：done/ 与 outbox/ 文件 |
| 2026-11-17 20:14–20:15 | t002–t004 连续成功：探针、列出全部 Space、切入目标 Space | A：done/ 时间戳 + 侧聊验收报告 |
| 2026-11-17 20:15–20:18 | t005/t006 跳转任务因等待页面加载信号挂起、阻塞队列；当时 run.sh 无超时保护，需人工清理进程 | A：done/ 时间戳 + 侧聊原文 |
| 2026-11-18 | 桥状态记录更新：4 个只读任务成功、第 5 个挂起堵队列 | B：当日记忆 |
| 2026-11-22 | 桥持续使用（t010–t040 系列任务） | A：done/ 时间戳 |
| 2026-11-30 01:43 | run.sh 更新：加入单任务超时强制结束（先 120 秒，后提高到 600 秒，watcher kill -9） | A：run.sh 时间戳（UTC 2026-11-29 17:43）与内容 + 当日记忆 |
| 2026-11-30 | 实测任务 JS 的 Node 环境具备完整 node:fs 与 node:child_process，桥成为可用的 Mac 本地命令通道 | B：当日记忆 + AGENTS 教训 |
| 2026-12-11 | 探针复测桥存活 | B：记忆 |
| 2026-12-12 21:04 | 复核 ego-browser 位于 $HOME/.local/bin/ego-browser，官方 Skill 指南 v2.2.1 | A：system.which + 记忆 |
| 2026-12-12 21:41 | 启动 OPERATION NEXUS 只读技术审计 | A：本对话 |

## 可复现证据（脱敏）
- daemon.sh：68 字节，创建/修改 2026-11-17 20:13:27 CST，此后未改。
- run.sh：607 字节，最后修改 2026-11-30 01:43:01 CST（600 秒超时保护版）。
- LaunchAgent：Label 为用户自选的反向域名式标识，RunAtLoad + KeepAlive，ProgramArguments 为 /bin/bash + $HOME/ego-bridge/daemon.sh。
- 任务量（2026-12-12 审计时）：done/ 156 个已执行任务脚本，outbox/ 159 份回传，inbox/ 为空。
- 首任务回传含 exit=0 标记，证明回传机制自首日起即包含退出码。
