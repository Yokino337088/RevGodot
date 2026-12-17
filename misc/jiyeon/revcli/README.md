# RevGodot RevCLI 与 RevMCP · A01–A07

从引擎仓库根目录执行，替换项目路径。Python 3.11 即可。

~~~powershell
python misc/jiyeon/revcli/rev.py --project G:/Games/Room doctor
python misc/jiyeon/revcli/rev.py --engine godot --project G:/Games/Mixed/project.godot doctor
python -B misc/jiyeon/revcli/test_doctor.py
~~~

不传项目时从当前目录向上查找，遇 Git 根或 Unity 工程边界停止。不会递归猜测子项目。同目录同时存在两个引擎时使用 --engine godot。需要指定其他编辑器时在 doctor 前传 --editor 及 EXE 路径。

仅检查 Windows x64 构建目录、Godot 4 的 project.godot、B03 生成的托管文件、本机已安装与当前目录选用的 .NET SDK 10.0.402、CoreCLR 10.0.13 关键文件、标准单目标 net10.0 项目及本地 SDK 包。仅运行 dotnet --list-sdks 和 --version，不启动编辑器、构建项目或连接网络。返回 UTF-8 JSON，成功退出 0，诊断失败退出 1，参数错误退出 2。缺少 .sln 产生导出警告。自定义 MSBuild 属性或条件目标需单独核对，离线检查不证明工程可以编译或运行。

此入口随 Godot fork 交付，独立于 Unity 仓库中的 rev.py。

## A02 · 创建与管理无窗口编辑器

在 Windows x64 仓库根目录运行，先准备 B02、B03、H01 锁定的 SDK 和运行时。新工程会写入 global.json，已有工程只检查，不自动修改。会话管理使用 psutil 检查进程身份。首次安装依赖需要包源，离线可从本地 wheel 安装。以下 PowerShell 示例将依赖安装到忽略目录。

~~~powershell
python -m pip install --target bin/revcli/python -r misc/jiyeon/revcli/requirements.txt
$env:PYTHONPATH = "$PWD/bin/revcli/python"
$cli = "misc/jiyeon/revcli/rev.py"
$project = "G:/Games/RoomDemo"
python $cli --project $project project.create --name RoomDemo
python $cli --project $project doctor
$session = python $cli --project $project connect | ConvertFrom-Json
python $cli --project $project connect --no-launch
python $cli --project $project stop --session $session.session
~~~

- project.create 只接受新目录或空目录。先在同级临时目录使用本机 SDK 包生成 .sln、.csproj、Node2D 场景与 C# 脚本并编译，再以独占创建方式写入源文件。NuGet.Config 指向本机编辑器旁的 Tools/nupkgs，换机器后需调整。不要把名称设置为 Main，以免与根节点脚本冲突。
- connect 仅用于可信项目，会执行项目构建和工具脚本。首次以本地包源构建后用 --headless --editor 启动。等待布局加载完成，默认 90 秒，可传 --timeout 秒数。每个项目在 LOCALAPPDATA 下有独立的 JiYeon/RevCLI 目录，含进程锁、会话与最近一次启动日志。外部手动打开的编辑器不归此工具管理。
- 重连核对可执行路径、工作目录、进程创建时间与命令行会话。已有进程复用，进程已退出时下次 connect 重建。--no-launch 只查会话，不拉起或构建。recovered 表示新建替代会话，未保存的编辑状态不会恢复。connect 和复用会话都要求原生桥返回本次请求的响应。旧版无桥进程先用原会话 ID 停止，再使用新编译的编辑器启动。
- stop 只终止 ID 匹配的后台进程，不执行交互式保存。编译或导入中避免停止。自动验收可运行 python -B misc/jiyeon/revcli/check_session.py，使用隔离临时项目，验证重连、异常退出和旧会话拒绝，全程无窗口。

## A03 · C++ 主线程状态查询

使用含 A03 的编辑器与上面的环境，在 connect 成功之后、stop 之前调用以下命令。查询不会拉起编辑器或重新编译。

~~~powershell
python $cli --project $project editor.status
~~~

- success 和 bridgeReady 表示原生主线程已处理本次请求。lastLaunchBuild.success 表示本轮启动前 dotnet build 是否成功。即使项目脚本编译失败，connect 也会继续启动原生编辑器。必须检查这两个结果，不能用进程在线推断项目可玩。lastLaunchBuild 是启动阶段的记录，后续更改源码不会自动刷新，最新一次受管构建请查询 editor.compilation。
- 原生端仅在 headless 编辑器且环境与命令行会话匹配时监听 127.0.0.1 动态端口。每连接接受一行 JSON，最多 1024 字节，最多 8 个待处理连接，每帧至多处理 4 个请求，超时 3 秒。无客户端时每 50 毫秒检查一次。允许动作以原生 RevHub 的注册表为准。关闭编辑器释放监听。
- CLI 核对进程、项目目录、协议、会话、请求 ID 与主线程标记。会话 ID 用于本机隔离，不能用作生产授权。A04 起使用协议 2。无响应时查询失败，不启动另一个进程替代仍在运行的实例。
- check_session.py 在隔离目录故意产生编译错误，验证未完成请求不会阻塞状态查询、无效会话和未知操作被拒绝。随后修复并验证重连、过期 ID 与 finally 清理。

## A04 · 会话凭证与写入回执

协议 2 需要同版本 CLI 和编辑器。旧会话请先核对归属，按原 ID 停止后重连。不要转发本机端口。只使用可信工程，构建和工具脚本本来就能以当前用户的身份运行。

- 每次启动随机生成 256 位密钥，传给子进程后由原生桥移除对应环境变量。重连需要的密钥保存在当前用户 LOCALAPPDATA 下的 JiYeon/RevCLI 项目会话文件中。文件是敏感信息，禁止提交或作为日志上传。正常 stop 删除，异常退出后新会话换密钥。此方案不隔离同一用户下的恶意进程。
- 请求带会话、动作、编号、随机数、到期毫秒和写入基线。使用 HMAC-SHA256 验证原始请求体。响应签名绑定该次请求签名。未通过校验的请求直接断开。有效期最长 5 秒，过期在主线程执行前拒绝。客户端等待上限约 5 秒，超时并不撤销已执行的写入。
- rev.session.mark 只给当前会话的内存计数加一。revision 为当前值，appliedRevision 为首次执行该编号时的结果。会话标记和重新编译共用最多 4096 个成功受理的编号，满后拒绝新写，不淘汰旧回执。读请求始终查实时状态。尚未支持项目资产写入或跨进程持久事务。

下面的命令沿用上文连接变量，保持同一会话。先记下请求编号和基线，执行一次，再查结果。

~~~powershell
$status = python $cli --project $project editor.status | ConvertFrom-Json
if (-not $status.success) { throw "编辑器尚未就绪" }
$id = [guid]::NewGuid().ToString("N")
$ticket = @("--session", $status.session, "--request-id", $id)
python $cli --project $project rev.session.mark @ticket --baseline $status.revision
python $cli --project $project rev.request.status @ticket
~~~

遇到 OUTCOME_UNKNOWN 或任何无法确认的响应，先查原编号。found 为真时直接使用原回执。只有仍处于原会话且确需继续时，才用相同编号和原基线重试。成功重试返回 replayed=true。相同编号改变基线返回 REQUEST_CONFLICT，新编号的旧基线返回 STALE_BASELINE。会话已换代时停止重放并重新核对当前状态。

离线检查运行 python -B misc/jiyeon/revcli/revReceiptTests.py。无窗口集成检查沿用 check_session.py，额外覆盖过期、错误密钥、丢失回执、换代和去重。

<a id="revmcp"></a>

## A05 · RevMCP 与 RevCLI 共用原生 RevHub

先用含 A05 的源码重新构建编辑器。以同一个可信的 Windows x64 工程启动 A02 会话。首次使用需要 Python 3.11、psutil 和 B03 的本地托管包，以下命令在仓库根执行。把工程路径换成已有的 project.godot 所在目录。

~~~powershell
python -m venv bin/rev-tools
$py = "$PWD/bin/rev-tools/Scripts/python.exe"
$cli = "misc/jiyeon/revcli/rev.py"
$project = "G:/Games/RoomDemo"
& $py -m pip install -r misc/jiyeon/revcli/requirements.txt
$session = & $py $cli --project $project connect | ConvertFrom-Json
if (-not $session.success) { throw ($session | ConvertTo-Json -Depth 5) }
& $py $cli --project $project rev_discover
& $py $cli --project $project rev_discover --query status --offset 0 --limit 1
& $py $cli --project $project rev_call editor.status
~~~

### 接入标准输入输出客户端

将以下配置合入 MCP 客户端配置，替换绝对路径。Codex 可使用以下 TOML 片段。不要把不同项目共用的机器路径或会话文件提交到仓库。

~~~toml
[mcp_servers.rev-godot]
command = "G:/Project/GodotSource/godot-JiYeon/bin/rev-tools/Scripts/python.exe"
args = ["-B", "G:/Project/GodotSource/godot-JiYeon/misc/jiyeon/revcli/revMcp.py", "--project", "G:/Games/RoomDemo", "serve"]
~~~

启动 MCP 适配器不会拉起引擎、执行项目脚本或接管普通窗口。服务端通过标准输入输出交换 JSON-RPC，日志不写协议流。未连接时工具列表仍有三个稳定入口，实际调用报告 SESSION_OFFLINE。旧编辑器需先按 A02 关闭自有会话并升级后重新连接。服务退出不会擅自关闭其他客户端共用的编辑器。

|工具|参数与结果|
|---|---|
|rev_discover|传空对象或 target、query、offset、limit、full。当前仅 editor，默认 20 项，最大 500 项。actions 给出 id、target、description、readOnly、inputSchema。过滤分页不改变全目录指纹|
|rev_run|传含 plan 的对象。先检查整份计划，再顺序执行主步骤与清理。详见下方 A07。|
|rev_call|传 {"target":"editor","action":"editor.status","arguments":{}}。其余动作按发现结果构造 arguments。失败检查 isError 和 issues。签名请求总长上限 1024 字节，超限在发出前拒绝|

### 哪些工作在引擎里完成？

- editor/RevHub.cpp 在编辑器主线程维护动作表、参数契约、执行逻辑与会话回执。未启用桥的普通编辑器不会实例化它。未将命令服务编入游戏模板。capabilityVersion 是完整原生目录的 SHA-256，session 变化仍需重新发现。
- revHub.py 负责把 CLI 和 MCP 的输入转成同一份签名请求，处理分页和显示。revMcp.py 只提供 MCP 协议适配。离线 doctor、project.create、connect 和 stop 归进程外 RevCLI 管理，不通过 MCP 暴露。
- editor.status 只读。rev.session.mark 只增加会话内计数，需要 arguments.session、arguments.requestId 和非负整数 baseline。rev.request.status 使用同一 session 和 requestId。业务编号是 32 位小写十六进制字符串，与传输层临时编号分离。重复请求、回执丢失和超时仍按 A04 处理。
- 不开放任意脚本执行、文件编辑或运行时 GM。使用当前会话的真实能力表，不把规划中的命令当成已实现操作。

结束后只停止自己创建的会话。

~~~powershell
if ($session.success -and -not $session.reused) {
    & $py $cli --project $project stop --session $session.session
}
~~~

### 独立客户端验证

MCP Python SDK 仅作验收客户端，服务端不依赖它。下列测试使用临时项目、独立进程和无窗口编辑器，检查离线结果、真实工具发现、能力版本、参数拒绝、跨入口重复写入和退出清理。

~~~powershell
& $py -m pip install "mcp==1.30.0"
& $py -B misc/jiyeon/revcli/revMcpTests.py
~~~

<a id="compile"></a>

## A06 · 后台编译与诊断

使用 A06 编辑器重新连接可信项目。先读 rev_discover，确认 7 个动作可用。MCP 与 CLI 都通过 rev_call 访问 editor 目标，无需启动额外窗口。编译会执行项目自身的 MSBuild 逻辑，只在可信工程中使用。

|动作|输入与可核对结果|
|---|---|
|editor.compilation|空参数。state 表示最近一次 RevCLI 启动编译或桥内编译的状态。首次 jobId 为空，后续与受理的业务 requestId 相同|
|editor.console|空参数。editorTail 与 buildTail 分别是本次会话编辑器和编译输出的末尾，各最多读取 1600 字节。日志可能包含本机路径和项目内容，分享前脱敏|
|rev.runtime.identity|空参数。identity 来自 H02 原生核验，检查 verified、pid、runtimeVersion 和两个 DLL 的实际路径、文件版本、摘要|
|editor.recompile|传 session、requestId、baseline。只对当前会话绑定的工程后台执行 dotnet build --no-restore。返回 jobId 后轮询 editor.compilation|

连接之后在 PowerShell 里运行。这里的 $py、$cli 和 $project 沿用 A05。参数采用 PowerShell 7.3 及以上的标准原生命令传参方式。

~~~powershell
& $py $cli --project $project rev_call rev.runtime.identity
& $py $cli --project $project rev_call editor.console
$status = & $py $cli --project $project editor.status | ConvertFrom-Json
if (-not $status.success) { throw "编辑器未就绪" }
$id = [guid]::NewGuid().ToString("N")
$ticket = @{session=$status.session; requestId=$id; baseline=$status.revision} | ConvertTo-Json -Compress
$job = & $py $cli --project $project rev_call editor.recompile --arguments $ticket | ConvertFrom-Json
if (-not $job.success) { throw "未确认受理，请用原编号 $id 查询回执" }
$end = (Get-Date).AddSeconds(130)
do {
    Start-Sleep -Milliseconds 500
    $result = & $py $cli --project $project rev_call editor.compilation | ConvertFrom-Json
    if (-not $result.success -or $result.session -ne $status.session -or $result.jobId -ne $id) {
        throw "会话或任务已变化，停止等待"
    }
} while ($result.state -eq "running" -and (Get-Date) -lt $end)
$result | ConvertTo-Json -Depth 6
if ($result.state -ne "succeeded") { throw "请检查 diagnostics 和 editor.console" }
& $py $cli --project $project rev_discover
~~~

- 受理时占用一个 revision。相同编号与基线重试返回原任务，不再编译。跨动作复用编号会收到 REQUEST_CONFLICT。有任务在跑时另一项编译返回 BUILD_BUSY。超时先用 rev.request.status 查原编号，不要盲目创建新编号。
- 只保存最近一次编译结果。running 期间不返回旧诊断。完成后从最近 64 KiB 构建记录提取最多三条带行列号的 MSBuild 诊断，包含 file、line、column、severity、code 和 message。没有源位置的错误看 summary 和控制台。启动时的 lastLaunchBuild 保留原样。
- 编译等待上限为 120 秒，状态可为 running、succeeded、failed、timeout 或 unavailable。若改过依赖，需要重新连接并恢复依赖。后台编译成功后重新发现动作，目录指纹只在定义变化时变化。执行新行为还需另外验证程序集加载和游戏状态。
- 本轮覆盖 Windows x64。用 check_session.py 验证损坏工程的冷启动查询，用 revMcpTests.py 验证写入编译错误、定位、恢复、同会话重编与重新发现。测试只更改临时工程。

<a id="plan"></a>

## A07 · rev_run 计划

使用 A07 编辑器启动可信工程，检查 rev_discover 中的 planProtocol 为 1。rev_run 属于编排入口，原生目录仍有 7 个编辑器动作。执行器在编辑器进程外等待，C++ RevHub 在主线程核验请求和执行动作。无需打开界面，也不会启动新的游戏进程。

- CLI 在 A05 连接环境中运行 & $py $cli --project $project rev_run ./plan.json。文件是 UTF-8 编码的计划本身。成功返回 0，失败返回 1，标准输出为 JSON。
- MCP 客户端调用 rev_run，传入 {"plan": ...}。可用 notifications/cancelled 发送当前请求 ID。单个服务同一时刻只处理一份计划，运行期间可 ping。取消会停止后续主步骤，已受理的写操作与后台编译不会自动回滚。
- 计划可含 name、intent、steps 与 finally。1–64 个主步骤、0–16 个清理步骤。先发现能力并预检整份计划，包括清理。未知动作、重复步骤 ID、前向引用、错误参数、写入轮询都会被拒绝，预检失败不执行任何步骤。
- 每步指定 target 为 editor、action 为已发现的动作 ID。arguments 遵循当前 inputSchema。可选 id 供后续步骤引用。arguments 单个字段可用 {"$ref":"上一步ID#/revision"} 指向早先响应，保留原始 JSON 类型。只支持当前能力的平面参数。引用缺失或类型不对时该步失败。
- expect 为断言数组。每项用 path 指定 JSON Pointer，搭配 equals 或 exists 二选一。路径从动作响应根开始，例如 /identity/runtime、/diagnostics/0/line。until 为一个同格式条件，可加 timeoutSeconds（0.05–180，默认 30）和 intervalSeconds（0.05–10，默认 0.2）。只轮询目录明确标为只读的动作。动作调用失败立即返回，条件满足后再检查 expect。
- 运行期间锁定会话和能力版本。切换会话或目录失效后，不向新会话补发原计划的操作。单次桥请求仍有 5 秒上限。写入只调用一次，结果未知时沿用原业务编号查询回执，不自动重复提交。
- 主步骤遇错结束。finally 的每一步均单独尝试，有独立时限，前一项清理失败不跳过后一项。不要让所有清理都依赖可能没执行到的步骤。没有隐式 stop 或还原资产操作。主流程成功但清理失败时，整份计划也失败。
- 顶层 error、failedPhase 和 failedStep 指向首次失败。steps、cleanup 分开保留动作响应、轮询次数 polls 和耗时 seconds。响应会包含本地路径和编译日志，共享前请脱敏。

以下只读计划核对当前进程与编译结果，不会主动发起编译。若上一轮已经编译失败，等待成功会超时。此时先检查编译输出再决定是否重编。

~~~json
{
  "name": "编辑器健康检查",
  "steps": [
    {"id":"host","target":"editor","action":"rev.runtime.identity",
     "expect":[{"path":"/identity/verified","equals":true}]},
    {"id":"build","target":"editor","action":"editor.compilation",
     "until":{"path":"/state","equals":"succeeded","timeoutSeconds":10,"intervalSeconds":0.25}}
  ],
  "finally": [
    {"id":"tail","target":"editor","action":"editor.console"}
  ]
}
~~~

回归入口为 revPlanTests.py 与 revMcpTests.py。前者在离线环境检查参数、取消、超时保护和首错。后者使用 A05 的 MCP SDK 测试环境，在临时工程完成跨入口计划、超时、断言失败和后续清理写入的验证。
