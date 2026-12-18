#pragma once

#include "CoreMinimal.h"

// Codex's burnt ruin (#1073, tools/art/court/RUIN_FIRE.md; the #1035 follow-up): the burnt materials on the ruin kit's pieces
// from fire stage 3, and the kit's real openings as the window fire's anchors. Pure rules over the compiled-in records of
// ruin_fire.json (ContentionRuinFireTable.inl, written by tools/unreal/ruin_fire_table.py). Cosmetic only: the sim decides the
// stages, the damage and the smoke (CLAUDE.md rule 3); nothing here is read back. Tested in ContentionRuinFireTests.cpp.
namespace ContentionRuinFire
{
// The lane's copies of Codex's six burnt materials (tools/unreal/setup_ruin_fire.py): M_BurntRuin_<family>[_Dust].
inline const TCHAR* const BurntRoot = TEXT("/Game/Environment/Ruins/Burnt");
// The scalar each burnt material instance reads for its cell of the lintel atlas (0: a piece with no entry).
inline const TCHAR* const TileParameter = TEXT("BurnTile");
// The residue materials' opacity scalar (copied from the original kit material when it has one).
inline const TCHAR* const DustOpacityParameter = TEXT("DustOpacity");

// An opening of a wall or breach piece, in the piece's own frame: XM along the wall from its pivot, ZM up from its foot (the clear
// centre of the hole), and the hole's approximate width and height (metres).
struct FOpening
{
	float XM = 0.f;
	float ZM = 0.f;
	float SpanWM = 0.f;
	float SpanHM = 0.f;
};

// A piece's record: its atlas tile (1..255) and its openings (none: a solid wall, which gets no window fire).
struct FPiece
{
	int32 Tile = 0;
	TConstArrayView<FOpening> Openings;
};

// The compiled table: the ruin_fire.json it was written from, and its size.
CONTENTION_API const TCHAR* IndexSha256();
CONTENTION_API int32 PieceCount();
CONTENTION_API int32 OpeningCount();

// The record of a run-14 piece id (r14_brick_breach_2m_a), or null: beams, roof bays, rubble, corners and other pieces have none.
CONTENTION_API const FPiece* FindPiece(FStringView PieceId);
// The piece id of a kit mesh's name (SM_<id>); the name itself when it has no SM_ prefix.
CONTENTION_API FStringView PieceIdOfMesh(FStringView MeshName);
// The tile a piece's burnt material reads: its record's, else 0.
CONTENTION_API int32 TileOf(FStringView PieceId);

// The burnt material for a kit slot whose material is M_Ruin_<family> or M_Ruin_<family>_Dust (family render, brick or stone):
// the object path of M_BurntRuin_<family>[_Dust] under BurntRoot, keeping the _Dust suffix on residue. Empty for any other
// material (the caller keeps its tint or flat fallback).
CONTENTION_API FString BurntMaterialPath(FStringView RuinMaterialName);

// Where the window fire stands in an opening (RUIN_FIRE.md, binding step 4), in the piece's local Unreal frame (cm; +X along the
// wall, +Y the exterior, +Z up): 5 cm inside the opening's clear centre, raised by a quarter of the opening's smaller dimension for
// smoke, lowered by it for the flame's base.
inline constexpr float RecessCm = 5.f;
inline constexpr float OffsetOfSmaller = 0.25f;
enum class EEmit : uint8
{
	Smoke,
	Flame
};
CONTENTION_API FVector OpeningLocalCm(const FOpening& Opening, EEmit Emit);

// An opening's window fire in the world: the smoke's and the flame base's points and the wall's outward unit normal, through the
// piece instance's world transform (its scale applied once to the points; the normal by the inverse transpose, so a negative Y
// scale turns it).
struct FAnchor
{
	FVector SmokeAt = FVector::ZeroVector;
	FVector FlameAt = FVector::ZeroVector;
	FVector Out = FVector::ZeroVector;
	// #1105: which opening it is (KitAnchors fills these): the group's index in the groups given, the instance's in its group, the
	// opening's in its piece's record (ruin_fire.json order, the slot Codex's M_Streak and payload address), and the instance's
	// world transform and the opening, for the fire volume inside it.
	int32 Group = INDEX_NONE;
	int32 Instance = INDEX_NONE;
	int32 Slot = INDEX_NONE;
	FTransform InstanceToWorld = FTransform::Identity;
	FOpening Opening;
};
CONTENTION_API FAnchor OpeningAnchor(const FOpening& Opening, const FTransform& InstanceToWorld);

// One drawn kit group: a piece id and the world transforms of its instances, in the order drawn.
struct FKitGroup
{
	FString PieceId;
	TArray<FTransform> Instances;
};
// The window fire anchors of a building's drawn kit: every opening of every instance of every group with a record, in group,
// instance and opening order (the order is the windows' ordinals). True when any group is a wall or breach piece with a record:
// the building's walls are the kit's, even when none of them has an opening (a solid wall gets no guessed window).
CONTENTION_API bool KitAnchors(TConstArrayView<FKitGroup> Groups, TArray<FAnchor>& Out);
} // namespace ContentionRuinFire
