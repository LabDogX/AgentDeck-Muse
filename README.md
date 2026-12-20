# AgentDeck × Meta Muse 0.1 · JC3248W535-3.5-kit

目标是让 Meta Muse 手机 App / 网页主聊天，在 AgentDeck 的 3.5 寸屏幕上显示一行状态。本压缩包是主机端扩展，不能当作 .bin 刷入。目标版本为 AgentDeck ESP32 v2.4.1，板型 ips_35 / ips35。默认不联网、不使用账号的演示见第一步。

## 1. 先在 Windows 试运行

解压，进入含 muse.mjs 的 AgentDeck-Muse 目录，在 PowerShell 中执行。只需 Node.js 22、24 或 26，推荐 24。

```powershell
node --test test.mjs
node muse.mjs demo
```

demo 会输出一轮模拟的 sessions_list，最后一帧为空，表示 Muse 已断开。也可用 Python 3.9+ 执行以下命令查看发送给屏幕的数据和串口模拟测试，均不会打开串口。

```powershell
py ips35.py --preview
py -B test_usb.py
```

## 2. 可选，在 Windows 上试一轮真屏演示

板子须已运行匹配的 AgentDeck IPS35 固件。若还在用出厂固件，先跳过本步骤。上游 [固件与说明](https://github.com/puritysb/AgentDeck/releases/tag/esp32-v2.4.1) 和 [刷机文档](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/docs/esp32.md)。

先退出串口监视器，避免另一个 AgentDeck 主机同时向这块板推送数据。接数据线前后分别列一次端口，找新增的 COM 号。下方 COM8 仅为示例。只操作确认属于这块板的端口。打开串口可能使板子重启。

```powershell
py -m pip install pyserial==3.5
py ips35.py --list
py ips35.py --demo --port COM8
```

工具以 115200 波特率询问 device_info。仅收到 board=ips_35 才发送完整会话列表，约 24 秒，最后清空演示会话。不会修改 Wi-Fi、写固件或配置开机启动。预期在水族箱的会话区域先后出现 Muse Online、Thinking、Research、Replying、Working、Done、Idle、Failed。失败是演示的最后一项。这里是单独驱动整张列表的工具，多助手同时显示请用第 5 步。

## 3. 接入真正的 Meta Muse

使用独立的 Linux 机器或 Ubuntu 22.04+ 虚拟机，装好 Node.js。PVE 需要把支持 BLE 的蓝牙适配器直通给这台虚拟机，手机首次配对须在蓝牙范围内。Windows 上的板子不用直通。若已配好最新版官方 Linux Gadget，直接做订阅检查。

**先了解权限。** 扩展仅发送 subscribe_chat。Meta 的 Linux Gadget 服务本身可以用配置的系统账号执行命令和操作文件。建议空白虚拟机、无 sudo 权限的专用运行账号，不挂载 NAS、实验数据、SSH 私钥或其他敏感目录。不要为了看状态直接给主力工作站授权。安装过程需要管理员执行，服务运行账号可通过 --run-as 单独选择。请先阅读 [官方说明](https://github.com/meta/muse-gadget-sdk/blob/main/linux/README.md) 和 [SDK 条款](https://gadgets.muse.ai/sdk-terms)。

用手机 App 登录对应的 Muse 账号。在 [SDK tokens](https://gadgets.muse.ai/settings/sdk-tokens) 创建本机令牌。只在自己的 Linux 终端输入。以下为 Bash 示例，museuser 应为已创建的普通用户。安装脚本使用令牌参数，避免在共享机器上运行。

```bash
curl -fsSL https://raw.githubusercontent.com/meta/muse-gadget-sdk/main/linux/install.sh -o install.sh
less install.sh
read -rsp 'Muse SDK token ' MUSE_TOKEN
echo
bash install.sh --run-as museuser --sdk-token "$MUSE_TOKEN"
unset MUSE_TOKEN
```

安装器开启配对后，手机 Muse 的 Settings → Devices → Developer mode 中启用 Allow community devices。返回 Devices，点 Add Device，核对安装器显示的 MuseGadget 名称，按 App 提示完成配对。错过配对窗口时用 sudo musegadget pair。不要把令牌或配对材料写到本项目或发给他人。

把解压后的目录放到 Linux 上。以下命令按目录为 ~/AgentDeck-Muse 举例。用有 Gadget 本地套接字访问权的账号操作，通常是配置的运行账号。不要把套接字权限改成所有人可访问。

```bash
cd ~/AgentDeck-Muse
node muse.mjs watch
```

看到 Muse Online 后，从手机或网页的**主聊天**发一条测试消息，例如“用三句话介绍珊瑚礁”。看到 Thinking、Replying 或 Replied 等变化就说明订阅有数据。快速回复可能跳过中间状态。按 Ctrl+C 停止。若长时间无回复，可单独运行官方 musegadget chat 做对照，该命令会在终端显示聊天正文。不要同时运行两个诊断程序。

- ENOENT 通常表示 Linux Gadget 未启动或路径不同。默认路径 /run/musegadget/musegadget.sock，可通过 MUSEGADGET_SOCKET 环境变量指定。
- EACCES 表示权限不足。请检查运行账号和组，勿用 root 运行整个 AgentDeck。
- 订阅被拒绝时，先用 sudo musegadget doctor 检查服务、配对及网络，再确认已安装支持 chat 的版本。没有账号权限或设备选项时，仍能跑模拟演示。
- 订阅仅接收当前连接期间的主聊天事件，不回填历史或枚举所有后台任务，不支持侧边聊天和语音通话。SDK 会把完整事件交给订阅进程，适配器在内存解析，去重只保留有限数量的标识，不记录或转发正文。控制台和屏幕只显示预设状态，连接故障使用固定提示。

## 4. 最短的实机路径 · Windows USB + Linux Muse

适用于板子接 Windows、Linux 虚拟机已完成第 3 步的情况。要求 Windows 的 SSH 客户端能登录虚拟机并在非交互环境找到 node。先单独确认 SSH 主机身份和连接，在 Windows 命令提示符 cmd.exe 的项目目录运行。把 museuser、VM_HOST、COM8 换成实际值。通过已有 SSH 连接传递固定英文状态，无需开放 Muse 服务端口。

```bat
ssh -T museuser@VM_HOST "cd ~/AgentDeck-Muse && node muse.mjs stream" | py ips35.py --stdin --port COM8
```

用手机发消息，观察屏幕变化。发送端每 3 秒补发一次状态。SSH 结束会清空会话，数据流静默约 15 至 19 秒后也会清空。中断后手动重启管道。若 SSH 无法找到 node，可在 Linux 运行 command -v node 后把绝对路径代入。本模式使用第 2 步的单助手工具，无需安装 AgentDeck 电脑端。不要与第 5 步同时控制同一块屏幕。

若板子已直通到 Linux，可在 Linux 用户有串口权限和 pyserial 3.5 的环境中运行以下命令，替换串口路径。

```bash
node muse.mjs stream | python3 ips35.py --stdin --port /dev/ttyACM0
```

## 5. 与其他助手共用 AgentDeck

可选。使用官方 Node 版 AgentDeck Bridge 2.4.1。本扩展在前台进程内包装会话快照，保留上游原有会话与广播，不修改上游文件。此接口属于内部实现，版本不匹配时停止。无须注册 Claude hooks 才能运行本项目的模拟。建议先测试干净环境，避免与既有常驻服务争用。若已有同版本构建，直接指定 AGENTDECK_BRIDGE 为含 package.json 和 dist 的 bridge 目录。

在有 Git、Node.js 24、pnpm 11.5.0、Python 3 和编译工具链的 Linux 主机上，按 [上游 Linux 文档](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/docs/linux.md) 准备。目录应为 ~/AgentDeck 和 ~/AgentDeck-Muse 同级。

```bash
cd ~
git clone --depth 1 --branch esp32-v2.4.1 https://github.com/puritysb/AgentDeck.git AgentDeck
cd AgentDeck
pnpm install
pnpm build
cd ~/AgentDeck-Muse
export AGENTDECK_BRIDGE="$HOME/AgentDeck/bridge"
node muse.mjs verify
node muse.mjs deck-demo
```

verify 导入实际编译产物并检查 4 种串口投影，无须连板。deck-demo 启动前台守护进程，循环模拟 Muse 状态，默认 --loopback，保留 Linux USB 串口。板子直通 Linux 时检查 /dev/ttyACM* 或 /dev/ttyUSB* 及 dialout 组。等待 [Muse] Attached，按 Ctrl+C 结束演示。已经运行的普通 AgentDeck daemon 不会自动加载本扩展。已有后台服务时先检查其自启动配置，避免新旧进程争用。

同一 Linux 环境已配好 Muse 时，运行真实订阅。

```bash
node muse.mjs deck
```

如需 Wi-Fi，在可信局域网内显式用 node muse.mjs deck --lan，恢复上游常规联网行为，包括局域网监听与设备发现。按原版 AgentDeck 流程连接板子。这会让可访问的 AgentDeck 客户端看到状态。请勿把服务端口转发到公网。

也可以把完整 AgentDeck Bridge 运行于 Windows，Linux 仅负责 Muse。按 [上游 Windows 文档](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/docs/windows.md) 构建，使用板子的 Wi-Fi 连接。Windows 上游不会自动扫描 COM 口。在 cmd.exe 中运行以下命令。

```bat
ssh -T museuser@VM_HOST "cd ~/AgentDeck-Muse && node muse.mjs stream" | node muse.mjs deck-stdin --lan
```

退出前台进程即移除内存中的适配，之后可恢复原本的 AgentDeck 启动方式。退出扩展并不会解除 Muse 的设备授权。若不再使用，请单独在 Muse 中解除配对，并按官方说明卸载 Linux Gadget。

## 6. 读懂状态和限制

| 屏幕文字 | 含义 |
| --- | --- |
| Muse Online | 订阅已连接，尚不能判断先前是否有任务在跑 |
| Muse Thinking | 收到用户消息后推断为等待回复，或有 thinking 活动事件 |
| Muse Planning / Research / Working | SDK 报告相应活动，或观察到运行中的任务 |
| Muse Replying / Replied | 正在输出或回复已结束，回复结束不代表任务已完成 |
| Muse Done / Failed / Canceled | 收到任务终态。多个已知任务并行时等它们都结束，失败优先 |
| Muse Unknown | 忙碌状态 15 分钟没有更新，避免一直显示正在工作 |
| Muse Idle | 空闲，或终态提示停留约 12 秒后回落 |

断线移除 Muse 行，Linux 订阅自动重连。短事件可能被 AgentDeck 约 2 秒的广播节流合并。IPS35 会话区优先展示两行，其他会话忙碌时 Muse 可能在汇总中。未给 Muse 添加专属水族生物、触屏发消息、扬声器或 Grok Bot。多个交叠提问按会话汇总，无法逐句精确配对。只有 SDK 发出 task.status 时才会出现对应的任务终态。

## 验证范围与参考

本地用 Node.js 26 和 Python 3.13 测试状态机、模拟套接字、断线重连、SSH 状态解析、串口识别和输出。另用上游 v2.4.1 的会话广播及串口转换函数片段、模拟的周边依赖检查 10 次状态变化与断开。ips35.json 保存经过该串口逻辑筛选的固定状态模板。尚未运行完整上游构建、真实 Muse 配对、实际 SSH 链路或实物串口测试。

- [Meta 本地服务协议](https://github.com/meta/muse-gadget-sdk/blob/main/linux/src/musegadget/service.py) · [聊天事件](https://github.com/meta/muse-gadget-sdk/blob/main/linux/src/musegadget/terminal_chat.py) · [任务状态](https://github.com/meta/muse-gadget-sdk/blob/main/linux/src/musegadget/muse_turn.py)
- [AgentDeck 会话快照](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/bridge/src/bridge-core.ts) · [串口投影](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/bridge/src/esp32-serial.ts) · [固件解析](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/esp32/src/net/protocol.cpp) · [屏幕会话区](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/esp32/src/ui/widgets/hud_bar.cpp)

