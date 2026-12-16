# RevGodot 技术方案 v0.5

**首发做轻量、离线、AI 能完整操作的 2D 引擎。** Windows x64、C# 与微软 CoreCLR。默认模板围绕 Sprite2D、TileMapLayer、CharacterBody2D、Camera2D、CanvasLayer、Control 和 2D 动画设计。3D 保留上游兼容，暂不新增专用能力。下述新接口是设计目标。

[游戏域与显式依赖](游戏域与显式依赖.md) · [原生 2D 渲染管线](原生2D渲染管线.md) · [每日任务](每日开发任务表.md)

**三条决策**。场景根显式装配依赖，游戏域负责资源与行为寿命。渲染按视口和 Canvas 层扩展，空计划直通。每个制作动作同步交付 C++ 操作、C# 入口、AI 可发现描述与可验证结果。以 AI 能从空目录完成一间可玩房间、修复故障、保存重开、导出并离线验收作为交付标准。

2026-12-16 · 架构评审稿 · Godot 4.9.dev f2547cfeea × Revolution c76f146

[AI 全流程开发与脚本语言决策](AI全流程开发与脚本语言决策.md) · [RevCLI 171 项源动作审计清单](RevCLI迁移清单.md)

**[C# 是唯一脚本语言，微软 CoreCLR 是唯一托管运行时](CoreCLR与脚本裁剪.md)。引擎与原生桥使用 C++。** 从 P0 开始同步建设 RevCLI 和 RevMCP。每项新制作能力都应能通过面板和自动化操作同一份源资产。仅为批量提交、强类型结果、作用域释放或演出编排增加 SDK 便捷方法，单纯转发的 C# 包装不进入产品。

[每日开发任务表与完成记录](每日开发任务表.md) · 已完成 10/120，下一项 A05。

**产品范围**。遵循[轻量化与 Revolution 工作流保障](轻量化与Revolution工作流保障.md)。Fantasy 与 Gal 整体移出 RevGodot，不引入其运行库、编辑器、模板、资源、CLI/MCP 动作或可选安装入口。技术美术与 ShowTime 均为正式交付能力。详见[Revolution 原生内核、技术美术与 ShowTime](原生内核与技术美术演出.md)。

**单机离线发行**。整版交付游戏、本地内容与微软 CoreCLR。取消运行时代码和资源热更新。保留编辑期脚本重编译、资源重导入与 Play 调试。

![RevGodot 单机引擎目标架构](jiyeon-architecture.svg)

[放大架构图](jiyeon-architecture.svg) · [单机架构与原生工作流](单机架构与原生工作流.md) · [26 个运行时模块与 7 组编辑器工具](框架本体原生化清单.md)

**取舍结果**。26 个运行时目录中，4 个取消，10 个合并，2 个仅开发态启用，10 个只补原生缺口。7 组编辑器工具并入现有编辑界面，C# 工具脚本可直接调用。

## 0. 设计总纲 · 同一份数据，两种工作方式

**Unity 提供制作时的操作习惯，Godot 定义项目数据与运行语义，Revolution 提供可组合的生产工具。** 开发者能随时在组件视图、原生节点树、文本文件和自动化之间切换。每条编辑路径最终修改同一份源资产。工作台不拥有独占数据。

|开发者的操作|底层真实变化|反向操作|
|---|---|---|
|Add Component|增加一个有 owner 的真实节点，或编辑根上已有原生属性|原生树新增符合契约的行为节点，组件卡片自动出现|
|拖入材质、配置、技能数据|写入外部 Resource 引用或内嵌子资源|直接修改 .tres，刷新受影响的所有实例|
|双击 Prefab、制作变体|编辑普通场景、场景实例或继承场景|原生场景编辑器保存后，工作台重新计算差异|
|切换到原生视图|只切换投影和选择状态|切回时不得重写文件、节点顺序或 UID|
|用 CLI 批量修改|与面板共用属性校验、变更集和保存入口|输出路径和字段差异，可在 Git 直接审阅|

**必须保留的自由**。可直接用 C#、信号、组、工具脚本、Resource、场景组合和自定义节点。无需给每个节点包一层 GameObject。不依赖 GDScript 的原生场景无需 Revolution 即可打开。关闭工作台不影响数据和原生编辑。引用 SDK 类型的项目仍需相应运行库，缺失时进入保护模式，禁止丢字段保存。原生项目不强制 Bootstrap、目录迁移或安装 Revolution SDK，编辑器仍需匹配的微软 .NET SDK。

**资源开放是第一道交付门槛。** 所有新增制作资产必须公开结构、提供可读可写的权威源、支持脚本批量编辑和往返验证。允许优化导出，禁止只有专用数据库、二进制包或云端服务才能恢复工程。详见 [资源开放与双向编辑规范](资源开放与双向编辑规范.md)。

### 从游戏制作出发的五条判断

1. **房间能独立运行**。设计师只打开关卡就能做碰撞、动画与 UI。缺少外部依赖时用明确的预览装配或显示诊断，不自动生成隐形常驻对象。
2. **状态只写一次**。数值配置留在表或 Resource，局内状态由玩家或本局对象持有，HUD 读快照并接收变化。存档使用稳定键。命令走真实业务方法，不能通过 UI 或 GM 再造一份状态。
3. **进入和退出成对设计**。拾取、切房、暂停、取消演出都先写清谁拥有、何时交接和中断后如何恢复。作用域收尾有证据，重复关闭安全。
4. **人和 AI 改同一份游戏**。每个制作能力先交付一条可回放的小路径。编辑器可撤销，AI 可读取差异，运行时能通过真实玩家输入复验；素材、脚本和证据都能离开工作台查看。
5. **为小项目留下直路**。一个 Sprite2D 只需要节点与脚本，简单动画直接使用 Tween。直到出现跨对象所有权、批量成本或新增合成阶段才引入额外能力。

## 1. 目标与第一条验收路径

从 Project Manager 创建 RevGodot 2D 项目，选中角色，添加两个 C# 行为，拖入相机引用，把角色保存成 Prefab，拖出 A、B 两个实例。只改 A 的速度，保存、关闭、重开。Play 后在 Game 中看到两者按不同速度运动，Console 能跳回组件。通过 RevMCP 查询速度和位移，停止后编辑数据保持原样。Revert A 后两者一致。最后用同一项目导出 Windows 开发版重复断言。

这条路径同时检验编辑器、组件模型、序列化、C#、框架和工具链。建议第一版面向 Windows x64、微软 .NET 10 CoreCLR、2D 新项目，保留原生 Godot 项目入口。Android 仅在 CoreCLR 真机验证通过后支持。Unity 包、场景、程序集、Shader 和 AssetBundle 二进制兼容不在首版承诺内。若主要目标变成存量 Unity 项目无修改运行，需要单独评估转换器和 API 兼容层。

## 2. 两份源码给出的边界

在 G:/Project/GodotSource/godot-JiYeon 看到 master 的开发快照。固定这个提交做实验，验证通过后再决定长期维护基线。在 G:/RevRoot/Revolution/RevolutionFrameWork_Unity/Assets/Revolution/Runtime 按 .cs 文件检索 UnityEngine 或 UnityEditor，26 个目录共 251 个文件，140 个命中。该统计包含注释，未计算间接依赖，未覆盖扩展包。不能把剩余 111 个文件当作可直接编译的库。

|样本|命中/总数|工程决策|
|---|---:|---|
|RevModel、RevActionSequence|0/3、2/24|Resource 与信号承载状态，Tween 和 ShowTime 分担编排|
|RevTask、RevTimer、RevScope|2/5、3/10、4/10|复用 SceneTree 时间与 C# await，保留会话取消|
|RevUISystem、RevInput、RevObjectPool|33/35、13/16、9/11|保留调用习惯，重做视图、事件和对象宿主|
|RevResourceSystem、RevAutomation、RevShader|14/23、17/21、3/3|保留地址、命令、参数语义，替换加载、采集、渲染后端|

RevInitialize.cs 引用 UnityEngine，RevUIPanel.cs 直接继承 MonoBehaviour。RevGodot 保留有价值的工作流，直接复用原生能力，取消重复框架层，执行层在引擎仓以 C++ 实现，C# SDK 只保留门面和业务扩展点。Unity 原工程独立维护。

## 3. 产品交付与依赖方向

    RevGodot 编辑器发行包
      ├─ Godot .NET 编辑器 + 同提交导出模板
      ├─ modules/jiyeon_editor       编辑器注册、布局、少量原生接口
      └─ Revolution 项目模板        SDK 版本锁 + 可选示例
    普通 C# 节点 → GodotSharp → Godot 原生系统
    游戏批处理 → GodotSharp → C++ 运行时服务（需要时加 C# 便捷方法）
    编辑器脚本 → GodotSharpEditor → C++ 编辑器工具
    RevCLI / RevMCP → Godot 适配器 → Editor 命令或开发版 Runtime 命令

* 编辑器 Dock、Inspector、导入、烘焙、导表、导出和自动化命令用 TOOLS_ENABLED 隔离。可用插件验证交互，但正式实现不依赖项目插件。运行时必需类型不能只注册在编辑器。
* 引擎仓负责 C++ 内核、GodotSharp 绑定和 C# SDK。Revolution 仓提供原 API 参考和工具协议。项目模板自带固定版本的本地包源与项目引用，启动时比对 engine、SDK、protocol、contentSchema 四个版本。旧项目明确选择升级，写入前预览差异并备份。
* 保持 scene/main 和 PackedScene 的数据语义，允许修改 modules/mono 的宿主与导出策略。若编辑器插件无法访问必要能力，优先在 modules 内使用公开 C++ 接口，最后才增加小型上游补丁。每个补丁记录原因、回归样例和删除条件。
* 保留的运行时增量与编辑器工具在引擎仓由 C++ 实现，C# 提供强类型接口。运行时复用原生节点与资源，编辑工具编入编辑器。TA 与 ShowTime 默认交付、按需创建会话。原生场景可独立运行。

## 4. 编辑器改造地图

下列路径相对 Godot 根。先利用现有入口，再依据原型决定是否改文件。

|体验|现有入口|增量|
|---|---|---|
|Hub / 新工程|editor/project_manager/project_manager.cpp|项目模板选择、SDK 自检、恢复依赖、初次编译诊断|
|默认工作区|editor/editor_node.cpp、editor/docks/editor_dock_manager.cpp|左 Hierarchy，中 Scene/Game，右 Inspector，下 Project/Console。提供重置布局，用户布局优先|
|工作台插件|editor/plugins/editor_plugin.h 第 169、258、264 行|add_dock、add_inspector_plugin、add_debugger_plugin 分别验证停靠、属性扩展、调试会话|
|层级与选择|editor/docks/scene_tree_dock.cpp、editor/editor_undo_redo_manager.cpp|第一版自建投影视图，与原生选择同步，保留显示内部节点开关。参照第 425 行处理 owner|
|组件检查器|editor/inspector/editor_inspector.cpp|先用自定义 Dock 验证多对象属性编辑，按组件显示折叠卡片、启用、删除、重排、覆盖标识和脚本跳转|
|Play / Pause / Step|editor/run/editor_run_bar.cpp、editor/run/game_view_plugin.cpp|沿用 GameViewPlugin 和现有运行进程，区分启动场景与当前场景，断开后禁用远程写操作|
|Prefab / Project|scene/resources/packed_scene.cpp、core/io/resource_uid.cpp|复用场景与资源 UID，Project 提供目录、网格、搜索、拖放、依赖查看和创建菜单|
|脚本与导出|modules/mono/csharp_script.cpp、editor/export/editor_export_platform.cpp|复用 C# 编译和导出，新增 Build Profiles 映射导出预设、内容清单和开发开关|

快捷键按工作区启用 Q/W/E/R、F 聚焦、Ctrl+D 复制、Ctrl+P 播放。先检查现有映射，文本输入时不抢键。新项目可选 Assets 目录，Project 视图始终允许浏览整个项目，底层仍使用 res://。保持 .tscn、.tres 和原有导入缓存规则。

## 5. 最重要的设计决策

### 5.1 一个可编辑对象，多张组件卡片

    Player (CharacterBody2D，承担 Transform 和物理主体)
      ├─ Visual (Sprite2D)
      ├─ Shape (CollisionShape2D)
      ├─ Movement (Node + Movement.cs)
      └─ Health (Node + Health.cs)

根节点可以是 Node2D、Control 或具体的引擎类型。行为使用普通 Node 或原生派生类型，暴露 C# 导出字段和信号。通过编辑器规则识别组件，普通子对象依旧显示。Transform 映射根属性。原生组件注册表声明允许的宿主、唯一性、依赖、工厂和编辑器。添加碰撞形状时校验父类型，涉及替换根类型时先展示迁移影响，首版拒绝隐式转换。多选只编辑相同类型且能唯一配对的组件。

添加组件在一次 UndoRedo 动作内完成创建、挂接、设置正确场景 owner、选择和引用保活。撤销先解除绑定再移除，重做恢复同一对象。删除前检查引用，撤销恢复原顺序和 owner。保存重开验证，避免节点只存在于编辑器内存。首版禁止直接改变嵌套实例内部结构。

### 5.2 SceneTree 驱动生命周期

普通节点直接使用 _EnterTree、_Ready、_Process、_PhysicsProcess 和 _ExitTree。遵循 Godot 原有父子顺序和重复入树规则。用处理优先级和信号表达依赖，不模拟全局 Awake、Update 或 LateUpdate。批量任务需要时才创建协调节点，由 SceneTree 驱动，不能重复触发业务方法。

节点 owner 用于场景保存，运行期取消由显式会话或租约负责。离树时暂停树内工作并解绑临时监听，换父后恢复。最终释放或主动关闭会话时才回收状态。入池清理租约和监听，重租分配新代次，不依赖 _Ready 再次触发。编辑模式默认不执行业务。编译失败保留场景和错误，首版允许重启 Play。

### 5.3 Prefab 先解决身份与保存

Prefab 源为普通 .tscn，实例来自 PackedScene。资源 UID 定位源文件，场景内唯一 ID 链定位实例和组件，属性名定位字段。scene/resources/packed_scene.cpp 第 1183–1206 行会为缺失或重复 ID 重新赋值，第 1478 行附近已有 ID 路径逻辑。先验证重命名、同源双实例、复制、换父、继承、另存为和重开。新建未保存对象使用会话句柄，落盘后重建索引。若脚本侧无法读取 ID，增加只读编辑器桥。禁止使用跨进程 ObjectID 或单独用名字当持久键。

1. 第一版只支持根导出属性覆盖。内部行为字段通过显式根属性代理公开，避免依赖嵌套可编辑子节点。原生序列化是唯一数据源，覆盖列表从源与实例计算。Revert 恢复当前源值，保留其他字段。
2. 第二版增加组件属性覆盖。先验证原生 editable children 的保存差异、资源共享和重载。可变 Resource 需显式复制或按场景本地化。无法稳定定位时阻止写入并列出失效字段。
3. Apply 必须检查源版本、未保存编辑和跨实例引用。预览受影响实例，备份源与当前场景，暂存写出并重载校验，失败恢复。跨文件操作使用独立事务记录，不能假设普通 Undo 自动回滚磁盘。嵌套、变体、结构覆盖最后开放。

### 5.4 Play 与编辑态分离

运行项目遵循 project.godot 主场景，当前场景可直接运行。依赖由场景局部节点提供，本局对象由 GameRoot 持有并显式注入。Play 创建 sessionId，远程 Inspector 展示运行副本。停止后销毁会话、回收订阅和挂起任务。默认不回写，后续仅允许显式复制可序列化字段，通过稳定键、版本检查和编辑器 Undo 应用。测试期间关闭会干扰隔离的实时同步并验证停止后磁盘差异。

## 6. 按 Godot 原生能力重新设计 Revolution

|原能力参考|RevGodot 的实现选择|最小验收|
|---|---|---|
|初始化、日志与诊断|场景按需取得上下文。使用窗口通知、Console 和导出类型自检|不用 SDK 可独立运行，重复打开不重复注册|
|状态、事件、作用域和存档|配置用 Resource，运行状态由实例持有，信号通知，存档写 user://。取消框架单例、服务定位器、全局驱动和通用 FSM|切场景后旧订阅归零，旧存档迁移失败可恢复|
|异步、计时与池|优先信号、SceneTreeTimer、Tween 和 C# await。仅成批任务用原生队列，节点池复用 PackedScene|暂停、取消、重租和离树各测一次|
|场景与本地资产|原生引用优先。ResourceLoader 后台请求，主线程实例化。补充请求合并、场景租约、使用来源和本地导出检查|共享引用不提前失效，断网可加载全部必需资产|
|RevUI、Popup、Input、Sound|Control、Container、CanvasLayer、InputMap、AudioStreamPlayer 与总线。保留面板栈、遮罩、焦点恢复、绑定接口|两个弹窗叠加，关闭顶层恢复底层焦点，无输入穿透|
|ExcelTool、DataLoad|保留表校验与生成流程，输出类型化 .tres 或 JSON，定义唯一源和回写规则|重复键、坏引用阻止发布，错误定位表行|
|RevShader、TA、性能工具|ShaderMaterial、实例参数与独立材质回退。重写 Shader，按固定场景对比 CPU/GPU、内存及批次|两个实例只改一个颜色，归池恢复|
|ShowTime|保留演出代码蓝图，镜头、动画、角色改用 Camera2D、AnimationPlayer、Tween 和场景。演出参数写开放 Resource|取消演出恢复镜头与输入|
|GM、Automation、RevCLI、RevMCP、Android|共享命令描述、计划、断言和报告。开发版接独立运行端，Android 复用设备选择和日志能力|编辑器和独立包跑相同业务用例，发行包无调试入口|

以原生导出预设整版交付。构建期生成依赖报告，运行期只读取本地资源。存档与设置写入 user://。构建脚本、Wiki 和 CI 留在工具层。

### 自动化协议

从 Revolution.RevMCP/revmcp/backends.py 和 Revolution.RevCLI/revautomation/connect.py 评估增加 Godot 后端，保留 rev_discover、rev_call、rev_run。发现记录携带 engine、project、session、protocol 和 capabilities，严格区分编辑器与运行进程。编辑器命令走主线程和 Undo，运行命令走真实游戏接口。调试通道默认本机、短期凭证、命令白名单，发行构建移除。

拟新增用例命令，需注册并经发现后才可调用。rev_run 先加载样例，等待 ready，调用 GM jiyeon.sample.move(actorId, ticks) 驱动真实输入，再调用 jiyeon.sample.inspect(actorId) 查询速度、位移与会话。固定物理步、无碰撞平地，速度 120 和 240 像素/秒，60 Hz 下运行 60 步，位移应分别为 120 和 240 像素，容差 0.1 像素。finally 调用 jiyeon.sample.reset() 清理并停止会话。保留首个错误及清理结果。

## 7. 建议排期与停止条件

按 1 名引擎、1 名 C++ 内核及 C# 绑定、1 名编辑器与工具工程师全职估算。以下为顺序工作周的初估，未编译实测，扩展包全面迁移另估。

|阶段|周期|产出与决策|
|---|---|---|
|P0|重新估算|从干净检出构建 .NET 编辑器与模板。B03 后记录启动、空闲和迭代基线。打通 CLI/MCP 发现和编译失败恢复，建原生和 SDK 两个项目，先跑资源往返、双实例、外部改写、删除缓存重建。丢字段则停止扩大编辑器改造|
|P1|重新估算|先交付 2D 模板、域隔离、空管线和 AI 基础操作，完成双视图、根字段覆盖、Play 与最小 GM 用例。若 ID 失效先限制 Apply，保留原生编辑|
|P2|重新估算|分层合成与附件回收、Core 双端契约、UI、表、资源、输入、声音、CLI/MCP、Windows 导出。用一个真实小项目验收|
|P3|后续评估|Android CoreCLR 导出可行性、断网首次启动与存档迁移、脚本重载压力和性能回归。目标设备存在硬性约束时前移至 P0|
|P4|按模块估算|完成 TA、ShowTime 生产能力，按项目选择复杂 Prefab 和内容迁移工具。每个模块独立验收|

原 C# 框架方案的前三阶段初估 8–12 周，转为原生内核并纳入 TA、ShowTime 与全流程自动化后需重新估算，不包含 171 项源动作的逐项评估。优先交付一个可编辑、可导出、可回退的样例。每次合并上游都在 GitHub Actions 复跑原生项目与 Revolution 项目的读写、编译、导出及开发态隔离检查。记录冷启动、脚本改动到可玩时间、千对象调度耗时、峰值内存和资源差异。首轮实测后设预算。

## 8. 第一批变更建议

1. 独立提交只加样例和读写测试夹具，记录未改引擎的行为，保留原始文本和语义快照。
2. 在 C++ 编辑器模块实现选择同步、组件卡片和撤销。原生树与工作台来回修改同一对象。
3. 在引擎仓打通原生服务注册和 C# SDK，先验证场景内批量计时、信号取消和 GM。Unity 工程保持原入口。
4. 验证插件边界后再完善 modules/jiyeon_editor、内置布局和项目模板。首轮不修改 Node、Object、Variant、原生资源格式和渲染器。

本文来自本地源码静态审阅与 Revolution 0.9.64 技能说明。已完成 B01–B04 的 Windows 构建与导出验证，以及 A01–A04 的体检、重连、状态查询与会话写入去重。其余能力按[每日任务](每日开发任务表.md)逐项验收。
