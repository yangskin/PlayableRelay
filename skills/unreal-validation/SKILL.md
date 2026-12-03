---
name: unreal-validation
description: 为 Unreal 改动执行 Automation、PIE、性能分析、截图核验及证据交接时使用。
---

# unreal-validation

按需求选择验证：构建、Automation、实际 PIE、视觉和性能各自独立，报告未执行项。记录工程版本、环境、地图、命令、结果及可访问证据；区分失败与基础设施不足。截图来自实际目标画面，检查黑帧、遮挡和状态，复现视角并比较基线及细节。性能记录场景、设备、采样条件和基线，区分 Game、Render 和真实 GPU 数据；缺数据不推断。交接保留有界证据、来源版本、决定、失败尝试与下一步，不含凭据或私有机器配置。

## 可执行路线

对种子工程，从发布包运行 `relay.cmd test -Project "<工程.uproject>"`；检查退出码及生成报告与实际 PIE 截图，记录运行时间、地图与工程版本。其他工程先查看自身 Automation 入口与 suite，运行目标测试并记录终态、断言和日志。没有适配的 suite 时不能把种子测试当作该工程验收。

截图任务先确认当前地图、相机和状态，采集原始图，检查黑帧、裁切和目标内容；可复现时在相同视角比较前后图。性能任务使用工程支持的 Unreal Insights 或其他实际采样入口，记录硬件、分辨率、场景、采样时长、帧耗时分布和可用线程数据；缺 GPU 事件时不写 GPU 结论。

通过工程 UEEditor MCP stdio 通道搜索测试、状态、截图和日志动作，读取完整 schema；缺失时报告不可用，不直接启动编辑器脚本绕过。异步任务按返回 ID 查询终态，保存证据路径与过滤条件。工程内的 Lisp SOP 通过 `sop-run` 执行、`sop-status` 读回本地记忆中的验证结果与失败。早期工程通过 `relay.cmd handoff -Project "<工程>"` 读取 Markdown 交接。缺少可用运行环境时标记未验证。

## PlayableRelay 视觉证据

用 `project.capture_editor_viewport` 截取关卡视口，用 `project.capture_gameplay` 采集 PIE 的原图、视频和同次日志。通过项目绑定的 UEEditorMCP 查询现场 schema。录像仅接受 UE 内部渲染视口输出，缺少该来源时标记不可用。检查报告、日志、实际视频解码和 PNG 内容；独立试玩自动化记录不代表人工体验。
