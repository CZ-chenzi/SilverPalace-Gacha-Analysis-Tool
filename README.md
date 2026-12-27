<p align="center">
  <img src="docs/app-icon.png" width="104" alt="破幕观测站图标">
</p>
<h1 align="center">破幕观测站</h1>
<p align="center">把《白银之城》的「破幕记录」留在本地，整理成看得懂的抽卡统计。<br><strong>不登录游戏账号 · 数据只保存在本机 · 非官方工具</strong></p>

![破幕观测站数据总览（演示数据）](docs/overview.png)

## 下载

- **Windows 10 / 11（64 位）**：[PomuObserver-26-1227-windows-x64.exe](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/PomuObserver-26-1227-windows-x64.exe)，免安装。
- **Android 7.0 及以上**：[PomuObserver-26-1227-android.apk](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/PomuObserver-26-1227-android.apk)，可独立使用，可从旧版直接覆盖安装。
- [SHA-256 校验](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/SHA256SUMS.txt) · [更新说明](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases)

当前版本：**26-1227**。小更新使用日期号（上次 **26-1226** → 本次 **26-1227**），不再递增 1.0、1.1。这是软件的发布日期版本；软件内「版本号」显示的是《白银之城》的游戏版本 **1.0 焚尽灰姑娘**。

## 本版亮点

- **五星图鉴**：不用导入账簿，按「角色」「动机」浏览 21 幅五星立绘（7 位角色、14 件动机）；点击动机可看高清大图与档案。
- **五星记录**：数据总览里紧挨垫抽进度、最新在上；详细记录页仍按序号升序。
- **Android 自动捕获**：自动选择《白银之城》；导入后继续捕获，无需重新开启 VPN，点「停止」才结束。

![五星图鉴的动机页（演示数据）](docs/catalog.png)

## 功能与开始

- **Windows**：运行 EXE，浏览器会打开 `http://127.0.0.1:8765/`。按「导入数据」指引操作，保持命令行窗口开启；账簿默认在 EXE 同目录的 `data\`。除手动导入外，还可一键读取本机近期官方记录，或在同一 Wi-Fi 下用手机扫码导入。
- **Android**：打开「导入数据」，可自动捕获、手动粘贴官方记录或导入 CSV / JSON。账簿在应用私有目录，卸载或清除数据前请先导出备份。
- **本地账簿**：支持多账簿、CSV / JSON 导入导出与分析表图片；不登录游戏账号，无遥测、广告或第三方统计。

> **自动捕获提示**：开启后按提示授予本机 VPN 与通知权限，再重新进入游戏「破幕记录」。出现无法连接提示后，立刻全选并复制**这次新出现的错误页文字**，回到破幕观测站；未自动识别时请马上粘贴到「手动粘贴官方记录」。链接有效期很短，超时需彻底退出并重开游戏。导入后仍会继续捕获，无需重新开启 VPN。此功能仅在所选游戏查询破幕记录官方域名时返回本机 DNS 失败，不读取 HTTPS 内容；其他 VPN 或系统限制可能导致不可用。

更多界面：[导入数据](docs/import.png) · [分析表预览](docs/analysis-sheet.png)

## 使用须知

- 请勿上传未加密的账簿；局域网入口仅限可信网络，二维码含本次启动的访问凭证。仅本机使用可加 `--local-only`。
- Windows 一键读取限于本机近期记录；缓存过期时请回官方客户端重开「破幕记录」，官方记录通常有约 1 小时延迟。
- 链接导入若遇到官方限流，会自动等待并重试数次；仍提示「请求较多」时请稍候，再重新打开游戏「破幕记录」获取新链接，不要反复提交旧链接。
- EXE 未做商业代码签名，APK 为自签名且未上架应用商店。统计与评级仅供参考，不能预测下一抽。

## 开发与许可

Windows 端仅依赖 Python 3.10+ 标准库：`python app.py`；测试：`python -m unittest discover -s tests -v`。Android 工程在 [`android/`](android/)，日期版发布流程见 [RELEASING.md](RELEASING.md)。

原创代码以 [MIT 许可](LICENSE) 发布；游戏名称、角色立绘、活动海报等素材版权归原权利人，不在 MIT 授权范围内。本项目与游戏官方无关。感谢 **狩妊** 的支持。
