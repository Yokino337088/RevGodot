# JiYeon RevCLI · A01

从引擎仓库根目录执行，替换项目路径。Python 3.11 即可。

~~~powershell
python misc/jiyeon/revcli/rev.py --project G:/Games/Room doctor
python misc/jiyeon/revcli/rev.py --engine godot --project G:/Games/Mixed/project.godot doctor
python -B misc/jiyeon/revcli/test_doctor.py
~~~

不传项目时从当前目录向上查找，遇 Git 根或 Unity 工程边界停止。不会递归猜测子项目。同目录同时存在两个引擎时使用 --engine godot。需要指定其他编辑器时在 doctor 前传 --editor 及 EXE 路径。

仅检查 Windows x64 构建目录、Godot 4 的 project.godot、B03 生成的托管文件、本机已安装与当前目录选用的 .NET 10 SDK、标准单目标 net10.0 项目及本地 SDK 包。仅运行 dotnet --list-sdks 和 --version，不启动编辑器、构建项目或连接网络。返回 UTF-8 JSON，成功退出 0，诊断失败退出 1，参数错误退出 2。缺少 .sln 产生导出警告。自定义 MSBuild 属性或条件目标需单独核对，离线检查不证明工程可以编译或运行。

此入口随 Godot fork 交付，独立于 Unity 仓库中的 rev.py。启动与重连属于 A02。
