#include "ContentionValeAlder.h"

#include "ContentionValeBough.h"
#include "ContentionValeWattle.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#if WITH_EDITOR
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#endif

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>/Contention.uproject -ExecCmds="Automation RunTests Contention.ValeAlder;Quit" -unattended
// -nullrhi -nosplash -log
// Codex's Alder916Kit on Brodek Vale (#1251): which Bough and Wattle meshes it stands in for, the in-place swap's path mapping, and
// (when imported) that each mesh is its namesake's height with its namesake's Nanite choice, wears an Alder material that lights
// leaves through, and keeps Codex's leaf mask: alpha 0 or 1, one value per triangle, as many leaf triangles as the release pins.

using namespace ContentionValeAlder;

namespace
{
// vale_alder_rules.DRAWN without SM_, by the kit it stands in for.
const TCHAR* const AlderBough[] = {TEXT("tree_oak_0"), TEXT("tree_oak_0_down"), TEXT("tree_oak_1"), TEXT("tree_oak_1_down"),
	TEXT("shrub_0"), TEXT("shrub_1"), TEXT("shrub_2"), TEXT("grass_0"), TEXT("grass_1"), TEXT("grass_2")};
const TCHAR* const AlderWattle[] = {TEXT("hedge_0"), TEXT("hedge_1"), TEXT("hedge_2"), TEXT("hedge_3"), TEXT("hedge_4"),
	TEXT("hedge_5"), TEXT("hedge_6"), TEXT("hedge_cut_0"), TEXT("hedge_cut_1"), TEXT("hedge_cut_2")};

FString AlderPath(const TCHAR* Name)
{
	return FString::Printf(TEXT("/Game/Environment/Vale/Alder/SM_%s.SM_%s"), Name, Name);
}

FName BoughKit(const TCHAR* Name)
{
	return FName(*(FString(ContentionValeBough::Prefix) + Name));
}

FName WattleKit(const TCHAR* Name)
{
	return FName(*(FString(ContentionValeWattle::Prefix) + Name));
}

// Each drawn Alder mesh with the Bough or Wattle mesh it stands in for.
TArray<TPair<FString, FString>> Pairs()
{
	TArray<TPair<FString, FString>> Out;
	for (const TCHAR* N : AlderBough)
	{
		Out.Emplace(AlderPath(N), ContentionValeBough::MeshPath(BoughKit(N)));
	}
	for (const TCHAR* N : AlderWattle)
	{
		Out.Emplace(AlderPath(N), ContentionValeWattle::MeshPath(WattleKit(N)));
	}
	return Out;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeAlderNamesTest, "Contention.ValeAlder.Names",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeAlderNamesTest::RunTest(const FString&)
{
	for (const TCHAR* N : AlderBough)
	{
		TestEqual(*FString::Printf(TEXT("bough %s"), N), MeshPath(BoughKit(N)), AlderPath(N));
	}
	for (const TCHAR* N : AlderWattle)
	{
		TestEqual(*FString::Printf(TEXT("wattle %s"), N), MeshPath(WattleKit(N)), AlderPath(N));
	}
	// Bough's other trees, a dressing name, a street model, a name in the wrong kit: Alder has nothing for them.
	for (const FName N : {BoughKit(TEXT("tree_birch_0")), BoughKit(TEXT("tree_pine_2")), BoughKit(TEXT("tree_alder_0_down")),
			 BoughKit(TEXT("hedge_0")), WattleKit(TEXT("tree_oak_0")), FName(TEXT("tree_oak_0")), FName(TEXT("hedge_0")),
			 FName(TEXT("winter_maple")), FName(NAME_None)})
	{
		TestTrue(*FString::Printf(TEXT("%s: none"), *N.ToString()), MeshPath(N).IsEmpty());
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeAlderSwapTest, "Contention.ValeAlder.Swap",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeAlderSwapTest::RunTest(const FString&)
{
	for (const TPair<FString, FString>& P : Pairs())
	{
		TestEqual(*FString::Printf(TEXT("%s -> Alder"), *P.Value), SwapPath(P.Value, true), P.Key);
		TestEqual(*FString::Printf(TEXT("%s -> back"), *P.Key), SwapPath(P.Key, false), P.Value);
		TestTrue(*FString::Printf(TEXT("%s: already Alder"), *P.Key), SwapPath(P.Key, true).IsEmpty());
		TestTrue(*FString::Printf(TEXT("%s: already the kit's"), *P.Value), SwapPath(P.Value, false).IsEmpty());
	}
	for (const TCHAR* Path : {TEXT("/Game/Environment/Vale/Bough/SM_tree_birch_0.SM_tree_birch_0"),
			 TEXT("/Game/Environment/Dressing/Meshes/SM_tree_oak_0.SM_tree_oak_0"),
			 TEXT("/Game/Environment/Vale/Bough/SM_tree_oak_0.SM_tree_oak_1"), // not a package's own object
			 TEXT("/Game/Environment/Vale/Bough/SM_tree_oak_0"), TEXT("/Game/Environment/Vale/BoughX/SM_tree_oak_0.SM_tree_oak_0"),
			 TEXT("/Game/Environment/Vale/Alder/SM_Reed_Thorn_0.SM_Reed_Thorn_0"), TEXT("")})
	{
		TestTrue(*FString::Printf(TEXT("%s: nothing to swap to Alder"), Path), SwapPath(Path, true).IsEmpty());
		TestTrue(*FString::Printf(TEXT("%s: nothing to swap back"), Path), SwapPath(Path, false).IsEmpty());
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeAlderAssetsTest, "Contention.ValeAlder.Assets",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeAlderAssetsTest::RunTest(const FString&)
{
	// The imported kit (tools/unreal/import_vale_alder.py) next to the meshes it stands in for. Skipped (with a note) where it is not
	// imported: CI has no Content/, and the trial is not on every machine.
	int32 Checked = 0;
	for (const TPair<FString, FString>& P : Pairs())
	{
		const UStaticMesh* Alder = LoadObject<UStaticMesh>(nullptr, *P.Key, nullptr, LOAD_NoWarn | LOAD_Quiet);
		const UStaticMesh* Kit = LoadObject<UStaticMesh>(nullptr, *P.Value, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Alder || !Kit)
		{
			if (Checked > 0 || Alder)
			{
				AddError(FString::Printf(TEXT("%s or %s missing beside the rest of the kit (re-run import_vale_alder.py)"), *P.Key, *P.Value));
			}
			continue;
		}
		++Checked;
		const FBox A = Alder->GetBoundingBox(), K = Kit->GetBoundingBox();
		// Same height and foot as the namesake (the view scales by height, and seats at the foot); the crown may differ by a few cm.
		TestEqual(*FString::Printf(TEXT("%s: as tall"), *P.Key), A.Max.Z, K.Max.Z, 0.5);
		TestEqual(*FString::Printf(TEXT("%s: same foot"), *P.Key), A.Min.Z, K.Min.Z, 0.5);
		TestTrue(*FString::Printf(TEXT("%s: footprint within 10 cm"), *P.Key),
			FVector::Dist(A.Min, K.Min) < 10.0 && FVector::Dist(A.Max, K.Max) < 10.0);
		const UMaterialInterface* Slot = Alder->GetMaterial(0);
		const UMaterial* Base = Slot ? Slot->GetMaterial() : nullptr;
		if (!TestNotNull(*FString::Printf(TEXT("%s: a material"), *P.Key), Base))
		{
			continue;
		}
		TestTrue(*FString::Printf(TEXT("%s: an Alder material (%s)"), *P.Key, *Base->GetPathName()),
			Base->GetPathName().StartsWith(FString(Folder) + TEXT("/M_Alder")));
		TestTrue(*FString::Printf(TEXT("%s: foliage shading"), *P.Key), Base->GetShadingModels().HasShadingModel(MSM_TwoSidedFoliage));
		TestFalse(*FString::Printf(TEXT("%s: one-sided, as its namesake's"), *P.Key), Base->IsTwoSided());
		const UMaterialInterface* KitSlot = Kit->GetMaterial(0);
		TestEqual(*FString::Printf(TEXT("%s: blend mode as its namesake's"), *P.Key), static_cast<int32>(Base->GetBlendMode()),
			KitSlot ? static_cast<int32>(KitSlot->GetBlendMode()) : -1);
#if WITH_EDITOR
		TestEqual(*FString::Printf(TEXT("%s: Nanite as its namesake"), *P.Key), Alder->IsNaniteEnabled(), Kit->IsNaniteEnabled());
		TestEqual(*FString::Printf(TEXT("%s: Nanite shape preservation as its namesake"), *P.Key),
			static_cast<int32>(Alder->GetNaniteSettings().ShapePreservation), static_cast<int32>(Kit->GetNaniteSettings().ShapePreservation));
		TestNotNull(*FString::Printf(TEXT("%s: subsurface colour wired"), *P.Key), Base->GetEditorOnlyData()->SubsurfaceColor.Expression);
#endif
	}
	AddInfo(FString::Printf(TEXT("%d of %d Alder meshes checked%s"), Checked, Pairs().Num(),
		Checked == 0 ? TEXT(" (skipped: tools/unreal/import_vale_alder.py not run here)") : TEXT("")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeAlderMasksTest, "Contention.ValeAlder.Masks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeAlderMasksTest::RunTest(const FString&)
{
#if WITH_EDITOR
	// ALDER.md: "check [each mask] after FBX import". The leaf mask is the vertex alpha: 1 on thin foliage, 0 elsewhere, one value per
	// triangle; the release pins each mesh's leaf-triangle count (tools/art/court/alder_release.json, "meshes": name ->
	// [triangles, leaf triangles]).
	FString Text;
	const FString Pins = FPaths::ProjectDir() / TEXT("tools/art/court/alder_release.json");
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *Pins) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root)
		|| !Root.IsValid() || !Root->HasTypedField<EJson::Object>(TEXT("meshes")))
	{
		AddError(FString::Printf(TEXT("%s: unreadable"), *Pins));
		return false;
	}
	const TSharedPtr<FJsonObject> Meshes = Root->GetObjectField(TEXT("meshes"));
	int32 Checked = 0;
	for (const TPair<FString, FString>& P : Pairs())
	{
		UStaticMesh* Alder = LoadObject<UStaticMesh>(nullptr, *P.Key, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Alder)
		{
			continue; // Contention.ValeAlder.Assets says whether the kit is imported
		}
		const FString Name = FPaths::GetBaseFilename(P.Key); // SM_x
		const TArray<TSharedPtr<FJsonValue>>* Pin = nullptr;
		if (!Meshes->TryGetArrayField(Name, Pin) || Pin->Num() != 2)
		{
			AddError(FString::Printf(TEXT("%s: not pinned in %s"), *Name, *Pins));
			continue;
		}
		const FMeshDescription* Description = Alder->GetMeshDescription(0);
		if (!TestNotNull(*FString::Printf(TEXT("%s has a LOD 0 mesh description"), *Name), Description))
		{
			continue;
		}
		const FStaticMeshConstAttributes Attributes(*Description);
		const TVertexInstanceAttributesConstRef<FVector4f> Colours = Attributes.GetVertexInstanceColors();
		int32 Triangles = 0, Leaf = 0, NotBinary = 0, Mixed = 0;
		for (const FTriangleID T : Description->Triangles().GetElementIDs())
		{
			++Triangles;
			int32 Ones = 0;
			for (const FVertexInstanceID V : Description->GetTriangleVertexInstances(T))
			{
				const float Alpha = Colours[V].W;
				NotBinary += (Alpha > 0.002f && Alpha < 0.998f) ? 1 : 0;
				Ones += Alpha >= 0.5f ? 1 : 0;
			}
			Mixed += (Ones != 0 && Ones != 3) ? 1 : 0;
			Leaf += Ones == 3 ? 1 : 0;
		}
		TestEqual(*FString::Printf(TEXT("%s: triangles"), *Name), Triangles, static_cast<int32>((*Pin)[0]->AsNumber()));
		TestEqual(*FString::Printf(TEXT("%s: leaf triangles"), *Name), Leaf, static_cast<int32>((*Pin)[1]->AsNumber()));
		TestEqual(*FString::Printf(TEXT("%s: alpha 0 or 1"), *Name), NotBinary, 0);
		TestEqual(*FString::Printf(TEXT("%s: one alpha per triangle"), *Name), Mixed, 0);
		++Checked;
	}
	AddInfo(FString::Printf(TEXT("%d Alder leaf masks checked%s"), Checked,
		Checked == 0 ? TEXT(" (skipped: tools/unreal/import_vale_alder.py not run here)") : TEXT("")));
#endif
	return true;
}

#endif
