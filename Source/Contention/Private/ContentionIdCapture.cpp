// The id capture (#725): every object of a scene's register drawn in its own flat colour, nothing else drawn, from the same camera
// as the beauty frame. tools/art/match_report.py reads the picture back.
//
//   Contention.IdCapture <register.json> <ids.json>   apply: the register's n-th object (file order) is drawn in IdColour(n); the colours
//                                                     of the objects found are written to ids.json ({"house_a": [r, g, b], ...}), which
//                                                     is also the list of the objects the scene has
//   Contention.IdCapture off                          undo: materials, visibility, show flags and anti-aliasing as they were
//
// An object is found when an actor carries the tag "reg:<id>", or its label is the id, or its label is in the object's "actors" list
// (labels exist in the editor build the capture runs use). All mesh components of such an actor are drawn in the id colour with the
// unlit material /Game/Dev/SceneGate/M_IdFlat (tools/unreal/setup_scene_gate.py); every other primitive is hidden, and the sky, fog,
// post process and anti-aliasing are off, so a pixel is either background (black) or exactly one object's colour.
#include "ContentionIdCapture.h"

#include "Contention.h"

#include "Components/MeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UObject/WeakObjectPtr.h"

namespace ContentionIdCapture
{
FColor IdColour(int32 N)
{
	check(N >= 1 && N <= MaxObjects);
	return FColor(static_cast<uint8>(N % 6 * 51), static_cast<uint8>(N / 6 % 6 * 51), static_cast<uint8>(N / 36 % 6 * 51), 255);
}
} // namespace ContentionIdCapture

#if !UE_BUILD_SHIPPING
namespace
{
const TCHAR* IdMaterialPath = TEXT("/Game/Dev/SceneGate/M_IdFlat.M_IdFlat");
const TCHAR* ShowFlags[] = {TEXT("PostProcessing"), TEXT("Atmosphere"), TEXT("Fog"), TEXT("VolumetricFog"), TEXT("Bloom"), TEXT("Tonemapper")};

struct FSavedComponent
{
	TWeakObjectPtr<UMeshComponent> Component;
	TArray<TObjectPtr<UMaterialInterface>> Materials;
	bool bWasHidden = false;
};

struct FIdCaptureState
{
	TWeakObjectPtr<UWorld> World;
	TArray<FSavedComponent> Painted;
	TArray<TWeakObjectPtr<UPrimitiveComponent>> Hidden;
	int32 Antialiasing = 0;
	TMap<FString, bool> ShowFlagWasOn; // the viewport's flags before the capture
	bool bOn = false;
};
FIdCaptureState GIdCapture;

bool HasObjectTag(const AActor* Actor, const FString& Id)
{
	return Actor->ActorHasTag(FName(*(TEXT("reg:") + Id)));
}

bool Matches(const AActor* Actor, const FString& Id, const TArray<FString>& Labels)
{
	if (HasObjectTag(Actor, Id))
	{
		return true;
	}
#if WITH_EDITOR
	const FString Label = Actor->GetActorLabel();
	return Label == Id || Labels.Contains(Label);
#else
	return false;
#endif
}

void Undo(UWorld* World)
{
	for (FSavedComponent& Saved : GIdCapture.Painted)
	{
		if (UMeshComponent* Mesh = Saved.Component.Get())
		{
			for (int32 Slot = 0; Slot < Saved.Materials.Num(); ++Slot)
			{
				Mesh->SetMaterial(Slot, Saved.Materials[Slot]);
			}
			Mesh->SetHiddenInGame(Saved.bWasHidden);
		}
	}
	for (const TWeakObjectPtr<UPrimitiveComponent>& Hidden : GIdCapture.Hidden)
	{
		if (UPrimitiveComponent* Prim = Hidden.Get())
		{
			Prim->SetHiddenInGame(false);
		}
	}
	if (GEngine && World)
	{
		for (const TCHAR* Flag : ShowFlags)
		{
			const bool* WasOn = GIdCapture.ShowFlagWasOn.Find(Flag);
			GEngine->Exec(World, *FString::Printf(TEXT("showflag.%s %d"), Flag, (!WasOn || *WasOn) ? 1 : 0));
		}
		GEngine->Exec(World, *FString::Printf(TEXT("r.AntiAliasingMethod %d"), GIdCapture.Antialiasing));
	}
	GIdCapture = FIdCaptureState();
}

void Apply(UWorld* World, const FString& RegisterPath, const FString& IdsPath)
{
	FString Text;
	TSharedPtr<FJsonObject> Root;
	const TArray<TSharedPtr<FJsonValue>>* Objects = nullptr;
	if (!FFileHelper::LoadFileToString(Text, *RegisterPath) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid()
		|| !Root->TryGetArrayField(TEXT("objects"), Objects) || Objects->Num() == 0 || Objects->Num() > ContentionIdCapture::MaxObjects)
	{
		UE_LOG(LogContention, Error, TEXT("Contention.IdCapture: %s is not a register (an \"objects\" list of 1..%d)"), *RegisterPath, ContentionIdCapture::MaxObjects);
		return;
	}
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, IdMaterialPath);
	if (!Base)
	{
		UE_LOG(LogContention, Error, TEXT("Contention.IdCapture: %s is missing; run tools/unreal/setup_scene_gate.py"), IdMaterialPath);
		return;
	}
	if (GIdCapture.bOn)
	{
		Undo(GIdCapture.World.Get());
	}
	GIdCapture.World = World;
	GIdCapture.bOn = true;
	const IConsoleVariable* Aa = IConsoleManager::Get().FindConsoleVariable(TEXT("r.AntiAliasingMethod"));
	GIdCapture.Antialiasing = Aa ? Aa->GetInt() : 4;

	TSet<UPrimitiveComponent*> Painted;
	TSharedRef<FJsonObject> Ids = MakeShared<FJsonObject>();
	int32 Found = 0;
	for (int32 I = 0; I < Objects->Num(); ++I)
	{
		const TSharedPtr<FJsonObject>* Entry = nullptr;
		FString Id;
		if (!(*Objects)[I]->TryGetObject(Entry) || !(*Entry)->TryGetStringField(TEXT("id"), Id))
		{
			UE_LOG(LogContention, Error, TEXT("Contention.IdCapture: object %d of the register has no id"), I);
			continue;
		}
		TArray<FString> Labels;
		(*Entry)->TryGetStringArrayField(TEXT("actors"), Labels);
		const FColor Colour = ContentionIdCapture::IdColour(I + 1);
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, World);
		Mid->SetVectorParameterValue(TEXT("Id"), FLinearColor::FromSRGBColor(Colour));
		int32 Components = 0;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (!Matches(*It, Id, Labels))
			{
				continue;
			}
			TArray<UMeshComponent*> Meshes;
			It->GetComponents<UMeshComponent>(Meshes);
			for (UMeshComponent* Mesh : Meshes)
			{
				FSavedComponent Saved;
				Saved.Component = Mesh;
				Saved.bWasHidden = Mesh->bHiddenInGame;
				for (int32 Slot = 0; Slot < Mesh->GetNumMaterials(); ++Slot)
				{
					Saved.Materials.Add(Mesh->GetMaterial(Slot));
					Mesh->SetMaterial(Slot, Mid);
				}
				GIdCapture.Painted.Add(MoveTemp(Saved));
				Mesh->SetHiddenInGame(false);
				Painted.Add(Mesh);
				++Components;
			}
		}
		if (Components > 0)
		{
			TArray<TSharedPtr<FJsonValue>> Rgb = {MakeShared<FJsonValueNumber>(Colour.R), MakeShared<FJsonValueNumber>(Colour.G), MakeShared<FJsonValueNumber>(Colour.B)};
			Ids->SetArrayField(Id, Rgb);
			++Found;
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.IdCapture: no actor for '%s' (tag reg:%s, or a label)"), *Id, *Id);
		}
	}
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		TArray<UPrimitiveComponent*> Prims;
		It->GetComponents<UPrimitiveComponent>(Prims);
		for (UPrimitiveComponent* Prim : Prims)
		{
			if (!Painted.Contains(Prim) && !Prim->bHiddenInGame)
			{
				Prim->SetHiddenInGame(true);
				GIdCapture.Hidden.Add(Prim);
			}
		}
	}
	if (GEngine)
	{
		const FEngineShowFlags* Flags = World->GetGameViewport() ? &World->GetGameViewport()->EngineShowFlags : nullptr;
		for (const TCHAR* Flag : ShowFlags)
		{
			const int32 Index = FEngineShowFlags::FindIndexByName(Flag);
			GIdCapture.ShowFlagWasOn.Add(Flag, !Flags || Index == INDEX_NONE || Flags->GetSingleFlag(Index));
			GEngine->Exec(World, *FString::Printf(TEXT("showflag.%s 0"), Flag));
		}
		GEngine->Exec(World, TEXT("r.AntiAliasingMethod 0"));
	}
	FString Out;
	FJsonSerializer::Serialize(Ids, TJsonWriterFactory<>::Create(&Out));
	if (!FFileHelper::SaveStringToFile(Out, *IdsPath))
	{
		UE_LOG(LogContention, Error, TEXT("Contention.IdCapture: cannot write %s"), *IdsPath);
	}
	UE_LOG(LogContention, Display, TEXT("Contention.IdCapture: %d of %d registered objects drawn (%d mesh components), %d other components hidden; ids in %s"),
		Found, Objects->Num(), GIdCapture.Painted.Num(), GIdCapture.Hidden.Num(), *IdsPath);
}

FAutoConsoleCommandWithWorldAndArgs IdCaptureCommand(TEXT("Contention.IdCapture"),
	TEXT("Contention.IdCapture <register.json> <ids.json> | off: draw each registered object in its flat id colour, everything else hidden, no sky, fog, "
		 "post process or anti-aliasing; ids.json gets the colours. Capture runs only (#725)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		if (World && Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			Undo(World);
			UE_LOG(LogContention, Display, TEXT("Contention.IdCapture: off"));
		}
		else if (World && Args.Num() == 2)
		{
			Apply(World, Args[0], Args[1]);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.IdCapture <register.json> <ids.json> | off"));
		}
	}));
} // namespace
#endif
