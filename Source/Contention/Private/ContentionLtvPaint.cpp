#include "ContentionLtvPaint.h"

#include "ContentionUnitArt.h"

namespace
{
struct FLtvSheetRow
{
	const TCHAR* Unit;
	int32 Body;  // ContentionLtvPaint::EBody
	int32 Key;   // EKey
	int32 Shape; // ESkin: Whole, Broken, Bent
	FVector Corners[4];
};
#include "ContentionLtvPaintTable.inl"

// The sheet rows as quads, built once (the table is constant): per unit, indexed by body, key and shape, so a lookup on the
// redraw path is one map find and three array indices. A slot the table has no row for keeps bSet false.
struct FUnitSheets
{
	ContentionLtvPaint::FQuad Quads[static_cast<int32>(ContentionLtvPaint::EBody::Count)][ContentionLtvDoors::KeyCount]
								   [ContentionLtvDoors::ShapeCount];
	bool bSet[static_cast<int32>(ContentionLtvPaint::EBody::Count)][ContentionLtvDoors::KeyCount][ContentionLtvDoors::ShapeCount] = {};
};
struct FSheetIndex
{
	TMap<FString, FUnitSheets> Units; // by asset id (the table's unit names)
	FSheetIndex()
	{
		for (const FLtvSheetRow& R : GLtvSheets)
		{
			check(R.Body >= 0 && R.Body < static_cast<int32>(ContentionLtvPaint::EBody::Count) && R.Key >= 0
				&& R.Key < ContentionLtvDoors::KeyCount && R.Shape >= 0 && R.Shape < ContentionLtvDoors::ShapeCount);
			FUnitSheets& U = Units.FindOrAdd(R.Unit);
			U.Quads[R.Body][R.Key][R.Shape] = ContentionLtvPaint::FQuad{R.Corners[0], R.Corners[1], R.Corners[2], R.Corners[3]};
			U.bSet[R.Body][R.Key][R.Shape] = true;
		}
	}
};

const TCHAR* const PlateFolder = TEXT("/Game/Units/Vehicles/Plate13");
const TCHAR* const DentFolder = TEXT("/Game/Units/Vehicles/Dent");
} // namespace

float ContentionLtvPaint::Width(EKey Key)
{
	return Key == EKey::NegFront || Key == EKey::PosFront ? 160.f : 138.f;
}

bool ContentionLtvPaint::FQuad::IsValid() const
{
	const FVector E = C - A;
	const FVector First = FVector::CrossProduct(E, B - A), Second = FVector::CrossProduct(E, D - A);
	return !First.ContainsNaN() && !Second.ContainsNaN() && First.SizeSquared() > 1.0 && Second.SizeSquared() > 1.0;
}

FVector ContentionLtvPaint::FQuad::At(double U, double V) const
{
	return A + (C - A) * FMath::Min(U, V) + (U >= V ? (B - A) * (U - V) : (D - A) * (V - U));
}

const TCHAR* ContentionLtvPaint::TableSha256()
{
	return GLtvPaintSha256;
}

const ContentionLtvPaint::FQuad* ContentionLtvPaint::Sheet(const FString& UnitId, EBody Body, EKey Key, ESkin Shape)
{
	static const FSheetIndex Index;
	const int32 K = static_cast<int32>(Key), S = static_cast<int32>(Shape), B = static_cast<int32>(Body);
	if (K < 0 || K >= ContentionLtvDoors::KeyCount || S < 0 || S >= ContentionLtvDoors::ShapeCount || B < 0
		|| B >= static_cast<int32>(EBody::Count))
	{
		return nullptr;
	}
	const FUnitSheets* U = Index.Units.Find(ContentionUnitArt::AssetId(UnitId));
	return U && U->bSet[B][K][S] ? &U->Quads[B][K][S] : nullptr;
}

ContentionLtvPaint::FSlot ContentionLtvPaint::Project(const FQuad& Sheet, EKey Key, const FVector& Point, const FVector& Incoming,
	EFinish Finish, double RadiusCm)
{
	// Codex's project(), line for line: which half the point is on (by the shared diagonal a -> c), its plane, then U and V
	// across that half and the travel's direction in undeformed sheet cm.
	if (Point.ContainsNaN() || Incoming.ContainsNaN() || Incoming.SizeSquared() < 1.e-14 || !(RadiusCm >= 0.25 && RadiusCm <= 14.0)
		|| (Finish != EFinish::Scrape && Finish != EFinish::Penetration))
	{
		return {};
	}
	const FVector E = Sheet.C - Sheet.A, V = Point - Sheet.A;
	const bool bLower = FVector::DotProduct(FVector::CrossProduct(E, V), FVector::CrossProduct(E, Sheet.B - Sheet.A)) >= 0.0;
	const FVector F = (bLower ? Sheet.B : Sheet.D) - Sheet.A, N = FVector::CrossProduct(E, F);
	const double Area = N.SizeSquared();
	if (!(Area > 1.0 && FMath::Abs(FVector::DotProduct(N, V)) < PlaneToleranceCm * FMath::Sqrt(Area)))
	{
		return {};
	}
	const FVector Diag = FVector::CrossProduct(F, N) * (1.0 / Area), Edge = FVector::CrossProduct(N, E) * (1.0 / Area);
	const FVector DU = bLower ? Diag + Edge : Diag, DV = bLower ? Diag : Diag + Edge;
	const double U = FVector::DotProduct(DU, V), H = FVector::DotProduct(DV, V);
	if (!(U >= -0.00001 && U <= 1.00001 && H >= -0.00001 && H <= 1.00001))
	{
		return {};
	}
	const double X = FVector::DotProduct(DU, Incoming) * Width(Key), Y = FVector::DotProduct(DV, Incoming) * SheetHeightCm;
	const bool bNormal = X * X + Y * Y < 1.e-8 * Incoming.SizeSquared();
	if (bNormal && Finish == EFinish::Scrape)
	{
		return {}; // no travel direction along the metal
	}
	return {static_cast<float>(U), static_cast<float>(H), bNormal ? 0.f : static_cast<float>(FMath::Atan2(Y, X)),
		static_cast<float>(Finish == EFinish::Scrape ? -RadiusCm : RadiusCm)};
}

bool ContentionLtvPaint::FMarks::Add(const FSlot& Mark)
{
	if (Mark.Radius == 0.f)
	{
		return false;
	}
	int32 Vacancy = INDEX_NONE, OldestScrape = INDEX_NONE;
	for (int32 I = 0; I < 4; ++I)
	{
		if (Slots[I] == Mark)
		{
			return false;
		}
		if (Vacancy == INDEX_NONE && Slots[I].Radius == 0.f)
		{
			Vacancy = I;
		}
		if (OldestScrape == INDEX_NONE && Slots[I].Radius < 0.f)
		{
			OldestScrape = I;
		}
	}
	// A scrape is recycled before a pit; four pits are never healed for a scuff.
	if (Vacancy == INDEX_NONE && OldestScrape == INDEX_NONE && Mark.Radius < 0.f)
	{
		return false;
	}
	if (Vacancy != INDEX_NONE)
	{
		Slots[Vacancy] = Mark;
	}
	else
	{
		for (int32 I = OldestScrape != INDEX_NONE ? OldestScrape : 0; I < 3; ++I)
		{
			Slots[I] = Slots[I + 1];
		}
		Slots[3] = Mark;
	}
	return true;
}

bool ContentionLtvPaint::FHistory::RecordLocal(const FQuad* Driving, ESkin Current, ContentionLtvDoors::ESurface Surface, EKey Key,
	ESkin Observed, const FVector& Local, const FVector& Incoming, EFinish Finish, double RadiusCm, FSlot* Accepted)
{
	if (Accepted)
	{
		*Accepted = {};
	}
	const int32 K = static_cast<int32>(Key);
	if (!Driving || K < 0 || K >= ContentionLtvDoors::KeyCount || Surface != ContentionLtvDoors::ESurface::Plate || Current != Observed
		|| Observed == ESkin::Missing || !Driving->IsValid())
	{
		return false;
	}
	const FSlot Mark = Project(*Driving, Key, Local, Incoming, Finish, RadiusCm);
	if (!Doors[K].Add(Mark))
	{
		return false;
	}
	if (Accepted)
	{
		*Accepted = Mark;
	}
	return true;
}

bool ContentionLtvPaint::FHistory::Any() const
{
	for (const FMarks& Door : Doors)
	{
		for (const FSlot& S : Door.Slots)
		{
			if (S.Radius != 0.f)
			{
				return true;
			}
		}
	}
	return false;
}

ContentionLtvPaint::FPaintData ContentionLtvPaint::FHistory::Pack(const FQuad* Drawn, EKey Key) const
{
	FPaintData Out;
	const int32 K = static_cast<int32>(Key);
	if (!Drawn || K < 0 || K >= ContentionLtvDoors::KeyCount || !Drawn->IsValid())
	{
		return Out;
	}
	bool bMarked = false;
	for (const FSlot& S : Doors[K].Slots)
	{
		bMarked |= S.Radius != 0.f;
	}
	if (!bMarked)
	{
		return Out;
	}
	int32 I = 0;
	for (const FVector& P : {Drawn->A, Drawn->B, Drawn->C, Drawn->D})
	{
		Out.Values[I++] = static_cast<float>(P.X);
		Out.Values[I++] = static_cast<float>(P.Y);
		Out.Values[I++] = static_cast<float>(P.Z);
		++I; // W: the width on the first corner, set below
	}
	Out.Values[3] = Width(Key);
	for (const FSlot& S : Doors[K].Slots)
	{
		Out.Values[I++] = S.U;
		Out.Values[I++] = S.V;
		Out.Values[I++] = S.Angle;
		Out.Values[I++] = S.Radius;
	}
	return Out;
}

double ContentionLtvPaint::MarkRadiusCm(EFinish Finish, bool bHeavy)
{
	if (Finish == EFinish::Scrape)
	{
		return bHeavy ? 6.0 : 4.0;
	}
	return Finish == EFinish::Penetration ? (bHeavy ? 9.0 : 5.0) : 0.0;
}

bool ContentionLtvPaint::RecordHit(FHistory& History, const FString& UnitId, ContentionLtvDoors::EPose Pose,
	const ContentionLtvDoors::FContact& Contact, ESkin Was, const FVector& From, const FVector& To, bool bPenetration, bool bHeavy,
	FSlot* Accepted)
{
	if (Accepted)
	{
		*Accepted = {};
	}
	FVector Pin;
	FQuat Rotation;
	if (Contact.Surface != ContentionLtvDoors::ESurface::Plate || !ContentionLtvDoors::DoorMount(UnitId, Pose, Contact.Key, Pin, Rotation))
	{
		return false;
	}
	// DENTS.md 2: local = Rotation.UnrotateVector(Contact.Point - Pin), and the same inverse rotation on the travel.
	const EFinish Finish = bPenetration ? EFinish::Penetration : EFinish::Scrape;
	return History.RecordLocal(Sheet(UnitId, EBody::Driving, Contact.Key, Was), Was, Contact.Surface, Contact.Key, Was,
		Rotation.UnrotateVector(Contact.Point - Pin), Rotation.UnrotateVector(To - From), Finish, MarkRadiusCm(Finish, bHeavy), Accepted);
}

FString ContentionLtvPaint::PlateMaterialPath(const FString& UnitId, EBody Body)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	if (!Sheet(UnitId, Body, EKey::NegFront, ESkin::Whole))
	{
		return FString(); // not a unit with the kit
	}
	// adc_ltv -> adc; a wreck panel wears the char whatever its faction.
	const FString Side = Body == EBody::Driving ? U.Left(U.Find(TEXT("_"))) : FString(TEXT("char"));
	const FString Name = TEXT("M_Plate13_") + Side;
	return FString::Printf(TEXT("%s/%s.%s"), PlateFolder, *Name, *Name);
}

FString ContentionLtvPaint::DentInstancePath(const FString& UnitId, EBody Body, EKey Key)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	const TCHAR* K = ContentionLtvDoors::KeyName(Key);
	if (!K || !Sheet(UnitId, Body, Key, ESkin::Bent))
	{
		return FString();
	}
	static const TCHAR* const Bodies[] = {TEXT(""), TEXT("burnt_"), TEXT("disabled_"), TEXT("turret_off_")};
	// CREASE.md / DENTS.md: MI_ plus the mesh name without SM_ (SM_adc_ltv_burnt_neg_front_bent -> MI_adc_ltv_burnt_neg_front_bent).
	const FString Name = FString::Printf(TEXT("MI_%s_%s%s_bent"), *U, Bodies[static_cast<int32>(Body)], K);
	return FString::Printf(TEXT("%s/%s.%s"), DentFolder, *Name, *Name);
}
