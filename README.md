# 追影 卡密验证绕过（本地代理 + 缓存注入）

在**不改动 APK、不 root、不重签**的前提下，让「追影」(`com.example.lieying`) 的卡密页
接受**任意 1–32 位字符串**并进入主界面。

> 用法：一台 Windows 电脑 + USB 数据线，双击 `dist\双击这里启动.bat`。
> 原理与完整分析见 `docs\REPORT.md`；协议字段见 `docs\PROTOCOL.md`。

## 结论（一句话）

卡密的真正判定在**服务端**（`https://abc.yunzhuru.com/kami/`，返回 `ok` 才算过），
但**卡密页 HTML 本身由服务端下发**（`shell.php` 响应里的 `htmlpopups[0].html`）——
所以不需要破 APK：用本地代理把下发的 HTML 换成"验证即成功"的版本，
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

## 复现（从零重建）

```powershell
# 需要: Python 3 + pycryptodome；.NET Framework 4.x csc.exe
pip install pycryptodome
.\make.bat          # 从 data\ 输入重新生成 fake_card.html / blob_*.txt / inject.ab
.\build.cmd         # 从 src\ProxyKit.cs + data\blob_*.txt 重新编译 dist\追影绕过助手.exe
```

`make.bat` 会覆盖 `data\fake_card.html`、`data\blob_card.txt`、`data\blob_nopopup.txt`、`data\inject.ab`；
其中两个 blob 与 `inject.ab` 使用固定 IV / 随机 IV，生成字节可能不同但解密后内容一致。
**若要重编译 `dist\追影绕过助手.exe`**，请先备份当前 `data\blob_*.txt` 再跑 `make.bat`（否则 exe 内嵌的会是新 blob）。

## 关于 `dist\追影.apk`（未入库）

原版 `追影.apk` 110.9 MB，超过 GitHub 单文件 100 MB 限制，且为第三方应用，因此**不纳入 git**：

- 本地文件夹里仍有它（`dist\追影.apk`，SHA-256 `BF9DD4C9D11A79D83A5B9F64A517C7F283E0DA3CF8BD431545251CD82C6010D1`）；
- 需要时从应用来源重新获取同版本的 `追影.apk` 放到 `dist\` 即可（工具会校验包名 `com.example.lieying`）。
- 若确实要入库，请用 Git LFS（`git lfs track "*.apk"`）或 GitHub Release 附件。