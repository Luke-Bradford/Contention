#include "ContentionTread.h"

#include <cmath>
#include <cstdint>
#include <limits>

#include "Engine/Texture2D.h"
#include "HAL/PlatformTime.h"
#include "RenderUtils.h"
#include "TextureResource.h"

// Codex's headers as he ships them (tools/art/court, on this module's private include path: Contention.Build.cs).
#include "ride_contact.h"
#include "tread_field.h"

namespace ContentionTread
{
static_assert(TexelsPerM == CourtTread::density, "the window's density is the pages' (tread_contact.h)");
static_assert(PageTexels == CourtTread::pageSide, "a page is 16 m (tread_field.h)");
static_assert(MapTexels == CourtTread::Field<1>::side, "the field is Vale's 1 km (tread_field.h)");
static_assert(WindowTexels % PageTexels == 0 && WindowTexels <= MapTexels, "the window holds whole pages");
static_assert((WindowTexels >> (WindowMips - 1)) >= 1, "every mip has texels");
static_assert(sizeof(FColor) == 4, "BGRA8 texels");

namespace
{
constexpr int32 WindowPages = WindowTexels / PageTexels;

FColor Encode(const CourtTread::Ink& Ink)
{
	// TREAD.md 3: R = 255 - compression, G turned earth, B loose straw, A 255 (FColor's members are named, its memory is BGRA).
	return FColor(static_cast<uint8>(255 - Ink.pressure), Ink.earth, Ink.straw, 255);
}

CourtTread::Ground ToCourt(EBed Bed)
{
	switch (Bed)
	{
	case EBed::Turf: return CourtTread::Ground::turf;
	case EBed::Soil: return CourtTread::Ground::soil;
	case EBed::Paving: return CourtTread::Ground::paving;
	default: return CourtTread::Ground::none;
	}
}

// One Field<N> behind a plain interface, so Contention.TreadPages can choose the pool at run time (the limit is a template argument
// in tread_field.h).
struct IField
{
	virtual ~IField() = default;
	virtual void Write(int X, int Y, CourtTread::Ink Ink) = 0;
	virtual CourtTread::Ink Read(int X, int Y) const = 0;
	virtual int Count() const = 0;
	virtual const CourtTread::Page& PageAt(int K) const = 0;
	virtual void Clear() = 0;
	virtual int Limit() const = 0;
};
template <int N> struct TField final : IField
{
	CourtTread::Field<N> F;
	void Write(int X, int Y, CourtTread::Ink Ink) override { F(X, Y, Ink); }
	CourtTread::Ink Read(int X, int Y) const override { return F.read(X, Y); }
	int Count() const override { return F.count(); }
	const CourtTread::Page& PageAt(int K) const override { return F.page(K); }
	void Clear() override { F.clear(); }
	int Limit() const override { return N; }
};
TUniquePtr<IField> MakeField(int32 Budget)
{
	switch (Budget)
	{
	case 24: return MakeUnique<TField<24>>();
	case 48: return MakeUnique<TField<48>>();
	case 192: return MakeUnique<TField<192>>();
	default: return MakeUnique<TField<96>>();
	}
}

int64 TexelKey(int32 X, int32 Y)
{
	return (static_cast<int64>(Y) << 32) | static_cast<uint32>(X);
}
} // namespace

double BedWet(EBed Bed)
{
	return Bed == EBed::Turf ? 0.22 : Bed == EBed::Soil ? 0.47 : 0.0;
}

EBed BedFor(uint8 TerrainClass, bool bPloughed, bool bFeature)
{
	if (bFeature)
	{
		return EBed::None;
	}
	// simcore::TerrainClass: Open 0, Road 1, Track 2, Field 3, Forest 4, Urban 5, Water 6, Marsh 7 (static_assert in the battle view).
	switch (TerrainClass)
	{
	case 0: return EBed::Turf;
	case 1: return EBed::Paving;
	case 2: return EBed::Soil;
	case 3: return bPloughed ? EBed::Soil : EBed::Turf;
	case 4: return EBed::Soil;
	case 5: return EBed::Paving;
	default: return EBed::None;
	}
}

double MapYaw(float UnrealYawDeg)
{
	return -FMath::DegreesToRadians(static_cast<double>(UnrealYawDeg));
}

FQuat SeatRotation(float UnrealYawDeg, double PitchRad, double RollRad)
{
	const double Yaw = MapYaw(UnrealYawDeg);
	const double C = std::cos(Yaw), S = std::sin(Yaw);
	const double Cp = std::cos(PitchRad), Sp = std::sin(PitchRad);
	const double Cr = std::cos(RollRad), Sr = std::sin(RollRad);
	// ride_contact.h: a local point (x forward, y left, z up) is at forward x cp - (y sr + z cr) sp, left y cr - z sr, height
	// x sp + (y sr + z cr) cp; map = (c f - s l, s f + c l). Unreal world is (map x, -map y, up).
	const FVector Forward(C * Cp, -(S * Cp), Sp);
	const double F = -Cr * Sp, L = -Sr;
	const FVector Up(C * F - S * L, -(S * F + C * L), Cr * Cp);
	return FRotationMatrix::MakeFromXZ(Forward, Up).ToQuat();
}

bool Seat(double XM, double YM, double YawRad, FHeightFn Height, FSeat& Out)
{
	CourtRide::Rig Rig;
	if (!CourtRide::solve(CourtTread::Pose{XM, YM, YawRad}, CourtRide::Travel{}, [&Height](double X, double Y) { return Height(X, Y); }, Rig))
	{
		return false;
	}
	Out.HeightM = Rig.height;
	Out.PitchRad = Rig.pitch;
	Out.RollRad = Rig.roll;
	return true;
}

FVector BendScale(float Force)
{
	if (!(Force > BendFrom))
	{
		return FVector::OneVector;
	}
	const double F = FMath::Min(1.f, Force);
	return FVector(1.0 + 0.23 * F, 1.0 + 0.23 * F, 1.0 - 0.87 * F);
}

FBrush StrikeBrush(FVector2f PlantM, float Width, double XM, double YM, double YawRad)
{
	FBrush Out;
	const double DX = PlantM.X - XM, DY = PlantM.Y - YM;
	if (!(FMath::Abs(DX) <= 5.0 && FMath::Abs(DY) <= 5.0))
	{
		return Out;
	}
	const double C = std::cos(YawRad), S = std::sin(YawRad);
	const double Along = DX * C + DY * S, Side = DY * C - DX * S;
	// tread_grade.scrub_contact: the belly, grass (not woody) x 0.52 (reed_contact.crush).
	const double Clearance = std::hypot(FMath::Max(0.0, FMath::Abs(Along) - 3.32), FMath::Max(0.0, FMath::Abs(Side) - 1.92));
	const double Belly = 0.52 * FMath::Max(0.0, 1.0 - Clearance / 0.72);
	// strike_ground.bend: the projected belt.
	const double Reach = 0.12 + FMath::Min(0.89, 0.54 * static_cast<double>(Width));
	const double Outside = FMath::Max(FMath::Max(-2.98 - Along, Along - 2.79), FMath::Max(FMath::Abs(FMath::Abs(Side) - 1.49) - 0.282, 0.0));
	const double Belt = 1.0 - Outside / Reach;
	Out.Load = static_cast<float>(FMath::Clamp(FMath::Max(Belly, Belt), 0.0, 1.0));
	Out.HeadingRad = YawRad;
	return Out;
}

// The Strike functions use libm trig and floats freely: they shape what is drawn and nothing the sim reads (rule 3, ADR-0003).
float StrikeWheel(TFunctionRef<float(FVector2f AtM)> Pressure, FVector2f PlantM, float Width)
{
	float Wheel = Pressure(PlantM);
	const float R = FMath::Min(0.79f, 0.54f * Width);
	for (int32 K = 0; K < 8; ++K)
	{
		const double A = K * UE_DOUBLE_PI / 4.0;
		Wheel = FMath::Max(Wheel, 0.87f * Pressure(PlantM + FVector2f(static_cast<float>(R * std::cos(A)), static_cast<float>(R * std::sin(A)))));
	}
	return Wheel;
}

float StrikeLoad(float Wheel, float Brush)
{
	return FMath::Clamp(StrikeSod * FMath::Max(Wheel, Brush), 0.f, 1.f);
}

FVector StrikeScale(float Load)
{
	const double L = FMath::Clamp(static_cast<double>(Load), 0.0, 1.0);
	return FVector(1.0, 1.0 - 0.31 * L, 1.0 - 0.97 * L);
}

float StrikeDepthM(TFunctionRef<float(FVector2f AtM)> Pressure, FVector2f AtM)
{
	constexpr float D = 1.f / 32.f;
	const float C = (Pressure(AtM + FVector2f(-D, -D)) + Pressure(AtM + FVector2f(D, -D)) + Pressure(AtM + FVector2f(-D, D))
		+ Pressure(AtM + FVector2f(D, D))) / 4.f;
	return FMath::RoundToFloat(StrikeDepthMm * C) / 1000.f;
}

struct FLayer::FImpl
{
	// One texel under or behind a belt in the current visible stretch: the trail's ink there, the most support any fitted shoe gave it
	// in the stretch, and the support its ink was last written with. RIDE.md: ink is retained in proportion to the maximum support
	// over the observed drive (ride_bake.contact_mask); a live drive learns that maximum as the shoes pass, so ink laid at the raised
	// front of the run waits here until a shoe reaches it.
	struct FTexel
	{
		CourtTread::Ink Ink;
		uint8 Support = 0;
		uint8 Written = 0;
		bool bKept = false;
	};
	struct FTrack
	{
		CourtTread::Trail Trail;
		CourtRide::Travel Travel;
		CourtTread::Pose Last{};
		int64 LastTick = -1;
		bool bLast = false;
		bool bFitted = false;
		TMap<int64, FTexel> Ledger;
		TArray<int64> Touched;            // ledger texels whose ink or support grew this tick
		CourtTread::Pose PrunedAt{};       // where the ledger was last pruned
		bool bPruned = false;

		void Restart()
		{
			Travel = CourtRide::Travel{};
			bFitted = false;
			Ledger.Reset();
			Touched.Reset();
			bPruned = false;
		}
	};

	TUniquePtr<IField> Field;
	TMap<uint32, FTrack> Tracks;
	TArray<FIntPoint> SlotAt; // each page slot's SW corner (map texels) as last seen, to see reuse
	TSet<FIntPoint> Resident; // the corners SlotAt holds: a write anywhere else takes a page, perhaps the least recently used one
	FIntPoint Origin{(MapTexels - WindowTexels) / 2, (MapTexels - WindowTexels) / 2};
	TArray<FColor> Mip[WindowMips];
	FIntRect Dirty[WindowPages * WindowPages]; // level-0 window texels per window page; empty = clean
	bool Ink[WindowPages * WindowPages] = {}; // window pages that may hold a non-neutral texel (the rest are neutral)
	bool bAllDirty = true;
	TArray<FBox2f> Inked, Cleared;
	TMap<FIntPoint, FBox2f> InkBoxes; // #1285: per page (SW corner), the union of the texels written since TakeChanges
	TWeakObjectPtr<UTexture2D> Tex;
	FStats Stats;
	double TickSeconds = 0.0;

	explicit FImpl(int32 Budget) : Field(MakeField(Budget))
	{
		Stats.PageBudget = Field->Limit();
		SlotAt.Init(FIntPoint(-1, -1), Field->Limit());
		for (int32 L = 0; L < WindowMips; ++L)
		{
			const int32 Side = WindowTexels >> L;
			Mip[L].Init(Neutral, Side * Side);
		}
	}

	void MarkDirty(int32 WX, int32 WY)
	{
		FIntRect& R = Dirty[(WY / PageTexels) * WindowPages + WX / PageTexels];
		if (R.IsEmpty())
		{
			R = FIntRect(WX, WY, WX + 1, WY + 1);
		}
		else
		{
			R.Union(FIntRect(WX, WY, WX + 1, WY + 1));
		}
	}

	bool InWindow(int32 X, int32 Y) const
	{
		return X >= Origin.X && Y >= Origin.Y && X < Origin.X + WindowTexels && Y < Origin.Y + WindowTexels;
	}

	static FBox2f PageBox(FIntPoint SW)
	{
		const FVector2f Min(static_cast<float>(SW.X) / TexelsPerM, static_cast<float>(SW.Y) / TexelsPerM);
		return FBox2f(Min, Min + FVector2f(static_cast<float>(PageTexels) / TexelsPerM));
	}

	// Ink scaled by support (ride_bake.contact_mask) into the field, the window and the plants' list.
	void Retain(int64 Key, FTexel& T)
	{
		if (T.Support <= T.Written || !(T.Ink.pressure || T.Ink.earth || T.Ink.straw))
		{
			return;
		}
		const int32 S = T.Support;
		const auto Scale = [S](std::uint8_t V) { return static_cast<std::uint8_t>((V * S + 127) / 255); };
		const CourtTread::Ink Kept{Scale(T.Ink.pressure), Scale(T.Ink.earth), Scale(T.Ink.straw)};
		if (!T.bKept)
		{
			T.bKept = true;
			++Stats.KeptTexels;
		}
		T.Written = T.Support;
		if (!(Kept.pressure || Kept.earth || Kept.straw))
		{
			return;
		}
		const int32 X = static_cast<int32>(Key & 0xffffffff), Y = static_cast<int32>(Key >> 32);
		// The field's own page corner (tread_field.h: "p.x = x - x % pageSide;", PageTexels == pageSide by the static_assert above);
		// it takes no page off the map ("x >= 0 && y >= 0 && x < side && y < side"), so a write there never needs NoteReuse.
		const bool bNewPage = X >= 0 && Y >= 0 && X < MapTexels && Y < MapTexels
			&& !Resident.Contains(FIntPoint(X - X % PageTexels, Y - Y % PageTexels));
		Field->Write(X, Y, Kept); // the field keeps the strongest per channel: a later, better supported write only adds
		if (bNewPage)
		{
			// The write took a page, maybe over the least recently used one: settle that now, before any later write of this tick
			// can need the old page again (the old ground is cleared first; ink written back into it then stays).
			NoteReuse();
		}
		if (InWindow(X, Y))
		{
			const int32 WX = X - Origin.X, WY = Y - Origin.Y;
			Mip[0][WY * WindowTexels + WX] = Encode(Field->Read(X, Y));
			MarkDirty(WX, WY);
			Ink[(WY / PageTexels) * WindowPages + WX / PageTexels] = true;
		}
		const FVector2f AtM(static_cast<float>(X) / TexelsPerM, static_cast<float>(Y) / TexelsPerM);
		const FBox2f TexelBox(AtM, AtM + FVector2f(1.f / TexelsPerM));
		if (FBox2f* Box = InkBoxes.Find(FIntPoint(X - X % PageTexels, Y - Y % PageTexels)))
		{
			*Box += TexelBox;
		}
		else
		{
			InkBoxes.Add(FIntPoint(X - X % PageTexels, Y - Y % PageTexels), TexelBox);
		}
		if (Inked.IsEmpty() || !Inked.Last().IsInsideOrOn(AtM))
		{
			// One box per page touched (merged with the last one): the plants under it are looked at again.
			Inked.Add(PageBox(FIntPoint(X - X % PageTexels, Y - Y % PageTexels)));
		}
	}

	// A page slot that now holds another page: its old ground is undisturbed again (in the window and for the plants).
	void NoteReuse()
	{
		for (int32 K = 0; K < Field->Count(); ++K)
		{
			const CourtTread::Page& P = Field->PageAt(K);
			const FIntPoint SW(P.x, P.y);
			if (SlotAt[K] == SW)
			{
				continue;
			}
			if (SlotAt[K].X >= 0)
			{
				Resident.Remove(SlotAt[K]);
				++Stats.Evicted;
				Cleared.Add(PageBox(SlotAt[K]));
				const FIntPoint Old = SlotAt[K];
				if (InWindow(Old.X, Old.Y))
				{
					const int32 WX = Old.X - Origin.X, WY = Old.Y - Origin.Y;
					for (int32 J = 0; J < PageTexels; ++J)
					{
						FColor* Row = &Mip[0][(WY + J) * WindowTexels + WX];
						for (int32 I = 0; I < PageTexels; ++I)
						{
							Row[I] = Neutral;
						}
					}
					MarkDirty(WX, WY);
					MarkDirty(WX + PageTexels - 1, WY + PageTexels - 1);
				}
			}
			SlotAt[K] = SW;
			Resident.Add(SW);
		}
		Stats.PagesUsed = Field->Count();
	}

	// The window's level 0 again from the field (after a move or a clear). Only pages that held ink before or hold it now change, so
	// only they are cleared, filled and marked for upload: everything else is neutral on both sides of the move.
	void Repack()
	{
		const double Start = FPlatformTime::Seconds();
		bool Was[WindowPages * WindowPages];
		FMemory::Memcpy(Was, Ink, sizeof(Ink));
		for (int32 K = 0; K < WindowPages * WindowPages; ++K)
		{
			if (Was[K])
			{
				const int32 WX = (K % WindowPages) * PageTexels, WY = (K / WindowPages) * PageTexels;
				for (int32 J = 0; J < PageTexels; ++J)
				{
					FColor* Row = &Mip[0][(WY + J) * WindowTexels + WX];
					for (int32 I = 0; I < PageTexels; ++I)
					{
						Row[I] = Neutral;
					}
				}
				MarkDirty(WX, WY);
				MarkDirty(WX + PageTexels - 1, WY + PageTexels - 1);
			}
			Ink[K] = false;
		}
		for (int32 K = 0; K < Field->Count(); ++K)
		{
			const CourtTread::Page& P = Field->PageAt(K);
			if (!InWindow(P.x, P.y))
			{
				continue;
			}
			const int32 WX = P.x - Origin.X, WY = P.y - Origin.Y;
			for (int32 J = 0; J < PageTexels; ++J)
			{
				FColor* Row = &Mip[0][(WY + J) * WindowTexels + WX];
				const CourtTread::Ink* Src = &P.pixels[static_cast<size_t>(J) * PageTexels];
				for (int32 I = 0; I < PageTexels; ++I)
				{
					Row[I] = Encode(Src[I]);
				}
			}
			Ink[(WY / PageTexels) * WindowPages + WX / PageTexels] = true;
			MarkDirty(WX, WY);
			MarkDirty(WX + PageTexels - 1, WY + PageTexels - 1);
		}
		Stats.PackSeconds += FPlatformTime::Seconds() - Start;
	}

	// Level L (> 0) over Rect (texels of level L), each texel the mean of the four under it.
	void Downsample(int32 L, const FIntRect& Rect)
	{
		const int32 Side = WindowTexels >> L, Below = Side * 2;
		for (int32 Y = Rect.Min.Y; Y < Rect.Max.Y; ++Y)
		{
			for (int32 X = Rect.Min.X; X < Rect.Max.X; ++X)
			{
				const FColor* A = &Mip[L - 1][(2 * Y) * Below + 2 * X];
				const FColor* B = A + Below;
				FColor& Out = Mip[L][Y * Side + X];
				Out.R = static_cast<uint8>((A[0].R + A[1].R + B[0].R + B[1].R + 2) / 4);
				Out.G = static_cast<uint8>((A[0].G + A[1].G + B[0].G + B[1].G + 2) / 4);
				Out.B = static_cast<uint8>((A[0].B + A[1].B + B[0].B + B[1].B + 2) / 4);
				Out.A = 255;
			}
		}
	}

	// Level L's texels over a level-0 rectangle, rounded out: every texel with a changed texel under it.
	static FIntRect LevelRect(const FIntRect& R0, int32 L)
	{
		return FIntRect(R0.Min.X >> L, R0.Min.Y >> L, ((R0.Max.X - 1) >> L) + 1, ((R0.Max.Y - 1) >> L) + 1);
	}

	// Rebuilds the mips over everything changed since the last call ("rebuild mips before displaying", TREAD.md 3) and returns the
	// level-0 rectangles (the whole window after a repack), clean again.
	TArray<FIntRect> Refresh()
	{
		TArray<FIntRect> Rects;
		if (bAllDirty)
		{
			Rects.Add(FIntRect(0, 0, WindowTexels, WindowTexels));
		}
		else
		{
			for (const FIntRect& R : Dirty)
			{
				if (!R.IsEmpty())
				{
					Rects.Add(R);
				}
			}
		}
		bAllDirty = false;
		for (FIntRect& R : Dirty)
		{
			R = FIntRect();
		}
		for (const FIntRect& R0 : Rects)
		{
			for (int32 L = 1; L < WindowMips; ++L)
			{
				Downsample(L, LevelRect(R0, L));
			}
		}
		return Rects;
	}
};

FLayer::FLayer(int32 PageBudget) : Impl(MakeUnique<FImpl>(PageBudget)) {}
FLayer::~FLayer() = default;

int32 FLayer::PageBudget() const
{
	return Impl->Field->Limit();
}

void FLayer::Reset()
{
	FImpl& M = *Impl;
	for (int32 K = 0; K < M.Field->Count(); ++K)
	{
		const CourtTread::Page& P = M.Field->PageAt(K);
		M.Cleared.Add(FImpl::PageBox(FIntPoint(P.x, P.y)));
	}
	M.Field->Clear();
	M.SlotAt.Init(FIntPoint(-1, -1), M.Field->Limit());
	M.Resident.Reset();
	M.Tracks.Reset();
	M.Inked.Reset();
	M.InkBoxes.Reset();
	M.Stats.PagesUsed = 0;
	++M.Stats.Resets;
	M.Repack();
}

void FLayer::Observe(uint32 Key, int64 Tick, double XM, double YM, double YawRad, bool bVisible, FBedFn Bed, FHeightFn Height)
{
	FImpl& M = *Impl;
	const double Start = FPlatformTime::Seconds();
	++M.Stats.Observed;
	FImpl::FTrack& T = M.Tracks.FindOrAdd(Key);
	const CourtTread::Pose Pose{XM, YM, YawRad};
	if (!bVisible)
	{
		// Unseen: the trail, the travel and every pending texel go (TREAD.md 2: never reconstruct unseen movement).
		++M.Stats.Hidden;
		T.Trail.reset();
		T.Restart();
		T.bLast = false;
		const double Spent = FPlatformTime::Seconds() - Start;
		M.Stats.ObserveSeconds += Spent;
		M.TickSeconds += Spent;
		return;
	}
	// Each belt's travel from consecutive observed poses (ride.h: "start afresh after visibility cuts or seeks").
	if (T.bLast && Tick == T.LastTick + 1)
	{
		T.Travel.step(T.Last, Pose);
	}
	else
	{
		T.Restart();
	}
	const bool bMoved = !T.bLast || FMath::Abs(XM - T.Last.x) > 1e-3 || FMath::Abs(YM - T.Last.y) > 1e-3
		|| FMath::Abs(std::remainder(YawRad - T.Last.yaw, 2.0 * UE_DOUBLE_PI)) > 1e-4;
	T.Last = Pose;
	T.LastTick = Tick;
	T.bLast = true;

	// The trail's ink for this step joins the ledger (strongest per texel) and is retained as far as a shoe has supported it.
	const auto Sample = [&Bed](double X, double Y) {
		const EBed B = Bed(X, Y);
		return CourtTread::Bed{ToCourt(B), BedWet(B)};
	};
	bool bInked = false;
	double Lap = FPlatformTime::Seconds();
	const auto Split = [&Lap](double& Into) {
		const double Now = FPlatformTime::Seconds();
		Into += Now - Lap;
		Lap = Now;
	};
	T.Trail.advance(Tick, Pose, true, Sample, [&M, &T, &bInked](int X, int Y, CourtTread::Ink Ink) {
		FImpl::FTexel& Out = T.Ledger.FindOrAdd(TexelKey(X, Y));
		if (!(Out.Ink.pressure || Out.Ink.earth || Out.Ink.straw))
		{
			++M.Stats.InkTexels;
		}
		const bool bMore = Ink.pressure > Out.Ink.pressure || Ink.earth > Out.Ink.earth || Ink.straw > Out.Ink.straw;
		if (bMore)
		{
			Out.Ink.pressure = FMath::Max(Out.Ink.pressure, Ink.pressure);
			Out.Ink.earth = FMath::Max(Out.Ink.earth, Ink.earth);
			Out.Ink.straw = FMath::Max(Out.Ink.straw, Ink.straw);
			Out.Written = 0; // stronger ink: (re)write it at the support it has
			T.Touched.Add(TexelKey(X, Y));
		}
		bInked = true;
	});
	if (bInked)
	{
		++M.Stats.Printed;
	}
	Split(M.Stats.TrailSeconds);

	// Support at this pose: where a fitted shoe's sole is within reach of the drawn ground (ride_contact.h). Only a moved pose (or the
	// first of a stretch) changes it.
	if (bMoved || !T.bFitted)
	{
		CourtRide::Rig Rig;
		const auto Ground = [&Height](double X, double Y) { return Height(X, Y); };
		++M.Stats.Fits;
		if (CourtRide::solve(Pose, T.Travel, Ground, Rig))
		{
			T.bFitted = true;
			CourtRide::contacts(Pose, Rig, Ground, [&T](int X, int Y, std::uint8_t S) {
				FImpl::FTexel& Out = T.Ledger.FindOrAdd(TexelKey(X, Y));
				if (S > Out.Support)
				{
					Out.Support = S;
					T.Touched.Add(TexelKey(X, Y));
				}
			});
		}
		else
		{
			++M.Stats.FitsFailed;
		}
	}

	Split(M.Stats.SupportSeconds);
	// Write what gained ink or support this tick (the rest of the ledger is as it was written).
	for (const int64 K : T.Touched)
	{
		if (FImpl::FTexel* Texel = T.Ledger.Find(K))
		{
			M.Retain(K, *Texel);
		}
	}
	T.Touched.Reset();
	Split(M.Stats.RetainSeconds);
	// Forget texels the belts have left behind (outside the hull's footprint with a margin): no shoe of this stretch reaches them
	// again without new ink being laid. Pruned once the hull has gone a metre or turned 0.2 rad since the last time.
	if (!T.bPruned || FMath::Square(XM - T.PrunedAt.x) + FMath::Square(YM - T.PrunedAt.y) > 1.0
		|| FMath::Abs(std::remainder(YawRad - T.PrunedAt.yaw, 2.0 * UE_DOUBLE_PI)) > 0.2)
	{
		const double C = std::cos(YawRad), S = std::sin(YawRad);
		constexpr double Behind = CourtTread::rear - 1.5, Ahead = CourtTread::front + 1.5, Side = CourtTread::halfGauge + 1.5;
		for (auto It = T.Ledger.CreateIterator(); It; ++It)
		{
			const double PX = (static_cast<int32>(It.Key() & 0xffffffff) + 0.5) / TexelsPerM - XM;
			const double PY = (static_cast<int32>(It.Key() >> 32) + 0.5) / TexelsPerM - YM;
			const double U = PX * C + PY * S, V = PY * C - PX * S;
			if (U < Behind || U > Ahead || FMath::Abs(V) > Side)
			{
				It.RemoveCurrent();
			}
		}
		T.PrunedAt = Pose;
		T.bPruned = true;
	}
	Split(M.Stats.PruneSeconds);
	const double Spent = FPlatformTime::Seconds() - Start;
	M.Stats.ObserveSeconds += Spent;
	M.TickSeconds += Spent;
}

void FLayer::EndTick()
{
	Impl->Stats.WorstTickMs = FMath::Max(Impl->Stats.WorstTickMs, Impl->TickSeconds * 1000.0);
	Impl->TickSeconds = 0.0;
}

bool FLayer::Recentre(FVector2f FocusM)
{
	FImpl& M = *Impl;
	if (!FMath::IsFinite(FocusM.X) || !FMath::IsFinite(FocusM.Y))
	{
		return false;
	}
	const FVector2f Centre = FVector2f(M.Origin) / TexelsPerM + FVector2f(WindowM * 0.5f);
	if (FMath::Abs(FocusM.X - Centre.X) <= RecentreM && FMath::Abs(FocusM.Y - Centre.Y) <= RecentreM)
	{
		return false;
	}
	// The page whose centre is nearest the focus becomes one of the window's four middle pages.
	const auto Snap = [](float M) {
		const int32 Page = FMath::RoundToInt32(M * TexelsPerM / PageTexels) - WindowPages / 2;
		return FMath::Clamp(Page * PageTexels, 0, MapTexels - WindowTexels);
	};
	const FIntPoint Origin(Snap(FocusM.X), Snap(FocusM.Y));
	if (Origin == M.Origin)
	{
		return false;
	}
	M.Origin = Origin;
	++M.Stats.Recentres;
	M.Repack();
	return true;
}

FLinearColor FLayer::Area() const
{
	return FLinearColor(static_cast<float>(Impl->Origin.X) / TexelsPerM, static_cast<float>(Impl->Origin.Y) / TexelsPerM, 1.f / WindowM, 0.f);
}

FIntPoint FLayer::WindowOrigin() const
{
	return Impl->Origin;
}

UTexture2D* FLayer::Texture(UObject* Outer)
{
	FImpl& M = *Impl;
	if (UTexture2D* Existing = M.Tex.Get())
	{
		return Existing;
	}
	M.Refresh(); // every level current before it goes up whole
	UTexture2D* Tex = NewObject<UTexture2D>(Outer ? Outer : GetTransientPackage(), NAME_None, RF_Transient);
	FTexturePlatformData* Data = new FTexturePlatformData();
	Data->SizeX = WindowTexels;
	Data->SizeY = WindowTexels;
	Data->PixelFormat = PF_B8G8R8A8;
	for (int32 L = 0; L < WindowMips; ++L)
	{
		const int32 Side = WindowTexels >> L;
		FTexture2DMipMap* Level = new FTexture2DMipMap(Side, Side, 1);
		Data->Mips.Add(Level);
		Level->BulkData.Lock(LOCK_READ_WRITE);
		void* Bytes = Level->BulkData.Realloc(static_cast<int64>(Side) * Side * sizeof(FColor));
		FMemory::Memcpy(Bytes, M.Mip[L].GetData(), static_cast<SIZE_T>(Side) * Side * sizeof(FColor));
		Level->BulkData.Unlock();
	}
	Tex->SetPlatformData(Data);
	Tex->SRGB = false; // linear data (TREAD.md 3)
	Tex->Filter = TF_Trilinear;
	Tex->AddressX = TA_Clamp;
	Tex->AddressY = TA_Clamp;
	Tex->NeverStream = true; // every mip stays resident
	Tex->UpdateResource();
	M.Tex = Tex;
	return Tex;
}

int64 FLayer::Upload()
{
	FImpl& M = *Impl;
	const double Start = FPlatformTime::Seconds();
	TArray<FIntRect> Rects = M.Refresh();
	UTexture2D* Tex = M.Tex.Get();
	if (!Tex)
	{
		Rects.Reset(); // the CPU levels are current; the texture takes them whole when it is made
	}
	int64 Bytes = 0;
	for (const FIntRect& R0 : Rects)
	{
		for (int32 L = 0; L < WindowMips; ++L)
		{
			const FIntRect R = FImpl::LevelRect(R0, L);
			const int32 Side = WindowTexels >> L, W = R.Width(), H = R.Height();
			const SIZE_T RowBytes = static_cast<SIZE_T>(W) * sizeof(FColor);
			// The render thread reads the copy later: it owns it and frees it with the region (UpdateTextureRegions' cleanup).
			uint8* Copy = static_cast<uint8*>(FMemory::Malloc(RowBytes * H));
			for (int32 Y = 0; Y < H; ++Y)
			{
				FMemory::Memcpy(Copy + RowBytes * Y, &M.Mip[L][(R.Min.Y + Y) * Side + R.Min.X], RowBytes);
			}
			FUpdateTextureRegion2D* Region = new FUpdateTextureRegion2D(R.Min.X, R.Min.Y, 0, 0, W, H);
			Tex->UpdateTextureRegions(L, 1, Region, static_cast<uint32>(RowBytes), sizeof(FColor), Copy,
				[](uint8* Data, const FUpdateTextureRegion2D* Regions) {
					FMemory::Free(Data);
					delete Regions;
				});
			Bytes += static_cast<int64>(RowBytes) * H;
			++M.Stats.Uploads;
		}
	}
	M.Stats.UploadBytes += Bytes;
	M.Stats.PackSeconds += FPlatformTime::Seconds() - Start;
	return Bytes;
}

float FLayer::Pressure(FVector2f AtM) const
{
	const IField& F = *Impl->Field;
	const int32 I = FMath::FloorToInt32(AtM.X * TexelsPerM), J = FMath::FloorToInt32(AtM.Y * TexelsPerM);
	static constexpr int32 Offsets[][2] = {{0, 0}, {0, 0}, {0, 0}, {-2, 0}, {2, 0}, {0, -2}, {0, 2}};
	int32 Sum = 0;
	for (const auto& O : Offsets)
	{
		Sum += F.Read(I + O[0], J + O[1]).pressure;
	}
	return FMath::Min(1.f, static_cast<float>(Sum) / (255.f * UE_ARRAY_COUNT(Offsets)) * 1.48f);
}

bool FLayer::HasPage(FVector2f AtM) const
{
	const int32 X = FMath::FloorToInt32(AtM.X * TexelsPerM), Y = FMath::FloorToInt32(AtM.Y * TexelsPerM);
	return X >= 0 && Y >= 0 && X < MapTexels && Y < MapTexels && Impl->Resident.Contains(FIntPoint(X - X % PageTexels, Y - Y % PageTexels));
}

void FLayer::TakeChanges(TArray<FBox2f>& OutInked, TArray<FBox2f>& OutCleared, TArray<FBox2f>* OutInk)
{
	OutInked = MoveTemp(Impl->Inked);
	OutCleared = MoveTemp(Impl->Cleared);
	Impl->Inked.Reset();
	Impl->Cleared.Reset();
	if (OutInk)
	{
		OutInk->Reset();
		for (const TPair<FIntPoint, FBox2f>& B : Impl->InkBoxes)
		{
			OutInk->Add(B.Value);
		}
	}
	Impl->InkBoxes.Reset();
}

const FStats& FLayer::Stats() const
{
	return Impl->Stats;
}

FColor FLayer::WindowTexel(int32 MapX, int32 MapY, int32 Level) const
{
	const FImpl& M = *Impl;
	if (Level < 0 || Level >= WindowMips || !M.InWindow(MapX, MapY))
	{
		return Neutral;
	}
	const int32 Side = WindowTexels >> Level;
	return M.Mip[Level][((MapY - M.Origin.Y) >> Level) * Side + ((MapX - M.Origin.X) >> Level)];
}

FColor FLayer::PageTexel(int32 MapX, int32 MapY) const
{
	return Encode(Impl->Field->Read(MapX, MapY));
}
} // namespace ContentionTread
