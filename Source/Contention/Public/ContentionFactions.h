#pragma once

#include "CoreMinimal.h"

namespace simcore
{
struct DataTables;
struct LoadedScenario;
class World;
} // namespace simcore

// Faction look-ups for presentation (start zones #91, HUD #138). Colours come from data/factions.json "colour": the
// sim has no use for them, so they are read here, not by simcore.
namespace ContentionFactions
{
// data/factions.json -> faction id: colour. Empty (logged) if the file does not read.
CONTENTION_API TMap<FString, FLinearColor> LoadColours();

// The faction id each sim player fights for, indexed by player id: the scenario's sides when there is one, else the
// faction of the player's first typed squad (data/units.csv "faction"). Empty string: unknown.
CONTENTION_API TArray<FString> PlayerFactions(const simcore::World& World, const simcore::DataTables* Data,
	const simcore::LoadedScenario* Scenario);
} // namespace ContentionFactions
