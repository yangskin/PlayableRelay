---
name: playablerelay-deploy
description: 在 Windows 上用 PlayableRelay 新建或接入 Unreal 工程，识别版本控制归属，保存、恢复版本及更新工程工具。适用于“接入这个工程”“存一下”“只恢复某项改动”等请求。
---

从对应版本发布包根运行 `relay.cmd`。操作工程文件时，传入创作者选定的路径。若本 Skill 位于工程的 `.playablerelay` 内，命令入口在原解压包。可用 `relay.cmd help` 查看动作。

用户用中文点名关卡对象时，先读工程自己的规则和命名表，在已构建编辑器目标的工程执行 `relay.cmd find-object -Project "<工程>" -Name "<称呼>"`。可用 `-Map` 指向已保存的关卡。从结果读出实际实例、位置、网格和材质，重名时列出候选供辨认。新种子的 `Design/Names.md` 给出 World Outliner 搜索方法。

首次装机使用独立的 `playablerelay-init` Skill。已有发布包时，Agent 可直接执行 `agent-setup -PlanOnly` 和 `agent-setup`。从这两个入口都能在没有系统 Python 或 uv 的机器上起步。核对本机 Gitea 状态和 Win64 编译、链接、运行结果；遇到 `RESTART_REQUIRED` 在主机重启后续跑同一命令。UE 本体由用户维护。

1. **建工程。** 引擎尚在安装或用户只验基础工具时，先用 `relay.cmd verify` 校验包，执行 `relay.cmd create -PrepareOnly -Destination "<新目录>"` 生成工程并保存起点。需要马上编译试玩时，用 `relay.cmd check` 检测引擎，再执行 `relay.cmd create -Destination "<新目录>"`。读出 `CREATED project=` 后以该描述文件为后续 `-Project`。若创建后因缺 Git/LFS 暂停，补齐后对同一工程执行 `attach` 继续。
2. **接手已有工程。** `relay.cmd inspect -Project "<工程>"` 列出管理范围、已有规则、插件、资产数量及补入计划。核对所选工程后执行 `attach`，已有根规则和默认关卡均沿用。遇到已修改的能力文件，按计划保留定制或只选其他能力。
3. **编译与试玩。** 对选中工程依次运行 `doctor`、`build`、`play`。有缺项时使用 `install-toolchain` 并留给用户处理微软许可、系统授权或重启。选非默认关卡时传 `-Map /Game/路径/地图`。种子的无人值守验收用 `test`，保存报告及 PIE 截图。启动请求、成功编译和通过试玩分别报告。
4. **存档与找回。** 读 `history` 找出用户所指的版本。保存前核对编辑器里手调的包已落盘；编辑器仍运行时可在 Save All 后传 `-EditorSaved`。用 `save -Files "<相对路径>" -Message "<用户能认出的改动>"` 保存相关工作。多项选择用 `-PathsFile "<UTF-8 JSON 数组文件>"`。只有实际验证过这版才传 `-Playtested`。用 `restore -Revision "<提交>" -Files "<相对路径>"` 恢复目标文件。若目标属性与要保留的值同在一个资产内，在副本打开旧版提取该属性，再应用到当前资产。整版恢复先确认范围再用 `-WholeProject`。每条版本命令均带 `-Project`。
5. **更新。** 在新版包目录运行 `plan-update -Project "<工程>"`，查看将写入的文件。用 `update` 全部更新，或用 `-Capability deploy-skill`、`-Capability offline-tools` 选择能力。中断后重跑原命令；需要回到上个可用工具集时执行 `rollback`。离线解释器和包校验步骤见发布包的 `docs/offline.md`。
