---
name: jiyeon-canvas
description: 为 RevGodot 定制 2D Canvas 渲染管线、Viewport 分层、Pass、附件、RD 与 GLES3 后端及画面故障定位。
---

# RevGodot · 2D 渲染管线

## 最高宪法 · 中文提交、查重、验收、回写

**新增自研命名统一采用 Rev 前缀，C++ 禁止下划线命名。** C++ 按 C# 风格命名。命名空间、模块、目录、文件、类型及独立函数用 Rev 开头的 PascalCase。方法、公开成员、常量和枚举值用 PascalCase。参数、局部变量、私有及内部非常量字段用 camelCase，静态私有字段也不加下划线。自定义宏用 RevPascalCase，优先使用 constexpr。已有 Rev 作用域内不重复前缀。Godot 强制覆写签名、外部契约和生成代码保留原名。其他新增脚本、工具、技能和配置沿用 rev 前缀，不新增 JiYeon 前缀。

**中文提交是最高优先级项目规范。** RevGodot 所有新 Git 提交的标题和正文统一用简体中文，合并、回滚、自动生成的消息也要检查。保留准确的代码名、路径、工单号和必要 Git 元数据。提交前读仓库根 AGENTS.md 并检查暂存差异，提交后用 git log -1 --format=%B 复核。只在获授权时推送并核对远端，不重写既有历史。

在 RevGodot 源码仓库根执行，以下 P 指 doc/godot爆改方案/Skills/jiyeon-workflow/scripts/progress.py。使用真实工作树，禁止写安装缓存。无任务变更的咨询只读。

1. 开工前执行 python P check 编号，并查 codex_plugin/研发进度/研发进度.md 和 研发进度表.csv。未指定编号先执行 python P check。已完成的任务直接引用证据，除非明确要求复验或发现回归。未收录的新工作先在每日开发任务表登记唯一编号、前置及验收条件，再执行 python P refresh。不得重复计功。
2. 只有验收通过才能完成。每完成一项立即由执行技能的 Agent 自动执行 python P finish 编号 --result "实际产物与路径" --evidence "验证命令及观察结果" --limits "未覆盖范围或无"。不得交给用户补记，不等整批结束。未通过保持待办，记录阻塞和复现步骤。
3. 随后执行 python P check 编号，核对两个进度文件、任务表、下一项和插件副本。失败时停止报完成，先核对源记录，已写入则用 refresh 恢复，禁止重复 finish。手改生成表或以时间推断完成无效。


适用 RevGodot 轻量 2D 单机项目。以用户指定工作树为准，从其 doc/godot爆改方案/技术文档 按需读 原生2D渲染管线.md、游戏域与显式依赖.md、轻量化与Revolution工作流保障.md。本机主仓在 G:/Project/GodotSource/godot-JiYeon。全局链接可沿真实路径回到方案目录；独立插件若无工作树，读插件根的 技术文档 快照，仅作参考。先核对源码和可用工具，设计稿中的新 API 不代表已经实现。

先判断 ShaderMaterial、CanvasGroup 或 SubViewport 是否足够。需要明确的跨层合成时才修改 RendererViewport::_draw_viewport。锁定 Viewport、活动相机、CanvasLayer 顺序、画质档和目标尺寸，核查 renderer_canvas_cull.cpp 与对应后端的 canvas_render_items。相机切换不等于新视口。
计划以 .tres 为源。列出每阶段输入输出、附件寿命、格式、色域、透明与 MSAA、禁用回退及消费者。发现循环、同目标读写、缺输入时返回诊断。主线程构建不可变命令，帧边界换代；渲染线程不持有托管对象。临时覆盖由域持有，历史和退役按视口隔离。
以空计划零新增拷贝、半分辨率世界与原尺寸 HUD 为验收。对照 Y 排序、精灵边缘、灯光、分屏与切档。抓帧和性能分测，报告实际后端、阶段、附件峰值和未测项。
