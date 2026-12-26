# 项目概述与版本基线（《余忆》）

## 项目与版本

- **项目名称**：《余忆》（《数据科学与人工智能》课程结课综合实践作品，现实主义阿尔茨海默病与家庭照护互动叙事游戏，标注“部分 AI 生成”）
- **目标平台**：三端同步架构
  1. **网页 / 手机横屏版**：轻量在线入口 `index.html`（加载 `./game/...`，适配 GitHub Pages 与 iOS Safari）及离线单文件版 `mobile/余忆-手机横屏版.html`
  2. **Python 桌面版**：`main.py`（已装 PyQt5 时启动原生 16:9 窗口；未装 PyQt5 时自动降级为 `phone.py` 零依赖本机浏览器模式，默认绑定 `127.0.0.1:18026`）
  3. **Ren'Py 桌面演出版**：`game/script.rpy`（目标引擎 Ren'Py `8.6.2.26112614`）
  4. **配套协作工具**：`tools/asset_studio.py`（可视化素材与台词工坊，默认 `127.0.0.1:18028`）、`tools/replace_audio.py`（配乐音效替换脚本）
- **本次交接主版本（事实基线）**：
  - **路径**：`D:\余忆\Yuyi-Repo`
  - **Git 分支 / 提交**：`main` / `1fc55fcb6985fc7f6c365f63ff2d65765604a85d`（工作区除本交接目录 `qa/` 外完全干净）
  - **版本号标识**：`v0.8.8-1fc55fc`（在 V0.8.8 基础上已合入 `双击启动-余忆.bat` 纯 ASCII 修复、`phone.py` 静态资产服务、以及组员修改后的 `game/book.json` 并重新生成 `index.html`）
  - **公开地址**：
    - GitHub：`https://github.com/ZhanDeLing/Yuyi`
    - Gitee：`https://gitee.com/zhandeling/yuyi`
    - 在线试玩（GitHub Pages）：`https://zhandeling.github.io/Yuyi/`（实际可访问性需测试时在线确认）
- **关键文件与构建指纹（核对日期：2026-12-25，详见 `EVIDENCE/version-artifact-audit.txt`）**：
  - `main.py`：`58,004 B` / `sha256=a37b696d0ba62c5aed9735d12cd517dfd5704ee7ab22fbdea82353297ba74d48`
  - `phone.py`：`4,167 B` / `sha256=f019606096865b8cd97437f52a8347f35c6d4c0fad06105d577ea30059951d49`
  - `index.html`：`271,507 B` / `sha256=d284b9dcbf590595a7e1d5050eaceeb19d77c9771c9cbc90c7992857d83e420a`（已确认与当前 `game/book.json` 同步）
  - `game/script.rpy`：`51,538 B` / `sha256=2474942587b0dee6fb045384207bcdd4234f10b0305f5944443b560c204d9cde`
  - `game/book.json`：`230,355 B`（206 节点）/ `sha256=bf2da5f06794c3d15179a1098a85471fa6f56f1c7f8d1828334db3cb094369f8`
  - `game/medical_kb.json`：`33,946 B`（8 张科普卡片 `MK01`–`MK08`）/ `sha256=43d96a18751c1d5867ce6ec54db59e6cc2ff2de219f3d7601c521156dc3b950d`
  - `game/python-packages/yuyi_core.py`：`22,276 B` / `sha256=6737a188408f446965b9cd9d5a96b0af7bde7f51a5c947a44f01e04084f0709f`
  - `game/python-packages/yuyi_med.py`：`12,735 B` / `sha256=ab23142bee9b1f7b6625d76f479b1ad907c57ce81017d153a4abde9e1dbfeea4`
  - `mobile/template.html`：`72,952 B` / `sha256=48eacfd6a353f0956e2404fb34a95856da9f9d3d74faa0cb66c61d82c3ed657b`
  - `tools/asset_studio.py`：`40,945 B` / `sha256=d3b3e6274f7262633bff2afdee685deb40ae72658ede68e199d0bdc445348192`
  - 运行环境基线：Windows 11，本机系统 Python `3.15.2`（无 PyQt5），Ren'Py SDK `8.6.2.26112614`（位于 `D:\RenPy\renpy-8.6.2-sdk\`）。

### 候选版本与外部产物隔离说明（避免测试错版本）

本机磁盘同时存在以下历史/候选产物，**均独立于本次主交接版本 `D:\余忆\Yuyi-Repo`**，测试时切勿混测：

| 候选位置 | 分支 / 形态 | 与主版本 `1fc55fc` 的主要差异 |
| --- | --- | --- |
| `D:\余忆\Yuyi-Refactor-Test` | `dev/modular` / `30e9929`（另有 3 个未提交改动：`game/book.json`、`index.html`、`tools/asset_studio.py`） | 三端轻量 MVVM 模块拆分（`desktop/`、`mobile/src/`、7 个 `.rpy`）、自动播放遇互动暂停续播修复、`asset_studio.py` UTF-8 BOM 容错 |
| `D:\余忆\余忆-V0.8.9-测试版.zip` | 打包 ZIP（`114,824,202 B`） | 打包自 `30e9929`，**尚未**包含后期 `1/book.json` 改动与 `asset_studio.py` BOM 容错 |
| `D:\余忆\课程提交材料包-V0.8.8\` | 历史归档包（源码 ZIP `142.96 MB`、离线单文件 `41.42 MB`） | 打包于 `双击启动-余忆.bat` 修复与 `1/book.json` 更新之前 |
| `D:\余忆\0.7版_V07锁定备份` / `0.6版` | 只读历史备份 | 锁定留底，不得修改或作为当前验收目标 |

## 范围与来源

- **本次模式**：`handoff`（开发交接）。仅核对当前项目与运行产物、整理自包含测试资料，**未修改任何业务代码**，不代替独立测试（`test`）与最终验收（`acceptance`）。
- **事实与需求来源**：
  1. **课程任务书**：`D:\余忆\老师给的\数据科学作品任务书.pdf`（已与 `数据科学作品任务书新.pdf` 做 SHA-256 比对，两者完全一致）。
  2. **用户已确认的产品与界面锁定要求**：
     - 团队分工与署名：占德龄（组长 / 成员 B / 程序与测试）、姚诗语（成员 A / 原创剧本与“焦躁值”构想）、杜紫云（成员 C / 美术与界面视觉）；保留原作者贡献归属。
     - 主菜单锁定 V0.7 五按钮布局（开始游戏、继续游戏、医学知识、回忆档案、设置与说明；桌面端可多 1 个退出按钮）；回忆档案即结局收藏系统，不另开独立入口。
     - 医学知识卡片保留 `MK01`–`MK08` 左右分栏、离线默认/在线可选双模式、推荐提问与自主输入、柔和红点提醒、不弹窗打断剧情、严禁硬编码开发者 API Key。
     - 多结局综合判定（4 结局）、9 节点纯净回溯、多槽位存读档（覆盖/删除/清空需二次确认）、3D 拆信完整交互、音量独立调节（BGM/SFX/静音）。
     - `mobile/余忆-手机横屏版.html` 与轻量 `index.html` 均需保证离线或公网可独立运行。
  3. **当前源码与可运行核对证据**：
     - `EVIDENCE/version-artifact-audit.txt`（源码与外部产物大小及 SHA-256 指纹）
     - `EVIDENCE/routes-check.txt`（`python tests/routes.py` 实际执行输出，退出码 0）
     - `EVIDENCE/http-smoke-check.txt`（`phone.py` 本地 HTTP 服务实测 `/`、`/game/book.json`、`/game/art/bg/cover.png` 返回 200，越权路径 `/game/../main.py` 返回 403）
