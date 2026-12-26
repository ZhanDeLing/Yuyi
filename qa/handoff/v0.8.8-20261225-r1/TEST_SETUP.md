# 测试环境搭建与启动指南（《余忆》v0.8.8-1fc55fc）

## 启动与依赖

### 1. 环境与依赖清单
- **操作系统**：Windows 10 / 11（推荐）；网页版同时支持 Android 浏览器与 iOS Safari（通过本地局域网或 GitHub Pages 访问）。
- **基础依赖（零第三方包即可启动网页/浏览器桌面/协作工具）**：
  - Python `3.8+`（本机实测 `3.15.2`，仅依赖标准库）。
- **可选依赖（按测试端按需准备）**：
  - **PyQt5 原生桌面版**：需在支持 PyQt5 预编译包的 Python 环境（通常 Python `3.10`–`3.12` 或 PyCharm 既有虚拟环境）执行 `pip install -r requirements.txt`（内容为 `PyQt5>=5.15`）。**提示**：Python `3.14`/`3.15` 常无 PyQt5 官方 wheel，切勿在系统 Python 3.15 强行安装，建议直接用 PyCharm 独立虚拟环境。
  - **Ren'Py 桌面演出版**：Ren'Py SDK `8.6.2`（本机已安装于 `D:\RenPy\renpy-8.6.2-sdk\`）。
  - **在线 AI 模式测试**：需联网环境及测试者自有 OpenAI 兼容 API Key（如 DeepSeek、通义千问、智谱 GLM、Kimi）。

### 2. 四种启动方式（均在 `D:\余忆\Yuyi-Repo` 下操作）

1. **方式 A：本机浏览器桌面模式（最快，零第三方依赖，推荐首选）**
   - 直接双击 `双击启动-余忆.bat`，或在终端执行：
     ```powershell
     cd D:\余忆\Yuyi-Repo
     python -u main.py
     ```
   - 若当前 Python 未装 PyQt5，程序自动启动本机服务 `http://127.0.0.1:18026/`（端口占用时自动分配空闲端口）并拉起系统浏览器；按 `F11` 可全屏。
2. **方式 B：PyQt5 原生桌面窗口模式**
   - 在已安装 `PyQt5` 的 PyCharm 虚拟环境中运行 `main.py`：
     ```powershell
     <PyQt5虚拟环境>\python.exe D:\余忆\Yuyi-Repo\main.py
     ```
3. **方式 C：局域网手机真机 / 离线单文件测试**
   - **局域网真机（含 iOS Safari）**：确保电脑与手机连同一可信 Wi-Fi，运行 `python phone.py`，用手机浏览器访问终端打印的 `http://<电脑局域网IP>:8026/`。
   - **断网单文件版（Android / PC 浏览器）**：直接用浏览器打开 `mobile\余忆-手机横屏版.html`（若未生成，先运行 `python mobile/rebuild.py`）。
   - **公网在线试玩**：联网访问 `https://zhandeling.github.io/Yuyi/`（前提：GitHub Pages 已开启）。
4. **方式 D：Ren'Py 8.6.2 正式演出版与静态检查**
   - 启动游戏：打开 Ren'Py Launcher（`D:\RenPy\renpy-8.6.2-sdk\renpy.exe`），将项目目录指向 `D:\余忆\Yuyi-Repo` 并点击“启动项目”。
   - 命令行静态检查（Lint）：
     ```powershell
     & "D:\RenPy\renpy-8.6.2-sdk\lib\py3-windows-x86_64\python.exe" "D:\RenPy\renpy-8.6.2-sdk\renpy.py" "D:\余忆\Yuyi-Repo" lint
     ```
5. **方式 E：可视化素材与台词协作工坊（测试前请先复制项目副本！）**
   - 双击 `双击打开可视化素材工具.bat` 或运行 `python tools/asset_studio.py`，浏览器访问 `http://127.0.0.1:18028/`。

### 3. 一键自动化校验与日志诊断
- **全剧情/结局/元数据一致性回归**：
  ```powershell
  cd D:\余忆\Yuyi-Repo
  python tests/routes.py
  ```
  预期输出：`OK 4 endings reachable: ['A', 'B', 'C', 'D'] | 9 checkpoints: 9 | 8 med cards: ['MK01', ..., 'MK08'] | preset routes visited 194/206 nodes | HTML/Python parity OK`。
- **诊断方法**：
  - 网页版：浏览器按 `F12` 查看 `Console` 与 `Network`（确认 `/game/...` 静态资源无 404）。
  - 桌面版：保留命令行黑框观察标准输出与 Python 异常堆栈。
  - Ren'Py 版：查看项目根目录生成的 `log.txt` / `traceback.txt`。

## 账号与数据重置

### 1. 测试账号与会话准备
- **游戏本体无需注册登录账号**；各端通过本地存储区分会话：
  - **网页版多会话隔离**：使用浏览器“无痕/隐私窗口”或切换不同端口启动 `phone.py`（`localStorage` 按 `origin` 端口隔离），即可模拟全新的首次进入玩家。
  - **在线 AI 助手测试凭据**：不使用任何内置或他人密钥；测试者可准备：
    1. **负向测试假 Key**：如 `sk-test-invalid-0000`（用于验证 401 报错提示与自动回退离线知识库）；
    2. **正向测试个人 Key**（可选）：测试者自有临时低额度 Key，测完立即点界面「一键清除本机 Key」。

### 2. 测试数据初始化、备份与重置方法
- **网页 / 手机版**：
  - **导出备份**：打开「存读档」→ 点击导出 JSON 保存当前进度。
  - **界面重置**：打开「设置与说明」或「存读档」→ 点击「清空所有进度」并二次确认。
  - **彻底清空**：浏览器 `F12` → `Application` → `Local Storage` → 删除对应源的 `yuyi_*` 键值后刷新。
- **PyQt5 桌面版**：
  - 存档路径：`%LOCALAPPDATA%\Yuyi-v06\state.json`（由 `QStandardPaths.AppDataLocation` 决定）。
  - **备份**：测试前复制 `state.json` 为 `state.json.bak`；**重置**：关闭程序后删除 `state.json` 即可恢复全新初始状态。
- **Ren'Py 版**：
  - 存档位于 Ren'Py 默认存档目录（通常 `%APPDATA%\RenPy\Yuyi*` 或 `game/saves/`）。
  - **重置**：备份后删除 `persistent` 与 `*.save` 文件即可恢复初始态。
- **可视化素材工具测试隔离**：
  - 若测试改台词/换图功能，**务必先复制一份临时副本目录**，不要直接在主仓库 `D:\余忆\Yuyi-Repo` 中留存脏数据；工具修改前会在同目录自动生成 `素材原稿备份/`，点击界面“恢复原版”或 `git checkout -- game/` 即可还原。

## 安全限制

1. **严禁修改业务代码与正式历史备份**：独立测试期间不得改动 `D:\余忆\Yuyi-Repo` 业务源码，不得触碰 `D:\余忆\0.7版_V07锁定备份` 与 `0.6版`。
2. **密钥与隐私保护**：严禁把任何真实 API Key、真实个人病历或真实个人身份信息写入测试报告、截图、日志或 Git 仓库；若截图包含接口设置页，确认 API Key 处于掩码状态。
3. **局域网服务边界**：运行 `phone.py`（监听 `0.0.0.0:8026`）时仅限在可信局域网内使用，不得映射至公网，测试完毕按 `Ctrl+C` 关闭。
4. **无破坏性外部操作**：测试期间不要运行 `一键同步到GitHub和Gitee.bat`（避免向公开仓库推送测试脏数据）。
