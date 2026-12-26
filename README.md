# 余忆（V0.9.0）

三年没回家。门开了，小满在路上练过好几遍的那句话，还没说出来。

这是一部以阿尔茨海默病与家庭照护为主题的中文现实主义互动叙事游戏（**V0.9.0 正式版**，部分 AI 生成）。你可以按响门铃、翻看旧物、看看鞋柜上的蓝边钥匙碟、接住母亲递来的梨，也可以在六章生活抉择中逐步理解母亲的认知变化。角色及情节为虚构，内置医学知识仅供健康科普与课堂交流，不能用于诊断。

- **在线试玩（手机 / 电脑浏览器直开）**：https://zhandeling.github.io/Yuyi/
- **GitHub 主仓库**：https://github.com/ZhanDeLing/Yuyi
- **Gitee 国内镜像**：https://gitee.com/zhandeling/yuyi

---

## 快速启动

1. **最省事启动（Windows 双击即玩，学校机房零依赖）**：
   - 双击根目录的 **`双击启动-余忆.bat`**（或终端运行 `python main.py`）。
   - 若本机已安装 PyQt5，自动启动原生 16:9 桌面窗口；若未安装 PyQt5，自动无缝切换为**零依赖本机浏览器模式**（读取根目录 `index.html` 与 `game/`，秒开不报错）。
2. **PyCharm 原生桌面版**：
   - 打开项目目录，在安装了 `PyQt5` 的虚拟环境中运行 `python main.py`（`Esc` 菜单、`F11` 全屏、`Space/Enter` 下一句、`A` 自动播放、`F` 快进、`S` 存读档、`M` 医学知识、`H` 回忆档案、`L` 最近对白）。
3. **Ren’Py 8.6.2 正式演出版**：
   - 将 Ren’Py Launcher 项目目录指向本仓库的上一级文件夹，选中本目录启动即可。
4. **手机局域网试玩 / 断网单文件版**：
   - 局域网真机：运行 `python phone.py`，同一 Wi-Fi 下手机浏览器访问终端输出的局域网地址（端口 `8026`），结束后按 `Ctrl+C`。
   - 断网离线单文件：运行 `python mobile/rebuild.py` 生成 `mobile/余忆-手机横屏版.html`（不提交进 Git）。

---

## 核心特色（V0.9.0）

- **六章剧情与四结局综合判定**：206 个剧情节点，融合原创“焦躁值”构想，综合判定 4 个结局（《未寄出的信》《双生镜像》《走失的黄昏》《以陌生人的名义》），支持 **9 节点纯净回溯** 与 **多槽位存读档**。
- **非打扰式医学知识库与双模 AI 助手**：内置 `MK01`–`MK08` 八张权威科普卡片（依据 WHO / NIA / CDC / Alzheimer's Association / NICE NG97），柔和圆点提示不打断剧情；默认 100% 离线检索，也支持自填个人 DeepSeek / 通义千问 / 智谱 / Kimi / OpenAI API Key（断网自动回退本地库，无硬编码密钥）。
- **交互式 3D 拆信与回忆档案**：完整拆封、抽纸、展开手写信纸与收起动画，收录至回忆档案随时重温。
- **团队零代码协作工具**：双击 **`双击打开可视化素材工具.bat`**（`tools/asset_studio.py`）或 **`双击更新配乐与音效.bat`**，可直接在浏览器修改台词、替换插画/UI/配乐并一键同步三端。

---

## 目录结构（三端轻量分层解耦）

详见 [docs/架构分层说明.md](docs/架构分层说明.md)：

- `game/book.json`、`game/medical_kb.json`：剧情数据与医学科普知识库（公共数据层）。
- `game/python-packages/yuyi_core.py`、`yuyi_med.py`：状态机、多结局判定、回溯与医学检索公共内核（Model 层）。
- `main.py` + `desktop/`（`viewmodel.py`、`audio.py`、`dialogs.py`、`stage_view.py`）：PyQt5 桌面版轻量 MVVM 分层。
- `mobile/src/`（`layout.html`、`style.css`、`state.js`、`med.js`、`overlays.js`、`stage.js`）+ `assemble.py`、`build_pages.py`、`rebuild.py`：网页与手机版模块化源码及拼装脚本。
- `game/script.rpy`、`yy_state.rpy`、`yy_styles.rpy`、`screen_*.rpy`：Ren’Py 8.6.2 模块化界面与演出脚本。
- `tests/routes.py`：全路径自动化回归校验（校验 4 结局可达、9 回溯节点、8 医学卡片与 HTML/Python 一致性）。

---

## 创作团队与声明

本作品为《数据科学与人工智能》课程结课实践作品（**部分 AI 生成**）：
- **占德龄（组长 / 成员 B）**：项目统筹、Python 核心引擎与三端工程实现、轻量 MVVM 解耦与测试打包
- **姚诗语（成员 A）**：原创六章剧本、人物设定、“焦躁值”多结局构想、医学科普资料调研
- **杜紫云（成员 C）**：美术风格与暖纸手绘视觉统筹、场景/立绘/CG 筛选、热点与界面排版评审

未使用真实患者病历；默认离线运行无需联网或模型密钥。中文字体为 Noto Serif CJK SC 子集，许可见 `game/OFL.txt`。Ren’Py 和 PyQt5 按各自许可另行获取。
