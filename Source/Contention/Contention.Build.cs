using System.IO;
using UnrealBuildTool;

// Game module. Also compiles the engine-agnostic simulation in simcore/ (ADR-0002): one wrapper per
// simcore .cpp under Private/SimCore, each its own translation unit, so CMake and Unreal build the same
// files the same way and simcore stays the single source of truth.
public class Contention : ModuleRules
{
	public Contention(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		CppStandard = CppStandardVersion.Cpp20;

		// simcore's .cpp files use anonymous namespaces; a unity build would merge them into one
		// translation unit (name clashes, and not what CMake compiles). This module is small, so the
		// build-time cost of turning unity off is negligible.
		bUseUnity = false;

		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "DeveloperSettings" });
		// GWhiteTexture for the grid overlay's filled cells (#14).
		PrivateDependencyModuleNames.Add("RenderCore");
		// Map grey box (#91): procedural ground and buildings, polygon triangulation, factions.json colours.
		PrivateDependencyModuleNames.AddRange(new string[] { "ProceduralMeshComponent", "GeometryCore", "Json" });
		// Combat audio (#353): the /Game/Audio file index.
		PrivateDependencyModuleNames.Add("AssetRegistry");
		PrivateDependencyModuleNames.Add("Niagara"); // #904: combat effects as Niagara systems
		PrivateDependencyModuleNames.Add("RHI"); // #1081: GPU frame time in Contention.FrameWindow

		// The run-20 building models' tests read the imported meshes' source vertices (#683): editor only.
		if (Target.bBuildEditor)
		{
			PrivateDependencyModuleNames.AddRange(new string[] { "MeshDescription", "StaticMeshDescription" });
		}

		string SimcoreRoot = Path.GetFullPath(Path.Combine(ModuleDirectory, "..", "..", "simcore"));
		string SimcoreInclude = Path.Combine(SimcoreRoot, "include");
		string SimcoreSrc = Path.Combine(SimcoreRoot, "src");
		if (!Directory.Exists(SimcoreInclude) || !Directory.Exists(SimcoreSrc))
		{
			throw new BuildException($"simcore not found at {SimcoreRoot}: the Unreal project must sit at the repo root next to simcore/.");
		}
		PublicIncludePaths.Add(SimcoreInclude);

		// #1187: Codex's moving Ardent plates, used as he ships them (tools/art/court/ardent_sides.h, spur_sides.h and the
		// headers they include), and the shape tables tools/unreal/plates_table.py generates into Private/Court. Only
		// ContentionPlates.cpp includes them.
		string CourtInclude = Path.GetFullPath(Path.Combine(ModuleDirectory, "..", "..", "tools", "art", "court"));
		string CourtTables = Path.Combine(ModuleDirectory, "Private", "Court");
		PrivateIncludePaths.Add(CourtInclude);
		PrivateIncludePaths.Add(CourtTables);
		// #1235: Codex's track contact (tread_contact.h, tread_field.h) and running gear fit (ride.h, ride_contact.h); only
		// ContentionTread.cpp includes them. #1236: Codex's detached-turret contact (keel_flight.h) and the ring table
		// tools/unreal/keel_table.py generates into Private/Court; only ContentionKeel.cpp includes them. #1250: Codex's turret
		// stowage contact (pannier_contact.h); only ContentionPlates.cpp includes it.
		foreach (string Header in new string[] { "ardent_sides.h", "spur_sides.h", "steel_strike.h", "steel_surface.h", "door_flight.h",
			"tread_contact.h", "tread_field.h", "ride.h", "ride_contact.h", "keel_flight.h", "pannier_contact.h" })
		{
			ExternalDependencies.Add(Path.Combine(CourtInclude, Header));
		}

		// Determinism (ADR-0003): match simcore's CMake build (/fp:precise). Unreal's MSVC default is
		// /fp:fast, which lets the compiler reorder float maths and would change results between builds.
		FPSemantics = FPSemanticsMode.Precise;

		// Rebuild when simcore changes, although its files live outside this module's folder.
		foreach (string Dir in new string[] { SimcoreSrc, SimcoreInclude })
		{
			foreach (string File in Directory.EnumerateFiles(Dir, "*.*", SearchOption.AllDirectories))
			{
				ExternalDependencies.Add(File);
			}
		}
	}
}
