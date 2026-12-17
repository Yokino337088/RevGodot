# 运行时决策 001 · 仅 C# 与微软 CoreCLR

[返回总方案](README.md) · 适用编辑器、工具脚本、开发包、发行包和无界面任务。H01、H02 已在 Windows x64 编辑器实现加载前校验和加载后身份日志。其余目标按工单验收。

## H01 · Windows x64 工具链锁定

**SDK 10.0.402、Microsoft.NETCore.App 10.0.13、win-x64。** 这组版本来自本机 B03、B04 已验证的工具链。modules/mono/global.json 锁定 SDK，关闭向前滚动和预览版。modules/mono/revDotnet.json 保存八个文件和运行时 NuGet 包的 SHA-256。哈希固定文件内容，不能代替发布者签名或加载后的身份检查。

### 从仓库根运行

~~~powershell
python misc/jiyeon/revcli/revDotnet.py
python misc/jiyeon/revcli/revDotnet.py --package
python misc/scripts/jiyeon_build_windows.py -j 8
python misc/scripts/jiyeon_build_managed.py
python misc/scripts/jiyeon_verify_templates.py
~~~

第二行和最后一行用于准备导出时的验证。需要本地 NuGet 缓存内的 Microsoft.NETCore.App.Runtime.win-x64 10.0.13 原始 nupkg。优先读取 NUGET_PACKAGES，未设置则使用用户目录下的 .nuget/packages。普通编辑器启动不依赖 NuGet 缓存。旧编辑器升级后务必重建托管工具，使 GodotPlugins.runtimeconfig.json 使用明确版本和 Disable。只生成绑定的引导步骤不加载 CLR，不受该配置缺失影响。

|检查点|实际验证范围|
|---|---|
|SCons|从清单和 SDK 锁生成 RevDotnet.gen.h，检查条目、版本与摘要格式；缺项或不一致中止。生成文件不入库|
|Windows x64 编辑器|在 ScriptServer 初始化前检查选中的 hostfxr、关键原生文件的 PE 架构、八个文件的 SHA-256 和运行时配置，失败时返回非零退出码|
|RevCLI 与托管工具|项目体检核对当前目录选中的 SDK；新建工程锁定 SDK 与运行时；不覆盖已有工程。版本变化后不要复用旧会话|
|模板验证脚本|检查完整运行时包摘要。导出后检查运行时声明和 hostfxr、hostpolicy、coreclr、clrjit、System.Private.CoreLib 五个文件，再无窗口启动。独立玩家程序自身的运行时限制留给 H03|

### 机器上有多个版本时

当前宿主查找逻辑优先选较新的 hostfxr。选中未锁定版本、工具根与 PATH 不一致或文件有差异时应停止。建议使用单独的微软 x64 安装目录，以下仅对当前 PowerShell 生效。路径替换成实际安装位置，不要修改系统共享文件。

~~~powershell
$env:DOTNET_ROOT_X64 = 'D:/Tools/RevGodot/dotnet'
$env:DOTNET_ROOT = $env:DOTNET_ROOT_X64
$env:PATH = "$env:DOTNET_ROOT_X64;$env:PATH"
python misc/jiyeon/revcli/revDotnet.py --package
~~~

REV_DOTNET_HOST_VERSION 表示选中不同宿主。REV_DOTNET_MISSING 检查提示路径。REV_DOTNET_ARCH 或 INVALID_PE 检查 x64 安装。REV_DOTNET_HASH 先核实来源并恢复对应版本。REV_DOTNET_CONFIG 先重建托管工具。CHECK_GLOBAL_JSON 检查游戏项目及父目录的 SDK 选择。

### 维护与证据

本次对八个安装文件的 Authenticode 签名逐项核验，签名有效。运行时包通过 dotnet nuget verify --all，作者签名为 Microsoft Corporation。已对照原始包内五个文件与安装文件的摘要。升级时重新验证来源、版本、签名与架构，成套修改清单、SDK 锁、GodotPlugins.csproj，重编后复验。禁止启动时自动信任当前文件并改写基准。

负向用例通过 python -B misc/jiyeon/revcli/revDotnetTests.py 运行。仅在临时副本中模拟错误宿主版本、ARM64、文件被更改、缺失与损坏的 NuGet 包。H01 不保证覆盖每个依赖、检查后的文件替换、其他平台或 H02 的加载后身份日志。

## H02 · 已加载的宿主与 CoreCLR 身份

**适用范围**。Windows x64 的编辑器二进制，含其无窗口编辑器模式和运行项目模式。保留 H01 的严格版本策略。独立导出模板由 H03 处理，不能用编辑器的日志代替独立 Player 验收。

1. 启动前用 H01 校验的安装根与清单中的 RevHostPath 拼出唯一宿主路径，避免再次从 PATH 查找另一套工具链。生成绑定时按原逻辑跳过运行时。
2. 取得 hostfxr 运行时委托之后、调用 GodotPlugins 之前，通过 Windows 模块句柄读取进程实际加载的 hostfxr.dll 和 coreclr.dll 路径。将规范化后的路径与已校验根比对，复核模块对应磁盘文件的 SHA-256 与 PE 文件版本。路径或摘要不符、模块缺失、版本不可读都不能通过身份检查。
3. 成功时输出一行 REV_DOTNET_IDENTITY= 加 JSON。pid 关联进程，rid 为 win-x64，runtimeVersion 由匹配清单确认。hostfxr 和 coreclr 下分别含 path、fileVersion 和 sha256。只在两项核验通过后输出 verified=true。它说明运行库已核验，不能证明项目脚本已编译成功。
4. 在仓库根执行 python -B misc/scripts/jiyeon_build_managed.py --verify-only。读取 bin/b03/probe-editor.log 与 probe-game.log。C# 探针输出 REV_DOTNET_OBSERVED，独立枚举当前进程模块并读取 Environment.Version。验证脚本逐个进程比对两条记录及锁定摘要。日志含本机绝对路径，对外分享前注意脱敏。

**本机结果**。发行版本 10.0.13，两个 DLL 的文件版本为 10.0.1326.50504。两者采用不同编号规则。出现 REV_DOTNET_PATH_MISMATCH 时检查实际模块路径和环境变量；REV_DOTNET_LOADED_HASH 表示加载后对应文件内容与基准不同。该检查不对进程内存做完整性证明。

## 产品边界

* C# 是唯一注册的项目脚本语言。禁止 GDScript 解释器、解析器、编译器、字节码、语言服务器、模板和兼容开关进入发行物。最终源码树删除 modules/gdscript 及专属构建、测试和模板引用，合并上游时检查回流。仅关闭菜单不算完成。
* 使用微软官方 .NET 10 SDK 与 CoreCLR 运行时作为首版基线，锁定 SDK、运行时包、架构和校验值。禁止 Mono VM、NativeAOT 或其他运行时回退。C++ 用于引擎、Revolution 执行内核、技术美术、ShowTime 与原生扩展，Python 只在进程外运行 RevCLI / RevMCP。保留 Shader 语言、ScriptServer、ScriptLanguage、Variant、ClassDB、信号、Resource 与 PackedScene。审核外部扩展注册语言的入口，拒绝额外脚本语言。
* 首发 Windows x64。Linux、macOS、Android 分别验证微软运行时打包、加载、调试和目标机运行。iOS、Web 暂不承诺。平台能编译 modules/mono 不构成实际运行 CoreCLR 的证据。

## 源码改动顺序

1. SConstruct 第 500、1133 行生成并消费模块开关。先用 module_gdscript_enabled=no module_mono_enabled=yes 编译编辑器与两套导出模板，记录未裁剪基线。随后删除 GDScript 模块源码，移除已失效的开关参数，在产品构建规则中拒绝重新加入该模块或关闭 C#。禁止删掉整个 modules/mono，该目录承载 GodotSharp、C# 绑定与 .NET 宿主。
2. 核查 main/main.cpp 的 --gdscript-docs 与语言服务器参数，editor/project_manager/project_manager.cpp 的帮助高亮，以及新建脚本、插件生成、自动加载、导出过滤、代码示例、测试和 CI。模板统一为 .cs，脚本选择器只允许 C#。清理按语言序号或硬编码 .gd 选择默认脚本的代码。保留 .gdshader、.gdextension 等无关格式。
3. modules/mono/mono_gd/gd_mono.cpp 第 432、465 行附近分别涉及编辑器 runtimeconfig 和自包含程序启动。第 654 行起先尝试 hostfxr，非工具构建失败时还会尝试直接加载和 NativeAOT。Windows 首版统一走 hostfxr，移除备用分支以及不再使用的 Mono 专用符号与依赖。同步调整 modules/mono/editor 下的导出逻辑，拒绝不符合策略的发布配置。
4. 编辑器通过 modules/mono/editor/hostfxr_resolver.cpp 解析指定微软安装目录，按 runtimeconfig 初始化。Windows Player 随包携带匹配架构的微软 CoreCLR 及宿主依赖，验证自包含目录解析，不依赖终端用户安装 SDK。启动后核对实际加载的 coreclr.dll 路径、版本和可信包清单。仅检测 hostfxr、目录名或 Environment.Version 不足以证明运行时身份。缺失或不符即终止托管启动，返回结构化诊断，不运行项目代码。
5. 编辑器与 Player 各自持有进程级 CoreCLR。脚本重编译只处理项目程序集与绑定，释放事件、静态引用、异步任务和原生句柄。卸载失败时重启对应进程并重新发现会话，禁止尝试反复卸载进程级 CLR。
6. RevCLI 离线驱动先检查 SDK 和运行时。CoreCLR 缺失时由外部驱动报告错误，不能依赖尚未启动的编辑器。业务编译失败时由原生桥返回诊断。RevMCP 发现结果增加 scriptLanguages、runtimeFlavor、runtimeVersion 和 runtimeVerified。script.create 只接受 C#，旧语言请求明确报错。

## 资源迁移与验收

在首次打开前离线扫描 .gd、.gdc、场景内嵌脚本、继承、插件、自动加载和动态路径，输出影响清单。对无法静态判断的动态引用标明待核查。保留原始文件，在副本中转为 C#，逐项核对导出字段、信号、生命周期与资源引用，验收后再切换。含旧脚本的二进制资源无法安全解析时，使用隔离的原版 Godot 离线转换。产品不捆绑旧运行时。

|门槛|通过条件|
|---|---|
|干净构建|源码模块已移除，编辑器、调试和发行模板均可构建，构建清单、帮助、模板和语言注册表无 GDScript 功能|
|运行时身份|编辑器、无界面、开发包与发行包实际加载匹配的微软 CoreCLR，托管行为能运行，发行机无 SDK 也能启动|
|负向验证|在隔离副本移走 CoreCLR 或放入错误架构，启动明确失败，无替代运行时。旧 .gd 和字节码均不能执行|
|兼容性|原生 .tscn、.tres、着色器及 C# 工具脚本往返正常，旧工程预检前后文件哈希不变|
|AI 恢复|人为引入 C# 编译错误，RevCLI 仍能读诊断，修复后 RevMCP 重新发现并完成角色用例|

以上为 P0 新增门槛，需重新评估工期。B01 已验证三个目标的模块清单。H02 已验证 Windows x64 编辑器进程的运行时身份，独立 Player 另行验收。
