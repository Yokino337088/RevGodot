# RevGodot 🎮

**一份面向 2D 单机游戏的 Godot 源码分支。用 C# 写游戏，让人和 AI 都能查清楚游戏为什么没跑起来。**

🧯 你改了一行代码，游戏突然不动了。是脚本没编过？编辑器卡住了？还是 AI 正在跟昨天那个已经关掉的进程聊天？RevGodot 先解决这个小而要命的问题。**即使游戏脚本编译失败，编辑器里的 C++ 代码仍能回答状态查询。**

> 🚧 **当前是开发版，已验证 Windows x64。** 仓库提供引擎源码和构建脚本。能编译编辑器、导出 C# 游戏、用命令行检查和连接无窗口编辑器。完整的 AI 制作流程、游戏域和自定义 2D 渲染管线仍在研发中。

[🧭 适不适合我](#choose) · [🗺️ 架构图](#architecture) · [🛠️ 从源码构建](#build) · [🔎 检查自己的工程](#doctor) · [🧯 排错](#help) · [📋 研发进度](doc/godot爆改方案/codex_plugin/研发进度/研发进度.md)

<a id="choose"></a>

## 🧭 我该用 RevGodot，还是继续用原版 Godot？

如果你刚接触游戏开发，**引擎**可以理解成一套制作游戏和运行游戏的工具。编辑器让你摆角色、调场景；脚本告诉角色何时移动；导出模板负责把它们装成玩家能启动的程序。这个仓库改动了这三者之间的接线方式。

🌱 **从零学 Godot、主要用 GDScript，或者准备近期交付多平台游戏**，建议先看 [Godot 官方下载](https://godotengine.org/download/)和[中文文档](https://docs.godotengine.org/zh-cn/stable/)。你仍然可以读这里的设计。先把角色做出来，没必要在它走第一步前先学会编译整台引擎。

🔧 **想用 C# 做 2D 单机、研究引擎源码，或者让 AI 安全地判断下一步该干什么**，可以从这里开始。RevGodot 基于 [Godot 4.9.dev 的这份源码](https://github.com/godotengine/godot/commit/f2547cfeeaad81e43a4537c58ee5b27f2eaa19d7)。下面的比较限定在这个基线和本分支已经验证的工作上。

| 你关心的事 | 上游 Godot | RevGodot 当前做法 | 对开发者的影响 |
|---|---|---|---|
| 游戏脚本 | 默认启用 GDScript，另有 .NET 构建 | [构建时锁定 C# 绑定并禁用 GDScript](SConstruct#L485-L522) | 团队统一使用 C#，依赖 `.gd` 的项目和插件需要迁移 |
| 2D 与 3D | 同一个引擎支持两者 | 优先验证 2D、Windows x64，保留上游 3D 基础 | 当前没有单独承诺 3D 扩展和其他平台交付 |
| 项目资产 | 节点树、场景、资源与信号 | 沿用原生数据模型 | 可读的源文件仍可做 Git 差异审查 |
| 构建与导出 | 支持源码构建、命令行及导出模板 | 增加 Windows 依赖准备、绑定生成与双模板验证脚本 | 能分别查到原生编译、C# 编译和导出在哪一步失败 |
| AI 协作 | 有原生命令行、无窗口运行及编辑器扩展机制 | RevCLI 和 RevMCP 共享 C++ 能力目录与执行器 | 能确认连的是哪个项目、哪次会话，以及编辑器主线程是否回应 |
| 内容交付 | 由项目决定打包策略 | 以整版离线交付为目标，不建设运行时热更新服务 | 游戏内容随安装包走，存档和偏好单独保存 |

⚠️ **已有工程先做副本。** 构建开关已经锁定，仓库里仍能搜到上游 GDScript 源文件。一个插件即使只用它画编辑器按钮，也不能假定按钮能继续工作。先检查插件、自动加载项和场景内嵌脚本。没有查清缺失类型之前，不要用这个分支覆盖原工程。

<a id="architecture"></a>

## 🗺️ 一张图看懂，游戏和 AI 各自走哪条路

![RevGodot 架构。左侧是场景、脚本到 Windows 游戏的路径，右侧是 RevCLI 到 C++ 编辑器主线程的只读查询，底部是规划中的能力。](doc/revgodot/architecture.svg)

*按 [A03 代码版本](https://github.com/Yokino337088/RevGodot/commit/a435d4e2c865bee643ca28f343b10942bb9d6dc0) 绘制。[放大架构图](doc/revgodot/architecture.svg) · [查看目标架构](doc/godot爆改方案/技术文档/单机架构与原生工作流.md)*

⬅️ **左边跟着玩家走。** Godot 把角色、相机、按钮这些对象叫作节点。节点按父子关系组成场景树，保存在场景文件里。C# 借助 GodotSharp 这套绑定调用引擎。导出时，模板提供能运行游戏的程序，PCK 文件装着游戏内容。给朋友发游戏时，记得把导出目录一起带上。只发一个 EXE，等于让朋友拿着电影院的钥匙去找电影。🍿

➡️ **右边跟着开发者走。** RevCLI 是这个仓库提供的命令行工具。它能体检工程、创建 C# 项目、启动或重连后台编辑器。编辑器中的原生桥只在指定的无窗口会话中开启。它负责转交状态查询，普通玩家运行游戏时不需要启动 Python 或 Codex。

🔌 **两条路可以分别排错。** 一个脚本语法错误足以让整批游戏代码编译失败。如果诊断工具也依赖这批代码才能启动，最需要它的时候，它恰好也请假了。RevGodot 把最基本的问答留在 C++ 编辑器里。这样即使脚本出错，你也能先确认编辑器还在工作。

## 🧠 哪些东西值得放进引擎？

**“为什么人的问题，是一个根本的问题，原则的问题。”** 对这个项目来说，最先要照顾的是正在改关卡的人。美术调一盏灯，程序改一段逻辑，AI 帮忙排错。他们应该能指着同一个场景解释改了什么，也应该有办法撤销它。

### 🌳 只保留一份场景数据

从 Unity 借鉴的是把相关属性放在一起编辑的便利。计划中的组件卡片会指回 Godot 的真实节点。**切换视图不应该改写场景文件。** 如果卡片和节点树各存一份角色速度，过两天迟早有人会问，“我明明改成了 240，它怎么还在散步？” 😅

📁 场景用 `.tscn`，可编辑资源优先用 `.tres`，行为用 `.cs`。工程内的路径以 `res://` 开头，用户专属的存档和设置写进 `user://`。导入缓存允许重建。二进制图片、模型和发布包各有格式限制，具体回写规则见[资源开放与双向编辑](doc/godot爆改方案/技术文档/资源开放与双向编辑规范.md)。

### 🧩 先问谁创建，再问谁收尾

固定的场景引用可以直接拖进检查器，动态对象由创建者传入所需依赖，向外通知用 Godot 的信号。**一个按钮只需要知道按下去通知谁，不必拿到整个游戏的钥匙。** 这样打开单独一间房，就能看出它缺少哪些东西。

🚪 下一步设计的[游戏域](doc/godot爆改方案/技术文档/游戏域与显式依赖.md)负责一批工作的寿命。关掉房间，归还这间房借来的对象、声音和输入锁；暂停菜单仍要能点，跨房间的音乐还要继续播。这里的难点是分清谁拥有资源。再添一个到处都能取东西的全局单例，解决不了这个问题。

### 🎨 世界可以像素化，字幕得让人看清

计划中的 [2D 渲染管线](doc/godot爆改方案/技术文档/原生2D渲染管线.md)允许游戏世界先以较小分辨率绘制，再叠上清晰的界面。单个角色闪白，优先用现有材质。整层世界要一起调色，才考虑新增绘制步骤。**关掉效果时，目标是连多余的整屏复制也一起关掉。**

📏 **轻量化是待测目标。** 我们会一起量冷启动、改一行到重新可玩、空闲时整组进程的内存、安装体积和每帧耗时。把编辑器的等待挪到首次运行，或者把内存移给后台工具，开发者仍然得付账。[测量口径和待验收指标](doc/godot爆改方案/技术文档/轻量化与Revolution工作流保障.md)已公开，目前没有足够数据声称比其他引擎更快。

<a id="build"></a>

## 🛠️ 第一次编译，先认清三个产物

🪟 **下面只写已走通的 Windows x64 路线。** 准备 Git、Python 3.11（含 pip）、系统的 `curl.exe`、Visual Studio 的“使用 C++ 的桌面开发”工作负载、Windows SDK 和微软 **.NET SDK 10.0.402 x64**（配套 CoreCLR **10.0.13**）。SDK 是用来编译的工具包，只装运行库还不够。首次准备会下载依赖，请预留网络和磁盘空间。

在 PowerShell 进入准备存放仓库的目录。已有仓库就进入根目录，跳过下面前两行。**看到 `SConstruct` 才算到站**，它是引擎的构建入口。游戏自己的根目录则有 `project.godot`。这两个目录经常被新手认成同一个。

```powershell
git clone https://github.com/Yokino337088/RevGodot.git
Set-Location RevGodot
python --version
dotnet --list-sdks
python misc/jiyeon/revcli/revDotnet.py
python misc/scripts/jiyeon_build_windows.py --prepare-only
```

1. 🧱 **编译原生编辑器。** 从下面第一行开始。参数 `-j 4` 让构建工具最多同时安排四个作业，适合还要用电脑做其他事的情况。成功时，`bin` 目录会出现编辑器主程序和控制台程序。
2. 🧬 **生成 C# 绑定和工具。** 第一步成功后再执行第二行。脚本会生成本地开发包，并用临时项目验证编辑器和游戏里的 C# 脚本都能进入场景树。看到 `B03 passed` 才算这一步完成。
3. 📦 **导出游戏时再编模板。** 只想研究命令行的读者可以先跳到[工程体检](#doctor)。需要导出时展开下面的步骤，调试和发布各编一份。

```powershell
python misc/scripts/jiyeon_build_windows.py -j 4
python misc/scripts/jiyeon_build_managed.py
```

🖱️ 想用鼠标操作时，完成前两步后手动打开 **`bin/godot.windows.editor.x86_64.mono.exe`**，进入项目管理器，选择“导入”并定位到自己的 `project.godot`。只需要后台检查时，跳过这一步。命令行连接管理的是它自己启动的编辑器，不会接管你手动打开的窗口。

<details>
<summary>📦 构建并检查 Windows 调试版与发布版</summary>

```powershell
python misc/scripts/jiyeon_build_windows.py --target template_debug -j 4
python misc/scripts/jiyeon_build_windows.py --target template_release -j 4
python misc/scripts/jiyeon_verify_templates.py
```

⚠️ 这一步依赖**本地的 .NET 运行时包**。验证脚本只查找 `bin/GodotSharp/Tools/nupkgs` 和本机 NuGet 缓存（.NET 存放依赖的地方）。若遇到 `NU1101`，请先核对报错里的包名和目标版本，并从可信来源补齐本机缓存。重编一遍 C++ 解决不了缺包问题。

🔍 [验证脚本](misc/scripts/jiyeon_verify_templates.py)会创建临时工程，分别导出并启动两个无窗口进程。它会检查导出程序与模板的文件指纹、资源包是否为空，以及 C# 脚本有没有真的执行。看见 `export-debug OK` 之后还要等到 `play-debug OK`，发布版同理。

**导出时请保留完整目录。** 实际游戏有自己的程序集和资源清单。这里验证过的最小工程无法替你证明另一个项目的字体、音频、动态加载资源都已随包交付。正式发布前仍需在没有开发工具的目标机器上复查。

</details>

🔏 H01 将 [Windows x64 版本与文件指纹](modules/mono/revDotnet.json) 编进编辑器。SDK、运行时或架构对不上时，先按[工具链锁定说明](doc/godot爆改方案/技术文档/CoreCLR与脚本裁剪.md)检查当前进程选用的 .NET 目录。别把机器上其他项目的 SDK 一股脑卸掉。

🧷 看到文件名里的 `mono` 先别急着改名。它是 Godot 沿用的模块标识。**仅凭文件名无法判断加载了哪个 .NET 运行时。** 编辑器已有加载前校验，加载后可查 `REV_DOTNET_IDENTITY` 中的实际 DLL 路径、版本与摘要。独立 Player 的回退限制仍在[专项计划](doc/godot爆改方案/技术文档/CoreCLR与脚本裁剪.md)里。

<a id="doctor"></a>

## 🔎 不打开编辑器，怎样检查自己的项目？

准备一个**你信任的、符合本分支构建要求的 C# 项目**。下面的命令仍从引擎仓库根目录运行。将路径换成自己的工程根目录。还没有工程时，可先运行 `python misc/jiyeon/revcli/rev.py --help` 查看可用操作。

```powershell
$cli = "misc/jiyeon/revcli/rev.py"
$project = "D:/你的游戏目录"
python $cli --project $project doctor
```

🩺 **先看 `success`，再看 `issues`。** 体检会检查目录、.NET SDK、项目文件和本地绑定，不启动编辑器。看到成功，说明这些前置条件对得上。它没有编译你的业务代码，更没有证明游戏能通关。医生量完体温，也不会顺手颁发马拉松奖牌。🏅

🆕 还没有项目时，`project.create` 能在指定的**空目录**生成工程。先用 `python $cli project.create --help` 看命名选项。选择新目录后，执行 `python $cli --project $project project.create`。生成文件里的包源指向本机编辑器，搬到另一台电脑时请检查 `NuGet.Config`。工具拒绝覆盖非空目录，遇到提示请换目录，别先删文件。

### 🔌 让编辑器在后台回答一次问题

下面的连接命令会构建项目并运行编辑器工具脚本。**陌生项目先审查代码。** 初次使用先把会话管理依赖装到仓库的 `bin` 目录。这里用环境变量让当前 PowerShell 会话找到它，不要求修改系统范围的 Python 配置。

```powershell
python -m pip install --target bin/revcli/python -r misc/jiyeon/revcli/requirements.txt
$env:PYTHONPATH = "$PWD/bin/revcli/python"
$session = python $cli --project $project connect | ConvertFrom-Json
if (-not $session.success) { throw ($session | ConvertTo-Json -Depth 5) }
try {
    python $cli --project $project editor.status
} finally {
    if (-not $session.reused) {
        python $cli --project $project stop --session $session.session
    }
}
```

🧹 **只关闭这次新开的会话。** 如果连接复用了原有进程，上面的清理步骤会保留它。只想检查已有会话时用 `connect --no-launch`。恢复连接能找回可用的编辑器进程，未保存的编辑内容不会随之复活。更多参数见 [RevCLI 说明](misc/jiyeon/revcli/README.md)。

### 🩺 我刚改了代码，怎么知道修好了？

连接保持期间，运行 `python $cli --project $project rev_call editor.compilation`。如果上次编译失败，先看 `diagnostics` 里的文件名、行列号和错误码。改好文件后按[后台编译说明](misc/jiyeon/revcli/README.md#compile)提交 `editor.recompile`，等**同一个 jobId 的 state 变为 succeeded** 再重新发现能力。收到任务编号仅代表已受理，编译成功也不能证明新行为已经运行。

### 🧪 编译失败了，为什么还能收到成功？

**“没有调查，没有发言权”**。我们在 [A03 的集成检查](misc/jiyeon/revcli/check_session.py#L39-L79)里给临时工程故意写入编译错误，再向编辑器发查询。这个测试要证明两件事能同时成立。**脚本确实编坏了，编辑器仍然能回答新的请求。**

| 先看哪个字段 | 它回答的问题 | 最容易看错的地方 |
|---|---|---|
| `bridgeReady` | 这一轮原生查询成功了吗？ | 不能据此宣布脚本编译成功 |
| `mainThread`、`frame` | 是编辑器主线程处理的吗？帧号还在走吗？ | 要在同一会话中间隔查询，换了进程不能直接比 |
| `lastLaunchBuild.success` | 本次启动之前的编译成功了吗？ | 这是启动时的记录，修完代码后不会自动刷新 |
| `lastLaunchBuild.message` | 启动编译失败时，编译器说了什么？ | 先查第一处文件和行号，后面的报错可能是连带结果 |

```mermaid
sequenceDiagram
    participant R as RevCLI
    participant D as .NET 编译器
    participant E as EditorNode
    participant B as C++ 状态桥
    R->>D: 构建可信项目
    D-->>R: 返回编译结果，包含错误
    R->>E: 以无窗口模式启动
    E->>B: 创建本机会话
    R->>B: editor.status 和本次请求编号
    E->>B: 主线程逐帧处理待办请求
    B-->>R: 返回项目、进程、帧号和主线程标记
    Note over R: 核对身份，再附上启动编译结果
```

🧭 **沿着代码走一遍。** [RevCLI 发出查询](misc/jiyeon/revcli/session.py#L119-L180)，[编辑器在主线程处理它](editor/editor_node.cpp#L950-L957)。下面四行摘自 [C++ 状态桥第 111–114 行](editor/jiyeon_editor_bridge.cpp#L111-L114)，中文注释解释每个字段的用途。

```cpp
reply["project"] = ProjectSettings::get_singleton()->globalize_path("res://"); // 把工程根目录还原为本机路径，供客户端核对。
reply["frame"] = Engine::get_singleton()->get_process_frames(); // 读当前处理帧编号，便于与同一会话的上次响应比较。
reply["mainThread"] = Thread::is_main_thread(); // 检查这段代码是否在编辑器主线程执行。
reply["protocol"] = 2; // 标出回执格式版本，避免新旧两端把字段读错。
```

🔐 当前原生桥只在指定的无窗口会话监听本机地址，**A04 为每次请求签发有效期 5 秒的凭证**。除状态查询外，还能给当前会话打标记、按请求编号查回执。重复发送同一个标记不会多记一次。它不会修改游戏资产。仅连接可信项目，不要转发端口或分享本机会话文件。[协议与重试步骤](misc/jiyeon/revcli/README.md)中说明了丢失回执时如何处理。最新编译结果请查 `editor.compilation`。

### 🤖 AI 怎样知道这个编辑器会做什么？

**A05 已接入 RevMCP。** MCP 是让 AI 客户端发现并调用工具的协议。让客户端先用 `rev_discover` 询问当前会话，再用 `rev_call` 调用列出的动作。[RevHub](editor/RevHub.cpp) 在 C++ 编辑器里登记和执行能力，命令行与 AI 共享一份回执。A06 已开放 **7 个动作**，包括后台编译、诊断、控制台与运行库身份查询。规划目录里的 171 项仍需逐项评估。

🧪 **想把几次检查连起来？** [A07 的 rev_run](misc/jiyeon/revcli/README.md#plan) 把这 7 个动作组合成计划，CLI 和 MCP 共用同一个执行器。它会先检查步骤，再按顺序调用。只有标明只读的动作才能反复查询。超时后仍会尝试清理，并且把第一次失败单独列出来。

🔎 连接着编辑器时运行 `python $cli --project $project rev_discover`，再对比 MCP 返回的 `session` 和 `capabilityVersion`。前者确认是否同一次启动，后者确认动作和参数定义是否相同。如何接入自己的可信工程见 [RevMCP 启动与验收](misc/jiyeon/revcli/README.md#revmcp)。

<a id="help"></a>

## 🧯 卡住时，先看这张表

**“调查就是解决问题”**。先分清你正在做的是编引擎、编游戏，还是连接一个已经启动的编辑器。三步用的文件不同。删掉所有缓存再祈祷，通常只会多送自己一次完整编译。😅

| 你看到的现象 | 第一件值得做的事 |
|---|---|
| 找不到 `project.godot` | 指向游戏目录。混合仓库里同时有两套引擎标记时，显式传 `--engine godot` |
| `CHECK_GLOBAL_JSON` 或 `EXPECTED_NET10` | 在游戏目录运行 `dotnet --version`，核对上层 `global.json` 和项目的 `TargetFramework` |
| 编辑器有了，C# 工具却找不到 | 检查 `bin/GodotSharp`，回看 [B03 构建脚本](misc/scripts/jiyeon_build_managed.py)的日志，确认绑定与编辑器来自相同源码 |
| `SESSION_OFFLINE` | 没有可复用的后台会话。确认项目可信后再用 `connect`，不要反复开进程 |
| `BRIDGE_UNAVAILABLE` | 检查编辑器是否包含 A04、会话日志是否有端口记录。升级前先确认旧会话归属 |
| 导出生成 EXE，启动却没执行脚本 | 检查同名 `.sln`、项目程序集、资源包和导出日志，别只数文件夹里多了几个图标 |

📝 如果仍然无法定位，欢迎在 [RevGodot Issues](https://github.com/Yokino337088/RevGodot/issues) 附上操作系统、`git rev-parse --short HEAD` 的输出、触发步骤、第一条错误以及预期结果。**分享日志前遮住本机用户名、私人路径、会话编号和凭证。**

## 🧰 想参与开发，先从哪里读？

🧭 **三个名字，三份工作。** Godot 提供场景、渲染、音频等基础能力。Revolution 是这次改造参考的游戏开发框架。RevGodot 从中选取需要的做法，已经有原生方案的地方直接复用。比如节点本来就能每帧收到通知，再给它装一套更新循环，角色有可能一帧走两次。想知道哪些模块被舍弃或合并，可以查[运行时和编辑器工具取舍清单](doc/godot爆改方案/技术文档/框架本体原生化清单.md)。

- 🗺️ **想知道现在能用什么**，看[进度和验收记录](doc/godot爆改方案/codex_plugin/研发进度/研发进度.md)。工单号是查找依据，设计文档里出现的接口可能还没写进引擎。
- 🧑‍🎨 **关心画面和演出**，看[技术美术与 ShowTime 方案](doc/godot爆改方案/技术文档/原生内核与技术美术演出.md)。先查真实材质和动画的归属，再决定是否需要额外绘制步骤。
- 🤖 **想让 AI 接手更多工作**，看[自动化路线](doc/godot爆改方案/技术文档/AI全流程开发与脚本语言决策.md)和 [Codex 技能入口](doc/godot爆改方案/README.md)。技能教助手如何工作，实际能做的操作以当前工具和引擎回执为准。你不需要安装 Codex 才能使用 RevGodot。
- 🛠️ **准备改源码**，先读[项目最高宪法](AGENTS.md)、[贡献指南](CONTRIBUTING.md)和[任务表](doc/godot爆改方案/技术文档/每日开发任务表.md)。**新提交的标题、正文统一用简体中文**，写清改动对象、原因、验证结果和限制。

🔖 **为什么还有 JiYeon？** 仓库正式名称是 RevGodot。早期的 `misc/jiyeon`、`jiyeon_*.py` 和 Codex 插件标识仍在使用，保留这些路径可以让已有脚本继续工作。看到它们时不用再克隆第二份仓库。

## 📜 许可与致谢

RevGodot 是基于 [Godot Engine](https://github.com/godotengine/godot) 的独立分支。感谢 [Godot 作者与贡献者](AUTHORS.md) 提供引擎基础，也感谢 Revolution 的工程实践为域管理、自动化和调试设计提供思路。分支特有的问题请优先在本仓库反馈。

⚖️ 引擎沿用 [MIT 许可证](LICENSE.txt)。分发时请保留适用的版权和许可声明，并检查[第三方组件声明](COPYRIGHT.txt)。游戏素材、字体、插件和随包运行库也有各自的许可条件，发布前请按实际使用的内容逐项核对。
