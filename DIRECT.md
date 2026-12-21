# Muse Direct · JC3248W535 · 0.3.0-test1

这是为 3.5 寸 Guition 电容屏单独制作的直连实验固件。它使用 Meta 的 ESP-IDF 工程，增加了可滑动的水母状态页。刷入时会替换 0.2.3 的应用与设置。原版 AgentDeck 的横屏水族箱、多会话、USB 演示和音频测试面板仍留在 main 分支。本版显示为竖屏，不需要在自己的电脑或 NAS 上运行桥接服务。

## 先确认手机支持

1. 在手机 Muse 的 Settings → Devices → Developer mode 找到 Allow community devices。没有这个选项时，先别刷机。
2. 阅读 [Gadget SDK 条款](https://gadgets.muse.ai/sdk-terms)，在 [SDK tokens](https://gadgets.muse.ai/settings/sdk-tokens) 页面确认可以创建自己的 Token。请勿将 Token 发给他人，写入源码、命令参数或截图。
3. 仅适用 JC3248W535，ESP32-S3，16 MB Flash，8 MB Octal PSRAM。保留已有备份。准备支持数据的 USB 线，断开其他 ESP 板，关闭串口监视器。

## Windows 安装

在本项目根目录打开 PowerShell，使用已装有 esptool 5 和 pyserial 3.5 的 Python。电脑需有已登录的 GitHub CLI，或在 [Actions 构建页](https://github.com/LabDogX/AgentDeck-Muse/actions/runs/50906966283) 下载 Muse-Direct-IPS35 压缩包，使用 `py prepare_direct.py check --zip "压缩包完整路径"`。安装准备脚本固定了本次镜像的 SHA-256。Actions 默认保留 30 天。

```powershell
py prepare_direct.py check
py prepare_direct.py flash
```

第一条只下载、验证并将文件放进 Documents 下的 GitHub 项目 / JC3248W535 / AgentDeck-Muse-IPS35 / Muse-Direct-0.3.0-test1。可用 `--root` 指向另一个已有的 JC3248W535 目录。第二条检查原生 USB 及 16 MB Flash，读取全盘到 JC3248W535 / AgentDeck-backups，等待输入板型后才写入。等待回车时请按提示操作，若提示需要进入下载模式，按住 BOOT 后短按 RESET，再松开 BOOT。不要在写入中断电。

## 本地写入 Token 与手机配对

松开 BOOT，重启看到 Muse 界面后，在同一项目目录运行下列命令。

```powershell
py prepare_direct.py pair
```

确认是自己的板子后输入 MUSE 并回车。脚本先查询设备版本，再提示粘贴 Token。输入不回显。收到设备确认后板子重启。Token 和 Wi-Fi 凭据保存在板载存储，相关备份务必保密。以后更换 Token 需要重新配对。不要在公共场所配对。

在 Muse 手机应用打开社区设备开关，选择 Settings → Devices → Add Device，在附近选择 MuseGadget- 开头的本机，按屏幕提示确认并配置可用的 2.4 GHz Wi-Fi。不要在手机系统蓝牙菜单中手动配对。

## 首次验证

- 从 Muse 头像页向右滑动进入水母页。向左滑返回头像，再向左是设置。若设备仍有配对弹窗，先处理弹窗。
- 等待主对话的实时状态。Waiting 表示尚未收到状态，Ready 表示空闲，Working 表示忙碌。Approval 要回手机端处理。没有内置麦克风，建议用手机主聊天测试。不要用独立子线程验证。
- 在 Muse 设置里先打开扬声器并调低音量。水母页点按水母开启提示音，会尝试响一声。再次点按关闭，重启后默认关闭。仅在水母页亮屏时，对忙碌回到空闲、需要审批发出提示。语音繁忙、静音、短任务、休眠或断线都可能导致没有提示音。空闲不保证成功。
- 断开电脑但保持板子供电，在手机主对话发起较长的任务，观察是否从 Ready 变成 Working 再回到 Ready。记录看到的状态和是否响铃即可，不要分享 Token 或完整串口日志。

## 恢复及源码

如要恢复，优先使用刷入前的 16 MB 全盘备份并核对记录的 SHA-256。只重刷旧版合并镜像不会还原原有设置，也未必清除设备上残留的数据。备份与本次固件的分区布局不同，切勿交给旧版脚本校验或自行混刷分区。若不再使用此设备，请在 Muse 解除配对，并撤销专用于此设备的 Token。

基于 [Meta Muse Gadget SDK](https://github.com/meta/muse-gadget-sdk/tree/dfff3ea5e2b97b493b0b6495cb290dd2221662ed/esp32) 和 ESP-IDF 6.0.3。变更包含状态页、提示音和关闭家庭网络隧道、崩溃报告及自动 OTA 的板级配置。SDK 的配对、Wi-Fi、音频和云端功能仍由上游实现。重建可参见本分支 .github/workflows/muse-direct.yml。自建版本直接在解压后的目录用 `py muse_direct.py check` 校验。

Meta SDK 使用 Apache-2.0 许可。屏幕初始化序列的 BSD 声明见 Arduino_GFX.txt。另见 [上游第三方组件说明](https://github.com/meta/muse-gadget-sdk/blob/dfff3ea5e2b97b493b0b6495cb290dd2221662ed/README.md)。
