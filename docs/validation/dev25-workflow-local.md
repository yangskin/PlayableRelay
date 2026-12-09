# dev25 本机发布候选验收

2026-12-09，在 Windows PowerShell 5.1 与 UE 5.9.0 CL 60738873 上测试。先向 GitHub 核对 main 当时指向 19814bf97c59c1cda0416b1236be07dfd686e658，再将 dev14 工作区的维护修复整合到这份 dev24 基线。保留了 dev24 的项目记忆、工作区接续和 clangd 能力。

| 交付物 | SHA-256 |
| --- | --- |
| PlayableRelay-0.2.0.dev25.zip | 54a68cb19d2c3ff2a0273ca664e0c71a46b6bd4e90a8ba4be6e9fc2a39bf3ef1 |
| playablerelay-init-0.2.0.dev25.zip | 74a93572d46727eb6b69bdddb7e15e8a17368c63acf69e4e0c8830a8c864b12a |
| playablerelay-workbuddy-1.0.18.zip | 0366a8a956b17ab1f273bc495894c8a939cd0a6d145bc3c1f98efb398e5d10f2 |
| playablerelay-workbuddy-expert-1.0.10.zip | 17d072b12d92547eb249fa213a33598376ee5d3eb0ed8ecd02ecbbd6265d4ee9 |
| playablerelay-workbuddy-expert-1.0.10-lite.zip | cf9ee6d1bbdccdf6e50289dae839e5562d0c1462f246184a8c436c4b719edef8 |

整合候选包（SHA-256 为 fe58e3864783407b3d4295ccc8406f5664079d32a758bb4898c44c0c56fe4136）的 acceptance.ps1 八项全部通过。覆盖首次存档、Editor 编译、C++ 编译数据库、工具和编辑器中的离线 Python、真实 PIE、材质历史与单独恢复、重复接入保留未提交的创作者修改，以及 LFS 独立克隆后的重新编译和 PIE。最后一次独立克隆 PIE 的运行 ID 是 fd791d31f6124fe99227629e792c4a2b。

双编辑器追加检查发现现场快照错误地把 UE 进程参数传给了 MCP 客户端。最终运行包仅改变资产调用参数分支及发布清单。通过受管更新部署到两个验收工程，再同时打开，使用各自的 MCP 核对身份并取得快照。两个环回端口分别为 59993 与 58141，PID 分别为 88968 与 72092。 关闭两个临时编辑器后，最终包在恢复克隆中通过无头快照（运行 ID 61102af212284d97bddcd1f80b4d362a）和独立 PIE（运行 ID 09c1ab9ed0f84ea59ffa37b09b3299f6）。

通过了环境、Git 历史、包更新、Bootstrap、冷启动 Skill 规划、工程级 Skill 文件安装和卸载回归。项目 Memory 与 Lisp SOP 使用 dev24 固定的 Memory 上游版本运行，独立进程读写、中文理由回读和任务重试通过。P111 能力检查通过了记忆握手、clangd 工程与引擎定义跳转、编辑器身份和实际画面采集。首次 P111 运行选中了刻意留有自定义规则的验收夹具。复测时，在同一临时项目还原中性规则字节，运行结束后按哈希核对恢复了测试用自定义规则。

WorkBuddy Skill 1.0.18 内嵌 dev25 初始化 ZIP，标准专家包内的技能与单独交付的 Skill 字节一致。验证了受限 PATH 规划、两层摘要、破损包拒绝，以及轻量包的按需安装配置。从 Git 暂存区重新检出和构建，运行包、初始化包、客户端包和专家包的摘要均一致。公开安装入口仍指向已经发布并通过回归的 1.0.17。开放平台发布和远端 WorkBuddy 图形客户端验收属于后续步骤。
