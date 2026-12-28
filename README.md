<p align="center">
  <img src="docs/app-icon.png" width="104" alt="破幕观测站图标">
</p>
<h1 align="center">破幕观测站</h1>
<p align="center">把《白银之城》的「破幕记录」留在本地，整理成看得懂的抽卡统计。<br><strong>本地离线 · 无需登录游戏账号 · 非官方工具</strong></p>

![破幕观测站数据总览（演示数据）](docs/overview.png)

## 下载

- **Windows 10 / 11（64 位）**：[PomuObserver-26-1227-windows-x64.exe](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/PomuObserver-26-1227-windows-x64.exe)，免安装。
- **Android 7.0 及以上**：[PomuObserver-26-1227-android.apk](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/PomuObserver-26-1227-android.apk)，可独立使用，可从旧版覆盖安装。
- [SHA-256 校验](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/SHA256SUMS.txt) · [更新说明](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases)

当前版本：**26-1227**。

## 功能

- **本地账簿**：支持多账簿、CSV / JSON 导入导出和分析表图片；不登录游戏账号，无遥测或广告。
- **限定池保底分析**：限时剧目与限时独白分别统计。只有限定五星会清零对应的限定保底，常驻五星保留已垫抽数；同时展示五星总出率、限定出率与平均每限定五星所需抽数。
- **五星图鉴与记录**：无需导入即可按角色、动机浏览 21 幅五星立绘；数据总览中的五星记录紧挨垫抽进度，最新在上。
- **自动检查更新**：在「关于」页读取 GitHub 公开更新清单，发现新版本时提示下载入口；可关闭自动检查，只检查、不自动下载或安装。
- **Android 自动捕获**：自动选择《白银之城》，导入后继续捕获，无需重新开启 VPN，点「停止」才结束。

## 开始使用

- **Windows**：运行 EXE，浏览器会打开 `http://127.0.0.1:8765/`。按「导入数据」指引操作；账簿默认保存在 EXE 同目录的 `data\`。
- **Android**：打开「导入数据」，可自动捕获、手动粘贴官方记录，或导入 CSV / JSON。账簿保存在应用私有目录，卸载或清除数据前请先导出备份。
- 请勿上传未加密的账簿；二维码含本次启动的局域网访问凭证。统计与评级仅供参考。安装包未做商业代码签名，请只从本仓库的 Release 下载。

## 开发与许可

Windows 端仅依赖 Python 3.10+ 标准库：`python app.py`；测试：`python -m unittest discover -s tests -v`。Android 工程在 [`android/`](android/)，发布流程见 [RELEASING.md](RELEASING.md)。

原创代码以 [MIT 许可](LICENSE) 发布；游戏名称、角色立绘、活动海报等素材版权归原权利人。本项目与游戏官方无关。感谢 **狩妊** 的支持。
