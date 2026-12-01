using UnrealBuildTool;

public class RelaySeedTarget : TargetRules
{
    public RelaySeedTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
        ExtraModuleNames.Add("RelaySeed");
    }
}
