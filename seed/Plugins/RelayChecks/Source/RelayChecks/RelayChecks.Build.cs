using UnrealBuildTool;

public class RelayChecks : ModuleRules
{
    public RelayChecks(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "EngineSettings", "UnrealEd",
            "Slate", "SlateCore", "ImageCore", "RHI"
        });
    }
}
