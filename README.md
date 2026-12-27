<p align="center">
  <img src="docs/app-icon.png" width="104" alt="破幕观测站图标">
</p>
<h1 align="center">破幕观测站</h1>
<p align="center">把《白银之城》的「破幕记录」留在本地，整理成看得懂的抽卡统计。<br><strong>不登录游戏账号 · 数据只保存在本机 · 非官方工具</strong></p>

![破幕观测站数据总览（演示数据）](docs/overview.png)

## 下载

- **Windows 10 / 11（64 位）**：[PomuObserver-1.0-windows-x64.exe](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/PomuObserver-1.0-windows-x64.exe)，免安装，双击运行。
- **Android 7.0 及以上**：[PomuObserver-1.0-android.apk](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/PomuObserver-1.0-android.apk)，约 43 MB，可在应用内独立使用。
- [SHA-256 校验文件](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases/latest/download/SHA256SUMS.txt) · [全部版本与更新说明](https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool/releases)

当前统一版本：**1.0**。

## 主要功能

- **本地账簿**：多账簿管理，CSV / JSON 导入导出，官方记录链接、剪贴板与备份文件导入。
- **抽卡分析**：按卡池统计抽数、五星、平均出金与垫抽进度，并生成可保存的分析表图片。
- **五星图鉴**：无需导入账簿，即可按「角色」「动机」分类查看已收录的全部 21 幅五星立绘（7 位五星角色、14 件五星动机）。点击五星动机可查看大图、身份、主属性与简介；简介文字取自 [graynote.cn 动机档案](https://www.graynote.cn/motives/)。
- **Windows 一键读取**：在官方客户端登录并打开过「破幕记录」后，可直接读取本机缓存中的近期记录。
- **Android 自动捕获**：通过本机 VPN 引导游戏显示记录链接，自动选择《白银之城》并识别剪贴板中的本次错误页文字；导入完成后保持捕获，无需重新开启 VPN。
- **同一 Wi-Fi 扫码导入（可选）**：Windows 端开启局域网入口后，手机扫码即可在本机导入。

## 快速开始

**Windows**：运行 EXE，浏览器会打开 `http://127.0.0.1:8765/`。按「导入数据」页的指引操作，再查看「数据总览」。请保持启动后的命令行窗口开启；账簿默认保存在 EXE 同目录的 `data\`。

**Android**：安装 APK 后打开「导入数据」，可按需选择自动捕获、手动粘贴官方记录、CSV / JSON 导入。账簿位于应用私有目录，卸载或清除应用数据前请先导出备份。

> **自动捕获的时效提醒**：在 Android 点「开启自动捕获」，应用会自动选择《白银之城》（找不到时再从列表选）；按提示授予本机 VPN 和通知权限，然后**重新进入**游戏「破幕记录」。等页面出现无法连接的提示后，全选并复制**这次新出现的错误页文字**，立刻切回破幕观测站。  
> **如果应用没有自动捕获，请马上把刚复制的错误页文字粘贴到「手动粘贴官方记录」并导入，整个过程一定要快。链接有效期很短，拖久了 URL 会失效，只能彻底退出并重开游戏重新获取。**  
> 导入完成后自动捕获仍会继续，**无需重新开启 VPN**，可连续获取下一条记录；需要停止时，点应用里的「停止自动捕获」或通知栏的「停止」。自动捕获仅对所选游戏查询破幕记录官方域名时返回本机 DNS 失败，不读取 HTTPS 内容，也不需要电脑或同一 Wi-Fi；其他 VPN、系统限制或不可选中的错误页可能导致自动捕获不可用。

更多界面：[导入数据](docs/import.png) · [分析表预览](docs/analysis-sheet.png)

## 使用须知

- 一键读取仅限 Windows 版；登录缓存过期时，请回到官方客户端重新打开「破幕记录」，官方记录通常有约 1 小时延迟。
- 账簿为未加密的本地文件，请勿上传到网盘或 Git。只有 Windows 一键读取和官方链接导入会请求官方接口，没有遥测、广告或第三方统计。
- 局域网入口仅供可信网络使用；二维码链接含本次启动的访问凭证，重启或刷新后失效，请勿转发。只在电脑本机使用时，可用 `--local-only` 启动。
- Windows EXE 未做商业代码签名，Android APK 使用调试证书签名、未上架应用商店；系统可能提示未知发布者。
- 统计口径与趣味评级仅作娱乐参考，不等于官方概率，也不能预测下一抽。

## 开发与许可

桌面端仅依赖 Python 3.10+ 标准库：运行 `python app.py`，测试 `python -m unittest discover -s tests -v`。Android 工程在 [`android/`](android/)，单元测试由 GitHub Actions 自动运行。

原创代码以 [MIT 许可](LICENSE) 发布；《白银之城》的游戏名称、角色立绘、活动海报等素材版权归原权利人所有，不在 MIT 授权范围内。本项目与游戏官方无关。感谢 **狩妊** 的支持。
