# RevCLI 动作迁移清单

[返回 AI 方案](AI全流程开发与脚本语言决策.md)

取自 Revolution c76f146 的 commands.json。原目录 230 项，去掉 Gal 19 项、热更新 6 项、Unity AB 28 项及可切换资源后端 6 项，余 171 项待审。资源来源分析、导出校验与体积报告改走 Godot 原生预设。原环境和只读标记仅供参考，不能据此授权。

**计数规则**。只追踪源意图。多个动作可以合并为一个原生操作。仅通过实际注册表发布命令，不注册 Unity 兼容别名。TA、演出和导出工具新增接口单独验收。见[26 个运行时模块与 7 组编辑器工具](框架本体原生化清单.md)。

|原动作|原环境|原只读|迁移建议|
|---|---|---|---|
|animator.create|edit|False|重设原生资源与渲染语义|
|animator.inspect|either|True|重设原生资源与渲染语义|
|animator.parameter|edit|False|重设原生资源与渲染语义|
|animator.state|edit|False|重设原生资源与渲染语义|
|animator.transition|edit|False|重设原生资源与渲染语义|
|asset.copy|edit|未知|沿用意图，替换 Godot 后端|
|asset.create|edit|未知|沿用意图，替换 Godot 后端|
|asset.delete|edit|未知|沿用意图，替换 Godot 后端|
|asset.find|either|True|沿用意图，替换 Godot 后端|
|asset.import|edit|未知|沿用意图，替换 Godot 后端|
|asset.import-file|edit|False|沿用意图，替换 Godot 后端|
|asset.import-plan|edit|True|沿用意图，替换 Godot 后端|
|asset.importer|either|True|沿用意图，替换 Godot 后端|
|asset.importer-set|edit|未知|沿用意图，替换 Godot 后端|
|asset.inspect|either|True|沿用意图，替换 Godot 后端|
|asset.mkdir|edit|未知|沿用意图，替换 Godot 后端|
|asset.move|edit|未知|沿用意图，替换 Godot 后端|
|asset.read-text|either|True|沿用意图，替换 Godot 后端|
|asset.set|edit|未知|沿用意图，替换 Godot 后端|
|asset.write-text|edit|False|沿用意图，替换 Godot 后端|
|atlas.create|edit|False|重设原生资源与渲染语义|
|atlas.inspect|either|True|重设原生资源与渲染语义|
|atlas.set-packables|edit|False|重设原生资源与渲染语义|
|bake.status|either|True|重设原生资源与渲染语义|
|batch.call|either|False|沿用意图，替换 Godot 后端|
|build.configure|edit|未知|映射平台、导出或包管理|
|build.player|edit|未知|映射平台、导出或包管理|
|build.scene-add|edit|False|映射平台、导出或包管理|
|build.scene-remove|edit|False|映射平台、导出或包管理|
|build.settings|edit|True|映射平台、导出或包管理|
|build.target|live|未知|映射平台、导出或包管理|
|build.targets|either|True|映射平台、导出或包管理|
|clip.create|edit|False|重设原生资源与渲染语义|
|clip.curve|edit|False|重设原生资源与渲染语义|
|clip.inspect|either|True|重设原生资源与渲染语义|
|component.add|edit|未知|添加真实节点或编辑原生属性，沿用编辑事务|
|component.get|either|True|重设节点、属性与场景语义|
|component.list|either|True|重设节点、属性与场景语义|
|component.remove|edit|未知|重设节点、属性与场景语义|
|component.set|edit|未知|重设节点、属性与场景语义|
|component.types|either|True|重设节点、属性与场景语义|
|demo.ui-prefabs|edit|未知|沿用意图，替换 Godot 后端|
|editor.activity|either|True|接原生编辑器桥|
|editor.activity-window|live|False|合并到调试面板，按需读取记录|
|editor.capabilities|either|True|接原生编辑器桥|
|editor.compilation|either|True|接原生编辑器桥|
|editor.console|either|True|接原生编辑器桥|
|editor.console-clear|either|未知|接原生编辑器桥|
|editor.coverage|either|True|接原生编辑器桥|
|editor.launch|client|未知|接原生编辑器桥|
|editor.menu|live|未知|接原生编辑器桥|
|editor.menus|either|True|接原生编辑器桥|
|editor.pause|live|未知|接原生编辑器桥|
|editor.play|live|未知|接原生编辑器桥|
|editor.recompile|edit|False|接原生编辑器桥|
|editor.redo|live|未知|接原生编辑器桥|
|editor.refresh|edit|未知|接原生编辑器桥|
|editor.reload-domain|edit|False|无独立域重载命令，合并到编辑器编译与恢复|
|editor.resume|live|未知|接原生编辑器桥|
|editor.select|live|未知|接原生编辑器桥|
|editor.selection|live|未知|接原生编辑器桥|
|editor.status|either|True|接原生编辑器桥|
|editor.step|live|未知|接原生编辑器桥|
|editor.stop|live|未知|接原生编辑器桥|
|editor.undo|live|未知|接原生编辑器桥|
|editor.wait|client|未知|接原生编辑器桥|
|excel.check|either|True|扩展包按需发现|
|excel.clean|edit|未知|扩展包按需发现|
|excel.configure|edit|未知|扩展包按需发现|
|excel.export|edit|未知|扩展包按需发现|
|excel.mark|edit|未知|扩展包按需发现|
|excel.orphans|edit|True|扩展包按需发现|
|excel.plan|edit|True|扩展包按需发现|
|excel.preview|either|True|扩展包按需发现|
|excel.read|edit|True|扩展包按需发现|
|excel.settings|edit|True|扩展包按需发现|
|gameobject.configure|edit|False|合并到原生节点操作，不引入 GameObject|
|gameobject.create|edit|未知|合并到原生节点操作，不引入 GameObject|
|gameobject.delete|edit|未知|合并到原生节点操作，不引入 GameObject|
|gameobject.duplicate|edit|未知|合并到原生节点操作，不引入 GameObject|
|gameobject.find|either|True|合并到原生节点操作，不引入 GameObject|
|gameobject.inspect|either|True|合并到原生节点操作，不引入 GameObject|
|gameobject.parent|edit|未知|合并到原生节点操作，不引入 GameObject|
|gameobject.primitive|edit|False|合并到原生节点操作，不引入 GameObject|
|gameobject.set|edit|未知|合并到原生节点操作，不引入 GameObject|
|gm.exec|live|未知|核对运行态与 Control 接口|
|gm.list|either|未知|核对运行态与 Control 接口|
|lighting.bake|live|False|重设原生资源与渲染语义|
|lighting.clear|edit|False|重设原生资源与渲染语义|
|material.clone|edit|False|重设原生资源与渲染语义|
|material.create|edit|False|重设原生资源与渲染语义|
|material.inspect|either|True|重设原生资源与渲染语义|
|material.set|edit|False|重设原生资源与渲染语义|
|navmesh.bake|edit|False|重设原生资源与渲染语义|
|navmesh.clear|edit|False|重设原生资源与渲染语义|
|package.add|edit|False|映射平台、导出或包管理|
|package.list|edit|True|映射平台、导出或包管理|
|package.remove|edit|False|映射平台、导出或包管理|
|platform.linkxml|edit|未知|取消 Unity 文件生成，改查导出类型与动态依赖|
|platform.resources|edit|True|完整本地内容的来源与体积审计|
|platform.size|edit|True|映射平台、导出或包管理|
|platform.size-baseline|edit|未知|映射平台、导出或包管理|
|platform.size-clear|edit|未知|映射平台、导出或包管理|
|prefab.apply|edit|False|重设节点、属性与场景语义|
|prefab.compose|edit|未知|重设节点、属性与场景语义|
|prefab.create|edit|未知|重设节点、属性与场景语义|
|prefab.inspect|edit|未知|重设节点、属性与场景语义|
|prefab.instantiate|edit|未知|重设节点、属性与场景语义|
|prefab.modify|edit|未知|重设节点、属性与场景语义|
|prefab.revert|edit|False|重设节点、属性与场景语义|
|prefab.unpack|edit|False|重设节点、属性与场景语义|
|prefab.variant|edit|False|重设节点、属性与场景语义|
|rect.get|either|True|重设节点、属性与场景语义|
|rect.set|edit|False|重设节点、属性与场景语义|
|render.inspect|either|True|重设原生资源与渲染语义|
|runtime.call|play|False|核对运行态与 Control 接口|
|runtime.capabilities|play|True|核对运行态与 Control 接口|
|runtime.screenshot|play|True|核对运行态与 Control 接口|
|runtime.start|play|False|核对运行态与 Control 接口|
|runtime.state|play|True|核对运行态与 Control 接口|
|runtime.stop|play|False|核对运行态与 Control 接口|
|scenario.run|live|未知|沿用意图，替换 Godot 后端|
|scenario.validate|client|未知|沿用意图，替换 Godot 后端|
|scene.active|edit|未知|沿用意图，替换 Godot 后端|
|scene.capture|either|True|沿用意图，替换 Godot 后端|
|scene.close|edit|未知|沿用意图，替换 Godot 后端|
|scene.compose|edit|False|沿用意图，替换 Godot 后端|
|scene.hierarchy|either|True|沿用意图，替换 Godot 后端|
|scene.list|either|True|沿用意图，替换 Godot 后端|
|scene.new|edit|未知|沿用意图，替换 Godot 后端|
|scene.open|edit|未知|沿用意图，替换 Godot 后端|
|scene.save|edit|未知|沿用意图，替换 Godot 后端|
|scene.save-all|edit|False|沿用意图，替换 Godot 后端|
|sceneview.frame|live|False|沿用意图，替换 Godot 后端|
|script.attach|edit|False|沿用意图，替换 Godot 后端|
|script.create|edit|False|沿用意图，替换 Godot 后端|
|settings.get|edit|True|沿用意图，替换 Godot 后端|
|settings.layer-add|edit|False|沿用意图，替换 Godot 后端|
|settings.set|edit|未知|沿用意图，替换 Godot 后端|
|settings.tag-add|edit|False|合并到 Node 原生分组操作|
|shader.list|either|True|重设原生资源与渲染语义|
|storage.configure|either|False|沿用意图，替换 Godot 后端|
|storage.prune|either|False|沿用意图，替换 Godot 后端|
|storage.status|either|True|沿用意图，替换 Godot 后端|
|ta.bake|edit|False|重设原生资源与渲染语义|
|ta.frame-analyze|live|False|重设原生资源与渲染语义|
|ta.frame-events|live|False|重设原生资源与渲染语义|
|ta.inspect|either|True|重设原生资源与渲染语义|
|ta.profile|edit|False|重设原生资源与渲染语义|
|ta.render|edit|True|重设原生资源与渲染语义|
|ta.shader-source|either|True|重设原生资源与渲染语义|
|test.list|live|未知|沿用意图，替换 Godot 后端|
|test.result|either|True|沿用意图，替换 Godot 后端|
|test.run|live|未知|沿用意图，替换 Godot 后端|
|transform.get|either|True|重设节点、属性与场景语义|
|transform.set|edit|False|重设节点、属性与场景语义|
|ui.back|play|未知|核对运行态与 Control 接口|
|ui.binding-check|edit|True|重做 Control 制作工具|
|ui.click|play|未知|核对运行态与 Control 接口|
|ui.close|play|未知|核对运行态与 Control 接口|
|ui.create|edit|False|重做 Control 制作工具|
|ui.drag|play|False|核对运行态与 Control 接口|
|ui.dump|play|True|核对运行态与 Control 接口|
|ui.generate|edit|未知|重做 Control 制作工具|
|ui.input|play|未知|核对运行态与 Control 接口|
|ui.layout|either|True|核对运行态与 Control 接口|
|ui.preview|edit|未知|重做 Control 制作工具|
|ui.raycast|play|True|核对运行态与 Control 接口|
|ui.scan|edit|未知|重做 Control 制作工具|
|ui.scroll|play|False|核对运行态与 Control 接口|
|ui.snapshot|either|True|核对运行态与 Control 接口|
