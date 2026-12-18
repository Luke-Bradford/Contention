#include "ContentionRuinFire.h"

namespace
{
struct FRuinFirePieceRow
{
	const TCHAR* Id;
	int32 Tile;
	int32 First; // into GRuinFireOpenings
	int32 Count;
};
#include "ContentionRuinFireTable.inl"

// The table as records by id, made once.
const TMap<FString, ContentionRuinFire::FPiece>& Pieces()
{
	static const TMap<FString, ContentionRuinFire::FPiece> Map = [] {
		TMap<FString, ContentionRuinFire::FPiece> M;
		M.Reserve(UE_ARRAY_COUNT(GRuinFirePieces));
		for (const FRuinFirePieceRow& Row : GRuinFirePieces)
		{
			ContentionRuinFire::FPiece P;
			P.Tile = Row.Tile;
			P.Openings = Row.Count > 0 ? TConstArrayView<ContentionRuinFire::FOpening>(GRuinFireOpenings + Row.First, Row.Count)
									   : TConstArrayView<ContentionRuinFire::FOpening>();
			M.Add(Row.Id, P);
		}
		return M;
	}();
	return Map;
}
} // namespace

namespace ContentionRuinFire
{
const TCHAR* IndexSha256()
{
	return GRuinFireIndexSha256;
}

int32 PieceCount()
{
	return Pieces().Num();
}

int32 OpeningCount()
{
	return GRuinFireOpeningCount;
}

const FPiece* FindPiece(FStringView PieceId)
{
	// By the view's hash: FString and FStringView hash alike (case-insensitive), so no FString is made per lookup.
	return Pieces().FindByHash(GetTypeHash(PieceId), PieceId);
}

FStringView PieceIdOfMesh(FStringView MeshName)
{
	return MeshName.StartsWith(TEXT("SM_"), ESearchCase::CaseSensitive) ? MeshName.RightChop(3) : MeshName;
}

int32 TileOf(FStringView PieceId)
{
	const FPiece* P = FindPiece(PieceId);
	return P ? P->Tile : 0;
}

FString BurntMaterialPath(FStringView RuinMaterialName)
{
	static const FStringView Prefix = TEXT("M_Ruin_");
	static const FStringView Dust = TEXT("_Dust");
	if (!RuinMaterialName.StartsWith(Prefix, ESearchCase::CaseSensitive))
	{
		return FString();
	}
	FStringView Family = RuinMaterialName.RightChop(Prefix.Len());
	const bool bDust = Family.EndsWith(Dust, ESearchCase::CaseSensitive);
	if (bDust)
	{
		Family = Family.LeftChop(Dust.Len());
	}
	if (Family != TEXT("render") && Family != TEXT("brick") && Family != TEXT("stone"))
	{
		return FString();
	}
	const FString Name = FString::Printf(TEXT("M_BurntRuin_%.*s%s"), Family.Len(), Family.GetData(), bDust ? TEXT("_Dust") : TEXT(""));
	return FString::Printf(TEXT("%s/%s.%s"), BurntRoot, *Name, *Name);
}

FVector OpeningLocalCm(const FOpening& Opening, EEmit Emit)
{
	const float Shift = OffsetOfSmaller * FMath::Min(Opening.SpanWM, Opening.SpanHM) * (Emit == EEmit::Smoke ? 1.f : -1.f);
	return FVector(100.f * Opening.XM, -RecessCm, 100.f * (Opening.ZM + Shift));
}

FAnchor OpeningAnchor(const FOpening& Opening, const FTransform& InstanceToWorld)
{
	FAnchor A;
	A.SmokeAt = InstanceToWorld.TransformPosition(OpeningLocalCm(Opening, EEmit::Smoke));
	A.FlameAt = InstanceToWorld.TransformPosition(OpeningLocalCm(Opening, EEmit::Flame));
	// A normal goes through the inverse transpose: with the piece's axis scale that is (0, 1 / Sy, 0) turned by the rotation, so
	// only the sign of the Y scale matters (a piece mirrored across its wall faces the other way); X and Z scale leave it alone.
	const double Sy = InstanceToWorld.GetScale3D().Y;
	A.Out = InstanceToWorld.GetRotation().RotateVector(FVector(0.0, Sy < 0.0 ? -1.0 : 1.0, 0.0)).GetSafeNormal(); // unit even if the quat is not
	return A;
}

bool KitAnchors(TConstArrayView<FKitGroup> Groups, TArray<FAnchor>& Out)
{
	Out.Reset();
	bool bWalls = false;
	for (int32 Group = 0; Group < Groups.Num(); ++Group)
	{
		const FKitGroup& G = Groups[Group];
		const FPiece* P = FindPiece(G.PieceId);
		if (!P)
		{
			continue;
		}
		bWalls = true;
		for (int32 Instance = 0; Instance < G.Instances.Num(); ++Instance)
		{
			for (int32 Slot = 0; Slot < P->Openings.Num(); ++Slot)
			{
				FAnchor& A = Out.Add_GetRef(OpeningAnchor(P->Openings[Slot], G.Instances[Instance]));
				A.Group = Group;
				A.Instance = Instance;
				A.Slot = Slot;
				A.InstanceToWorld = G.Instances[Instance];
				A.Opening = P->Openings[Slot];
			}
		}
	}
	return bWalls;
}
} // namespace ContentionRuinFire
