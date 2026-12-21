# 虚幻游戏开发专家

没有开发经验，也能用虚幻引擎创作，并授权专家安装所需技能。

在 WorkBuddy 召唤专家后，可以直接说「帮我搭好虚幻引擎开发环境」，也可以说「我有一个想法，帮我整理成一页策划案」。已有项目请打开包含 `.uproject` 的目录。

在这个目录发起开发任务时，专家会通过工程自带的 Memory MCP 读取任务上下文，改动验证后写入并读回项目记忆。换会话时，在同一个工程目录里说「帮我接着上次的进度做」，专家会主动查询先前的项目决定。

日常修改按需编译、测试或在编辑器内试玩。保存、同步和普通验收默认不打包。需要独立试玩版时，可以直接说「打一个 Windows 试玩包」。

新工程默认打开空关卡，不带示例物件、脚本或界面。需要场景时，可以指定 UE「新建关卡」中的预设或描述要创建的内容。

首次配置面向 Windows 和 UE 5.9 正式版。标准包已内置 1.0.34 技能，轻量包可配合单独的技能 ZIP 使用。初始化版本为 0.2.0.dev42。专家先检查现有技能。如果缺少初始化技能，可授权安装 [「虚幻游戏开发」技能 1.0.34](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.34/playablerelay-workbuddy-1.0.34.zip)，如使用同版本的本地交付 ZIP，请核对 SHA-256 后扫描安装，并检查实际启用的版本。只授权安装技能时，检查完成后即停止。

工程通过独立验证后，专家会提供工程路径。首次实现玩法前，请确认策划案版本，再单独说明可以开始开发。

[项目主页](https://github.com/yangskin/PlayableRelay) · [安装指南](https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md) · [问题反馈](https://github.com/yangskin/PlayableRelay/issues)
