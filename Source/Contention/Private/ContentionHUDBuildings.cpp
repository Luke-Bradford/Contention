// The building badge over each roof and the buildings debug overlay (#297, docs/design/buildings.md 13 and 19.11). Every
// number drawn is read from simcore (state, capacity, own men inside, holed faces); the roof point comes from the map's
// polygon and the drawn ground. Rules for the text and counts: ContentionBuildingHud.h.

#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "ContentionBuildingFire.h"
#include "ContentionBuildingHud.h"
#include "ContentionSections.h"
#include "ContentionCoords.h"
#include "ContentionFog.h"
#include "ContentionHUD.h"
#include "ContentionHudSettings.h"
#include "ContentionMapView.h"
#include "ContentionOrderSettings.h"
#include "ContentionOverlay.h"
#include "ContentionSimSubsystem.h"
#include "Engine/Canvas.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "simcore/world.h"

namespace
{
using ContentionCoords::CmPerMetre;
constexpr float BadgeScale = 1.7f;      // the badge is read from 150 m: larger than the cards' own text and glyphs
constexpr float AboveRoofM = 1.5f;      // the badge floats this far over the roof line
constexpr float CrackWidthPixels = 6.f; // one damage pip: a zigzag crack (reference px)
constexpr float CrackHeightPixels = 11.f;
constexpr float HoleSizePixels = 9.f;   // the holed-face mark: a dark diamond
constexpr float PartGapPixels = 3.f;
constexpr float PadPixels = 3.f;
constexpr float StrokePixels = 1.5f;
constexpr float OverlayHeightM = 5.f; // the debug line floats this far over the roof line: clear of the badge (AboveRoofM)
const FLinearColor White(1.f, 1.f, 1.f, 1.f);
const FLinearColor Backing(0.06f, 0.07f, 0.08f, 0.72f);
const FLinearColor HoleFill(0.f, 0.f, 0.f, 0.9f);
const FLinearColor HoleLine(1.f, 0.55f, 0.15f, 1.f);
const FLinearColor Dim(0.8f, 0.8f, 0.78f, 1.f);
// The badge's flame (building-fire.md 12, #1035): an orange flame with a yellow heart.
const FLinearColor FlameOuter(1.f, 0.38f, 0.06f, 1.f);
const FLinearColor FlameInner(1.f, 0.85f, 0.3f, 1.f);
constexpr float FlameWidthPixels = 9.f;
constexpr float FlameHeightPixels = 12.f;

FLinearColor Lin(const FColor& C)
{
	return FLinearColor::FromSRGBColor(C);
}

// Where the roof of Building is, in world space: the polygon's centre at its drawn ground plus its height.
bool RoofPoint(const UContentionSimSubsystem& Sim, uint32 Building, float AboveM, FVector& Out)
{
	const simcore::LoadedMap* Map = Sim.GetMap();
	const AContentionMapView* MapView = Sim.GetMapView();
	if (!Map || !MapView || Building >= Map->buildings.size() || Map->buildings[Building].polygon.empty())
	{
		return false;
	}
	const simcore::MapBuilding& B = Map->buildings[Building];
	FVector2f Centre(0.f);
	for (const simcore::MapPoint& P : B.polygon)
	{
		Centre += FVector2f(static_cast<float>(P.x), static_cast<float>(P.y));
	}
	Centre /= static_cast<float>(B.polygon.size());
	const float GroundM = MapView->DrawnGroundM(Centre.X, Centre.Y);
	Out = ContentionCoords::ToWorld(Centre.X, Centre.Y, (GroundM + static_cast<float>(B.heightM) + AboveM) * CmPerMetre);
	return true;
}

// Contention.BadgeTest: look-dev only, as Contention.BuildingState is for the models. Draws one building's badge as if it
// were in this state with these men inside, whatever the sim says (the server has no fight to make a 9/6 garrison on
// demand). Nothing reads it but the badge drawing below.
struct FForcedBadge
{
	int32 State = 0;
	int32 Inside = 0;
	int32 Capacity = 0;
	int32 Holed = 0;
};
TMap<uint32, FForcedBadge> GForcedBadges;

FAutoConsoleCommandWithWorldAndArgs BadgeTestCommand(TEXT("Contention.BadgeTest"),
	TEXT("Contention.BadgeTest <building> <state 0..4> <own men inside> <capacity> <holed faces> | <building> off | off: draw a "
		 "building's badge as if (look-dev); `off` clears one or all."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld*) {
		int32 B = 0;
		FForcedBadge F;
		if (Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			GForcedBadges.Reset();
		}
		else if (Args.Num() == 2 && Args[1] == TEXT("off") && LexTryParseString(B, *Args[0]) && B >= 0)
		{
			GForcedBadges.Remove(static_cast<uint32>(B));
		}
		else if (Args.Num() == 5 && LexTryParseString(B, *Args[0]) && LexTryParseString(F.State, *Args[1])
			&& LexTryParseString(F.Inside, *Args[2]) && LexTryParseString(F.Capacity, *Args[3]) && LexTryParseString(F.Holed, *Args[4])
			&& B >= 0 && F.State >= 0 && F.State <= ContentionBuildingHud::RuinState && F.Inside >= 0 && F.Capacity >= 0 && F.Holed >= 0)
		{
			GForcedBadges.Add(static_cast<uint32>(B), F);
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("usage: Contention.BadgeTest <building> <state 0..4> <inside> <capacity> <holed> | <building> off | off"));
		}
	}));

// The untenable age of Building's fire class in seconds (building_fire.<class>.untenable_s), 0 when it cannot burn.
int32 UntenableS(const simcore::World& World, const simcore::DataTables* Data, uint32 Building)
{
	const int32 Class = World.buildingFireClass(Building);
	if (!Data || !Data->combat || !Data->combat->buildingFire.enabled || Class <= 0
		|| Class > static_cast<int32>(simcore::kFireClassCount))
	{
		return 0;
	}
	return Data->combat->buildingFire.cls(static_cast<simcore::FireClass>(Class)).untenableS;
}

int32 HoledFaces(const simcore::World& World, uint32 Building)
{
	int32 N = 0;
	for (uint32 F = 0; F < World.buildingFaceCount(Building); ++F)
	{
		N += World.buildingFaceHoled(Building, F) ? 1 : 0;
	}
	return N;
}
} // namespace

void AContentionHUD::DrawBuildingBadges(const UContentionSimSubsystem& Sim)
{
	const simcore::World& World = *Sim.GetSim();
	const uint32 Count = static_cast<uint32>(World.buildingCount());
	if (Count == 0 || !Canvas)
	{
		return;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	// Men inside each building: one pass over the soldiers (a building holds one side, buildings.md 5.2). Our own count;
	// for the enemy only the men the local side spots, and who they are (an enemy building shows nothing until then).
	TArray<int32> OwnInside;
	TArray<int32> EnemySpotted;
	TArray<int32> EnemyPlayer;
	OwnInside.SetNumZeroed(static_cast<int32>(Count));
	EnemySpotted.SetNumZeroed(static_cast<int32>(Count));
	EnemyPlayer.Init(INDEX_NONE, static_cast<int32>(Count));
	for (uint32 I = 0; I < World.soldierCount(); ++I)
	{
		const std::optional<simcore::SoldierSlot> Slot = World.soldierSlot(I);
		if (!Slot || Slot->building >= Count)
		{
			continue;
		}
		const int32 B = static_cast<int32>(Slot->building);
		if (World.soldierOwner(I) == Local)
		{
			++OwnInside[B];
		}
		else if (ContentionFog::IsShown(World, Sim.GetFog(), Local, I))
		{
			++EnemySpotted[B];
			EnemyPlayer[B] = static_cast<int32>(World.soldierOwner(I));
		}
	}
	const float CrackW = Px(CrackWidthPixels * BadgeScale);
	const float CrackH = Px(CrackHeightPixels * BadgeScale);
	const float Hole = Px(HoleSizePixels * BadgeScale);
	const float Gap = Px(PartGapPixels * BadgeScale);
	const float Pad = Px(PadPixels * BadgeScale);
	const float Stroke = FMath::Max(1.f, Px(StrokePixels * BadgeScale));
	const float TextPx = HudSettings->TextPixels * BadgeScale;
	for (uint32 B = 0; B < Count; ++B)
	{
		int32 State = World.buildingState(B);
		int32 Inside = OwnInside[static_cast<int32>(B)];
		int32 Holed = HoledFaces(World, B);
		int32 Capacity = World.buildingCapacity(B);
		if (const FForcedBadge* Forced = GForcedBadges.Find(B))
		{
			State = Forced->State;
			Inside = Forced->Inside;
			Holed = Forced->Holed;
			Capacity = Forced->Capacity;
		}
		const ContentionBuildingHud::EMarker Marker = ContentionBuildingHud::MarkerOf(Inside, EnemySpotted[static_cast<int32>(B)]);
		const bool bEnemyMarker = Marker == ContentionBuildingHud::EMarker::EnemySpotted && State < ContentionBuildingHud::RuinState;
		// Fire (building-fire.md 12): a flame on a building on fire, seen by both sides like smoke (a burning ruin too: the
		// fire is news even where there is no door); on an own garrison's building the countdown to stage 2.
		const int32 FireStage = World.buildingFireStage(B);
		const bool bFlame = ContentionBuildingFire::ShowsFlame(FireStage);
		const FString Countdown = ContentionBuildingFire::ShowsCountdown(FireStage, Inside)
			? ContentionBuildingFire::CountdownText(ContentionBuildingFire::SecondsToUntenable(World.tick(), World.buildingFireTick(B),
				  UntenableS(World, Sim.GetData(), B), static_cast<int32>(simcore::kTicksPerSecond)))
			: FString();
		if (!ContentionBuildingHud::HasBadge(State, Inside, Holed) && !bEnemyMarker && !bFlame)
		{
			continue; // intact, empty and not burning, or a ruin that is not burning
		}
		FVector Roof;
		if (!RoofPoint(Sim, B, AboveRoofM, Roof))
		{
			continue;
		}
		const FVector S = Project(Roof, false);
		if (S.Z <= 0.f || S.X < 0.f || S.Y < 0.f || S.X > Canvas->ClipX || S.Y > Canvas->ClipY)
		{
			continue;
		}
		const int32 Pips = ContentionBuildingHud::PipCount(State);
		const bool bCount = Inside > 0;
		const FString CountText = bCount ? ContentionBuildingHud::CountText(Inside, Capacity) : FString();
		const FVector2D CountSize = bCount ? TextSizePx(CountText, TextPx) : FVector2D::ZeroVector;
		// Left to right: cracks, count, hole. The badge is centred over the roof point, its bottom on it.
		float Width = 2.f * Pad;
		int32 Parts = 0;
		if (Pips > 0)
		{
			Width += Pips * CrackW + (Pips - 1) * Gap;
			++Parts;
		}
		if (bCount)
		{
			Width += CountSize.X;
			++Parts;
		}
		if (Holed > 0)
		{
			Width += Hole;
			++Parts;
		}
		if (bEnemyMarker)
		{
			Width += Hole; // the marker's diamond: the enemy's colour, no count (fog of war)
			++Parts;
		}
		const float FlameW = Px(FlameWidthPixels * BadgeScale);
		const float FlameH = Px(FlameHeightPixels * BadgeScale);
		const FVector2D CountdownSize = Countdown.IsEmpty() ? FVector2D::ZeroVector : TextSizePx(Countdown, TextPx);
		if (bFlame)
		{
			Width += FlameW;
			++Parts;
		}
		if (!Countdown.IsEmpty())
		{
			Width += CountdownSize.X;
			++Parts;
		}
		Width += Gap * (Parts - 1);
		const float Height = FMath::Max(FMath::Max(CrackH, bFlame ? FlameH : 0.f), FMath::Max(static_cast<float>(FMath::Max(CountSize.Y, CountdownSize.Y)), Hole))
			+ 2.f * Pad;
		const float Left = S.X - Width * 0.5f;
		const float Top = S.Y - Height;
		DrawRect(Backing, Left, Top, Width, Height);
		// Faction colour (buildings.md 13): a bar along the top edge in the owner's colour, ours or the spotted enemy's.
		const int32 BadgeOwner = bCount ? static_cast<int32>(Local) : EnemyPlayer[static_cast<int32>(B)];
		if (BadgeOwner != INDEX_NONE)
		{
			DrawRect(PlayerColours.IsValidIndex(BadgeOwner) ? PlayerColours[BadgeOwner] : Lin(HudSettings->NoFactionColour), Left, Top, Width,
				FMath::Max(2.f, Px(3.f * BadgeScale)));
		}
		float X = Left + Pad;
		const float MidY = Top + Height * 0.5f;
		// The crack's colour rises with the state: yellow, orange, red (the squad state colours).
		const FLinearColor CrackColour = Lin(State >= 3 ? HudSettings->BrokenColour : State == 2 ? HudSettings->PinnedColour : HudSettings->SuppressedColour);
		for (int32 P = 0; P < Pips; ++P)
		{
			const TArray<FVector2D> Zig = {FVector2D(X + CrackW * 0.6f, MidY - CrackH * 0.5f), FVector2D(X + CrackW * 0.15f, MidY - CrackH * 0.15f),
				FVector2D(X + CrackW * 0.85f, MidY + CrackH * 0.15f), FVector2D(X + CrackW * 0.4f, MidY + CrackH * 0.5f)};
			DrawPolyline(Zig, CrackColour, Stroke, false);
			X += CrackW + Gap;
		}
		if (bCount)
		{
			const bool bOver = ContentionBuildingHud::IsOverCapacity(Inside, Capacity);
			DrawTextPx(CountText, X, MidY - CountSize.Y * 0.5f, TextPx, bOver ? Lin(HudSettings->EngageColour) : White);
			X += CountSize.X + Gap;
		}
		if (Holed > 0)
		{
			DrawDiamond(FBox2D(FVector2D(X, MidY - Hole * 0.5f), FVector2D(X + Hole, MidY + Hole * 0.5f)), HoleFill, HoleLine, Stroke);
			X += Hole + Gap;
		}
		if (bEnemyMarker)
		{
			const FLinearColor EnemyColour = PlayerColours.IsValidIndex(EnemyPlayer[static_cast<int32>(B)])
				? PlayerColours[EnemyPlayer[static_cast<int32>(B)]]
				: Lin(HudSettings->NoFactionColour);
			DrawDiamond(FBox2D(FVector2D(X, MidY - Hole * 0.5f), FVector2D(X + Hole, MidY + Hole * 0.5f)), EnemyColour, White, Stroke);
			X += Hole + Gap;
		}
		if (bFlame)
		{
			// A kite-shaped flame, point up, with a smaller yellow one in its lower part.
			auto Kite = [&](float KiteX, float KiteY, float W, float H, const FLinearColor& Colour) {
				const FVector2D Tip(KiteX + W * 0.5f, KiteY);
				const FVector2D L(KiteX, KiteY + H * 0.62f);
				const FVector2D R(KiteX + W, KiteY + H * 0.62f);
				const FVector2D Foot(KiteX + W * 0.5f, KiteY + H);
				for (const auto& [A, B2, C] : {TTuple<FVector2D, FVector2D, FVector2D>(Tip, L, R), TTuple<FVector2D, FVector2D, FVector2D>(L, Foot, R)})
				{
					FCanvasTriangleItem Tri(A, B2, C, GWhiteTexture);
					Tri.SetColor(Colour);
					Tri.BlendMode = SE_BLEND_Translucent;
					Canvas->DrawItem(Tri);
				}
			};
			const float FlameTop = MidY - FlameH * 0.5f;
			Kite(X, FlameTop, FlameW, FlameH, FlameOuter);
			Kite(X + FlameW * 0.25f, FlameTop + FlameH * 0.4f, FlameW * 0.5f, FlameH * 0.6f, FlameInner);
			X += FlameW + Gap;
		}
		if (!Countdown.IsEmpty())
		{
			DrawTextPx(Countdown, X, MidY - CountdownSize.Y * 0.5f, TextPx, Lin(HudSettings->EngageColour));
		}
	}
}

void AContentionHUD::DrawBuildingOverlay()
{
	const UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	const simcore::LoadedMap* Map = Sim && Sim->IsRunning() ? Sim->GetMap() : nullptr;
	if (!Map || !Sim->GetSim())
	{
		return;
	}
	const simcore::World& World = *Sim->GetSim();
	for (uint32 B = 0; B < World.buildingCount() && B < Map->buildings.size(); ++B)
	{
		FVector Roof;
		if (!RoofPoint(*Sim, B, OverlayHeightM, Roof))
		{
			continue;
		}
		const int32 State = World.buildingState(B);
		FString Line = ContentionBuildingHud::DebugLine(B, FString(UTF8_TO_TCHAR(Map->buildings[B].kind.c_str())),
			World.buildingDamage(B), World.buildingStructure(B), State);
		const FString Points = ContentionSections::DebugPoints(World, B); // WP / RP / FP (#852)
		if (!Points.IsEmpty())
		{
			Line += TEXT("  ") + Points;
		}
		// Fire (building-fire.md 12): fire points over the class's ignite_points, and the stage.
		const FString Fire = ContentionBuildingFire::DebugText(World.buildingFirePoints(B), World.buildingFireIgnitePoints(B),
			World.buildingFireStage(B));
		if (!Fire.IsEmpty())
		{
			Line += TEXT("  ") + Fire;
		}
		// Dim while untouched, then the badge's colours: yellow, orange, red; a ruin grey.
		const FLinearColor Colour = State == 0 ? Dim
			: State >= ContentionBuildingHud::RuinState ? FLinearColor(0.6f, 0.6f, 0.6f)
			: State >= 3 ? FLinearColor(1.f, 0.3f, 0.25f)
			: State == 2 ? FLinearColor(1.f, 0.55f, 0.15f)
					     : FLinearColor(1.f, 0.85f, 0.3f);
		DrawWorldText(Line, Roof, Colour);
	}
}
