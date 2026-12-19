# 起始关卡的玩法

进入 `RelayStart` 后，用鼠标左键点击画面中的方块。命中后方块消失，屏幕显示胜利。按 R 可恢复方块并再玩一次。

在内容浏览器中打开 `UI/WBP_RelayStatus`，在 Designer 里选中 `StatusLabel` 就能改字体、对齐和边距。View Bindings 中的单向绑定负责刷新文字。游戏逻辑在 `RelaySample.cpp`，两条提示文案在 `RelayStatusViewModel.h`。调整外观时保留绑定和控件名。

这是供新人体验和修改的最小案例。`RelayCube` 仍是关卡中的原始实例，保留其位置、网格和材质；代码只在试玩期间隐藏它。创作者选定新玩法时，在这里记录动作、反馈和取代的规则。
