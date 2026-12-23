<p align="center">
  <img src="docs/app-icon.png" width="112" alt="破幕观测站图标">
</p>
<h1 align="center">破幕观测站</h1>
<p align="center">把《白银之城》的「破幕记录」留在本地，整理成看得懂的抽卡统计。<br><strong>不登录游戏账号 · 数据只保存在本机 · 非官方工具</strong></p>

![破幕观测站数据总览（演示数据）](docs/overview.png)

更多界面：[导入数据](docs/import.png) · [分析表预览](docs/analysis-sheet.png)

## 下载

| 平台 | 安装包 | 环境 |
| --- | --- | --- |
| Windows 电脑 | **[下载便携版 EXE](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/download/v1.0/%E7%A0%B4%E5%B9%95%E8%A7%82%E6%B5%8B%E7%AB%99-1.0-windows-x64.exe)** | Windows 10 / 11（64 位），无需安装 Python |
| Android 手机 | **[下载 APK](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/download/v1.0/%E7%A0%B4%E5%B9%95%E8%A7%82%E6%B5%8B%E7%AB%99-1.0-android.apk)** | Android 7.0 及以上 · 约 42 MB · arm64-v8a / x86_64 |

[SHA-256 校验文件](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/download/v1.0/SHA256SUMS.txt) · [v1.0 发布页](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/tag/v1.0)

## 功能

- **一键读取**：Windows 版在官方客户端登录并打开过「破幕记录」后，可直接读取本机缓存，拉取最近六个月的五个卡池。
- **四池分析**：分别统计垫抽、保底余量、五星平均抽数，以及限定角色与限定动机成本；五星记录可按卡池筛选。
- **分析表图片**：把当前账簿的抽卡总结、四池分析和五星记录排成一张 PNG，桌面端和 Android 版均可生成。
- **本地账簿**：多账簿切换、CSV / JSON 导入导出；另有官方记录链接、剪贴板、备份文件等导入方式。

## 快速开始

**Windows 电脑版**：下载 EXE 后放在可写目录并双击，浏览器会打开 `http://127.0.0.1:8765/`。到「导入数据」开始导入，再在「数据总览」查看统计或生成分析表。请保持启动时的命令行窗口开启，关闭后工具停止；账簿默认保存在 EXE 同目录的 `data\`。

**Android 手机版**：安装 APK 后可独立运行，支持官方记录链接或 CSV / JSON 备份导入。账簿保存在应用私有目录，卸载或清除应用数据前请先导出备份。

**同一 Wi-Fi 扫码导入（可选）**：Windows 版默认开启局域网入口。手机与电脑连接同一 Wi-Fi 后，用手机扫「导入数据」页的二维码，即可在手机端导入官方记录链接或上传 CSV / JSON 备份。只在本机使用时，可用 `--local-only` 参数启动来关闭该入口。

## 使用须知

- **一键读取仅限 Windows 版**。登录缓存过期时，请回到官方客户端重新打开「破幕记录」，或改用其他导入方式；官方记录通常有约 1 小时延迟。
- **数据不会上传**：Windows 账簿在 `data\silver-ledger.db`，Android 账簿在应用私有目录，均为未加密文件，请勿上传到网盘或 Git。仅 Windows 一键读取和官方链接导入会联网请求官方接口，没有遥测、广告或第三方统计。
- **局域网入口仅用于可信网络**：二维码链接含本次启动的访问凭证，重启或刷新后失效，请勿转发；手机端通过 HTTP 传输，不要在公共 Wi-Fi 开启。防火墙询问时，仅在需要扫码导入时允许「专用网络」。
- **统计口径**：趣味评级只是本地档位，不是官方概率，也不能预测下一抽。
- **安装说明**：Windows EXE 未做商业代码签名，Android APK 使用调试证书签名、未上架应用商店，系统可能提示未知发布者。Android 包已通过 release 构建、签名和静态打包校验，尚未在真机完成端到端测试。

## 开发与许可

桌面端仅依赖 Python 3.10+ 标准库，源码运行 `py -3 app.py`，运行测试 `py -3 -m unittest discover -s tests -v`；Android 工程位于 [android/](android/)。原创代码以 [MIT 许可](LICENSE) 发布；《白银之城》的游戏名称、角色图片、活动海报等素材版权归原权利人所有，不属于 MIT 授权范围。本项目为非官方工具，与游戏官方无关。
