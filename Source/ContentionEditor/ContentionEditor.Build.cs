using UnrealBuildTool;

// Editor-only tooling (asset import scripts, map generation from terrain extracts). Never shipped.
public class ContentionEditor : ModuleRules
{
	public ContentionEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		CppStandard = CppStandardVersion.Cpp20;

		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "UnrealEd", "Contention" });
	}
}
