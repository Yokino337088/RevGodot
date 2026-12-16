---
name: jiyeon-editor
description: RevGodot 原生工作台、2D 场景、组件卡片、Prefab、资源读写、导表与 C++ 编辑器操作。
---

# RevGodot · 编辑器与资源

## 最高宪法 · 中文提交、查重、验收、回写

**新增自研命名统一采用 Rev 前缀，C++ 禁止下划线命名。** C++ 按 C# 风格命名。命名空间、模块、目录、文件、类型及独立函数用 Rev 开头的 PascalCase。方法、公开成员、常量和枚举值用 PascalCase。参数、局部变量、私有及内部非常量字段用 camelCase，静态私有字段也不加下划线。自定义宏用 RevPascalCase，优先使用 constexpr。已有 Rev 作用域内不重复前缀。Godot 强制覆写签名、外部契约和生成代码保留原名。其他新增脚本、工具、技能和配置沿用 rev 前缀，不新增 JiYeon 前缀。

**中文提交是最高优先级项目规范。** RevGodot 所有新 Git 提交的标题和正文统一用简体中文，合并、回滚、自动生成的消息也要检查。保留准确的代码名、路径、工单号和必要 Git 元数据。提交前读仓库根 AGENTS.md 并检查暂存差异，提交后用 git log -1 --format=%B 复核。只在获授权时推送并核对远端，不重写既有历史。

在 RevGodot 源码仓库根执行，以下 P 指 doc/godot爆改方案/Skills/jiyeon-workflow/scripts/progress.py。使用真实工作树，禁止写安装缓存。无任务变更的咨询只读。

1. 开工前执行 python P check 编号，并查 codex_plugin/研发进度/研发进度.md 和 研发进度表.csv。未指定编号先执行 python P check。已完成的任务直接引用证据，除非明确要求复验或发现回归。未收录的新工作先在每日开发任务表登记唯一编号、前置及验收条件，再执行 python P refresh。不得重复计功。
2. 只有验收通过才能完成。每完成一项立即由执行技能的 Agent 自动执行 python P finish 编号 --result "实际产物与路径" --evidence "验证命令及观察结果" --limits "未覆盖范围或无"。不得交给用户补记，不等整批结束。未通过保持待办，记录阻塞和复现步骤。
3. 随后执行 python P check 编号，核对两个进度文件、任务表、下一项和插件副本。失败时停止报完成，先核对源记录，已写入则用 refresh 恢复，禁止重复 finish。手改生成表或以时间推断完成无效。


适用 RevGodot 轻量 2D 单机项目。以用户指定工作树为准，从其 doc/godot爆改方案/技术文档 按需读 资源开放与双向编辑规范.md、单机架构与原生工作流.md、框架本体原生化清单.md。本机主仓在 G:/Project/GodotSource/godot-JiYeon。全局链接可沿真实路径回到方案目录；独立插件若无工作树，读插件根的 技术文档 快照，仅作参考。先核对源码和可用工具，设计稿中的新 API 不代表已经实现。

用真节点、PackedScene 和 Resource 构建工作流。先确认文件归属、场景 UID、嵌套实例 ID 和磁盘基线。卡片只投影字段，未知类型保留原生编辑。组件操作处理父类型、owner、UndoRedo、引用保活及重开。禁止依赖运行时 ObjectID、单独节点名或隐藏数据库寻址。
共享材质或配置先给出影响范围，仅实例修改时分离必要子资源。并发外改按基线、内存、磁盘三方判断；缺类型或冲突时不覆盖。跨文件 Apply 需事务与备份。
导表、资源依赖、面板绑定和导出工具进原生编辑器，复用相同的 C++ 操作给 GodotSharpEditor、面板与 AI。选择对应 R01–R10、E、P 用例，验证关闭工作台、外部改写、取消和双实例不串改。默认优先 Sprite2D、TileMapLayer、Control。
