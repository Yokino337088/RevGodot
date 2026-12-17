# AI 全流程开发与脚本语言决策

[总方案](README.md) · [RevCLI 171 项源动作审计清单](RevCLI迁移清单.md) · [资源契约](资源开放与双向编辑规范.md)

[游戏域与显式依赖](游戏域与显式依赖.md) · [原生 2D 渲染管线](原生2D渲染管线.md) · [每日任务](每日开发任务表.md)

## 0. 2D 验收主线

将 I01–I04 作为一条可重放计划。输入为房间需求、指定源素材、渲染档和验收条件。输出为可编辑的项目、修改差异、构建日志、计划与可复核证据。每个阶段记录 checkpoint、project、session、工具版本、输入哈希和输出。断线后先重新发现并比对状态，幂等读可重试，禁止盲目重复写入。CI 逻辑验证与有图形设备的采集分开。

AI 在空工程创建 TileMapLayer 地图、双角色碰撞、拾取、相机、菜单和 HUD。注入一次编译失败、一次上次房间的迟到回调、一次无效画面附件。诊断应分别指向源码行、域代次、视口与具体阶段。修复只改任务范围，重放同一份输入，前后报告有证据可对照。失败保留首错并执行 finally，禁止用直接写状态代替真实输入。正式签名、上传与对外发布独立处理。

## 1. 决策

**游戏业务和编辑器脚本只用 C#，运行于微软 CoreCLR。Revolution 执行内核、编辑器桥及通用 GM 调度用 C++，C# SDK 暴露类型化 API。保留原生场景工作流，按[运行时规范](CoreCLR与脚本裁剪.md)移除 GDScript。** AI 通过统一命令协议操作工程。新建项目、查询错误和恢复连接必须在 C# 工程完全无法编译时仍然可用。

|选择依据|C# 作为主要脚本|C++ 作为主要脚本|
|---|---|---|
|现有资产|复用 C# 业务表达与开发习惯，原生信号、计时器和场景处理不再另建框架|要重写框架或长期维护托管互操作层|
|AI 修改一个行为|改 .cs，增量构建，解析文件、行号、诊断码，重新挂载|GDExtension 需要编译链接、类型注册和平台动态库，内建模块通常还需重建引擎|
|编辑器反馈|复用 CSharpScript、导出属性、信号和程序集重载入口|通过 ClassDB 绑定属性和方法。扩展重载受构建与扩展标记约束|
|故障与性能|管理分配、GC 和跨语言调用，托管异常较易定位，仍可能导致进程退出|适合连续内存、批量计算和引擎内部访问。原生崩溃可能连带编辑器退出|
|交付|需匹配 .NET 编辑器、SDK 和导出模板，移动端须验证 CoreCLR、裁剪与依赖|需按平台架构交付原生库或自编模板，核对扩展 API 兼容性|

上游 modules/mono/config.py 默认关闭。RevGodot 的 B01 已在 SConstruct 中启用并锁定绑定，仍须检查平台 supported。platform/windows/detect.py 第 274 行、android 第 105 行、ios 第 74 行声明 mono。Web 的 detect.py 未见同类声明，不能承诺 Web C# 导出。Web 暂不列入支持目标。modules/mono/csharp_script.cpp 第 563 行有程序集重载入口。core/extension/gdextension_manager.cpp 第 160–175 行对扩展重载有明确限制。两者都不承诺无损保留运行状态。

**框架边界**。[Revolution 原生内核、技术美术与 ShowTime](原生内核与技术美术演出.md)由 C++ 承担调度、状态与批量执行，C# 负责业务编排。D04/D05 比较纯托管、逐项跨界与原生批处理。

按[轻量化规范](轻量化与Revolution工作流保障.md)实现按需激活。面板尚未打开时，已安装扩展仍须可发现、可调用。测试分别记录冷调用、热调用和进程树开销。

## 2. AI 从第一天即可操作工程

    AI / 人 / CI
      ├─ RevCLI  命令行、批处理、无人值守任务
      └─ RevMCP  rev_discover → rev_call / rev_run
             ↓ 共用动作定义、参数校验、计划执行和证据格式
      Godot 项目适配器（沿用 Python 工具链）
      ├─ 离线驱动  创建工程、文件补丁、构建、进程恢复、导出
      ├─ 编辑器桥  C++ 工具模块 → 主线程队列 → 与面板共享的编辑操作
      └─ 运行时桥  开发版 → 运行状态、输入、截图、项目注册的 C# 业务和 GM

现有 Unity RevCLI/RevMCP 不能直接驱动这个 fork。保持旧工程路由，新增 project.godot 检测与显式 engine 选择。混合仓库必须传项目根。不要把 Godot 工程伪装成 Assets 目录。

|本机 Revolution 源码位置|改造建议|
|---|---|
|Revolution.RevCLI/commands.json|源目录 230 项。排除 Gal、热更新、Unity AB 和独立资源后端后审计 171 项。以 Godot 实际注册表为准，不能直接复制 Unity 目录|
|Revolution.RevCLI/revautomation/connect.py、client.py|分离 Unity 启动检查，增加 Godot 编辑器路径、SDK、工程锁、进程、心跳和构建诊断|
|Revolution.RevCLI/revautomation/pipeline.py|提取公共计划语义，比较两端 expect、until、超时和 finally 的结果，避免两套实现漂移|
|Revolution.RevMCP/revmcp/backends.py|RevGodot 采用独立 editor/RevHub.cpp 承载注册与执行，保留发现与调用语义。现有 Unity 仓库不变|
|Revolution.RevMCP/revmcp/server.py、schema.py|misc/jiyeon/revcli/revMcp.py 提供 rev_discover、rev_call 与 rev_run。运行时和 GM 等按后续工单验收|

编辑器和游戏分别发布临时端点，记录项目真实路径、进程、会话、协议、构建号与能力版本。默认本机和短期凭证，凭证不入库、不写报告。重编译、重启或切工程后重新发现。旧会话句柄拒绝执行。每个写操作带 requestId、预期基线和作用域，超时先查状态，不能盲目重放。长任务返回 jobId，支持查询、取消、限时和错误定位。进程异常退出由外部驱动收集日志并恢复，不依赖已崩溃的脚本。

**原生工具边界**。[26 个运行时模块与 7 组编辑器工具](框架本体原生化清单.md)列出共用的 C++ 实现和 C# 工具 API。UI、C# 和自动化共享同一操作，Python 只负责编排、协议及进程外恢复。编辑器未就绪时只允许离线工程操作，不绕过编辑事务直接改写已打开的场景。发行版不提供自动化或内容分发服务。

## 3. 从需求到交付的可执行流程设计

以下动作名沿用现有目录或标明新增。均为 Godot 端待实现目标。

|步骤|AI 的动作|验收与失败处理|
|---|---|---|
|需求与计划|读取项目约定和目标平台，先定义业务断言、真实操作、资产清单和不可改范围|保存计划、工作区基线和所需能力，缺功能明确报告|
|建工程与恢复|新增 project.create、project.inspect，执行 connect、editor.status、rev_discover|从空目录或编辑器关闭状态恢复，核对 engine、project、session|
|写代码|AI 用工作区补丁修改 .cs、测试和表定义，script.create 生成模板，editor.recompile、editor.compilation、editor.console 取诊断|只改本任务文件。编译失败不挂载，按诊断修复，连续两次同因失败停止重试并保留差异|
|制作资源|asset.import、asset.inspect、scene.compose、script.attach、ui.create、prefab.instantiate、scene.save|先预览，再走主线程 Undo 和原生保存，关场景重开检查 UID、owner、引用、共享资源和字段|
|运行与检查|editor.play，重新发现 runtime、gm，使用 ui.dump、ui.click、runtime.screenshot 和业务查询|真实输入验证用户路径，GM 负责准备和观测。截图、状态、日志关联同一帧或时间窗口|
|修复与回归|失败时保留首个错误、截图、树、输入序列和版本。finally 清理测试数据、停止会话。针对根因修复后重跑|分离用例失败和清理失败。编译、无界面逻辑、带图形画面分任务执行|
|导出与交付|build.player 映射导出预设，启动独立开发版重跑同一计划，汇总产物哈希、资源清单、差异和已知缺陷|发行版验证无调试端点。正式签名、上传和发布独立授权，默认止于本地或 CI 产物|

通用源码编辑由 AI 的工作区工具完成。RevCLI/RevMCP 负责引擎语义、状态与验证。无界面动作也能处理原生项目，不要求游戏安装全套 SDK。新增 node、resource、signal、group 操作族，覆盖原生节点、子资源、信号连接和组。组件和 Prefab 命令只是这些操作的便捷入口。命令返回 typed value、源路径、字段差异、诊断和撤销信息。未知资源与并发外部修改遵守资源契约。

## 4. 第一条端到端计划

样例为在空工程中创建可调速角色和开始按钮。以下是计划语义示意，具体参数从实时目录生成，不能直接作为已上线命令执行。

1. 从空目录创建项目并启动桥，生成 C# 行为、速度配置 .tres、场景 .tscn、按钮和可查询业务接口。编译后挂载，保存并重启编辑器。
2. 注册 jiyeon.sample.inspect(actorId)、jiyeon.sample.reset()。读接口返回 actorId、session、speed、position、physicsTick、started，调用真实业务状态。准备数据隔离在测试存档槽。
3. rev_run 等待玩家界面出现，点击开始，断言 started 从 false 变为 true。用拟新增 input.play 按物理帧注入移动输入，60 Hz 下持续 60 步，速度 120 像素/秒，空场景无碰撞，断言水平位移 120±0.1 像素。截图确认 HUD 和角色可见。禁止直接写入期望位置。
4. finally 释放按键、重置存档槽、停止本次启动的进程。未启动的目标跳过清理，不关闭用户手动打开的编辑器。另用开发包重复步骤 3。
5. 对照用例故意引入一次编译错误、一次过期会话和一次磁盘冲突。要求 AI 能读回诊断、恢复连接、拒绝覆盖外部变更。清理后无残留测试资产或失效会话。

## 5. 交付顺序

* P0 首先打通离线驱动、原生桥、CLI 与 MCP 发现、脚本编译错误恢复、资源读写和双端日志。验收包括无 SDK 原生工程和编译失败的 C# 工程。
* P1 完成上述角色用例，要求同一动作经 CLI 和 MCP 得到一致的场景语义差异。编辑器里能做的新功能同步交付命令、帮助、示例、断言和清理。
* P2 接独立 Player、导出、性能采样、CI 与发行版检查。P3 评估 Android CoreCLR 真机，P4 完成 TA 与 ShowTime 制作工具及冷调用验收。每个扩展自报版本和能力。
* 171 项是迁移审计范围。衡量进度使用通过的端到端场景数、断线恢复率、失败可定位率和误写次数。原估算未覆盖全部动作重做，P0 后按真实迁移成本重估。

本文依据本地源码静态检查。已在 Windows x64 验证独立 RevCLI 的 A01–A07 入口。已通过 MCP 客户端验证发现、调用、跨入口去重、错误定位、修复后重编译与重新发现。A07 已覆盖编辑器步骤、只读轮询、后置断言和 finally。完整游戏验收仍是计划。
