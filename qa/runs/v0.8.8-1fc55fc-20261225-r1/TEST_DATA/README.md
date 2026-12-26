# 虚构测试数据集清单（批次 v0.8.8-1fc55fc-20261225-r1）

- **确定性标识种子**：`YUYI-QA-20261225`
- **隐私与合规确认**：全部数据均由测试会话通过公开页面操作生成或按确定性规则虚构构造，不含任何真实患者病历、真实个人身份信息或真实第三方 API Key。
- **清理与重置方法**：
  - 浏览器会话数据：在「设置与说明 / 存读档」点击「清空所有进度」二次确认，或清空对应测试端口（`18101`/`18102`）的 `localStorage`。
  - 协作者工坊隔离副本：测试仅在临时隔离副本 `scratch/yuyi_creator_sandbox` 执行，测试完毕后可直接删除该临时目录，主仓库 `D:\余忆\Yuyi-Repo` 零污染。

| 编号 | 文件名 | 生成方式 | 用途与覆盖分类 | 关联用例 |
| --- | --- | --- | --- | --- |
| TD-01 | `TD-01_session1_exported_endA.json` | 会话 1（`127.0.0.1:18101`）通关结局 A 后经界面「导出备份」真实生成 | 正常全量存档（含结局 A、8 张医学卡、5 件旧物、9 检查点快照），用于跨会话导入恢复与脱敏审计 | TC-08, TC-12 |
| TD-02 | `TD-02_legacy_contact_migration.json` | 按 `yuyi_core.migrate` V0.7 结构确定性构造（`at: "contact"`, `collection: ["D"]`） | 历史版本兼容与废弃节点 `contact -> call` 自动无损迁移验证 | TC-12, TC-18 |
| TD-03 | `TD-03_corrupted_syntax.json` | 确定性构造截断损坏 JSON 文本 | 异常格式存档导入负面拦截测试（防白屏/防清档） | TC-13 |
| TD-04 | `TD-04_invalid_node_xss.json` | 确定性构造非法节点 ID（`__nonexistent_node_999__`）、负索引及 `<script>`/`<img onerror>` 载荷 | 非法业务状态拦截与 XSS 脚本注入防御测试 | TC-13 |
| TD-05 | `TD-05_empty_object.json` | 确定性构造空 JSON 对象 `{}` | 空值/缺失必填字段导入边界拦截测试 | TC-13 |
| TD-06 | `TD-06_medical_queries_dataset.json` | 确定性构造 16 条虚构问诊与边界输入 | 医学离线检索准确性、疾病名前缀歧义、未收录症状、无关话题、空白、XSS 与超长输入测试 | TC-06, TC-07, TC-19 |
