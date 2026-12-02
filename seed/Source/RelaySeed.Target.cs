using UnrealBuildTool;

public class RelaySeedTarget : TargetRules
{
    public RelaySeedTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("RelaySeed");
    }
}
