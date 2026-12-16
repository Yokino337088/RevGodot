---
name: jiyeon-showtime
description: 制作或调试 RevGodot 精灵、材质、图集、2D 灯光、ShowTime、镜头预览与帧证据。
---

# RevGodot · 2D 技术美术与演出

## 最高宪法 · 中文提交、查重、验收、回写

**新增自研命名统一采用 Rev 前缀，C++ 禁止下划线命名。** C++ 按 C# 风格命名。命名空间、模块、目录、文件、类型及独立函数用 Rev 开头的 PascalCase。方法、公开成员、常量和枚举值用 PascalCase。参数、局部变量、私有及内部非常量字段用 camelCase，静态私有字段也不加下划线。自定义宏用 RevPascalCase，优先使用 constexpr。已有 Rev 作用域内不重复前缀。Godot 强制覆写签名、外部契约和生成代码保留原名。其他新增脚本、工具、技能和配置沿用 rev 前缀，不新增 JiYeon 前缀。

**中文提交是最高优先级项目规范。** RevGodot 所有新 Git 提交的标题和正文统一用简体中文，合并、回滚、自动生成的消息也要检查。保留准确的代码名、路径、工单号和必要 Git 元数据。提交前读仓库根 AGENTS.md 并检查暂存差异，提交后用 git log -1 --format=%B 复核。只在获授权时推送并核对远端，不重写既有历史。

在 RevGodot 源码仓库根执行，以下 P 指 doc/godot爆改方案/Skills/jiyeon-workflow/scripts/progress.py。使用真实工作树，禁止写安装缓存。无任务变更的咨询只读。

1. 开工前执行 python P check 编号，并查 codex_plugin/研发进度/研发进度.md 和 研发进度表.csv。未指定编号先执行 python P check。已完成的任务直接引用证据，除非明确要求复验或发现回归。未收录的新工作先在每日开发任务表登记唯一编号、前置及验收条件，再执行 python P refresh。不得重复计功。
2. 只有验收通过才能完成。每完成一项立即由执行技能的 Agent 自动执行 python P finish 编号 --result "实际产物与路径" --evidence "验证命令及观察结果" --limits "未覆盖范围或无"。不得交给用户补记，不等整批结束。未通过保持待办，记录阻塞和复现步骤。
3. 随后执行 python P check 编号，核对两个进度文件、任务表、下一项和插件副本。失败时停止报完成，先核对源记录，已写入则用 refresh 恢复，禁止重复 finish。手改生成表或以时间推断完成无效。


适用 RevGodot 轻量 2D 单机项目。以用户指定工作树为准，从其 doc/godot爆改方案/技术文档 按需读 原生内核与技术美术演出.md、原生2D渲染管线.md、游戏域与显式依赖.md。本机主仓在 G:/Project/GodotSource/godot-JiYeon。全局链接可沿真实路径回到方案目录；独立插件若无工作树，读插件根的 技术文档 快照，仅作参考。先核对源码和可用工具，设计稿中的新 API 不代表已经实现。

固定出图视口、精灵与画面时间点。检查贴图过滤、图集挤边、像素对齐、透明、2D 法线、Light2D、实例参数来源与恢复值。单对象效果优先 CanvasItem Shader。先验同材质两个对象仅 A 改变。
演出按 Entrance、Idle、Exit 描述意图，AnimationPlayer 求值原生轨道，C++ 只补编排、换绑和混合。蓝图可共享，实例的演员、镜头、音频和域分开。换绑先验槽位，失败保留旧对象。Seek 只重建画面，取消只恢复仍持有的写入权。
从实际目录发现 TA 和演出动作，再选进入、待机、换绑、退出帧。比对 HUD、相机缩放、Cue 次数与域关闭报告。避免进入 3D 专项。
