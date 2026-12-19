#include "ContentionConstruction.h"

#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ContentionConstruction
{
namespace
{
using ContentionRuinKit::EFamily;

constexpr double MaxHeightM = 100.0; // no building of ours is taller: a height past it is a typo

TSharedPtr<FJsonObject> Parse(const FString& Json)
{
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		return nullptr;
	}
	return Root;
}

const TSharedPtr<FJsonObject>* ObjectField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Key)
{
	const TSharedPtr<FJsonObject>* Out = nullptr;
	return Obj.IsValid() && Obj->TryGetObjectField(Key, Out) && Out && Out->IsValid() ? Out : nullptr;
}

bool LayerOf(const FString& Text, ELayer& Out)
{
	static const TPair<const TCHAR*, ELayer> Layers[] = {{TEXT("skin"), ELayer::Skin}, {TEXT("structure"), ELayer::Structure},
		{TEXT("frame"), ELayer::Frame}, {TEXT("covering"), ELayer::Covering}, {TEXT("glazing"), ELayer::Glazing}};
	for (const TPair<const TCHAR*, ELayer>& L : Layers)
	{
		if (Text == L.Key)
		{
			Out = L.Value;
			return true;
		}
	}
	return false;
}

// A construction object as written: only the keys it has.
FConstruction ReadConstruction(const TSharedPtr<FJsonObject>& Obj)
{
	FConstruction C;
	if (!Obj.IsValid())
	{
		return C;
	}
	Obj->TryGetStringField(TEXT("walls"), C.Walls);
	Obj->TryGetStringField(TEXT("upper_walls"), C.UpperWalls);
	double From = -1.0;
	if (Obj->TryGetNumberField(TEXT("upper_from_m"), From) && FMath::IsFinite(From) && From >= 0.0 && From <= MaxHeightM)
	{
		C.UpperFromM = static_cast<float>(From);
	}
	Obj->TryGetStringField(TEXT("skin"), C.Skin);
	Obj->TryGetStringField(TEXT("upper_skin"), C.UpperSkin);
	Obj->TryGetStringField(TEXT("roof"), C.Roof);
	Obj->TryGetStringField(TEXT("floors"), C.Floors);
	C.bHasOpenings = Obj->TryGetStringArrayField(TEXT("openings"), C.Openings);
	return C;
}

void AddShare(TArray<FMixPart>& Mix, const FString& Material, float Share)
{
	if (Material.IsEmpty() || Share <= 0.f)
	{
		return;
	}
	for (FMixPart& P : Mix)
	{
		if (P.Material == Material)
		{
			P.Share += Share;
			return;
		}
	}
	Mix.Add({Material, Share});
}

FColor Hex(const TCHAR* Text) { return FColor::FromHex(Text); }

// construction.md 3.1's sixteen materials as the presentation draws them. The dust colours read the records' words in the sRGB
// of vfx.json's surface colours (lime render's pale cream-grey is the old building dust, #B9B2A4); the tints are the stand-ins of
// a material whose own rubble pieces are not made yet (timber, sheets and felt in the family closest in shape). Codex's to refine.
struct FLookRow
{
	const TCHAR* Id;
	EFamily Family;
	FLinearColor Tint;
	const TCHAR* Dust; // nullptr: "none"
};
const FLookRow LookRows[] = {
	{TEXT("lime_render"), EFamily::Render, FLinearColor(1.f, 1.f, 1.f), TEXT("#B9B2A4")},
	{TEXT("cement_render"), EFamily::Render, FLinearColor(0.78f, 0.79f, 0.8f), TEXT("#9C9C98")},
	{TEXT("whitewash_render"), EFamily::Render, FLinearColor(1.15f, 1.15f, 1.15f), TEXT("#D8D6D0")},
	{TEXT("tar_coat"), EFamily::Stone, FLinearColor(0.12f, 0.11f, 0.1f), TEXT("#6B5A48")},
	{TEXT("brick"), EFamily::Brick, FLinearColor(1.f, 1.f, 1.f), TEXT("#9A6A52")},
	{TEXT("fieldstone"), EFamily::Stone, FLinearColor(1.f, 1.f, 1.f), TEXT("#8E8778")},
	{TEXT("concrete_block"), EFamily::Stone, FLinearColor(1.05f, 1.05f, 1.03f), TEXT("#A9A9A4")},
	{TEXT("timber_boards"), EFamily::Stone, FLinearColor(0.62f, 0.45f, 0.28f), TEXT("#7A6650")},
	{TEXT("timber_frame"), EFamily::Stone, FLinearColor(0.5f, 0.36f, 0.22f), TEXT("#7A6650")},
	{TEXT("steel_frame"), EFamily::Stone, FLinearColor(0.3f, 0.27f, 0.25f), nullptr},
	{TEXT("reinforced_concrete"), EFamily::Stone, FLinearColor(0.95f, 0.95f, 0.93f), TEXT("#9A9A96")},
	{TEXT("clay_pantile"), EFamily::Brick, FLinearColor(1.15f, 0.85f, 0.75f), TEXT("#A0583E")},
	{TEXT("fibre_cement_sheet"), EFamily::Render, FLinearColor(0.68f, 0.7f, 0.7f), TEXT("#9C9C98")},
	{TEXT("steel_sheet"), EFamily::Stone, FLinearColor(0.55f, 0.36f, 0.24f), nullptr},
	{TEXT("roofing_felt"), EFamily::Render, FLinearColor(0.09f, 0.09f, 0.09f), nullptr},
	{TEXT("glass"), EFamily::Render, FLinearColor(0.6f, 0.66f, 0.66f), nullptr},
};
} // namespace

bool ParseRecords(const FString& Json, FRecords& Out, FString& Error)
{
	Out = FRecords();
	const TSharedPtr<FJsonObject> Root = Parse(Json);
	if (!Root)
	{
		Error = TEXT("constructions.json: not JSON");
		return false;
	}
	double Aim = 1.0;
	if (Root->TryGetNumberField(TEXT("aim_height_m"), Aim))
	{
		if (!FMath::IsFinite(Aim) || Aim < 0.0 || Aim > MaxHeightM)
		{
			Error = TEXT("constructions.json: aim_height_m is not a height");
			return false;
		}
		Out.AimHeightM = static_cast<float>(Aim);
	}
	if (const TSharedPtr<FJsonObject>* Materials = ObjectField(Root, TEXT("materials")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& M : (*Materials)->Values)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			FString Layer;
			FMaterialRecord Row;
			Row.Id = M.Key;
			if (!M.Value.IsValid() || !M.Value->TryGetObject(Obj) || !(*Obj)->TryGetStringField(TEXT("layer"), Layer) || !LayerOf(Layer, Row.Layer))
			{
				Error = FString::Printf(TEXT("constructions.json: materials.%s has no known layer"), *M.Key);
				return false;
			}
			(*Obj)->TryGetBoolField(TEXT("burns"), Row.bBurns);
			(*Obj)->TryGetStringField(TEXT("dust"), Row.Dust);
			Out.Materials.Add(M.Key, MoveTemp(Row));
		}
	}
	if (const TSharedPtr<FJsonObject>* Walls = ObjectField(Root, TEXT("walls")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& W : (*Walls)->Values)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			FWall Row;
			Row.Id = W.Key;
			if (!W.Value.IsValid() || !W.Value->TryGetObject(Obj) || !(*Obj)->TryGetStringField(TEXT("structure"), Row.Structure))
			{
				Error = FString::Printf(TEXT("constructions.json: walls.%s has no structure"), *W.Key);
				return false;
			}
			(*Obj)->TryGetStringField(TEXT("frame"), Row.Frame);
			Out.Walls.Add(W.Key, MoveTemp(Row));
		}
	}
	if (const TSharedPtr<FJsonObject>* Roofs = ObjectField(Root, TEXT("roofs")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& R : (*Roofs)->Values)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			FRoof Row;
			Row.Id = R.Key;
			if (!R.Value.IsValid() || !R.Value->TryGetObject(Obj) || !(*Obj)->TryGetStringField(TEXT("covering"), Row.Covering)
				|| !(*Obj)->TryGetStringField(TEXT("structure"), Row.Structure))
			{
				Error = FString::Printf(TEXT("constructions.json: roofs.%s needs covering and structure"), *R.Key);
				return false;
			}
			Out.Roofs.Add(R.Key, MoveTemp(Row));
		}
	}
	if (const TSharedPtr<FJsonObject>* Floors = ObjectField(Root, TEXT("floors")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& F : (*Floors)->Values)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			FFloor Row;
			Row.Id = F.Key;
			if (!F.Value.IsValid() || !F.Value->TryGetObject(Obj) || !(*Obj)->TryGetStringField(TEXT("structure"), Row.Structure))
			{
				Error = FString::Printf(TEXT("constructions.json: floors.%s has no structure"), *F.Key);
				return false;
			}
			Out.Floors.Add(F.Key, MoveTemp(Row));
		}
	}
	if (const TSharedPtr<FJsonObject>* Openings = ObjectField(Root, TEXT("openings")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& O : (*Openings)->Values)
		{
			Out.Openings.Add(O.Key);
		}
	}
	if (const TSharedPtr<FJsonObject>* Defaults = ObjectField(Root, TEXT("defaults")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& D : (*Defaults)->Values)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			if (D.Value.IsValid() && D.Value->TryGetObject(Obj))
			{
				Out.Defaults.Add(D.Key, ReadConstruction(*Obj));
			}
		}
	}
	return true;
}

FConstruction Merge(const FConstruction& Base, const FConstruction& Over)
{
	FConstruction C = Base;
	if (!Over.Walls.IsEmpty())
	{
		C.Walls = Over.Walls;
	}
	if (!Over.UpperWalls.IsEmpty())
	{
		C.UpperWalls = Over.UpperWalls;
		C.UpperFromM = Over.UpperFromM;
		C.UpperSkin = Over.UpperSkin;
	}
	else if (!Over.UpperSkin.IsEmpty())
	{
		C.UpperSkin = Over.UpperSkin;
	}
	if (!Over.Skin.IsEmpty())
	{
		C.Skin = Over.Skin;
	}
	if (!Over.Roof.IsEmpty())
	{
		C.Roof = Over.Roof;
	}
	if (!Over.Floors.IsEmpty())
	{
		C.Floors = Over.Floors;
	}
	if (Over.bHasOpenings)
	{
		C.Openings = Over.Openings;
		C.bHasOpenings = true;
	}
	return C;
}

void Check(const FRecords& Records, const FConstruction& C, const FString& Where, TArray<FString>& Errors)
{
	const auto Fail = [&](const TCHAR* Key, const FString& Id) { Errors.Add(FString::Printf(TEXT("%s: %s %s"), *Where, Key, *Id)); };
	if (C.Walls.IsEmpty() || !Records.Walls.Contains(C.Walls))
	{
		Fail(TEXT("walls"), C.Walls.IsEmpty() ? FString(TEXT("(none)")) : C.Walls);
	}
	if (!C.UpperWalls.IsEmpty() && (!Records.Walls.Contains(C.UpperWalls) || C.UpperFromM < 0.f))
	{
		Fail(TEXT("upper_walls"), C.UpperWalls);
	}
	for (const TPair<const TCHAR*, const FString*> Skin : {TPair<const TCHAR*, const FString*>(TEXT("skin"), &C.Skin),
			 TPair<const TCHAR*, const FString*>(TEXT("upper_skin"), &C.UpperSkin)})
	{
		const FMaterialRecord* M = Skin.Value->IsEmpty() ? nullptr : Records.Materials.Find(*Skin.Value);
		if (!Skin.Value->IsEmpty() && (!M || M->Layer != ELayer::Skin))
		{
			Fail(Skin.Key, *Skin.Value);
		}
	}
	if (!C.Roof.IsEmpty() && !Records.Roofs.Contains(C.Roof))
	{
		Fail(TEXT("roof"), C.Roof);
	}
	if (!C.Floors.IsEmpty() && !Records.Floors.Contains(C.Floors))
	{
		Fail(TEXT("floors"), C.Floors);
	}
	for (const FString& O : C.Openings)
	{
		if (!Records.Openings.Contains(O))
		{
			Fail(TEXT("openings"), O);
		}
	}
}

bool BuildTable(const FString& RecordsJson, const FString& MapJson, const FString& DressingJson, FTable& Out, TArray<FString>& Errors)
{
	Out = FTable();
	FString Error;
	if (!ParseRecords(RecordsJson, Out.Records, Error))
	{
		Errors.Add(Error);
		return false;
	}
	const TSharedPtr<FJsonObject> Map = Parse(MapJson);
	if (!Map)
	{
		Errors.Add(TEXT("map.json: not JSON"));
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>* Features = nullptr;
	if (Map->TryGetArrayField(TEXT("features"), Features))
	{
		for (const TSharedPtr<FJsonValue>& V : *Features)
		{
			const TSharedPtr<FJsonObject>* F = nullptr;
			FString Type, Id, Kind;
			if (!V.IsValid() || !V->TryGetObject(F) || !(*F)->TryGetStringField(TEXT("type"), Type) || Type != TEXT("building")
				|| !(*F)->TryGetStringField(TEXT("id"), Id))
			{
				continue;
			}
			(*F)->TryGetStringField(TEXT("kind"), Kind);
			Out.BuildingKind.Add(Id, Kind);
			FConstruction C;
			if (const TSharedPtr<FJsonObject>* Key = ObjectField(*F, TEXT("construction")))
			{
				C = ReadConstruction(*Key);
			}
			else if (const FConstruction* Default = Out.Records.Defaults.Find(Kind))
			{
				C = *Default;
			}
			else
			{
				Errors.Add(FString::Printf(TEXT("building %s: no construction and no default for kind %s"), *Id, *Kind));
				continue;
			}
			Check(Out.Records, C, FString::Printf(TEXT("building %s"), *Id), Errors);
			Out.Buildings.Add(Id, MoveTemp(C));
		}
	}
	if (DressingJson.IsEmpty())
	{
		return true;
	}
	const TSharedPtr<FJsonObject> Dressing = Parse(DressingJson);
	if (!Dressing)
	{
		Errors.Add(TEXT("dressing.json: not JSON"));
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>* Buildings = nullptr;
	if (Dressing->TryGetArrayField(TEXT("buildings"), Buildings))
	{
		for (const TSharedPtr<FJsonValue>& V : *Buildings)
		{
			const TSharedPtr<FJsonObject>* B = nullptr;
			FString Id;
			const TArray<TSharedPtr<FJsonValue>>* Parts = nullptr;
			if (!V.IsValid() || !V->TryGetObject(B) || !(*B)->TryGetStringField(TEXT("id"), Id) || !(*B)->TryGetArrayField(TEXT("parts"), Parts))
			{
				continue;
			}
			const FConstruction* Base = Out.Buildings.Find(Id);
			if (!Base)
			{
				continue; // a dressing entry for a building the map does not have, or one already reported
			}
			TArray<FConstruction>& List = Out.Parts.Add(Id);
			for (int32 P = 0; P < Parts->Num(); ++P)
			{
				const TSharedPtr<FJsonObject>* Part = nullptr;
				FConstruction Over;
				if ((*Parts)[P].IsValid() && (*Parts)[P]->TryGetObject(Part))
				{
					if (const TSharedPtr<FJsonObject>* Key = ObjectField(*Part, TEXT("construction")))
					{
						Over = ReadConstruction(*Key);
					}
				}
				FConstruction Merged = Merge(*Base, Over);
				Check(Out.Records, Merged, FString::Printf(TEXT("building %s part %d"), *Id, P), Errors);
				List.Add(MoveTemp(Merged));
			}
		}
	}
	if (const TSharedPtr<FJsonObject>* Assets = ObjectField(Dressing, TEXT("assets")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& A : (*Assets)->Values)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			if (!A.Value.IsValid() || !A.Value->TryGetObject(Obj))
			{
				continue;
			}
			if (const TSharedPtr<FJsonObject>* Key = ObjectField(*Obj, TEXT("construction")))
			{
				FConstruction C = ReadConstruction(*Key);
				Check(Out.Records, C, FString::Printf(TEXT("asset %s"), *A.Key), Errors);
				Out.Assets.Add(A.Key, MoveTemp(C));
			}
		}
	}
	return true;
}

FString WallAt(const FConstruction& C, float HeightM)
{
	return !C.UpperWalls.IsEmpty() && C.UpperFromM >= 0.f && HeightM >= C.UpperFromM ? C.UpperWalls : C.Walls;
}

FString StructureWall(const FRecords& Records, const FConstruction& C) { return WallAt(C, Records.AimHeightM); }

FString SkinAt(const FConstruction& C, float HeightM)
{
	const bool bUpper = !C.UpperWalls.IsEmpty() && C.UpperFromM >= 0.f && HeightM >= C.UpperFromM;
	return bUpper && !C.UpperSkin.IsEmpty() ? C.UpperSkin : (bUpper ? FString() : C.Skin);
}

TArray<FMixPart> RubbleMix(const FRecords& Records, const FConstruction& C)
{
	TArray<FMixPart> Mix;
	const FWall* Wall = Records.Walls.Find(StructureWall(Records, C));
	if (!Wall)
	{
		return Mix;
	}
	const FRoof* Roof = Records.Roofs.Find(C.Roof);
	const FFloor* Floor = Records.Floors.Find(C.Floors);
	TArray<FString> Pieces; // the frame and floor pieces, sharing the 10 %
	for (const FString* M : {&Wall->Frame, Roof ? &Roof->Structure : nullptr, Floor ? &Floor->Structure : nullptr})
	{
		if (M && !M->IsEmpty())
		{
			Pieces.Add(*M);
		}
	}
	const float Structure = 0.7f;
	const float Covering = Roof ? 0.2f : 0.f;
	const float Frame = Pieces.IsEmpty() ? 0.f : 0.1f;
	const float Total = Structure + Covering + Frame; // a missing share is spread over the others in proportion
	AddShare(Mix, Wall->Structure, Structure / Total);
	if (Roof)
	{
		AddShare(Mix, Roof->Covering, Covering / Total);
	}
	for (const FString& M : Pieces)
	{
		AddShare(Mix, M, Frame / Total / static_cast<float>(Pieces.Num()));
	}
	return Mix;
}

TArray<FMixPart> BuildingMix(const FTable& Table, const FString& BuildingId)
{
	TArray<FMixPart> Mix;
	const TArray<FConstruction>* Parts = Table.Parts.Find(BuildingId);
	if (Parts && !Parts->IsEmpty())
	{
		for (const FConstruction& Part : *Parts)
		{
			for (const FMixPart& P : RubbleMix(Table.Records, Part))
			{
				AddShare(Mix, P.Material, P.Share / static_cast<float>(Parts->Num()));
			}
		}
		return Mix;
	}
	const FConstruction* C = Table.Building(BuildingId);
	return C ? RubbleMix(Table.Records, *C) : Mix;
}

FString PickMaterial(TConstArrayView<FMixPart> Mix, float U)
{
	float Sum = 0.f;
	for (const FMixPart& P : Mix)
	{
		Sum += P.Share;
		if (U < Sum)
		{
			return P.Material;
		}
	}
	return Mix.IsEmpty() ? FString() : Mix.Last().Material;
}

TArray<FString> DustOrder(const FRecords& Records, const FConstruction& C)
{
	TArray<FString> Out;
	const FWall* Wall = Records.Walls.Find(StructureWall(Records, C));
	if (!Wall)
	{
		return Out;
	}
	FLook Look;
	for (const FString& M : {SkinAt(C, Records.AimHeightM), Wall->Structure})
	{
		if (!M.IsEmpty() && LookOf(M, Look) && Look.Dust.A > 0 && !Out.Contains(M))
		{
			Out.Add(M);
		}
	}
	return Out;
}

bool TimberRoofOrFloor(const FRecords& Records, const FConstruction& C)
{
	const auto Burns = [&](const FString& Material) {
		const FMaterialRecord* M = Records.Materials.Find(Material);
		return M && M->bBurns;
	};
	const FRoof* Roof = Records.Roofs.Find(C.Roof);
	const FFloor* Floor = Records.Floors.Find(C.Floors);
	return (Roof && Burns(Roof->Structure)) || (Floor && Burns(Floor->Structure));
}

bool LookOf(const FString& MaterialId, FLook& Out)
{
	for (const FLookRow& R : LookRows)
	{
		if (MaterialId == R.Id)
		{
			Out.Family = R.Family;
			Out.Tint = R.Tint;
			Out.Dust = R.Dust ? Hex(R.Dust) : FColor(0, 0, 0, 0);
			return true;
		}
	}
	return false;
}

FLinearColor BlockColour(const FString& MaterialId)
{
	FLook Look;
	if (!LookOf(MaterialId, Look))
	{
		return FLinearColor(0.2f, 0.18f, 0.16f); // the old rubble grey
	}
	return Look.Dust.A > 0 ? FLinearColor::FromSRGBColor(Look.Dust) * 0.6f : Look.Tint * 0.25f;
}

FString Describe(const FConstruction& C)
{
	const auto Or = [](const FString& S) { return S.IsEmpty() ? FString(TEXT("-")) : S; };
	FString Walls = Or(C.Walls);
	if (!C.UpperWalls.IsEmpty())
	{
		Walls += FString::Printf(TEXT(" / %s from %.1f m"), *C.UpperWalls, C.UpperFromM);
	}
	FString Skin = Or(C.Skin);
	if (!C.UpperSkin.IsEmpty())
	{
		Skin += FString::Printf(TEXT(" / %s"), *C.UpperSkin);
	}
	return FString::Printf(TEXT("walls %s, roof %s, floors %s, skin %s"), *Walls, *Or(C.Roof), *Or(C.Floors), *Skin);
}
} // namespace ContentionConstruction
