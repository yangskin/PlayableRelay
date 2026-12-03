# 吊桥玩法与交接

离线打开 `../Prototype/index.html`，无需服务器或网络。A/D、左右方向键移动，E 在机关附近触发，R 重试；界面按钮也可使用。桥未放平时进入河面，或抬桥时仍在桥上会失败；到达对岸通关。预警后下放 0.6 秒，通行结束后抬起 0.6 秒。A 的预警为 0.35 秒、通行 1.6 秒；B 分别为 0.9 秒和 3 秒。

默认建议 B。隔离浏览器自动化在每个方案一放平就从起点向右走：A 因窗口结束失败，B 成功；先靠近桥沿再触发时 A 也能通关，成功记录可重放。该结论不是人工体验或平衡性定论；玩家可换方案并导出自己的选择。

桥面 V1/V2 源资产在 `../Art/Exports/deck-v1.glb`、`deck-v2.glb`。原型离线使用从 GLB 提取的嵌入网格 `../Prototype/model-data.js`，不是实时加载 GLB。模型 glTF 坐标 X 方向长 6 米、Z 方向宽 2 米、Y 向上，铰链为原点；侧视投影绕原点模拟单铰链。修改源模型后可在工程根运行 `node Prototype/generate-model.cjs` 重新提取网格并重新验证。

导出 `playablerelay.drawbridge.choice.v1` JSON：`selected`、`model`、`parameters`、`result` 和按模拟时间排序的 `events`。input 带 action 与 down，含按下和释放；select、model、phase、result 与 restart 便于复核。导入按钮重放记录，保留原始 JSON 给下个客户端；不同机器帧调度可能导致边界时刻有误差，不能将该原型记录视为确定性 UE 物理回放。当前会话不会自动持久化，关闭前导出。

原型以 UE 设计的 6 米桥长、起点距铰链 1.5 米、目标位于铰链前方 6.5 米、最大步速 4.6 米/秒为依据。Web 采用即时匀速和简化碰撞，UE 角色实际有加速度、胶囊体和物理碰撞；不能把两者通关时间当作完全相同。


已选方案 B 的代表性浏览器记录是 [selected-run.json](../Prototype/selected-run.json)；在原型中点击重放并选择该文件。它是自动化记录，供其他客户端复查，不代表人工试玩结论。
