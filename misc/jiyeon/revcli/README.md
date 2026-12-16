# JiYeon RevCLI · A01–A02

从引擎仓库根目录执行，替换项目路径。Python 3.11 即可。

~~~powershell
python misc/jiyeon/revcli/rev.py --project G:/Games/Room doctor
python misc/jiyeon/revcli/rev.py --engine godot --project G:/Games/Mixed/project.godot doctor
python -B misc/jiyeon/revcli/test_doctor.py
~~~

不传项目时从当前目录向上查找，遇 Git 根或 Unity 工程边界停止。不会递归猜测子项目。同目录同时存在两个引擎时使用 --engine godot。需要指定其他编辑器时在 doctor 前传 --editor 及 EXE 路径。

仅检查 Windows x64 构建目录、Godot 4 的 project.godot、B03 生成的托管文件、本机已安装与当前目录选用的 .NET 10 SDK、标准单目标 net10.0 项目及本地 SDK 包。仅运行 dotnet --list-sdks 和 --version，不启动编辑器、构建项目或连接网络。返回 UTF-8 JSON，成功退出 0，诊断失败退出 1，参数错误退出 2。缺少 .sln 产生导出警告。自定义 MSBuild 属性或条件目标需单独核对，离线检查不证明工程可以编译或运行。

此入口随 Godot fork 交付，独立于 Unity 仓库中的 rev.py。

## A02 · 创建与管理无窗口编辑器

在 Windows x64 仓库根目录运行，先准备 B02、B03 和 .NET 10。会话管理使用 psutil 检查进程身份。首次安装依赖需要包源，离线可从本地 wheel 安装。以下 PowerShell 示例将依赖安装到忽略目录。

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
- 重连核对可执行路径、工作目录、进程创建时间与命令行会话。已有进程复用，进程已退出时下次 connect 重建。--no-launch 只查会话，不拉起或构建。recovered 表示新建替代会话，未保存的编辑状态不会恢复。bridgeReady=false 表示 A03 尚未交付。状态检查不保证进程主线程响应。
- stop 只终止 ID 匹配的后台进程，不执行交互式保存。编译或导入中避免停止。自动验收可运行 python -B misc/jiyeon/revcli/check_session.py，使用隔离临时项目，验证重连、异常退出和旧会话拒绝，全程无窗口。
