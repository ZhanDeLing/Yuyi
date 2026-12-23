# 《余忆》三人 Git 协作与双仓（GitHub + Gitee）同步指南

## 一、三人分工与防冲突铁律
- **姚诗语（成员 A · 剧本）**：只编辑 `game/book.json`（用 `双击打开可视化素材工具.bat` 改台词）。
- **杜紫云（成员 C · 美术/音频）**：只替换 `game/art/`、`game/music/`、`game/sfx/`。
- **占德龄（组长 / 成员 B · 程序）**：维护 `main.py`、`game/script.rpy`、`mobile/`、`tools/`、`tests/`，每次合并后运行：
  ```bash
  python mobile/build_pages.py
  python mobile/rebuild.py
  python tests/routes.py
  ```

## 二、每天协作 2 步法（推荐用 PyCharm 左上角 Git 菜单或 GitHub Desktop）
1. **开工前先拉取**：`git pull`（拿到队友最新修改）。
2. **改完后提交并推送**：`git add .` → `git commit -m "说明改了什么"` → `git push`。

## 三、首次绑定 GitHub + Gitee 双仓库（由组长执行一次即可）
1. 在 GitHub 和 Gitee 各新建一个**空仓库**（不要勾选初始化 README）。
2. 在本目录打开终端，依次运行（把尖括号换成你的真实仓库地址）：
   ```bash
   git remote add origin <你的GitHub仓库地址.git>
   git remote add gitee <你的Gitee仓库地址.git>
   git push -u origin main
   git push -u gitee main
   ```
   > 首次推送会弹出浏览器官方登录窗口授权，无需在任何文件里写密码。
3. **开启苹果手机可直连的免费在线试玩链接（GitHub Pages）**：
   - 打开你的 GitHub 仓库 → **Settings → Pages → Branch 选 `main`，目录选 `/ (root)` → Save**。
   - 等 1 分钟，GitHub 会生成 `https://<你的用户名>.github.io/<仓库名>/` —— **iPhone 自带 Safari 1 秒打开、支持添加到主屏幕真全屏**，且可作为老师任务书的「公开访问链接」加分项！
