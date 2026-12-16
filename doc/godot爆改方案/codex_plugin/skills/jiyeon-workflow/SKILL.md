---
name: jiyeon-workflow
description: JiYeon 引擎的下一模块、工单依赖、架构取舍和进度回写。用户说继续下一个模块时用于此 fork。
---

# JiYeon · 研发调度

## 最高宪法 · 每项研发任务必须查重、验收、回写

在 JiYeon 源码仓库根执行，以下 P 指 doc/godot爆改方案/Skills/jiyeon-workflow/scripts/progress.py。使用真实工作树，禁止写安装缓存。无任务变更的咨询只读。

1. 开工前执行 python P check 编号，并查 codex_plugin/研发进度/研发进度.md 和 研发进度表.csv。未指定编号先执行 python P check。已完成的任务直接引用证据，除非明确要求复验或发现回归。未收录的新工作先在每日开发任务表登记唯一编号、前置及验收条件，再执行 python P refresh。不得重复计功。
2. 只有验收通过才能完成。每完成一项立即由执行技能的 Agent 自动执行 python P finish 编号 --result "实际产物与路径" --evidence "验证命令及观察结果" --limits "未覆盖范围或无"。不得交给用户补记，不等整批结束。未通过保持待办，记录阻塞和复现步骤。
3. 随后执行 python P check 编号，核对两个进度文件、任务表、下一项和插件副本。失败时停止报完成，先核对源记录，已写入则用 refresh 恢复，禁止重复 finish。手改生成表或以时间推断完成无效。


适用 JiYeon 轻量 2D 单机项目。以用户指定工作树为准，从其 doc/godot爆改方案/技术文档 按需读 README.md、每日开发任务表.md、单机架构与原生工作流.md。本机主仓在 G:/Project/GodotSource/godot-JiYeon。全局链接可沿真实路径回到方案目录；独立插件若无工作树，读插件根的 技术文档 快照，仅作参考。先核对源码和可用工具，设计稿中的新 API 不代表已经实现。

1. 确认是 JiYeon 源码工作树。读总方案开头、当前任务行和验收记录。运行技能目录下的 python scripts/tasks.py --root <仓库根>，指定任务追加 --task V04。输出前置、当前可做任务和推荐下一项；以用户指定任务优先。前置没有完成时检查实际文件与证据，先处理阻塞的必要部分，不要虚报。
2. B/H 选择 coreclr；R/E/P 选择 editor；N/F/Q 和运行时 C 选择 domain；V 选择 canvas；T/S 与 C07 选择 showtime；A/I/D01/D13 选择 automation；L 和打包评估选择 performance。C06、C08 涉及编辑器时读 editor。脚本列出所有编号的归属。若某个技能未安装，直接读对应技术文档。
3. 不把 Unity 的目录数当作要创建的服务数。判断谁拥有数据、哪条原生路径已实现、是否需要跨对象协调；优先组合已有节点，只有可验证的增量进入引擎。
4. 实施时只做当前工单和必需前置。完成后保存复现步骤、输出和限制，以最高宪法中的 finish 自动同步完成记录、进度和下一项。不得更新插件缓存中的快照充当进度。仅提方案或缺少验收时保持待办。
