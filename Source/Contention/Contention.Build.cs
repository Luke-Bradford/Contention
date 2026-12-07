using System.IO;
using UnrealBuildTool;

// Game module. Also compiles the engine-agnostic simulation in simcore/ (ADR-0002) via
// Private/SimCoreSources.cpp, so CMake and Unreal build the same files and simcore stays the single
// source of truth.
public class Contention : ModuleRules
{
	public Contention(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		CppStandard = CppStandardVersion.Cpp20;

		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput" });

		string SimcoreRoot = Path.GetFullPath(Path.Combine(ModuleDirectory, "..", "..", "simcore"));
		PublicIncludePaths.Add(Path.Combine(SimcoreRoot, "include"));

		// Determinism (ADR-0003): match simcore's CMake build (/fp:precise). Unreal's MSVC default is
		// /fp:fast, which lets the compiler reorder float maths and would change results between builds.
		FPSemantics = FPSemanticsMode.Precise;

		// Rebuild when simcore changes, although its files live outside this module's folder.
		foreach (string Dir in new string[] { "src", "include" })
		{
			foreach (string File in Directory.EnumerateFiles(Path.Combine(SimcoreRoot, Dir), "*.*", SearchOption.AllDirectories))
			{
				ExternalDependencies.Add(File);
			}
		}
	}
}
