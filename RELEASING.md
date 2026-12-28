# 发布约定

从 **26-1227** 起，破幕观测站的对外版本号改用日期号 **`YY-MMDD`**，不再递增 1.0、1.1。上次发布的版本记为 **26-1226**，本次为 **26-1227**；后续小更新沿用日期号。

每次发布都必须使用新的日期号并创建新的 GitHub Release。**不要移动已发布的标签，也不要覆盖旧 Release 的标题、说明或安装包。** 已有用户依靠旧版本号判断是否需要更新。

## 发布前同步版本

以下位置必须使用同一个日期号：

- `silverledger/__init__.py` 与 `android/app/src/main/python/silverledger/__init__.py` 的 `__version__`。
- `__game_version__` 是《白银之城》的游戏版本号（当前为 `1.0`），展示在软件内「版本号」和「当前版本」处；它不随软件发布日期变化。软件日期号只用于发布物、程序元数据和导出图页脚，不要与游戏版本混用。
- `android/app/build.gradle` 的 `versionName`；同时把仅供 Android 系统的 `versionCode` 加 1，用于覆盖安装并保留账簿。它不是对外版本号。
- `packaging/windows/version_info.txt`：`ProductVersion` 写日期号；`FileVersion` 与两组数字元组写对应日期（`26-1227` → `26.12.27.0` / `(26, 12, 27, 0)`）。Windows 要求数字格式，所以这里保留数字映射。
- `README.md` 的当前版本与下载文件名；在 `docs/releases/` 新增 `YY-MMDD.md`，作为 GitHub Release 正文。
- 在 `docs/releases/YY-MMDD.md` 开头写一两条简短的更新要点，供客户端「关于」页的更新说明使用。

`python -m unittest discover -s tests -v` 会检查这些元数据与两个平台的版本是否一致。

## 构建安装包

**Windows**（在仓库根目录运行；需另行安装 PyInstaller，图标、版本资源与 spec 已在仓库内）：

```powershell
python -m PyInstaller --noconfirm --clean --distpath <构建目录>\dist --workpath <构建目录>\work packaging\windows\PomuObserver.spec
```

把生成的 `PomuObserver.exe` 命名为 `PomuObserver-YY-MMDD-windows-x64.exe`。

**Android**（在 `android/` 中用已安装的 Gradle 9.x 运行；SDK 与签名设置不提交）：

```powershell
gradle assembleRelease
```

把 `android/app/build/outputs/apk/release/app-release.apk` 命名为 `PomuObserver-YY-MMDD-android.apk`。仓库已开启 `android.overridePathCheck=true`，含中文的本地路径也可构建。签名配置来自未提交的 `android/keystore.properties`，请备份签名文件与密码；换签名会阻止覆盖安装。

## 发布 GitHub Release

1. 在 `release/` 放入两个安装包，并生成 `SHA256SUMS.txt`（每行 `<小写 SHA-256>  <文件名>`）；不要上传测试账簿、`data/`、签名文件或构建中间产物。
2. 用仓库内置的生成器重新生成自动更新清单：

   ```powershell
   python scripts\build_update_manifest.py
   ```

   脚本默认读取代码版本、Android `versionCode`、`docs/releases/YY-MMDD.md` 和 `release/` 中的两个附件，计算文件大小与 SHA-256，再写出 `release/update.json`。不要手工编辑清单；重新构建或替换附件后必须重新运行。可用 `--published-at` 写入 ISO 8601 发布时间，省略时客户端不显示该字段。
3. 提交代码（含 `release/update.json`）并给提交打新的同名标签，例如 `26-1228`。GitHub Release 标题使用中性格式 `破幕观测站 YY-MMDD`，不添加宣传短句；正文用 `docs/releases/` 中对应的 Markdown。请新建 Release，不要复用或覆盖旧版本。
4. 上传两个安装包与 `SHA256SUMS.txt`，确认它们全部挂在该 Release 下再公开。README 的下载链接指向 `releases/latest/download/`，发布新 Release 后才会指向新文件。

客户端首先读取仓库 `main` 分支的 `https://raw.githubusercontent.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/main/release/update.json`，不占 GitHub API 配额；清单临时不可用时会回退到 GitHub Releases API。下载按钮始终指向对应版本的 GitHub Release 附件。为了不让已升级的客户端短暂看到空链接，请先准备好附件，再公开新的 `release/update.json` 与 Release。自动检查只提示更新，不会自动下载或执行声明中的文件。
