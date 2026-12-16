# RevGodot 2D 引擎研发入口

[技术方案 v0.5](技术文档/README.md) · [每日任务](技术文档/每日开发任务表.md) · [架构图](技术文档/jiyeon-architecture.svg) · [游戏域](技术文档/游戏域与显式依赖.md) · [渲染管线](技术文档/原生2D渲染管线.md)

## 最高宪法

**新增自研命名统一采用 Rev 前缀，C++ 禁止下划线命名。** C++ 按 C# 风格命名。命名空间、模块、目录、文件、类型及独立函数用 Rev 开头的 PascalCase。方法、公开成员、常量和枚举值用 PascalCase。参数、局部变量、私有及内部非常量字段用 camelCase，静态私有字段也不加下划线。自定义宏用 RevPascalCase，优先使用 constexpr。已有 Rev 作用域内不重复前缀。Godot 强制覆写签名、外部契约和生成代码保留原名。其他新增脚本、工具、技能和配置沿用 rev 前缀，不新增 JiYeon 前缀。

**中文提交是最高优先级项目规范。** RevGodot 所有新 Git 提交的标题和正文统一用简体中文，合并、回滚、自动生成的消息也要检查。保留准确的代码名、路径、工单号和必要 Git 元数据。提交前读仓库根 AGENTS.md 并检查暂存差异，提交后用 git log -1 --format=%B 复核。只在获授权时推送并核对远端，不重写既有历史。

## 研发进度

[进度文档](codex_plugin/研发进度/研发进度.md) · [Excel 可读进度表](codex_plugin/研发进度/研发进度表.csv)

8 个技能共用进度协议。Agent 在每项任务开始前运行 check，验收后立即用 finish 写入源任务表和完成证据，自动生成文档、CSV 和本地插件快照，再运行 check。直接改动代码不会触发完成判定。已安装插件的缓存是快照，始终以真实仓库为准。若中途失败，先确认源记录正确再执行 refresh，避免重复写入。以下命令在本目录执行。

~~~powershell
python Skills/jiyeon-workflow/scripts/progress.py check
python Skills/jiyeon-workflow/scripts/progress.py check B03
~~~

## 使用技能

|技能|适用请求|
|---|---|
|[$jiyeon-workflow](Skills/jiyeon-workflow/SKILL.md)|继续下一个模块、核对阻塞、查工单|
|[$jiyeon-coreclr](Skills/jiyeon-coreclr/SKILL.md)|编译引擎、C# 绑定、脚本裁剪和导出模板|
|[$jiyeon-domain](Skills/jiyeon-domain/SKILL.md)|域生命周期、替换单例、场景交接和原生服务|
|[$jiyeon-editor](Skills/jiyeon-editor/SKILL.md)|原生工作台、可逆编辑、场景、资源和导表|
|[$jiyeon-canvas](Skills/jiyeon-canvas/SKILL.md)|2D 渲染计划、附件、视口与后端|
|[$jiyeon-showtime](Skills/jiyeon-showtime/SKILL.md)|精灵技术美术、ShowTime 与画面验证|
|[$jiyeon-automation](Skills/jiyeon-automation/SKILL.md)|从需求到离线包的制作、验收与失败重放|
|[$jiyeon-performance](Skills/jiyeon-performance/SKILL.md)|轻量化基线、性能测量和发行检查|

在 PowerShell 进入本目录后可用以下命令。任务查询只读，优先实际工作树。完成任务时更新技术文档中的任务表；新增组或改变依赖语法后同步检查解析器。

~~~powershell
python Skills/jiyeon-workflow/scripts/tasks.py
python Skills/jiyeon-workflow/scripts/tasks.py --task Q06
python Skills/jiyeon-workflow/scripts/tasks.py --all
~~~

## 本机与插件分发

* 日常开发使用 [install_global.ps1](install_global.ps1) 创建的 8 个目录联接。默认位于用户 .codex/skills，设置 CODEX_HOME 时使用其 skills 目录。源文件只有 Skills 目录一套，改动后新会话可读取。重跑脚本不会覆盖同名目录。迁移仓库前先核对联接目标，只移除联接本身，保留源数据。
* [codex_plugin](codex_plugin/.codex-plugin/plugin.json) 是带技能、只读规划脚本和技术文档的便携快照。运行 python sync_plugin.py 更新，再运行 python sync_plugin.py --check 检查一致性。重新发布时更新清单版本。在插件副本内不回写任务进度。便携包中的构建脚本路径指向真实源码仓库。
* 给另一套 Codex 安装时，使用包含 [.agents/plugins/marketplace.json](.agents/plugins/marketplace.json) 和 codex_plugin 的本目录作为本地市场根。运行下列命令即可独立使用。日常环境同时保留全局联接和带命名空间的插件，执行同一任务只调用一次进度脚本。

~~~powershell
codex plugin marketplace add (Get-Location).Path
codex plugin add jiyeon-engine@jiyeon-local
~~~

插件提供研发技能与文档。RevMCP 的标准输入输出入口为源码仓库的 misc/jiyeon/revcli/revMcp.py，按可信项目显式连接，插件不自动启动编辑器。原生 C++、C# 新 API、RevCLI 和 RevMCP 的实施状态一律以当前工作树和验收记录为准。
