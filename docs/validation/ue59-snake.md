# UE 5.9 三轴贪吃蛇双机验收

2026-12-02，两台独立 Windows 机器从同一份 `playablerelay-init-0.2.0.dev5.zip` 建立新工程与本地目录形式的 SDD。独立 Skill 的 SHA-256 为 `6031081bc6524e62bd7eac8ec5e36513bbde5b85550cb8d6fbdfe072e3c24c40`。远端由 GPT-6.1 Terra 操作。两台机器的实际引擎均为 UE 5.9.0，CL 60738873。

| 验收项 | 开发机 | 远端 Windows 验收机 |
| --- | --- | --- |
| 初始化和独立复验 | 两次均为 `ready` | 两次均为 `ready` |
| 工程 | 8 项 Unreal Skills、AGENTS.md、玩法规格和任务清单 | 同一配方及工程配置 |
| 项目记忆 | 实际写入，独立进程读回 | 实际写入，独立进程读回 |
| 编辑器 MCP | 从目标关卡查询到 11 个对象 | 从目标关卡查询到 11 个对象 |
| Gitea 独立克隆 | 已恢复，Git 提交 `d8115073cfcf` | 已恢复，Git 提交 `93b0419b0730` |
| LFS 地图 | 18,461 字节，与 HEAD 指针一致 | 18,461 字节，与 HEAD 指针一致 |
| `PlayableRelay.Snake3D.Play` | 1 成功、0 失败，9 条玩法记录 | 1 成功、0 失败，9 条玩法记录 |
| 实际 PIE 截图 | 原图 SHA-256 `ebf8e06e18d5159f96565ace9f67df55a81b21d76ab04e879fffd7d40033e561` | 原图 SHA-256 `0aa8e79ed890df555fde986397bb141a4985fbee1cb54ba2d15171028328aeb4` |

测试用键盘事件启动游戏，连续吃五份食物并验证长度和得分，覆盖平面移动、Q 上升、E 下降、反向输入拦截、自撞、撞墙、R 重开。两张独立视口截图都显示三维场地、蛇身、食物以及首次进食后的 1 分和长度 4。两侧恢复所得地图的 SHA-256 均为 `1337db14ec98f2500373f81fc45505167ec611116993e009124caa0258d7c924`。

远端保留了旧候选的 UBT 故障日志。新诊断脚本实际返回 `netfxsdk-missing`。微软安装器已在旧候选重试时补装 SDK，最终候选在该机实测了组件复用。仅缺 NETFXSDK 时的静默参数、重启与重试分支由安装器回归覆盖。此轮双机 SDD 均使用独立本地目录。

复做时把[运维 Skill](../../skills/playablerelay-remote-deploy/SKILL.md)交给目标设备上的 Agent，按[部署 SOP](../../skills/playablerelay-remote-deploy/references/deployment-sop.md)运行。各机的完整本地路径、原始日志与凭据留在测试设备。可转移的报告、截图、摘要和恢复结果保存在本次的 `dist/evidence/0.2.0.dev5/` 证据目录。[远端实测问题台账](../../skills/playablerelay-remote-deploy/references/remote-incidents.md)
