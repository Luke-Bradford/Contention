using UnrealBuildTool;

public class CourtMix : ModuleRules
{
    public CourtMix(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "SignalProcessing" });
    }
}
