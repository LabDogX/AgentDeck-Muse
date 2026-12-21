> **Muse Direct 0.3.0-test1** 测试 ESP32 独立直连和水母状态页，请先读 [直连安装与配对指南](DIRECT.md)。下文的 0.2.3 USB 演示和旧刷机命令只用于原分支固件。

# AgentDeck × Meta Muse 0.2.3 · JC3248W535-3.5-kit

在 Guition 3.5 寸电容屏的水族箱里看 Meta Muse 的状态，点按水母试听提示音、设置音量。项目包含 Windows USB 工具、Linux Muse 状态订阅器、可选的 AgentDeck Bridge 适配器和 ESP32-S3 固件扩展。主聊天由已配对的 Linux Gadget 提供。板子可以独立试音，真实 Muse 状态需要主机转发。

**适用范围** 仅针对 Guition JC3248W535，ESP32-S3、16 MB Flash、AXS15231B 电容触摸、板型 ips_35。不要用于 ESP32-2432S028R、Waveshare 2 寸或其他同尺寸板子。本项目是社区二次开发。0.2.2 实机 16 kHz 双音正常，48 kHz 出现间歇性杂音。0.2.3 保留 16 kHz 默认值，提升音频任务优先级，在播放时推迟写入偏好设置。开机先尝试 6 × 128 帧 DMA 缓冲，内存不足则回退到 4 × 64 帧。48 kHz 效果待实机验证。

## 首次刷机

可以直接使用本项目构建出的完整镜像，无须先刷原版。已刷原版也能用第 2 步体验状态列表，但水母和声音需要定制固件。

1. 在 [GitHub Actions](https://github.com/LabDogX/AgentDeck-Muse/actions/workflows/ips35.yml) 登录 GitHub，打开最近一次 **firmware 成功**的运行记录，在 Artifacts 下载 AgentDeck-Muse-IPS35。把里面的 AgentDeck-Muse-IPS35-merged.bin 和 SHA256SUMS 解压到项目的 dist 目录。构建产物保留 30 天，过期可重新编译。
2. [下载项目源码](https://github.com/LabDogX/AgentDeck-Muse/archive/refs/heads/main.zip) 并解压。用数据线接板，退出占用串口的软件。在含 flash_ips35.py 的目录打开 PowerShell。对比插拔前后新增的串口。以下 COM8 仅为示例。
3. 安装依赖、列出设备、校验文件。校验本身不打开串口。

```powershell
py -m pip install "esptool>=5.2,<6" pyserial==3.5
py ips35.py --list
py flash_ips35.py .\dist\AgentDeck-Muse-IPS35-merged.bin
```

4. 确认实物型号和端口后执行下方命令。工具会检查 S3、16 MB 及镜像格式，再备份完整 Flash。若固件位于 JC3248W535 目录或其子目录内，备份存入该目录下的 AgentDeck-backups。其他情况沿用用户主目录下的 AgentDeck-backups。可用 `--backup-dir "路径"` 指定其他位置。只校验文件时也会显示预定目录，不会创建备份。备份可能含 Wi-Fi 等私人配置，请勿公开上传。工具无法仅凭芯片型号区分同芯片的不同开发板，输入 JC3248W535 才会覆盖现有固件。写入可能清除已有设置。仅在使用本项目的合并镜像时才用偏移 0x0。

```powershell
py flash_ips35.py .\dist\AgentDeck-Muse-IPS35-merged.bin --port COM8 --flash
```

如串口自动复位失败，在连接时按住 BOOT，按一下 RESET 后松开 BOOT。部分板子进入下载模式后端口可能变化，重新确认端口。工具遇到异常会停止，勿强制刷入其他板型。刷好后松开 BOOT，按 RESET。

## 触屏与声音验收

| 操作 | 预期结果 |
| --- | --- |
| 启动页或水族箱右侧点 MUSE 水母 | 显示当前会话状态和扬声器控制面板。无需登录即可试听 |
| 长按水母 | 静音或取消静音。静音时水母边框变红 |
| 点 − / + | 在 1 到 10 档之间调整。初始为 2 档。先从低音量试听 |
| Test OK / Test error | 成功上行双音、失败下行双音，均约 1 秒。静音状态下请先点 Unmute |
| 右上角 16 kHz / 48 kHz | 切换输出采样率。切换后再次点 Test OK。该设置会保存 |
| Alerts | 关闭或打开自动提示，仍可手动试听 |
| X | 关闭面板。左下角原版按钮保留横竖屏旋转 |
| 正在运行第 2 步演示 | 检查状态文字、颜色和完成/失败提示。演示最后的失败是预设场景 |

音量、静音和自动提示在最后一次调整约 1 秒后写入 NVS。这里的水母是带浮动动画的触摸入口，尚未接入原生游动生物系统。面板只读状态，不发送消息。语音通话、TTS、音乐串流、Grok Bot 暂未接入。原版 OTA 可能覆盖定制功能。

## 0.2.3 音频排查

右侧水母打开面板后，请确认左上角显示 MUSE 0.2.3。音量先从 2/10 开始，静音时点 Unmute。点 Test OK 或 Test error 后观察音量键上方一行。测试音固定为双音，使用自定义 WAV 时也能独立测试。

- 若报错，请记录整行。New 表示创建通道，Init 表示初始化标准模式，Hook 表示注册诊断回调，Start 表示启用，Write 表示写入，Stop 和 Clock 表示切换采样率时停用和重配时钟。0x101 表示内存分配失败。DMAmax 是出错时可供内部 DMA 使用的最大连续空闲块，单位为字节。它不能单独确定哪次分配失败。
- 正常发送时，面板依次显示 Sending 和 TX。16 kHz 发送 14880 个双声道有声帧，48 kHz 发送 44640 帧。统计不含中间的静音段。
- B、W、D 分别表示位时钟、字选择时钟、数据。1 表示在芯片引脚上采到过高低电平变化，0 表示没有采到。该检测不能测量波形质量、功放或喇叭是否工作。
- Q 是本次播放期间 I2S 发送队列溢出次数，不计预热和结尾静音。Q 大于 0 提示软件可能来不及补充数据。Q0 也不能保证声学质量。星号表示正在使用小缓冲。若 48 kHz 仍有杂音，请记录整行并切回 16 kHz 对比。
- TX 数量正确仍无声时，点右上角切换速率，重新试听并比较两次结果。记录完整的 TX 行或错误信息。调节音量也会触发短音，请在调整后重新点测试按钮再记录。
- Audio queued 长时间不变或 Audio task failed 表示应检查任务调度和可用内存。若一直显示 Test speaker below，先确认按键是否响应。
- 该版采用 Philips I²S、每帧 64 个位时钟、每个声道 32 位时隙内 16 位有效数据。左右通道写入相同内容。自定义 16 kHz 片段在 48 kHz 下按 3 倍重复采样保持时长。

## 固件实现与自定义提示音

构建固定在 [AgentDeck esp32-v2.4.1](https://github.com/puritysb/AgentDeck/tree/50a707e5073671ead6a3a487e3b29649207ea2e9)，保留原有显示、触摸和联网逻辑。固件扩展放在 firmware 目录，构建时只对独立上游工作副本应用改动。I²S 使用 BCLK 42、WS 2、DOUT 41，参考 [Meta 对本板的实现](https://github.com/meta/muse-gadget-sdk/blob/main/esp32/components/muse/boards/board_guition_jc3248w535.c)。使用板载喇叭插座，切勿把差分喇叭任一端接地。

想把成功音换成自己的声音，可在 Linux 开发机从项目根目录运行以下命令，准备单声道、16 kHz、16 位 PCM、最长 3 秒的 chime.wav。没有自定义音频时省略 --wav 及路径。每次从干净的上游工作副本开始。构建工具版本和完整步骤见 [工作流](.github/workflows/ips35.yml)。

```bash
git clone --depth 1 --branch esp32-v2.4.1 https://github.com/puritysb/AgentDeck.git upstream
python3 firmware/apply.py upstream --wav chime.wav
(cd upstream/esp32 && pio run -e ips35)
python3 firmware/merge.py upstream
```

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

板子须已运行匹配的 AgentDeck IPS35 固件。若还在用出厂固件，先按上面的首次刷机步骤操作。上游 [固件与说明](https://github.com/puritysb/AgentDeck/releases/tag/esp32-v2.4.1) 和 [刷机文档](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/docs/esp32.md)。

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

断线移除 Muse 行，Linux 订阅自动重连。短事件可能被 AgentDeck 约 2 秒的广播节流合并。IPS35 会话区优先展示两行，其他会话忙碌时 Muse 可能在汇总中。原版固件只会显示会话行。多个交叠提问按会话汇总，无法逐句精确配对。只有 SDK 发出 task.status 时才会出现对应的任务终态。

## 验证范围与参考

本地用 Node.js 26 和 Python 3.13 测试状态机、模拟套接字、断线重连、SSH 状态解析、串口识别和输出。另用上游 v2.4.1 的会话广播及串口转换函数片段、模拟的周边依赖检查 10 次状态变化与断开。ips35.json 保存经过该串口逻辑筛选的固定状态模板。尚未验证完整主机端守护进程、真实 Muse 配对、实际 SSH 链路及实体板。

- [Meta 本地服务协议](https://github.com/meta/muse-gadget-sdk/blob/main/linux/src/musegadget/service.py) · [聊天事件](https://github.com/meta/muse-gadget-sdk/blob/main/linux/src/musegadget/terminal_chat.py) · [任务状态](https://github.com/meta/muse-gadget-sdk/blob/main/linux/src/musegadget/muse_turn.py)
- [AgentDeck 会话快照](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/bridge/src/bridge-core.ts) · [串口投影](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/bridge/src/esp32-serial.ts) · [固件解析](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/esp32/src/net/protocol.cpp) · [屏幕会话区](https://github.com/puritysb/AgentDeck/blob/esp32-v2.4.1/esp32/src/ui/widgets/hud_bar.cpp)

