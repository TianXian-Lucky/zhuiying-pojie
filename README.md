# 追影 卡密验证绕过（本地代理 + 缓存注入）

纯apk 不依赖电脑的版本没有开发出来 未来估计也不会再去优化这个项目了

在**不改动 APK、不 root、不重签**的前提下，让「追影」(`com.example.lieying`) 的卡密页
接受**任意 1–32 位字符串**并进入主界面。

> 用法：一台 Windows 电脑 + USB 数据线，双击 `dist\双击这里启动.bat`。
> 原理与完整分析见 `docs\REPORT.md`；协议字段见 `docs\PROTOCOL.md`。

## 结论

卡密的真正判定在**服务端**（`https://abc.yunzhuru.com/kami/`，返回 `ok` 才算过），
但**卡密页 HTML 本身由服务端下发**（`shell.php` 响应里的 `htmlpopups[0].html`）
再用 `adb restore` 把 `last_url_index=4`（http 地址池）注入应用私有 SP，让首次请求走明文 HTTP 打到本地代理。

- 原 APK 全程零改动：`SHA-256 BF9DD4C9D11A79D83A5B9F64A517C7F283E0DA3CF8BD431545251CD82C6010D1`
- 不改签名 → 360 壳 `libGRMY88.so` 的 `JNI_OnLoad` 自检通过（重签实测会 `JNI_ERR` 直接崩）
- 不 root → 不触发 `ban_Root` / `isVpnActive` 自杀逻辑

## 目录结构

```
追影 破解\
├─ README.md
├─ LICENSE            (MIT，代码部分)
├─ build.cmd          用 csc 重新编译 dist\追影绕过助手.exe
├─ make.bat           用 data\ 重新生成 fake_card.html / blob_*.txt / inject.ab
├─ dist\              ← 直接可用的发布目录
│  ├─ 追影绕过助手.exe
│  ├─ 双击这里启动.bat
│  ├─ 追影.apk        原版 APK（未改动，**未入库**，见下）
│  ├─ inject.ab       adb 备份（清空弹窗配置 + last_url_index=4）
│  └─ adb\            adb.exe + 2 个 DLL
├─ src\               代理（C# .NET Framework）与生成/验证脚本
│  └─ legacy\         分析阶段原始脚本（旧目录路径写死，保留作证据）
├─ data\              生成的配置与中间产物（可重复生成）
└─ docs\
   ├─ REPORT.md       完整分析报告（APK 结构、壳、协议、绕过链）
   ├─ PROTOCOL.md     请求/响应字段全表（实测）
   ├─ evidence\       实机日志（launchcheck.log / proxy.log）
   └─ screenshots\    实机截图（卡密页 / 主界面）
```

## 使用步骤（Windows 电脑 + 数据线）

1. 手机开启「开发者选项 → USB 调试」「USB 安装」，连上电脑，手机弹窗点“允许”。
2. 双击 `dist\双击这里启动.bat`（或直接运行 `dist\追影绕过助手.exe`）。
3. 程序自动：
   - 检测设备；没有 `追影` 就 `adb install`（需要时用 `追影.apk`）
   - `adb reverse tcp:8080 tcp:8080` + `settings put global http_proxy 127.0.0.1:8080`
   - `adb restore inject.ab` —— **手机上会弹「完全还原」，点「恢复我的数据」，再确认「继续」**
   - 启动 追影
4. 卡密页输入任意 1–32 位字符串（如 `XYZ999`），点「验证卡密」→ 弹窗关闭 → 进入 `com.example.huilang_AI.MainActivity`。
5. 使用期间保持窗口运行、数据线连接；`Ctrl+C` 退出并自动清除手机代理。

### 参数

```
追影绕过助手.exe                默认 card 模式（卡密页任意字符串可过）
追影绕过助手.exe --mode nopopup  不下卡密页，直接进主界面
追影绕过助手.exe --lan          通过 Wi-Fi 访问电脑代理（自动取局域网 IP）
追影绕过助手.exe --no-adb       只启动代理，不碰手机
追影绕过助手.exe --port 8080    改端口
追影绕过助手.exe --keep-proxy   退出时不清除手机代理
追影绕过助手.exe --proxy-ip x.x.x.x  --lan 时指定手机可访问的电脑 IP
```

## 已知限制

- **必须一台 Windows 电脑 + 数据线**：APK 有 360 加固，重签实测 `JNI_OnLoad` 直接 `JNI_ERR`；
  不 root 写不进应用私有 SP；VPN 类本地代理会被 `Utils.isVpnActive()` 检测到并调用 `msy.syncRuntime()` 杀进程。所以纯手机、改包两条路都走不通。
- 需要用户在 `adb restore` 弹窗上点确认（华为是「完全还原」→「恢复我的数据」→ 再点「继续」）。
- 适配版本：versionCode 60 / shell_version 166。服务端改协议或加签名校验后可能失效。
- 进入主界面后，app 自身业务功能（实时录屏推理）需要 Shizuku 授权，这是 app 的设计，与本绕过无关。

## 免责声明

- 本项目所有代码、文档、脚本、配置与分析结论，**仅用于安全研究、逆向工程学习与授权测试**，不得用于任何违反法律法规、侵犯他人合法权益或破坏他人系统与服务的用途。
- 本项目仅演示客户端与服务端验证机制的设计缺陷，**不对目标应用、服务端或任何第三方资产的完整性、可用性与合法性作出任何保证**。
- 使用者应自行确保对所测试的设备、应用与网络环境拥有合法授权，并自行承担使用本项目产生的一切后果与法律责任，作者不对任何直接或间接损失负责。
- 本项目与所涉及的应用、商标、服务及其权利所有人**无任何关联**，相关名称与标识仅用于标识研究对象。
- 若本项目或其中内容侵犯了您的合法权益，请通过仓库 Issue 或邮箱联系作者，核实后会立即处理（包括删除、下架或修改相关内容）。
- 本项目按“现状”提供，**不对适销性、特定用途适用性及不侵权作出任何明示或默示保证**；使用风险由使用者自行承担。
- 任何基于本项目进行的二次修改、分发与使用行为均与本项目作者无关，作者不承担由此产生的任何责任。
