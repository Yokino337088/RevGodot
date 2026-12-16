# 运行时决策 001 · 仅 C# 与微软 CoreCLR

[返回总方案](README.md) · 适用编辑器、工具脚本、开发包、发行包和无界面任务。以下为实施要求，当前源码尚未裁剪。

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

以上为 P0 新增门槛，需重新评估工期。B01 已验证三个目标的模块清单，未验证运行时身份。
