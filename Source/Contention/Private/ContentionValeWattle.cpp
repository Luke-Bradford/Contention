#include "ContentionValeWattle.h"

namespace ContentionValeWattle
{
namespace
{
// The kit's pieces (tools/art/court/wattle_release.json and wattle_cut.json without SM_; tools/unreal/test_vale_wattle.py checks
// this list against both).
const TCHAR* const Pieces[] = {
	TEXT("hedge_0"), TEXT("hedge_1"), TEXT("hedge_2"), TEXT("hedge_3"), TEXT("hedge_4"), TEXT("hedge_5"), TEXT("hedge_6"),
	TEXT("hedge_cut_0"), TEXT("hedge_cut_1"), TEXT("hedge_cut_2"),
};
const TCHAR* const CutPieces[] = {TEXT("hedge_cut_0"), TEXT("hedge_cut_1"), TEXT("hedge_cut_2")};

bool InKit(const FString& Name)
{
	for (const TCHAR* P : Pieces)
	{
		if (Name == P)
		{
			return true;
		}
	}
	return false;
}
} // namespace

FName KitName(FName DressingMesh)
{
	const FString N = DressingMesh.ToString();
	return InKit(N) ? FName(*(FString(Prefix) + N)) : NAME_None;
}

bool IsKit(FName Name)
{
	return Name.ToString().StartsWith(Prefix, ESearchCase::CaseSensitive);
}

bool IsSection(FName Mesh)
{
	FString N = Mesh.ToString();
	if (IsKit(Mesh))
	{
		N.RightChopInline(FCString::Strlen(Prefix));
	}
	return InKit(N) && !N.Contains(TEXT("_cut_"), ESearchCase::CaseSensitive);
}

FString MeshPath(FName KitName)
{
	if (!IsKit(KitName))
	{
		return FString();
	}
	const FString N = KitName.ToString().RightChop(FCString::Strlen(Prefix));
	return FString::Printf(TEXT("%s/SM_%s.SM_%s"), Folder, *N, *N);
}

FName CutPiece(FIntPoint Cell)
{
	// Map cells are never negative; the modulo is kept non-negative all the same.
	const int32 N = UE_ARRAY_COUNT(CutPieces);
	return FName(CutPieces[((Cell.X + 2 * Cell.Y) % N + N) % N]);
}

FName BreachMesh(FIntPoint Cell, bool bKitOn)
{
	const FName Piece = CutPiece(Cell);
	return bKitOn ? KitName(Piece) : Piece;
}
} // namespace ContentionValeWattle
