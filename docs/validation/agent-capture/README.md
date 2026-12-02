# UE 5.9 视口、视频与同轮玩法日志

Windows 上的独立 stdio 客户端通过项目绑定的 UEEditorMCP，在 UE 5.9.0 CL 60738873 的 `RelayStart` 地图实际进入 PIE。客户端向玩家控制器发送 R、E、D 的按下和释放，连续从 Epic `CaptureGameViewport` 取得 41 张 PNG。以原图采集时间编码的 H.264 为 960 × 458、6.891 秒。请求上限为 12 fps，现场测得 5.806 fps。独立解码核对全部 41 帧、原图摘要和逐帧显示时间，误差小于 1 毫秒。[视频](video.mp4) · [结果与摘要](summary.json) · [原始帧时间与摘要](frames.json)

| 相对首帧的时间 | 引擎日志 | 画面复核 |
| --- | --- | --- |
| 约 0.76 秒 | `phase=warning` | 开始时角色在左岸，桥面抬起。[首帧](first.png) |
| 约 1.66 秒 | `phase=lowering` | 录像可见桥面向下转动。 |
| 约 2.27 秒 | `phase=open` | 桥面连接两岸，角色进入桥面，HUD 显示可通过。[中帧](middle.png) · [原生 PIE 截图](pie-viewport.png) |
| 约 4.31 秒 | `player=crossed x=658.8 z=62.1` | 结束时角色已在右岸，桥面再次抬起。[末帧](last.png) |

运行 ID 为 `5513a68b91c4494ba691e3a4efde6c38`。客户端按类别分段读取引擎日志并检查四条消息的顺序。时间换算采用第一张图的引擎动作起点，采集请求与回执保留在帧索引。相同客户端还以独立运行 ID 取得一张 887 × 585 的关卡编辑器视口图。[玩法日志](timeline.json) · [关卡视口](editor-viewport.png) · [关卡视口日志](editor-timeline.json)

### 录像实现选择

同机调用 Epic 原生 MP4 录制动作时，87 帧可以完整解码，工具报告丢帧数为零。角色与桥面边缘在实图上仍有彩块。同一时刻通过原生 GameViewport 取得的 PNG 能清楚显示角色、木桥和两岸。供 Agent 审阅的录像因此采用连续的引擎 PNG，并保留每帧的采集时间。操作系统屏幕和桌面窗口均不参与取图。此样例覆盖本机 PIE；独立 Windows 游戏的启动、画面和过桥另有单独记录。[仓库中的独立游戏实测](https://github.com/yangskin/PlayableRelay/blob/ad7d2a6/docs/validation/drawbridge/standalone-v2/README.md)
