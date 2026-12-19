# 追影 APK 逆向分析报告

- 样本：`追影.apk`（`com.example.lieying`）
- SHA-256：`BF9DD4C9D11A79D83A5B9F64A517C7F283E0DA3CF8BD431545251CD82C6010D1`
- 大小：110,952,952 B（105 个 zip 条目）
- 版本：versionCode 60 / versionName `1`
- 分析环境：Windows PC + 真机（arm64，Android 10，无 root；壳解密后的 dex 通过设备端提取）

---

## 1. 结论

1. **业务形态**：屏幕采集（MediaProjection）+ 端侧 YOLO 推理（TFLite / Qualcomm QNN）+ 悬浮窗叠加
   + 虚拟触控注入（Shizuku uinput）的游戏视觉辅助客户端。
2. **加固**：360 加固（`com.stub.StubApp` + `assets/libjiagu_a64.so`），业务 dex 在 `classes.dex`
   尾部 10.25 MB 的 AES 密文里，运行时解密后通过 `DexPathList` 加载；另有 `libGRMY88.so`
   （Ark 二次加载器）与 `libmsy-sdk.so`（自杀桩）、`libtoolChecker.so`（RootBeer）。
3. **两套验证链相互独立**：
   - `shell.php`：下发整份客户端配置（`disable`/`keystate`/`ban_*`/`htmlpopups`…）。
     `disable=true` 或任一 `ban_*` 命中 → `msy.syncRuntime()` + `Process.killProcess()`（全包 41 处退出点）。
   - `abc.yunzhuru.com/kami/`：**真正的卡密判定**，`body === "ok"` 才算通过。
4. **卡密页 HTML 由服务端下发**，且 JS 判定只看 `body === "ok"`、不校验响应签名头。
   这给出一条不碰 APK、不 root、不重签的绕过路径：**本地代理替换下发 HTML**。
5. **重签不可行（实测）**：原版 APK 内容一字不改、用现有 keystore 重签后安装启动即崩：
   `UnsatisfiedLinkError: JNI_ERR returned from JNI_OnLoad in ".../libGRMY88.so"`
   → `NoClassDefFoundError: com.example.lieying.WbgGYlwsDprRQ`。

---

## 2. 基本信息

| 项 | 值 |
|---|---|
| 包名 / 应用名 | `com.example.lieying` / 追影 |
| versionCode / minSdk / targetSdk | 60 / 29 / 35 |
| Application | `com.stub.StubApp`（壳入口），`AppComponentFactory = com.tianyu.util.a` |
| 主 Activity | `com.example.huilang_AI.MainActivity` |
| 启动壳 Activity | `com.example.lieying.QkiEuFegCnrXCpoKBXG`（LAUNCHER + exported） |
| 屏幕采集 | `ScreenCaptureRequestActivity` + `ScreenBenchmarkService`（mediaProjection） |
| 悬浮窗 | `ScreenControlOverlayService`（`SYSTEM_ALERT_WINDOW`） |
| 权限 | INTERNET、FOREGROUND_SERVICE(_MEDIA_PROJECTION)、SYSTEM_ALERT_WINDOW、QUERY_ALL_PACKAGES、`moe.shizuku.manager.permission.API_V23` 等 |
| ABI | 仅 arm64-v8a |
| 签名 | v1+v2+v3，证书 `CN=mykeys`（自签，2025-12-16 → 2050），SHA-256 `B9:F3:39:6C:…:CA:05` |

`CN=mykeys` 说明这份 APK 本身已是二次打包的第三方版本，不是原厂签名。

---

## 3. 加固结构

```
classes.dex 10,766,548 B
├─ 0x00000–0x028C8 (10,440 B)   合法 dex 头 + 4 个壳类（StubApp / DtcLoader / Configuration / a）
└─ 0x028C8–0xA4200C            高熵密文（entropy ≈ 8.0，256 种字节全覆盖）
```

- dex 头 `file_size` 与 adler32/SHA-1 覆盖**整个 10.76 MB**，说明是"先加密业务 dex、再写回合法头"。
- `libjiagu_a64.so` 导出 `JNI_OnLoad`，含 zlib inflate + 自研反射（`DexPathList.Element` 注入解密 dex）。
- `libGRMY88.so`（544 KB）：导出仅 `JNI_OnLoad`，动态 `RegisterNatives`；尾部 `AKP1` 载荷（515 KB）；
  用 `/proc/self/maps` 白名单 + `/proc/self/cmdline` 做加载路径/注入检测；硬编码 `zWhihGOsezFGB`（AES/GCM）。
- `libmsy-sdk.so` 导出 `Java_natives_cn_shell_msy_syncRuntimeNative` → 打印 `native active exit triggered`
  后 `kill(pid, 9)`；Java 层 `msy.syncRuntime()` 包装它。
- `libtoolChecker.so`：RootBeer native。

业务 dex 在真机上解密后从 `code_cache/i11111i111.zip` 提取（8 个 dex，28.8 MB），
反编译后得到 `java.trade.security.*`（验证）与 `com.example.huilang_AI.*`（业务）。

---

## 4. 验证协议（实测还原）

### 4.1 请求

```http
POST /shell.php?version=166&appid=62997 HTTP/1.1
Host: shell.yunzhuru.cn
Content-Type: application/x-www-form-urlencoded
User-Agent: okhttp/4.12.0

package=com.example.lieying&version_name=1.0&version_code=60
&appid=62997&appkey=10961&key=<卡密>&did=<ANDROID_ID>
&system_dns_ip=<解析IP>&shell_version=166
&brand=<Build.BRAND>&model=<Build.MODEL>&android_version=<release>
&sdk_int=<sdk>&abi=<SUPPORTED_ABIS>
```

地址池（`i.a[]`，6 个）：`https://shell.yunzhuru.com/shell.php?version=166&appid=`、
`https://shell.yunzhuru.cn/…`、`https://*.yunzhuru.com/…`、`https://*.yunzhuru.cn/…`、
`http://*.yunzhuru.com/…`、`http://*.yunzhuru.cn/…`（后两个是明文 HTTP 池 = index 4/5）。

### 4.2 响应

`Base64( IV[16] + AES-CBC-PKCS5(JSON) )`，密钥硬编码 `1234567890abcdef`。

关键字段（45+ 个）：`disable`（true 即杀进程）、`keystate`（仅展示）、`offline`、`websocket`、
`enableHook`、`ban_Root`/`ban_Xposed`/`ban_Emulator`/`ban_VirtualApp`/`ban_DualApp`、
`htmlpopups[]`（含 `id`/`html`）、各种 `*popups`/黑名单字段。

### 4.3 卡密验证

```javascript
// 下发的 htmlpopups[0].html 内（id=32487）
function startVerification() {
  const verify = androidApi("verifyCardKey2");
  verify("{#id#}", "https://abc.yunzhuru.com/kami/", card, "onCardVerified");
}
window.onCardVerified = function (success, statusCode, body, headers) {
  const passed = Boolean(success) && body === "ok";
  if (passed) {
    writeSP("kami", pendingCard);
    writeSP("kamiAutoVerify", "1");
    close("{#id#}");   // 关闭卡密弹窗 → 主界面
  }
};
```

**判定只有 `body === "ok"`，不校验 `x-kami-nonce`/`x-kami-sign-time`/`x-kami-sign-token`。**

### 4.4 启动链

```
QkiEuFegCnrXCpoKBXG(LAUNCHER)
  → 读 SP：shell_protected.last_url_index（默认 0=https 池）
  → POST shell.php → 解密 JSON
  → disable=true 或 ban_* 命中 → msy.syncRuntime() kill
  → htmlpopups[id=32487] 弹出 WebView（loadDataWithBaseURL）
  → 用户点验证 → JS → 通过 → close() → [LaunchCheck] → MainActivity
```

`Utils.isVpnActive()`（检查 `tun*/ppp*/vpn` 接口与 VPN transport）被 `d3` 的 500ms 定时器等 6 处调用；
VPN 类本地代理会被判定并走 `msy.syncRuntime()`——所以绕过必须用**系统 HTTP 代理**而非 VPN。

---

## 5. 绕过链（本仓库实现）

1. **本地代理**（`src/ProxyKit.cs`，`src/proxy_kit.py`）：监听 8080。
   - `CONNECT *.yunzhuru.com|yunzhuru.cn → 502`（让客户端 TLS 失败、回退明文 HTTP）
   - `http://*/shell.php → 200`：返回自制的 `blob`（清空所有弹窗/kill 标志 + 下发改造 HTML）
   - `/kami/ → 200 ok`
   - 其它请求原样转发（keep 网络正常）
2. **改造 HTML**（`src/make_fake_html.py` → `data/fake_card.html`）：
   把 `startVerification()` 改为直接 `window.onCardVerified(true, 200, "ok", "卡密剩余999天")`，
   保留输入长度校验（1–32）与 UI。
3. **注入缓存**（`data/inject.ab` → `adb restore`）：
   - `shell_config.xml`：干净配置（`disable/offline/ban_*` 全 false）
   - `shell_protected.xml`：`last_url_index=4`、`last_url_source=post`
     → 让首次请求直接走明文 HTTP 地址池，命中本地代理。
4. **系统代理**：`adb reverse tcp:8080` + `settings put global http_proxy 127.0.0.1:8080`
   （`--lan` 模式用电脑局域网 IP）。

### 实机验证

`docs/evidence/launchcheck.log`（设备日志原文）：

```
[菜鸟云验证调试器]卡密验证结果：success=true, statusCode=200
[菜鸟云验证调试器]【JS接口】writeSP 方法被调用 写入配置：kami:XYZ999
[菜鸟云验证调试器]【JS接口】close 方法被调用
关闭弹窗Html32487
[LaunchCheck] 开始检测是否可以跳转
[PopupCheck] HTML弹窗 需要=[Html32487] 已关闭=[Html32487]
[PopupCheck] ✅ 所有需要的弹窗ID均已关闭
[LaunchCheck] 所有弹窗已关闭，执行跳转
[菜鸟云验证调试器]前台Activity：com.example.huilang_AI.MainActivity
```

进程存活，`mResumedActivity = com.example.lieying/com.example.huilang_AI.MainActivity`。
截图：`docs/screenshots/01_card_page.png`（卡密页）、`02_main_ui.png`（主界面）。

---

## 6. 已排除的路线（实测）

| 路线 | 结果 | 原因 |
|---|---|---|
| 重打包 + 重签名 | ✗ | `JNI_ERR returned from JNI_OnLoad in libGRMY88.so` |
| 纯手机本地 VPN 代理 | ✗ | `Utils.isVpnActive()` → `msy.syncRuntime()` 杀进程 |
| 纯手机改全局代理 | ✗（无 root/Shizuku 时） | `WRITE_SECURE_SETTINGS` 需特权 |
| 直接写私有 SP | ✗（无 root） | `/data/data/.../shared_prefs/` 不可达；只能用 `adb restore` |
| 改 `libmsy-sdk.so` 自杀桩 | 可行但需 root + 重签 | 4 字节补丁 `0x770 → ret`，已静态验证但未采用 |

---

## 7. 缺口

- 真实标签表（66 类）由服务端下发（实测返回空数组）。
- `libGRMY88.so` 的 `AKP1` 载荷内容未解。
- 上游服务端改协议（如给 `/kami/` 加签名校验或改 HTML 结构）后，`data/fake_card.html` 与
  `blob` 需跟着更新——重新抓一次 `shell.php` 响应更新 `data/real_shell_resp.json` 即可。
