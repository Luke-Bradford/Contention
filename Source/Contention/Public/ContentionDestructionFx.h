#pragma once

#include "CoreMinimal.h"

// The cosmetic layer of destruction (#616, docs/design/destruction.md 11, 16): the rules of what the presentation draws
// around the sim's own changes. Pure functions and small containers, tested; nothing here reads a mesh, a physics body
// or a render result back (CLAUDE.md rule 3), and nothing changes a sim result, a hash or the RNG.
namespace ContentionDestructionFx
{
// vfx.json -> destruction (docs/design/destruction.md 16). The defaults are the spec's, used when a key is missing.
struct FConfig
{
	int32 FiresLive = 12;
	int32 DebrisBodiesLive = 150;
	float DebrisLifeS = 6.f;
	int32 SwapsPerFrame = 32;
	int32 ChipsLive = 150;
	int32 ShakeSourcesLive = 8;
	float FoliageShakeM = 40.f;
	float FoliageShakeS = 1.5f;
	int32 TreeStripPoints = 20;
	float DestructionGpuMs = 1.f;
};
// Reads the "destruction" object of a vfx.json text. False (Error says why) when the text is no JSON object or the block is
// missing; Out keeps its defaults for any key the block lacks, and a key of the wrong type or range is an error.
bool ParseConfig(const FString& JsonText, FConfig& Out, FString& Error);
bool LoadConfig(FConfig& Out);

// A first-in first-out list with a cap: adding past it gives back what is evicted, oldest first (chips, live debris).
template <typename T>
struct TCapped
{
	TArray<T> Items;
	// Adds Item; every item pushed out by the cap is appended to Evicted (not cleared). A cap under 1 keeps nothing.
	void Add(const T& Item, int32 Cap, TArray<T>& Evicted)
	{
		Items.Add(Item);
		const int32 Over = Items.Num() - FMath::Max(0, Cap);
		if (Over > 0)
		{
			Evicted.Append(Items.GetData(), Over);
			Items.RemoveAt(0, Over, EAllowShrinking::No);
		}
	}
};

// Cosmetic swaps wait here and are applied SwapsPerFrame at a time, in the order they came ("swaps_per_frame": the rest
// queue). Rule swaps never come through here: they are drawn the frame the state changes.
template <typename T>
struct TSwapQueue
{
	TArray<T> Waiting;
	int32 Head = 0;
	void Push(const T& Item) { Waiting.Add(Item); }
	int32 Num() const { return Waiting.Num() - Head; }
	// Up to Max items, oldest first.
	void Take(int32 Max, TArray<T>& Out)
	{
		for (; Max > 0 && Head < Waiting.Num(); --Max)
		{
			Out.Add(Waiting[Head++]);
		}
		if (Head == Waiting.Num())
		{
			Waiting.Reset();
			Head = 0;
		}
		else if (Head > 256 && Head * 2 > Waiting.Num())
		{
			Waiting.RemoveAt(0, Head, EAllowShrinking::No);
			Head = 0;
		}
	}
};

// A 2 m section of a building face (destruction.md 11): one per facade cell of the face.
inline constexpr float SectionM = 2.f;

struct FSection
{
	int32 Face = -1;     // the polygon edge: from vertex Face to Face + 1, in the polygon's file order
	int32 Index = 0;     // along the face, 0 at its first vertex
	int32 Count = 1;     // sections on the face
	FVector2f CentreM;   // the section's middle on the wall line
	FVector2f AlongU;    // unit direction of the face (vertex Face toward Face + 1)
	float WidthM = 2.f;  // the section's length on the wall
	float DistanceM = 0.f; // how far the impact was from the face's wall line
	uint32 Key() const { return static_cast<uint32>(Face) * 4096u + static_cast<uint32>(Index); }
};

// How many sections a face of this length has: round(length / 2 m), at least 1.
int32 SectionCount(float FaceLengthM);

// The section nearest an impact at ImpactM (sim metres) on a building polygon: the face is the nearest edge by point-to-segment
// distance (ties: the lower index, destruction.md 8.1), then the section under the impact's projection on it. False when the
// polygon has under 3 points, or the impact is farther than MaxDistM from every edge (a blast far outside the building).
bool NearestSection(TConstArrayView<FVector2f> Polygon, FVector2f ImpactM, float MaxDistM, FSection& Out);

// The marks on a building's sections: 1 = windows out and scorch, 2 = a hole piece (destruction.md 11). A mark never falls.
struct FSectionMarks
{
	TMap<uint32, uint8> Level; // FSection::Key -> 1 or 2
	// Records one more impact on a section; returns its new level, or 0 when it was already at 2 (nothing new to draw).
	int32 Hit(uint32 Key);
	// Sets a section's mark to at least ToLevel (1 or 2): a face the sim holed is a hole whatever it was.
	void Raise(uint32 Key, int32 ToLevel);
};

// What a lone tree does under an impact (destruction.md 11): the forest points of the weapon against the strip threshold.
// 0 none, 1 stripped (>= threshold), 2 snapped (>= twice it). The sim's own tree states (TreeDamaged) are what the view draws;
// this is for the shake/dust cosmetics that follow it, and its test pins the threshold arithmetic.
int32 TreeLookFor(int32 ForestPoints, int32 StripPoints);

// Foliage shake: the tilt (degrees) of one plant at DistM from a blast, AgeS into a shake of DurationS, within RadiusM, for a
// plant that is Phase (radians) out of step with its neighbours. 0 outside the radius or the time. Falls linearly with both.
float ShakeTiltDeg(float DistM, float RadiusM, float AgeS, float DurationS, float Phase);

// Debris: how many Chaos bodies a change may add given the bodies alive and the cap; the rest of a burst is sprites.
int32 DebrisAllowed(int32 Wanted, int32 Alive, int32 Cap);
} // namespace ContentionDestructionFx
