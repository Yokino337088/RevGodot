# RevGodot 项目最高宪法

适用于本仓库的协作者、自动化工具和全部 Codex 技能。仓库正式名是 **RevGodot**。已有 jiyeon-* 插件标识、脚本名和源码类型为兼容入口，引用它们时保留原拼写。

## 命名总则 · rev 前缀

**新增自研命名统一采用 Rev 前缀，C++ 禁止下划线命名。** C++ 按 C# 风格命名。命名空间、模块、目录、文件、类型及独立函数用 Rev 开头的 PascalCase。方法、公开成员、常量和枚举值用 PascalCase。参数、局部变量、私有及内部非常量字段用 camelCase，静态私有字段也不加下划线。自定义宏用 RevPascalCase，优先使用 constexpr。已有 Rev 作用域内不重复前缀。Godot 强制覆写签名、外部契约和生成代码保留原名。其他新增脚本、工具、技能和配置沿用 rev 前缀，不新增 JiYeon 前缀。

参照[微软 C# 标识符命名约定](https://learn.microsoft.com/zh-cn/dotnet/csharp/fundamentals/coding-style/identifier-names)。本项目的 C++ 补充规则优先，私有字段省去下划线，成员与形参同名时用 `this->` 区分。禁止用下划线分词或标记参数方向、成员可见性与静态存储。

| 新增对象 | 写法 |
|---|---|
| C++ 命名空间、模块目录、文件、类型 | RevGodot::Rendering、RevCanvas/RevCanvas.cpp、RevGameDomain.h |
| 独立函数、成员方法、枚举值、常量 | RevBuildPlan、CloseSession、Pending、MaxClients |
| 参数、局部变量、私有字段 | projectPath、nextFrame、activeSession |
| C# 类型、文件和程序集 | RevGameDomain、RevGameDomain.cs、RevGodot.Rendering |
| 独立脚本、技能、插件、命令、动作 | revExport.py、rev-canvas、rev-editor、rev.canvas.inspect |

新实现按本规则命名，即使旧设计稿中暂用其他名字。已有类内可写 RevGameDomain.Close()。Godot 回调、生成绑定、协议保留字段、README.md、SKILL.md 等遵循原契约。旧入口如 editor.status 继续可用，确需迁移时单独评估兼容性。提交前检查新增文件路径、公开符号和注册名。中文文档标题、工单号和提交说明继续采用原有规范。

## 第一条 · 中文提交

- **本仓库所有新提交的标题和正文统一用简体中文描述。** 普通提交、修复、合并、压缩合并、回滚、变基后的新说明和自动生成的提交都适用。提交前改写英文默认消息。保留准确的 API、代码标识、路径、工单号和必要的 Git 元数据。
- 标题讲清动作和对象，建议 72 字以内。有工单就带编号，例如 `A03 增加无窗口编辑器状态查询`。正文按需交代原因、验证结果和限制。避免“更新”“改一下”等无法定位的标题。
- 提交前核对暂存范围和 `git diff --cached --check`。提交后执行 `git log -1 --format=%B` 复核实际消息。未经授权不改写历史，不推送。获准推送后核对目标分支和远端提交哈希。

## 第二条 · 开发可追溯

- 先读[研发入口](doc/godot爆改方案/README.md)。研发工单开始前查重，已完成的工作优先核验证据，暂停的前台测试不自动恢复。
- 真实验收通过后逐项使用源码树中的 progress.py finish，再 check。同步任务表、进度文档、CSV 和插件快照，不写安装缓存。验证未通过时明确记录阻塞。
- 默认后台无窗口运行，不抢焦点。需要可见窗口的验证等用户明确授权。不得把未完成的路线图写成已交付能力。

## 第三条 · 改造边界

以 2D、轻量、离线和 AI 可验证为目标。优先复用 Godot 原生的场景树、资源和信号。引擎增量用 C++，开发者接口用 C#。编辑器工具与发行包隔离，开发命令不得进入发行包。保留上游许可、作者署名和第三方声明。
