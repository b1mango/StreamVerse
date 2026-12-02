# StreamVerse 维护上下文

## 2026-09-23 浏览器局部授权与批量同步

- 全局规则采用 Agent-settings 远程 main 的 rules，skills 按需参考。
- macOS Chrome/Edge 原生目录选择授权 + 只读书签；列表/读取/续期按操作恢复权限。独立 GUI 探针证实 macOS 27 从 EPERM 转为两个 Cookie 数据库可读，并可退出重启恢复。
- 同一真实 Profile 同步三个平台；域名/有效期过滤，失败平台保留旧 Cookie。授权先撤销，结果提交失败回滚 Cookie，设置原子持久化；清除后旧来源不能自动续期。
- 扫码降至其他方式末尾，保留 cookies.txt。
- Rust GUI 探针复用正式授权代码与 rookie，主 Profile 的 Bilibili/抖音/YouTube 关键 Cookie 均读取成功，退出重启后只读书签恢复并解密成功。
- Rust 109 项、脚本 9 项通过，svelte-check 0 错误/警告；独立审查发现的授权/保存一致性问题已修复。
- 尚未完成：正式 App 三平台在线解析、跨版本升级后书签稳定性、Windows GUI。控制正式 App 的工具授权未获响应，未重试。关键 Cookie 存在不等于平台服务端仍接受登录态，在线解析仍待用户验证。
- 测试包 App/DMG 已生成。现有图标后处理写入 FinderInfo 导致严格签名检查失败，本轮仅移除两个产物中 App 根目录该属性；校验随后通过，未改其他在途图标脚本，下次构建需留意此问题。


## 2026-09-21 抖音解析修复（本地 1.0.1 补丁）

- 复现旧请求返回 Argus `Uifid Not Found` / `Signature Not Found`；轮换 msToken 无法解决。
- 详情、用户资料、主页分页统一使用精简参数和 `open.douyin.com` 来源头，保留 Cookie 并单独发送 UIFID 请求头；移除桥接层旧 a_bogus 请求。403 不再误报超时，并校验业务状态和目标作品 ID。
- 实测单作品解析、主页跨页解析（限额 25 条）以及媒体 Range 下载返回 `206 video/mp4`；补充请求契约和异常回归测试。
- 请求兼容方案参考：https://github.com/SuInk/Diana/pull/612 ，本项目独立实现，无复制第三方代码。该方式经过当前实测，不代表平台长期保证兼容。
- 未发布远程版本；用户安装旧版不会自动获得本地补丁。

## 2026-09-21 长文案兼容补丁

- 修正上次精简参数时省略客户端版本导致的文案截断：接口声明 `version_code=290100`、`version_name=29.1.0`，与应用版本号独立。应用仍为 1.0.1。
- 对旧响应优先以 `item_title` + `caption` 恢复完整文案，不通过删除提示伪装恢复；单作品和主页共用处理。
- 使用反馈中的作品 `7687227684209042835` 对照实测，补充参数后返回完整文案与全部话题；新增回归测试。

## 2026-12-02 抖音主页批量修复

- 现象：主页批量报「抖音接口未返回有效数据」。复现确认 `/aweme/v1/web/aweme/post/` 不带签名时返回 200 空正文；vendor a_bogus 仍被拒（403 `Signature Not Found` 或空正文）；用户资料、作品详情不签名依旧正常。
- 作品列表改为对实际发送的查询串计算 X-Bogus（open.douyin.com 来源头不变），签名与 UA 绑定，请求固定发送 `DESKTOP_UA`。详情与用户资料保持不签名。
- 登录态：来宾只能拿到第一页（响应带 `not_login_module`），翻页返回无列表的 `status_code 0`。主页模式先检查 `sessionid`/`sessionid_ss` 是否过期，来宾翻页失败也报「登录态已失效」，命中 `is_auth_class_error`，已授权的浏览器来源会自动重取 Cookie 并重试一次。
- 实测：签名第一页 20 条均有格式；单作品解析不受影响；登录态续期后的跨页结果待用户重新导入登录态后验收。

## 长标题展示

- 单作品预览标题最多显示三行，超出省略；仅限制展示，不截断原始标题及文案数据，避免清晰度列表和下载按钮被长文案挤远。

## 当前基线

- 产品版本：`1.0.0`
- 桌面壳：Tauri 2
- 前端：Svelte 5 + TypeScript
- 后端：Rust
- 构建时 helper：Python 3.11 + PyInstaller；用户机器不需要 Python 或 pip
- 支持范围：抖音、Bilibili、YouTube 单视频；抖音和 Bilibili 主页批量；YouTube 频道与合集批量

1.0 是首个稳定版本。设置、任务、历史与认证使用当前稳定数据结构。

## 运行架构

三个平台 provider 内置在主程序中。项目没有动态 pack、远程 registry、模块安装器或首次启动依赖下载。

发布包包含四个 Tauri sidecar：

- `yt-dlp`：Bilibili / YouTube 解析与通用下载回退
- `deno`：yt-dlp 的 YouTube JavaScript 挑战求解
- `ffmpeg`：DASH 合流与音频提取
- `streamverse-helper`：抖音、Bilibili 主页和浏览器批量桥接

`sidecars.lock.json` 固定版本和 SHA-256。Deno 同时校验下载压缩包与解压后的可执行文件；`scripts/prepare-sidecars.mjs` 按目标 triple 校验并复制到 `src-tauri/binaries/`。

## 关键模块

- 前端壳层与工作流：[src/App.svelte](../src/App.svelte)
- 设置与 Cookie 授权：[src/lib/components/SettingsSheet.svelte](../src/lib/components/SettingsSheet.svelte)
- 虚拟化批量列表：[src/lib/components/BatchList.svelte](../src/lib/components/BatchList.svelte)
- 任务事件同步：[src/lib/backend.ts](../src/lib/backend.ts)
- Tauri 启动入口：[src-tauri/src/main.rs](../src-tauri/src/main.rs)
- IPC 与应用状态：[src-tauri/src/app.rs](../src-tauri/src/app.rs)
- 浏览器 Cookie：[src-tauri/src/auth.rs](../src-tauri/src/auth.rs)
- 内置 provider：[src-tauri/src/providers.rs](../src-tauri/src/providers.rs)
- sidecar 执行：[src-tauri/src/provider_runtime.rs](../src-tauri/src/provider_runtime.rs)
- 下载 facade：[src-tauri/src/ytdlp/mod.rs](../src-tauri/src/ytdlp/mod.rs)
- 任务控制：[src-tauri/src/ytdlp/controller.rs](../src-tauri/src/ytdlp/controller.rs)
- 传输与进程执行：[src-tauri/src/ytdlp/engine.rs](../src-tauri/src/ytdlp/engine.rs)
- 产物保存：[src-tauri/src/ytdlp/artifact.rs](../src-tauri/src/ytdlp/artifact.rs)

## Cookie 安全边界

- 首次浏览器读取前显示浏览器、Profile、平台域名和保存位置。
- `rookie-cookies` 只查询当前平台域名白名单。
- Chromium App-Bound Encryption 错误只允许二次确认后启动一次独立 UAC helper，主应用不提权。
- 不关闭用户浏览器，不调用 `cookies-from-browser`，不导出全站 Cookie。
- 手动 Header 和 `cookies.txt` 都由后端解析、过滤并原子写入应用认证目录。
- 前端不接收 Cookie 值或内部认证文件路径；日志不得记录 Cookie 值。

## 构建门禁

```powershell
npm ci
python -m pip install -r requirements-douyin-helper.txt pyinstaller==6.22.0
npm run build:helper
npm run prepare:sidecars
npm run check
npm test
npm run test:helper
cd src-tauri
cargo fmt --all -- --check
cargo clippy --all-targets -- -D warnings
cargo test --all-targets
```

GitHub Actions 在 Windows 生成 NSIS，在 macOS 生成 app/DMG。流水线只上传构建产物，不创建 Release。

## 待实机验证

- Windows Chrome / Edge / Firefox 的真实登录受限链接解析与下载
- Chromium App-Bound Encryption 的 UAC 取消、成功和失败路径
- macOS Chrome / Safari Cookie 读取与 DMG 启动 smoke test
- 三个平台对真实链接的长期稳定性与平台规则变动
