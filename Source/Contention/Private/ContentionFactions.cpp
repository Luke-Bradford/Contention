#include "ContentionFactions.h"

#include "Contention.h"
#include "ContentionMapMesh.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace ContentionFactions
{
TMap<FString, FLinearColor> LoadColours()
{
	TMap<FString, FLinearColor> Out;
	const FString File = FPaths::Combine(FPaths::ProjectDir(), TEXT("data"), TEXT("factions.json"));
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *File)
		|| !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
	{
		UE_LOG(LogContention, Warning, TEXT("Factions: could not read %s; faction colours unknown"), *File);
		return Out;
	}
	const TArray<TSharedPtr<FJsonValue>>* Factions = nullptr;
	if (Root->TryGetArrayField(TEXT("factions"), Factions))
	{
		for (const TSharedPtr<FJsonValue>& Value : *Factions)
		{
			const TSharedPtr<FJsonObject>* Faction = nullptr;
			FString Id;
			FString Hex;
			FLinearColor Colour;
			if (Value->TryGetObject(Faction) && (*Faction)->TryGetStringField(TEXT("id"), Id)
				&& (*Faction)->TryGetStringField(TEXT("colour"), Hex) && ContentionMapMesh::ParseHexColour(Hex, Colour))
			{
				Out.Add(Id, Colour);
			}
		}
	}
	return Out;
}

TArray<FString> PlayerFactions(const simcore::World& World, const simcore::DataTables* Data,
	const simcore::LoadedScenario* Scenario)
{
	TArray<FString> Out;
	// First answer wins: the scenario's sides, then squads in index order.
	auto Set = [&Out](uint32 Player, const std::string& Faction) {
		if (Out.Num() <= static_cast<int32>(Player))
		{
			Out.SetNum(Player + 1);
		}
		if (Out[Player].IsEmpty())
		{
			Out[Player] = UTF8_TO_TCHAR(Faction.c_str());
		}
	};
	if (Scenario)
	{
		for (const simcore::ScenarioSide& Side : Scenario->sides)
		{
			Set(Side.player, Side.faction);
		}
	}
	for (const simcore::Squad& S : World.squads())
	{
		if (S.members.empty())
		{
			continue;
		}
		const uint32 Type = World.soldierUnitType(S.members[0]);
		if (Data && Type < Data->units.size())
		{
			Set(S.owner, Data->units[Type].faction);
		}
	}
	return Out;
}
} // namespace ContentionFactions
