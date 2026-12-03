# 保存和恢复工程

在部署包目录运行命令。把 `-Project` 指向选中的 `.uproject`。相对文件名从该工程所在目录计算。已有上层 Git 仓库时，提交写入当前分支，工程外已暂存的文件继续留在暂存区。新建的个人仓库使用 `main` 和 Git LFS。

```powershell
.\relay.cmd history -Project 'D:\Games\Puzzle\Puzzle.uproject'
.\relay.cmd save -Project 'D:\Games\Puzzle\Puzzle.uproject' -Files 'Content/Materials/M_Cube.uasset' -Message '方块改成蓝色'
.\relay.cmd restore -Project 'D:\Games\Puzzle\Puzzle.uproject' -Revision abc1234 -Files 'Content/Materials/M_Cube.uasset'
```

用户说“存一下”时，先确定这次工作的文件，询问或检查仍在编辑器里的未落盘修改。若相关编辑器仍在运行，先执行 Save All，确认成功后加 `-EditorSaved`。保存会记录 `[saved]`。玩家明确表示已亲自试玩此版本时，可加 `-PlayerTested`（兼容旧名 `-Playtested`），保存说明会记录 `[playtested]`。自动化 PIE、截图和日志保存在开发验证记录，对应版本使用普通存档。选中同一文件同时含有不同的已暂存和未暂存版本时，先与用户核对。

用户说“只恢复昨天的颜色，保留今天摆的位置”时，用历史中的日期、说明和版本号定位改动，再检查材质和关卡是否分属不同文件。若颜色位于独立材质资产，只选材质文件，关卡中的实例位置会保留。若两项调整都在同一个二进制包中，文件恢复会同时替换二者。可在独立副本中读出旧参数，再在当前工程的编辑器中修改该参数并存档。

整版恢复前先确认工程范围，使用 `restore -Project ... -Revision ... -WholeProject`。脚本先把范围内可跟踪的本地修改保存为提交，随后以新提交记录恢复结果。历史中的中间版本可继续查阅。按工程忽略规则排除的缓存、独立文件和工程外的目录维持原状态。若有已忽略的本地文件占用历史版本的同名目标，脚本会指出路径，供用户先保全该文件。

从本地 Git 仓库取回独立副本时，可执行以下命令，再从新目录打开工程。Git LFS 必须取得本次恢复的对象。在离线电脑上补齐缺项时，可使用包含文件本体的本地原仓库作来源。

```powershell
git clone --no-local 'D:\Games\Puzzle' 'D:\Recovery\Puzzle'
git -C 'D:\Recovery\Puzzle' lfs pull
git -C 'D:\Recovery\Puzzle' lfs fsck
```

SVN 和 Perforce 工程沿用既有流程。接入前会检查现有工作副本、识别修订号或已同步的变更号。存在本地修改时，用原客户端先保留现场。部署后添加的新规则和工具文件由同一工作副本管理。多个系统同时对工程声明归属时，需要先选定管理范围。公开的个人自动存档与局部恢复命令用于 Git。

维护时运行 `powershell -NoProfile -ExecutionPolicy Bypass -File tests/history.ps1`。测试使用临时目录和真实 Git/LFS，可通过 `-PackageRoot` 指定解压后的部署包。
