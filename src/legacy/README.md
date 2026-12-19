# legacy — 分析阶段的原始脚本（保留作证据）

这些脚本是分析过程中在原工作目录（`cases/zhuiying/`）下跑的，**路径按旧目录布局写死**：

- `make_clean_cfg.py`  → 读 `logs/real_shell_resp.json` + `shell_config.xml`，写 `logs/shell_config_new.xml`
- `make_restore_idx4.py` → 读 `logs/cert_orig.der` + `logs/shell_config_new.xml`，写 `logs/inject_backup_idx4.ab`
- `make_kit_blobs.py`  → 读 `logs/real_shell_resp.json` + `fake_card.html`，写 `logs/blob_*.txt`
- `verify_idx4.py`     → 打印 `logs/inject_backup_idx4.ab` 的 tar 成员

仓库里 **`src/make_blobs.py` 和 `src/make_inject.py` 是这两条流程重写后的自包含版本**
（输入固定为 `data/`，输出固定为 `data/`），重新生成产物请用新脚本。
