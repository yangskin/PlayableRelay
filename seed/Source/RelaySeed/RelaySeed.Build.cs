using UnrealBuildTool;

public class RelaySeed : ModuleRules
{
    public RelaySeed(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore" });
        PublicDependencyModuleNames.AddRange(new[] { "UMG", "ModelViewViewModel", "FieldNotification" });
        if (target.bBuildEditor)
        {
            PrivateDependencyModuleNames.AddRange(new[] { "UnrealEd", "ImageCore", "RHI", "Slate", "SlateCore" });
        }
    }
}
