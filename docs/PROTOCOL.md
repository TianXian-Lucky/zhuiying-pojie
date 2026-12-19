# 协议参考（实测）

## 1. 下发配置：`POST /shell.php`

URL 地址池（`java.trade.security.i.a[]`，6 项，按 index 轮询）：

| index | URL 模板 |
|---|---|
| 0 | `https://shell.yunzhuru.com/shell.php?version=166&appid=` |
| 1 | `https://shell.yunzhuru.cn/shell.php?version=166&appid=` |
| 2 | `https://<随机子域>.yunzhuru.com/shell.php?version=166&appid=` |
| 3 | `https://<随机子域>.yunzhuru.cn/shell.php?version=166&appid=` |
| 4 | `http://<随机子域>.yunzhuru.com/shell.php?version=166&appid=` |
| 5 | `http://<随机子域>.yunzhuru.cn/shell.php?version=166&appid=` |

`shell_protected` SP：`last_url_index`（int）、`last_url_source`（string，`get`/`post`）。

### 请求体（顺序固定，x-www-form-urlencoded）

| 字段 | 示例值 | 说明 |
|---|---|---|
| package | `com.example.lieying` | 包名 |
| version_name | `1.0` | |
| version_code | `60` | |
| appid | `62997` | |
| appkey | `10961` | |
| key | `<卡密>` | 空字符串时也会发 |
| did | `<ANDROID_ID>` | `Settings.Secure.android_id` |
| system_dns_ip | `<解析 IP>` | |
| shell_version | `166` | |
| brand | `Xiaomi` | |
| model | `M2012K11AC` | |
| android_version | `13` | |
| sdk_int | `33` | |
| abi | `arm64-v8a` | |

`User-Agent: okhttp/4.12.0`。

### 响应

`Base64( IV[16] + AES-CBC-PKCS5(JSON) )`，AES key = `1234567890abcdef`（`mFICkkMBgZxETVWAUk` 常量）。

字段（`data/real_shell_resp.json` 为实测原始响应）：

| 字段 | 类型 | 含义 / 绕过取值 |
|---|---|---|
| disable | bool | **true → 立即杀进程**；伪造为 false |
| keystate | string | 仅 UI 展示（"key不合法" / "key正常"） |
| offline | bool | 离线模式；false |
| websocket | bool | 长连接心跳；false |
| enableHook | bool | hook 开关；false |
| ban_Root / ban_Xposed / ban_Emulator / ban_VirtualApp / ban_DualApp | bool | 环境检测；false |
| screen_priority | bool | |
| blackActivities / black_package / black_package_list / new_black_package_list | | 黑名单 |
| enable_popup_kill_all / kill_type / enable_popup_keywords / popup_keywords / popup_newkeywords / popup_type / replace | | 弹窗/替换规则 |
| enable_sp_put / sp_put / enable_sp_get / sp_get / enable_sp / sp | | SP 读写下发 |
| enablePopups / popups | | 全屏弹窗 |
| enableImagePopups / imagepopups | | 图片弹窗 |
| **enablehtmlPopups / htmlpopups** | | **HTML 弹窗（含卡密页）** |
| enableMessagePopups / Messagepopups | | 消息弹窗 |
| enableinputPopups / inputpopups | | 输入框弹窗 |
| enabledex / dex_list / newactivity / view | | 动态 dex |
| appid / appkey / key | | 回显 |
| classes（可选） | array | 目标标签（实测返回空） |

`htmlpopups[i]`：`{id, enable, other[], lock, white_list[], black_list[], html}`。
本样本卡密页：`id = "32487"`，`html` 约 34 KB。

### 轮询与失败

- 单地址失败计数 ≥3 → 重置计数并前进到下一个 index。
- 两套地址池各失败 2 轮 → `ActivityKeeper.clearAllMasks()` → `msy.syncRuntime()` kill。
- 因此 **必须让首次请求成功**（`last_url_index=4` + 本地代理响应）。

---

## 2. 卡密验证：`POST /kami/`

```
POST https://abc.yunzhuru.com/kami/
Content-Type: application/x-www-form-urlencoded

appid=62997&appkey=10961&key=<卡密>&did=<ANDROID_ID>
```

响应 `text/plain`：`body === "ok"` 为通过，否则显示 body 文本（如 `未知的设备Id`）。
响应头带 `x-kami-nonce` / `x-kami-sign-time` / `x-kami-sign-token`（客户端不校验）。

调用点：卡密页 JS `androidApi("verifyCardKey2")` → Java `JsInterface.verifyCardKey2`（OkHttp）。

---

## 3. JS ↔ Java 桥（`k2` 注入的 `Android` 对象）

| JS 调用 | Java 方法 | 行为 |
|---|---|---|
| `readSP(key)` | JsInterface.readSP | 读 `shell_protected` 同名键 |
| `writeSP(key,val)` | JsInterface.writeSP | 写 SP（`kami`、`kamiAutoVerify`） |
| `verifyCardKey2(id, url, card, cb)` | JsInterface.verifyCardKey2 | OkHttp POST /kami/，回调 `window.<cb>(success, code, body, headers)` |
| `close(id)` | JsInterface.close | `new z(this, str, 0)` → 关闭弹窗 + 触发 LaunchCheck |
| `log(msg)` | JsInterface.log | 输出 `卡密验证结果：...` 日志 |

`k2` 把 `{#id#}` / `{popupId}` 替换为弹窗 id（32487），并 `loadDataWithBaseURL` 加载 `html`。

---

## 4. 本地代理响应（`src/ProxyKit.cs`）

| 请求 | 响应 |
|---|---|
| `CONNECT *.yunzhuru.com/.cn:443` | `502 Bad Gateway`（客户端回退明文 HTTP） |
| `http://*/shell.php*` | `200` + `data/blob_card.txt` 或 `blob_nopopup.txt` |
| `*/kami/*` | `200` + `ok` |
| 其它 `*/yunzhuru*` | `404` + `{}` |
| 非 yunzhuru 请求 | 透明转发 |

`blob` = 同 §1 响应格式的 Base64+AES，配置为"干净 cfg + 改造 HTML"（`src/make_blobs.py` 生成）。
