// Player HUD, part 1 (#138, docs/design/hud.md "U-HUD1"): squad icons, the selection panel, the order bar and the cursor
// text. Everything drawn here is read from simcore (positions only through the battle view) and the player
// controller's presentation state; nothing is sent back to the sim except through the controller's orders (CLAUDE.md
// rule 3). The rules (names, states, labels, declutter) are in ContentionHudModel.h, tested on their own.
//
// Not built yet, drawn as their defaults until the sim exposes them (each TODO names the issue):
// pace (#118), fire mode, focus and Engage (#119), fall back and Face (#120), ContactHalt (#118).
// Fog of war (#139, hud.md 8): enemy icons over spotted members only, and ghosts where lost squads were last seen.

#include "CanvasItem.h"
#include "Contention.h"
#include "ContentionArcs.h"
#include "ContentionBattleView.h"
#include "ContentionBreach.h"
#include "ContentionCameraPawn.h"
#include "ContentionCoords.h"
#include "ContentionCrossingHud.h"
#include "ContentionDrillHud.h"
#include "ContentionFactions.h"
#include "ContentionFog.h"
#include "ContentionHUD.h"
#include "ContentionHudSettings.h"
#include "ContentionOrderSettings.h"
#include "ContentionPlayerController.h"
#include "ContentionSimSubsystem.h"
#include "ContentionFireMission.h"
#include "ContentionSmoke.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "simcore/grid.h"
#include "simcore/world.h"

using namespace ContentionHud;

namespace
{
using ContentionCoords::CmPerMetre;
const FLinearColor White(1.f, 1.f, 1.f, 1.f);
const FLinearColor Shadow(0.f, 0.f, 0.f, 0.8f);
const FLinearColor EmptyPip(0.15f, 0.15f, 0.15f, 0.9f);
constexpr int32 OvalSegments = 16;
// Spacing inside the cards and bar (reference px). The sizes hud.md fixes, and the ones worth tuning, are in
// UContentionHudSettings; these and the stroke widths and glyph geometry below (1-5 px) only lay things out.
constexpr float CardPadPixels = 8.f;   // card edge to content, and text after a frame or strength bar
constexpr float CardRowPixels = 18.f;  // one text row on the big card
constexpr float SmallPadPixels = 6.f;  // small-card and summary padding, key-label gap
constexpr float ColumnGapPixels = 12.f; // between text columns on a line
constexpr int32 VehicleMarksTestShakenTicks = 140; // Contention.HudVehicleMarksTest: "Shaken 7 s"
constexpr int32 VehicleMarksTestMissileTicks = 80;  // and "Missile 4 s"
constexpr float VehicleMarkGapPixels = 5.f; // between a vehicle's damage signs (#151)
constexpr float ScreenFlashHz = 4.f;        // the SCREEN cloud's flash after a drill throw (#840)

// Look-dev only, as Contention.VfxTest is for the effects: which outcome a tank gets is the sim's roll, so a staged
// fight cannot promise all three signs in one frame. Nothing reads this but the drawing below.
TAutoConsoleVariable<int32> CVarVehicleMarksTest(TEXT("Contention.HudVehicleMarksTest"), 0,
	TEXT("1: draw every vehicle damage sign (missile warning, immobilised, gun out, shaken) on every own living vehicle, whatever the sim "
		 "says, to check how they look. 0 (default): the sim's state."));

// Look-dev and frame-time comparison only: 0 draws the tactical icons at every height, as before #330.
TAutoConsoleVariable<int32> CVarStrategicSymbols(TEXT("Contention.StrategicSymbols"), 1,
	TEXT("1 (default): from StrategicHeightMetres up squads are drawn as strategic symbols. 0: the tactical icons at every "
		 "height (to compare the two)."));

FLinearColor Lin(const FColor& C)
{
	return FLinearColor::FromSRGBColor(C);
}

FLinearColor WithAlpha(FLinearColor C, float A)
{
	C.A *= A;
	return C;
}

bool IsSuppressibleClass(const simcore::DataTables* Data, uint32 Type)
{
	// combat.md 4: infantry and engineers (and generic soldiers, which count as infantry) can be suppressed.
	if (!Data || Type >= Data->units.size())
	{
		return true;
	}
	const simcore::UnitClass C = Data->units[Type].unitClass;
	return C == simcore::UnitClass::Infantry || C == simcore::UnitClass::Engineer;
}

bool UsesCover(const simcore::DataTables* Data, uint32 Type)
{
	// formations.md 11.1: a seeker's class has uses_cover (generic soldiers count as infantry).
	if (!Data || !Data->combat)
	{
		return false; // no combat rules: nobody takes cover
	}
	if (Type != simcore::kNoUnitType && Type >= Data->units.size())
	{
		return false; // not a unit type we know
	}
	const simcore::UnitClass C =
		Type == simcore::kNoUnitType ? simcore::UnitClass::Infantry : Data->units[Type].unitClass;
	return Data->combat->classSight(C).usesCover;
}
} // namespace

// One own squad as the HUD shows it this frame.
struct AContentionHUD::FSquadView
{
	uint32 Index = 0;
	uint32 Owner = 0;
	uint32 Leader = simcore::kNoSoldier;
	bool bSelected = false;
	bool bHover = false;
	bool bVehicle = false;   // a one-member squad of a driving class: hp bar instead of pips
	int32 Living = 0;
	int32 Total = 0;
	int32 Wounded = 0;       // members wounded, not killed (drills.md 6, 10 H-5): hollow pips with a red cross
	float HpFraction = 1.f;  // vehicles: soldierHp / units.csv hp
	FVehicleMarks Marks;     // own living vehicles: immobilised, gun out, shaken (#151); missile warned (#388)
	FStateCounts Counts;
	ESquadState State = ESquadState::Ok;
	FOrderInputs Order;
	EFireMode FireMode = EFireMode::FireAtWill; // simcore::Squad::fireMode
	bool bEngaging = false;                     // simcore::Squad::focusSquad is set
	bool bUnderFire = false;
	ECoverPip CoverPip = ECoverPip::None;
	int32 InCover = 0;        // living seekers at cover rank 2 (heavy or hidden), while halted with a cover threat
	TArray<uint32> CoverDots; // those soldiers, for the close-band dots
	FVector Anchor = FVector::ZeroVector; // world, cm: where the icon's bottom centre sits
	uint32 UnitType = simcore::kNoUnitType;
	bool bEnemy = false; // an enemy squad with a spotted member: diamond, glyph and state only (hud.md 7.1)
	// Transport (transport.md 13, #402): a rider's mount state, carrier and men aboard; a carrier's seats and passengers.
	EMount Mount = EMount::None;
	uint32 Carrier = simcore::kNoSquad;
	int32 Aboard = 0;
	int32 Seats = 0;
	int32 Passengers = 0;
	// Engineers (engineers.md 13, #450): charges left, and the breach in hand (None, Approaching, Placing + its progress).
	bool bEngineer = false;
	uint32 Charges = 0;
	simcore::BreachState Breach = simcore::BreachState::None;
	uint32 BreachProgress = 0;
	uint32 BreachTicks = 0;
	// Smoke (combat.md 6.8, #197): what the squad carries and uses left, and a mortar section's smoke mission label.
	simcore::SmokeSource SmokeSource = simcore::SmokeSource::None;
	uint32 SmokeCharges = 0;
	FString MissionText;
	// Smoke on the move (drills.md 5, 10 H-7, #840): the option is on; the squad has a grenade to throw.
	bool bScreenOn = false;
	bool bGrenades = false;
	// Firing arcs (arcs.md 10 H-4, #930): a listed team's set-up ring (unset = none: unlisted or moving) and the panel's state line.
	TOptional<float> SetUpRing;
	FString SetUpLine;
};

namespace
{
EMount MountOf(simcore::MountState State)
{
	switch (State)
	{
	case simcore::MountState::Approaching:
	case simcore::MountState::Boarding:
		return EMount::Mounting;
	case simcore::MountState::Aboard:
		return EMount::Aboard;
	case simcore::MountState::Dismounting:
		return EMount::Dismounting;
	case simcore::MountState::None:
		break;
	}
	return EMount::None;
}
} // namespace

bool AContentionHUD::LoadHudSettings()
{
	if (!bHudSettingsChecked)
	{
		bHudSettingsChecked = true;
		const UContentionHudSettings* Config = GetDefault<UContentionHudSettings>();
		const FString Problem = Config->Validate();
		if (Problem.IsEmpty())
		{
			HudSettings = Config;
		}
		else
		{
			UE_LOG(LogContention, Error, TEXT("HUD: [/Script/Contention.ContentionHudSettings] in Config/DefaultGame.ini "
											  "is unusable (%s); no player HUD."),
				*Problem);
		}
	}
	return HudSettings != nullptr;
}

void AContentionHUD::RefreshIdentity(const UContentionSimSubsystem& Sim)
{
	if (IdentityBattle == Sim.GetBattleSerial() && Names.Num() == static_cast<int32>(Sim.GetSim()->squads().size()))
	{
		return;
	}
	// Once per battle (and again if squads were added): names in squad index order (hud.md 4).
	IdentityBattle = Sim.GetBattleSerial();
	const simcore::World& World = *Sim.GetSim();
	const simcore::DataTables* Data = Sim.GetData();
	TArray<FSquadKey> Keys;
	Glyphs.Reset();
	SymbolGlyphs.Reset();
	for (const simcore::Squad& S : World.squads())
	{
		const uint32 Type = S.members.empty() ? simcore::kNoUnitType : World.soldierUnitType(S.members[0]);
		const bool bTyped = Data && Type < Data->units.size();
		Keys.Add({S.owner, bTyped ? Type : simcore::kNoUnitType});
		Glyphs.Add(bTyped ? GlyphFor(Data->units[Type].unitClass, Data->units[Type].role)
						  : GlyphFor(simcore::UnitClass::Infantry, simcore::UnitRole::Rifle));
		SymbolGlyphs.Add(bTyped ? StrategicGlyphFor(Data->units[Type].unitClass, Data->units[Type].role)
								: StrategicGlyphFor(simcore::UnitClass::Infantry, simcore::UnitRole::Rifle));
	}
	Names = DisplayNames(Keys, [Data](uint32 Type) { return FString(UTF8_TO_TCHAR(Data->units[Type].name.c_str())); });

	const TMap<FString, FLinearColor> Colours = ContentionFactions::LoadColours();
	const TArray<FString> Factions = ContentionFactions::PlayerFactions(World, Data, Sim.GetScenario());
	PlayerColours.Reset();
	PlayerShortIds.Reset();
	for (const FString& Faction : Factions)
	{
		const FLinearColor* Colour = Colours.Find(Faction);
		PlayerColours.Add(Colour ? *Colour : Lin(HudSettings->NoFactionColour));
		PlayerShortIds.Add(Faction.ToUpper());
	}
}

void AContentionHUD::BuildSquadViews(const UContentionSimSubsystem& Sim, TArray<FSquadView>& Out) const
{
	const AContentionPlayerController* PC = Cast<AContentionPlayerController>(PlayerOwner);
	const AContentionBattleView* View = Sim.GetBattleView();
	const UContentionOrderSettings* Orders = GetDefault<UContentionOrderSettings>();
	const simcore::World& World = *Sim.GetSim();
	const simcore::DataTables* Data = Sim.GetData();
	const simcore::Tick Now = World.tick();
	const auto& Squads = World.squads();
	// The arrive radius the subsystem's World uses (it keeps WorldConfig's default; formations.md 11.7).
	const float ArriveRadius = static_cast<float>(simcore::WorldConfig{}.arriveRadius);
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		const simcore::Squad& S = Squads[Q];
		FVector LeaderAt;
		if (static_cast<int32>(S.owner) != Orders->LocalPlayer || S.leader == simcore::kNoSoldier || !View
			|| !View->GetSoldierLocation(S.leader, LeaderAt))
		{
			continue; // enemy icons: BuildEnemyViews; an all-dead squad is not drawn (T-HUD-2)
		}
		FSquadView V;
		V.Index = Q;
		V.Owner = S.owner;
		V.Leader = S.leader;
		V.bSelected = PC && PC->GetSelection().Contains(Q);
		V.bHover = PC && PC->GetHoverSquad() == static_cast<int32>(Q);
		V.Total = static_cast<int32>(S.members.size());
		V.UnitType = World.soldierUnitType(S.members[0]);
		V.bVehicle = S.members.size() == 1 && World.soldierIsVehicle(S.members[0]);
		const bool bHasCoverThreat = World.squadCoverThreat(Q).has_value();
		FCoverCounts Cover;
		int32 Inside = 0; // living men holding a slot in a building (buildings.md 13)
		for (uint32 M : S.members)
		{
			if (!World.soldierAlive(M))
			{
				V.Wounded += World.soldierWounded(M) ? 1 : 0;
				continue;
			}
			++V.Living;
			// drills.md 10 H-2: a member dragging a wounded man (the label also needs the squad halted).
			V.Order.bDragging = V.Order.bDragging || World.soldierDragging(M) != simcore::kNoSoldier;
			const bool bInside = World.soldierSlot(M).has_value();
			Inside += bInside ? 1 : 0;
			V.Aboard += World.soldierAboard(M) ? 1 : 0;
			if (IsSuppressibleClass(Data, World.soldierUnitType(M)))
			{
				++V.Counts.Living;
				const simcore::SuppressionState St = World.soldierSuppressionState(M);
				V.Counts.Pinned += St == simcore::SuppressionState::Pinned ? 1 : 0;
				V.Counts.Suppressed += St == simcore::SuppressionState::Suppressed ? 1 : 0;
			}
			const simcore::Tick ShotAt = Sim.GetLastShotAtTick(M);
			if (ShotAt != simcore::kNeverTick && Now - ShotAt <= static_cast<simcore::Tick>(HudSettings->UnderFireTicks))
			{
				V.bUnderFire = true;
			}
			// Taking cover (formations.md 11.7): a man still walking to his cover cell, and the ranks where they stand.
			if (const std::optional<simcore::CellXY> Cell = World.soldierCoverCell(M); Cell && !S.moving)
			{
				const simcore::Vec2 Centre =
					simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cell->x), static_cast<uint32>(Cell->y));
				const simcore::Vec2 Goal = World.soldierGoal(M);
				const simcore::Vec2 At = World.soldierPosition(M);
				if (IsWalkingToCover(FVector2f(At.x, At.y), FVector2f(Goal.x, Goal.y), FVector2f(Centre.x, Centre.y),
						ArriveRadius))
				{
					V.Order.bTakingCover = true;
				}
			}
			if (bHasCoverThreat && !S.moving && UsesCover(Data, World.soldierUnitType(M)))
			{
				++Cover.Seekers;
				const uint32 Rank = World.soldierCoverRank(M);
				Cover.Rank1 += Rank == 1 ? 1 : 0;
				if (Rank >= 2)
				{
					++Cover.Rank2;
					if (!bInside) // no close-band dots for men inside a building: their window is the cover (buildings.md 13)
					{
						V.CoverDots.Add(M);
					}
				}
			}
		}
		// Ranks against the last halt's threat mean nothing on the move: no pip, count or dots then.
		V.CoverPip = CoverPip(S.moving, bHasCoverThreat, Cover);
		V.InCover = Cover.Rank2;
		const simcore::SquadGarrison Garrison = World.squadGarrison(Q);
		if (Garrison.state == simcore::GarrisonState::Garrisoned)
		{
			V.CoverPip = ECoverPip::Filled; // a garrisoned squad is always in cover (buildings.md 13)
		}
		if (V.bVehicle && Data && V.UnitType < Data->units.size() && Data->units[V.UnitType].hp > 0)
		{
			V.HpFraction = FMath::Clamp(static_cast<float>(World.soldierHp(S.members[0]))
					/ static_cast<float>(Data->units[V.UnitType].hp), 0.f, 1.f);
		}
		if (V.bVehicle && World.soldierAlive(S.members[0]))
		{
			// The sim's own state (vehicles.md 8.5), read every frame: nothing is counted from the events.
			const uint32 M = S.members[0];
			V.Marks = {World.soldierImmobilised(M), World.soldierDisarmed(M), ShakenTicksLeft(Now, World.soldierShakenUntil(M)),
				View->GetMissileWarningTicks(M, Now)};
			if (CVarVehicleMarksTest.GetValueOnGameThread() != 0)
			{
				V.Marks = {true, true, VehicleMarksTestShakenTicks, VehicleMarksTestMissileTicks};
			}
		}
		V.State = SquadState(S.broken, V.Counts);
		const simcore::SquadMount Mount = World.squadMount(Q);
		V.Mount = MountOf(Mount.state);
		V.Carrier = Mount.carrier;
		V.Seats = static_cast<int32>(World.carrierSeats(Q));
		V.Passengers = V.Seats > 0 ? static_cast<int32>(World.carrierPassengers(Q)) : 0;
		V.bEngineer = Data && V.UnitType < Data->units.size() && Data->units[V.UnitType].role == simcore::UnitRole::Engineer;
		if (V.bEngineer)
		{
			const simcore::SquadBreach B = World.squadBreach(Q);
			V.Charges = World.squadCharges(Q);
			V.Breach = B.state;
			V.BreachProgress = B.progress;
			V.BreachTicks = B.placeTicks;
		}
		V.SmokeSource = S.smokeSource;
		V.SmokeCharges = S.smokeCharges;
		V.bScreenOn = World.squadScreenMoves(Q);
		V.bGrenades = S.smokeSource == simcore::SmokeSource::Grenade && S.smokeCharges > 0;
		V.Order.bReacting = World.squadReacting(Q);
		V.Order.BoundPhase = World.squadBoundPhase(Q);
		if (ContentionFireMission::IsIndirectSquad(World, Q) && !(S.missionActive && S.missionShell == simcore::Shell::Smoke))
		{
			// indirect-fire.md 9: Setting up / Ranging k/n / Firing N left / Firing blind N left / Holding.
			V.MissionText = ContentionFireMission::MissionLabel(ContentionFireMission::LabelInput(World, Q));
		}
		else if (S.missionActive && S.missionShell == simcore::Shell::Smoke && S.leader != simcore::kNoSoldier)
		{
			const simcore::HeWeaponRule* He = World.heRule(World.soldierWeapon(S.leader));
			V.MissionText = ContentionSmoke::MissionLabel(true, S.missionShell, S.hasRanging, S.rangedCount,
				He ? static_cast<uint32>(FMath::Max(0, He->adjustRounds)) : 0u, S.roundsLeft);
		}
		if (Data)
		{
			const simcore::SquadSetUp SetUp = World.squadSetUp(Q);
			const simcore::UnitArc Arc = World.unitArc(V.UnitType);
			const int32 TicksLeft = SetUp.endsAt > Now ? static_cast<int32>(SetUp.endsAt - Now) : 0;
			V.SetUpRing = ContentionArcs::RingFill(SetUp.state, TicksLeft, static_cast<float>(Arc.setupS), static_cast<float>(Arc.teardownS));
			V.SetUpLine = ContentionArcs::StateLine(SetUp.state, TicksLeft);
		}
		V.Order.bBroken = S.broken;
		V.Order.bMoving = S.moving;
		switch (Garrison.state)
		{
		case simcore::GarrisonState::Approaching:
		case simcore::GarrisonState::Entering:
			V.Order.Garrison = EGarrison::Entering;
			break;
		case simcore::GarrisonState::Garrisoned:
			V.Order.Garrison = EGarrison::Garrisoned;
			break;
		case simcore::GarrisonState::Exiting:
			V.Order.Garrison = EGarrison::Exiting;
			break;
		case simcore::GarrisonState::None:
			break;
		}
		V.Order.GarrisonInside = Inside;
		V.Order.GarrisonLiving = V.Living;
		if (const simcore::LoadedMap* Map = Sim.GetMap();
			Map && Garrison.state != simcore::GarrisonState::None && Garrison.building < Map->buildings.size())
		{
			V.Order.GarrisonKind = UTF8_TO_TCHAR(Map->buildings[Garrison.building].kind.c_str());
		}
		V.Order.Pace = PaceOf(S.pace);
		V.Order.bFallingBack = S.fallingBack;
		V.FireMode = FireModeOf(S.fireMode);
		V.bEngaging = S.focusSquad != simcore::kNoSquad;
		// TODO(#137): V.Order.TicksSinceContactHalt from the ContactHalt event.
		const float Up = V.bVehicle ? HudSettings->VehicleAnchorUpMetres : HudSettings->AnchorUpMetres;
		V.Anchor = LeaderAt + FVector(0.f, 0.f, Up * CmPerMetre);
		Out.Add(V);
	}
}

void AContentionHUD::BuildEnemyViews(const UContentionSimSubsystem& Sim, TArray<FSquadView>& Out) const
{
	// hud.md 7.1 and 8.1: one icon per enemy squad with a spotted living member, placed at, and stating, only what is
	// spotted. With fog off (Contention.Fog 0) every living enemy counts as spotted.
	const AContentionBattleView* View = Sim.GetBattleView();
	if (!View)
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const simcore::DataTables* Data = Sim.GetData();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const bool bFog = ContentionFog::IsFogOn();
	const auto& Squads = World.squads();
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		const simcore::Squad& S = Squads[Q];
		if (S.owner == Local || S.members.empty())
		{
			continue;
		}
		FSquadView V;
		V.Index = Q;
		V.Owner = S.owner;
		V.Leader = S.leader;
		V.bEnemy = true;
		V.UnitType = World.soldierUnitType(S.members[0]);
		V.bVehicle = S.members.size() == 1 && World.soldierIsVehicle(S.members[0]);
		FVector Sum = FVector::ZeroVector;
		int32 Seen = 0;
		for (uint32 M : S.members)
		{
			FVector Where;
			if (!World.soldierAlive(M) || (bFog && !World.spottedBy(Local, M)) || !View->GetSoldierLocation(M, Where))
			{
				continue;
			}
			Sum += Where;
			++Seen;
			if (IsSuppressibleClass(Data, World.soldierUnitType(M)))
			{
				++V.Counts.Living;
				const simcore::SuppressionState St = World.soldierSuppressionState(M);
				V.Counts.Pinned += St == simcore::SuppressionState::Pinned ? 1 : 0;
				V.Counts.Suppressed += St == simcore::SuppressionState::Suppressed ? 1 : 0;
			}
		}
		if (Seen == 0)
		{
			continue; // a ghost, if the side has seen it before (DrawGhosts)
		}
		V.Living = Seen;
		V.State = SquadState(S.broken, V.Counts);
		const float Up = V.bVehicle ? HudSettings->VehicleAnchorUpMetres : HudSettings->AnchorUpMetres;
		V.Anchor = Sum / static_cast<double>(Seen) + FVector(0.f, 0.f, Up * CmPerMetre);
		Out.Add(V);
	}
}

int32 AContentionHUD::PickEnemyIcon(FVector2D Pixel) const
{
	for (int32 I = EnemyIconHits.Num() - 1; I >= 0; --I)
	{
		if (EnemyIconHits[I].Rect.IsInside(Pixel))
		{
			return static_cast<int32>(EnemyIconHits[I].Hit.Squads[0]);
		}
	}
	return INDEX_NONE;
}

int32 AContentionHUD::PickGhost(FVector2D Pixel) const
{
	if (!HudSettings)
	{
		return INDEX_NONE;
	}
	// hud.md 6.3: within GhostPickPixels of a ghost's centre; the nearest wins, ties to the earlier (lower squad).
	return ContentionSelection::PickSquad(GhostHits, Pixel, Px(HudSettings->GhostPickPixels));
}

FContentionHudHit AContentionHUD::HitTest(FVector2D Pixel) const
{
	for (int32 I = Hits.Num() - 1; I >= 0; --I)
	{
		if (Hits[I].Rect.IsInside(Pixel))
		{
			return Hits[I].Hit;
		}
	}
	return {};
}

void AContentionHUD::DrawPlayerHud()
{
	Hits.Reset();
	EnemyIconHits.Reset();
	GhostHits.Reset();
	UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Canvas || !Sim || !Sim->IsRunning() || !Sim->GetBattleView() || !LoadHudSettings())
	{
		return;
	}
	Scale = Canvas->ClipY / HudSettings->ReferenceHeightPixels;
	RefreshIdentity(*Sim);
	TakeMatchEvents(*Sim);
	DrawPointMarkers(*Sim); // on the ground: under the icons
	DrawCrossingGround(*Sim); // the exit zone and the crossing marks (#1257): under the icons too
	DrawBuildingBadges(*Sim); // over the roofs: under the icons too
	TArray<FSquadView> Squads;
	BuildSquadViews(*Sim, Squads);
	DrawCoverDots(*Sim->GetBattleView(), Squads); // on the men: under the icons
	// Enemy views go only to the icons (declutter places own and enemy icons together); the panel and every other
	// consumer of Squads see own squads only.
	TArray<FSquadView> Icons = Squads;
	BuildEnemyViews(*Sim, Icons);
	const AContentionCameraPawn* Rts = PlayerOwner ? Cast<AContentionCameraPawn>(PlayerOwner->GetPawn()) : nullptr;
	bStrategic = Rts && CVarStrategicSymbols.GetValueOnGameThread() != 0 && IsStrategicZoom(Rts->GetHeightMetres(), HudSettings->StrategicHeightMetres);
	DrawDrillGround(*Sim); // wounded crosses and drag lines on the ground: under the icons (drills.md 10 H-8)
	DrawGhosts(*Sim); // faded, under the live icons
	if (bStrategic)
	{
		DrawSymbols(Icons);
	}
	else
	{
		DrawIcons(Icons);
	}
	DrawContactMarks(*Sim, Squads); // over the icons it points from (drills.md 10 H-3)
	DrawEngageLines(*Sim); // over the icons, under the panel
	DrawPanel(Squads);
	DrawVictory(*Sim); // top bar, toasts, banner: over everything else
	if (!Sim->IsMatchOver())
	{
		DrawCursorText(); // hud.md 9.3: cursor orders go once the match is over
	}
}

// --- Primitives ----------------------------------------------------------------------------------------------------

FVector2D AContentionHUD::TextSizePx(const FString& Text, float PxRef) const
{
	UFont* Font = GEngine->GetSmallFont();
	const float TextScale = Px(PxRef) / FMath::Max(1.f, Font->GetMaxCharHeight());
	float W = 0.f;
	float H = 0.f;
	const_cast<AContentionHUD*>(this)->GetTextSize(Text, W, H, Font, TextScale);
	return FVector2D(W, H);
}

float AContentionHUD::DrawTextPx(const FString& Text, float X, float Y, float PxRef, const FLinearColor& Colour)
{
	UFont* Font = GEngine->GetSmallFont();
	const float TextScale = Px(PxRef) / FMath::Max(1.f, Font->GetMaxCharHeight());
	DrawText(Text, WithAlpha(Shadow, Colour.A), X + 1.f, Y + 1.f, Font, TextScale); // readable over any ground
	DrawText(Text, Colour, X, Y, Font, TextScale);
	return TextSizePx(Text, PxRef).X;
}

void AContentionHUD::DrawBox(const FBox2D& R, const FLinearColor& Colour, float Thickness)
{
	DrawLine(R.Min.X, R.Min.Y, R.Max.X, R.Min.Y, Colour, Thickness);
	DrawLine(R.Max.X, R.Min.Y, R.Max.X, R.Max.Y, Colour, Thickness);
	DrawLine(R.Max.X, R.Max.Y, R.Min.X, R.Max.Y, Colour, Thickness);
	DrawLine(R.Min.X, R.Max.Y, R.Min.X, R.Min.Y, Colour, Thickness);
}

FLinearColor AContentionHUD::StateColour(ESquadState State) const
{
	switch (State)
	{
	case ESquadState::Suppressed:
		return Lin(HudSettings->SuppressedColour);
	case ESquadState::Pinned:
		return Lin(HudSettings->PinnedColour);
	case ESquadState::Broken:
		return Lin(HudSettings->BrokenColour);
	case ESquadState::Ok:
		break;
	}
	return White;
}

void AContentionHUD::DrawGlyph(const FGlyph& Glyph, const FBox2D& R, const FLinearColor& Colour)
{
	const float T = FMath::Max(1.f, Px(1.2f));
	const FVector2D C = R.GetCenter();
	const FVector2D E = R.GetExtent();
	auto Cross = [&](const FBox2D& B) {
		DrawLine(B.Min.X, B.Min.Y, B.Max.X, B.Max.Y, Colour, T);
		DrawLine(B.Min.X, B.Max.Y, B.Max.X, B.Min.Y, Colour, T);
	};
	auto Oval = [&](FVector2D Radius) {
		FVector2D Prev = C + FVector2D(Radius.X, 0.0);
		for (int32 I = 1; I <= OvalSegments; ++I)
		{
			const double A = 2.0 * PI * I / OvalSegments;
			const FVector2D Next = C + FVector2D(Radius.X * FMath::Cos(A), Radius.Y * FMath::Sin(A));
			DrawLine(Prev.X, Prev.Y, Next.X, Next.Y, Colour, T);
			Prev = Next;
		}
	};
	switch (Glyph.Kind)
	{
	case EGlyph::Infantry:
		Cross(R);
		break;
	case EGlyph::MachineGun:
	{
		Cross(R);
		const float D = Px(3.f);
		DrawRect(Colour, C.X - D * 0.5f, C.Y + E.Y * 0.45f - D * 0.5f, D, D);
		break;
	}
	case EGlyph::AntiTank:
		DrawLine(R.Min.X, R.Max.Y, C.X, R.Min.Y, Colour, T);
		DrawLine(C.X, R.Min.Y, R.Max.X, R.Max.Y, Colour, T);
		break;
	case EGlyph::Engineer:
		Cross(R);
		DrawLine(R.Min.X, R.Min.Y + Px(2.f), R.Max.X, R.Min.Y + Px(2.f), Colour, T);
		break;
	case EGlyph::Tracked:
		Oval(E * FVector2D(0.85, 0.6));
		break;
	case EGlyph::Armoured:
		Oval(E * FVector2D(0.85, 0.6));
		Cross(FBox2D(C - E * FVector2D(0.5, 0.4), C + E * FVector2D(0.5, 0.4)));
		break;
	case EGlyph::Recon:
		DrawLine(R.Min.X, R.Max.Y, R.Max.X, R.Min.Y, Colour, T);
		break;
	case EGlyph::Mortar:
	{
		Oval(FVector2D(E.Y * 0.8, E.Y * 0.8));
		const float D = Px(3.f);
		DrawRect(Colour, C.X - D * 0.5f, C.Y - D * 0.5f, D, D);
		break;
	}
	case EGlyph::Wheeled:
		Oval(E * FVector2D(0.85, 0.6));
		DrawLine(C.X - E.X * 0.85f, C.Y, C.X + E.X * 0.85f, C.Y, Colour, T);
		break;
	case EGlyph::Letter:
	{
		const FString Letter = FString::Chr(Glyph.Letter);
		const FVector2D Size = TextSizePx(Letter, HudSettings->TextPixels);
		DrawTextPx(Letter, C.X - Size.X * 0.5f, C.Y - Size.Y * 0.5f, HudSettings->TextPixels, Colour);
		break;
	}
	}
}

void AContentionHUD::DrawUnitFrame(const FBox2D& R, const FGlyph& Glyph, const FString& Short, const FLinearColor& Colour)
{
	const FVector2D Size = R.GetSize();
	DrawRect(WithAlpha(Colour, HudSettings->FrameOpacity), R.Min.X, R.Min.Y, Size.X, Size.Y);
	DrawBox(R, White, FMath::Max(1.f, Px(1.f)));
	const float Inset = Px(2.f);
	if (Short.IsEmpty())
	{
		DrawGlyph(Glyph, FBox2D(R.Min + Inset, R.Max - Inset), White);
		return;
	}
	// Glyph in the left square, the short label to its right (hud.md 7.1: "✕ 2").
	const float Square = Size.Y;
	DrawGlyph(Glyph, FBox2D(R.Min + Inset, FVector2D(R.Min.X + Square - Inset, R.Max.Y - Inset)), White);
	const FVector2D TextSize = TextSizePx(Short, HudSettings->TextPixels);
	const float LabelX = R.Min.X + Square + (Size.X - Square - TextSize.X) * 0.5f;
	DrawTextPx(Short, LabelX, R.Min.Y + (Size.Y - TextSize.Y) * 0.5f, HudSettings->TextPixels, White);
}

void AContentionHUD::DrawStrength(const FSquadView& Q, float CentreX, float Top, float PipScale)
{
	const FVector2D Bar = HudSettings->HpBarPixels * PipScale;
	auto DrawBar = [&](float Fraction) {
		const float W = Px(Bar.X);
		const float H = Px(Bar.Y);
		DrawRect(EmptyPip, CentreX - W * 0.5f, Top, W, H);
		DrawRect(White, CentreX - W * 0.5f, Top, W * Fraction, H);
	};
	if (Q.bVehicle)
	{
		DrawBar(Q.HpFraction);
		return;
	}
	if (Q.Total > HudSettings->MaxPips)
	{
		DrawBar(Q.Total > 0 ? static_cast<float>(Q.Living) / static_cast<float>(Q.Total) : 0.f);
		return;
	}
	const float W = Px(HudSettings->PipPixels.X * PipScale);
	const float H = Px(HudSettings->PipPixels.Y * PipScale);
	const float Gap = Px(HudSettings->PipGapPixels * PipScale);
	const float Span = Q.Total * W + FMath::Max(0, Q.Total - 1) * Gap;
	float X = CentreX - Span * 0.5f;
	// Filled first, then the wounded, then the dead: which member it was does not matter to the player, how many does.
	const FLinearColor Red = Lin(HudSettings->BrokenColour);
	for (const ContentionDrillHud::EPip Pip : ContentionDrillHud::PipList(Q.Total, Q.Living, Q.Wounded))
	{
		if (Pip == ContentionDrillHud::EPip::Wounded)
		{
			// drills.md 10 H-5: hollow, with a red cross (dead stay empty).
			DrawRect(EmptyPip, X, Top, W, H);
			DrawBox(FBox2D(FVector2D(X, Top), FVector2D(X + W, Top + H)), White, 1.f);
			const FVector2D C(X + W * 0.5f, Top + H * 0.5f);
			const float Arm = FMath::Max(1.f, FMath::Min(W, H) * 0.35f);
			DrawLine(C.X - Arm, C.Y, C.X + Arm, C.Y, Red, 1.f);
			DrawLine(C.X, C.Y - Arm, C.X, C.Y + Arm, Red, 1.f);
		}
		else
		{
			DrawRect(Pip == ContentionDrillHud::EPip::Alive ? White : EmptyPip, X, Top, W, H);
		}
		X += W + Gap;
	}
}

void AContentionHUD::DrawStateGlyph(ESquadState State, FVector2D BottomCentre)
{
	const float Size = Px(HudSettings->StateGlyphPixels);
	const FLinearColor Colour = StateColour(State);
	const float T = FMath::Max(1.5f, Px(2.f));
	auto Chevron = [&](float Bottom) {
		const float H = Size * 0.4f;
		DrawLine(BottomCentre.X - Size * 0.5f, Bottom - H, BottomCentre.X, Bottom, Colour, T);
		DrawLine(BottomCentre.X, Bottom, BottomCentre.X + Size * 0.5f, Bottom - H, Colour, T);
	};
	switch (State)
	{
	case ESquadState::Ok:
		return;
	case ESquadState::Suppressed:
		Chevron(BottomCentre.Y);
		return;
	case ESquadState::Pinned:
		Chevron(BottomCentre.Y);
		Chevron(BottomCentre.Y - Size * 0.45f);
		return;
	case ESquadState::Broken:
	{
		// Flashes at BrokenFlashHz: on for the first half of each period.
		const float Phase = FMath::Frac(GetWorld()->GetRealTimeSeconds() * HudSettings->BrokenFlashHz);
		if (Phase >= 0.5f)
		{
			return;
		}
		FCanvasTriangleItem Tri(FVector2D(BottomCentre.X - Size * 0.6f, BottomCentre.Y),
			FVector2D(BottomCentre.X + Size * 0.6f, BottomCentre.Y), FVector2D(BottomCentre.X, BottomCentre.Y - Size * 1.1f),
			GWhiteTexture);
		Tri.SetColor(Colour);
		Canvas->DrawItem(Tri);
		const FVector2D Bang = TextSizePx(TEXT("!"), HudSettings->TextPixels);
		DrawTextPx(TEXT("!"), BottomCentre.X - Bang.X * 0.5f, BottomCentre.Y - Size * 0.95f, HudSettings->TextPixels,
			White);
		return;
	}
	}
}

void AContentionHUD::DrawVehicleMarks(const FVehicleMarks& Marks, FVector2D BottomCentre)
{
	if (!Marks.Any())
	{
		return;
	}
	const float Size = Px(HudSettings->StateGlyphPixels);
	const float Gap = Px(VehicleMarkGapPixels);
	const float T = FMath::Max(1.5f, Px(2.f));
	const int32 Count = (Marks.MissileTicks > 0 ? 1 : 0) + (Marks.bImmobilised ? 1 : 0) + (Marks.bDisarmed ? 1 : 0)
		+ (Marks.ShakenTicks > 0 ? 1 : 0);
	float X = BottomCentre.X - (Count * Size + (Count - 1) * Gap) * 0.5f; // left edge of the next sign
	const float Bottom = BottomCentre.Y;
	const float Top = Bottom - Size;
	const FLinearColor Lost = Lin(HudSettings->BrokenColour);
	// A dark plate behind each sign: it sits over the battlefield, where thin lines alone get lost.
	auto Plate = [&] {
		DrawRect(WithAlpha(Lin(HudSettings->PanelColour), 0.85f), X - 2.f, Top - 2.f, Size + 4.f, Size + 4.f);
	};
	auto Strike = [&] { DrawLine(X, Bottom, X + Size, Top, Lost, T); };
	if (Marks.MissileTicks > 0)
	{
		// The launch warning (#388, vehicles.md 10.6): an alarm triangle that pulses while the missile is in the air, the
		// way a broken squad's does. The card says how many seconds are left.
		Plate();
		const bool bOn = WarningLit(GetWorld()->GetRealTimeSeconds(), HudSettings->BrokenFlashHz);
		FCanvasTriangleItem Tri(FVector2D(X, Bottom), FVector2D(X + Size, Bottom), FVector2D(X + Size * 0.5f, Top), GWhiteTexture);
		Tri.SetColor(bOn ? Lost : WithAlpha(Lost, 0.45f));
		Canvas->DrawItem(Tri);
		const FVector2D Bang = TextSizePx(TEXT("!"), HudSettings->TextPixels);
		DrawTextPx(TEXT("!"), X + (Size - Bang.X) * 0.5f, Bottom - Bang.Y - Size * 0.05f, HudSettings->TextPixels, White);
		X += Size + Gap;
	}
	if (Marks.bImmobilised)
	{
		// A track seen from the side: a long loop with its wheels, struck out.
		Plate();
		const float Y0 = Top + Size * 0.35f;
		const float Y1 = Bottom - Size * 0.1f;
		DrawBox(FBox2D(FVector2D(X, Y0), FVector2D(X + Size, Y1)), White, 1.f);
		for (int32 Wheel = 0; Wheel < 3; ++Wheel)
		{
			const float Cx = X + Size * (0.2f + 0.3f * Wheel);
			DrawRect(White, Cx - 1.f, (Y0 + Y1) * 0.5f - 1.f, 2.f, 2.f);
		}
		Strike();
		X += Size + Gap;
	}
	if (Marks.bDisarmed)
	{
		// A gun seen from the side: the breech block and the barrel, struck out.
		Plate();
		const float Mid = Top + Size * 0.5f;
		DrawRect(White, X, Mid - Size * 0.18f, Size * 0.3f, Size * 0.36f);
		DrawLine(X + Size * 0.3f, Mid, X + Size, Mid, White, T);
		Strike();
		X += Size + Gap;
	}
	if (Marks.ShakenTicks > 0)
	{
		// A zigzag in the suppressed colour: it passes (vehicles.md 8.5: 10 s).
		Plate();
		const FLinearColor Colour = Lin(HudSettings->SuppressedColour);
		const float Mid = Top + Size * 0.5f;
		const float Step = Size / 4.f;
		for (int32 K = 0; K < 4; ++K)
		{
			const float Y0 = Mid + (K % 2 == 0 ? Size * 0.3f : -Size * 0.3f);
			DrawLine(X + Step * K, Y0, X + Step * (K + 1), 2.f * Mid - Y0, Colour, T);
		}
	}
}

// --- Icons (hud.md 7.1) --------------------------------------------------------------------------------------------

void AContentionHUD::DrawDiamond(const FBox2D& R, const FLinearColor& Fill, const FLinearColor& Line, float Thickness)
{
	const FVector2D C = R.GetCenter();
	const FVector2D Top(C.X, R.Min.Y);
	const FVector2D Right(R.Max.X, C.Y);
	const FVector2D Bottom(C.X, R.Max.Y);
	const FVector2D Left(R.Min.X, C.Y);
	if (Fill.A > 0.f)
	{
		for (const FVector2D& Tip : {Top, Bottom})
		{
			FCanvasTriangleItem Tri(Left, Right, Tip, GWhiteTexture);
			Tri.SetColor(Fill);
			Tri.BlendMode = SE_BLEND_Translucent;
			Canvas->DrawItem(Tri);
		}
	}
	// Each edge as a thin quad of translucent triangles: canvas lines draw opaque, and a ghost's outline must fade.
	const FVector2D Ring[] = {Top, Right, Bottom, Left, Top};
	for (int32 I = 0; I < 4; ++I)
	{
		const FVector2D A = Ring[I];
		const FVector2D B = Ring[I + 1];
		const FVector2D Side = (B - A).GetSafeNormal().GetRotated(90.0) * (Thickness * 0.5);
		for (const auto& [P0, P1, P2] : {TTuple<FVector2D, FVector2D, FVector2D>(A - Side, B - Side, B + Side),
				 TTuple<FVector2D, FVector2D, FVector2D>(A - Side, B + Side, A + Side)})
		{
			FCanvasTriangleItem Tri(P0, P1, P2, GWhiteTexture);
			Tri.SetColor(Line);
			Tri.BlendMode = SE_BLEND_Translucent;
			Canvas->DrawItem(Tri);
		}
	}
}

void AContentionHUD::DrawGhosts(const UContentionSimSubsystem& Sim)
{
	// hud.md 8.2: where each enemy squad the side has lost sight of was last seen, outline only, with "?", fading.
	// None with fog off: every living enemy has its icon then (the memory is still kept, for when fog comes back on).
	const AContentionBattleView* View = Sim.GetBattleView();
	const simcore::World& World = *Sim.GetSim();
	if (!View || !ContentionFog::IsFogOn())
	{
		return;
	}
	const ContentionFog::FGhostRules Rules = HudSettings->GetGhostRules();
	const FVector2D Frame = (bStrategic ? HudSettings->SymbolEnemyPixels : HudSettings->EnemyFramePixels) * Scale;
	const float Up = HudSettings->AnchorUpMetres * CmPerMetre;
	for (const ContentionFog::FGhost& G : Sim.GetFog().GetGhosts().GhostsAt(World.tick(), Rules))
	{
		const TOptional<float> Opacity = ContentionFog::GhostOpacity(World.tick() - G.LastSeenTick, Rules);
		const FVector S = Project(ContentionCoords::ToWorld(G.Where, View->GroundAt(G.Where) + Up), false);
		if (!Opacity.IsSet() || S.Z <= 0.f)
		{
			continue;
		}
		const FVector2D Bottom(S.X, S.Y);
		const FBox2D Rect(Bottom - FVector2D(Frame.X * 0.5, Frame.Y), Bottom + FVector2D(Frame.X * 0.5, 0.0));
		const FLinearColor Colour = PlayerColours.IsValidIndex(static_cast<int32>(World.squads()[G.Squad].owner))
			? PlayerColours[World.squads()[G.Squad].owner]
			: Lin(HudSettings->NoFactionColour);
		const FLinearColor Line = WithAlpha(Colour, *Opacity);
		const FVector2D C = Rect.GetCenter();
		if (bStrategic)
		{
			// campaign-battles.md 11: a ghost is a dashed frame, here with the unit's own glyph (the "?" is for the close view).
			DrawDashedFrame(Rect, true, Line, FMath::Max(1.f, Px(1.5f)));
			const FVector2D E = Rect.GetExtent() * 0.45;
			DrawGlyph(SymbolGlyphs[G.Squad], FBox2D(C - E, C + E), WithAlpha(White, *Opacity));
		}
		else
		{
			DrawDiamond(Rect, FLinearColor::Transparent, Line, FMath::Max(1.f, Px(1.5f)));
			const FVector2D Size = TextSizePx(TEXT("?"), HudSettings->TextPixels);
			DrawTextPx(TEXT("?"), C.X - Size.X * 0.5f, C.Y - Size.Y * 0.5f, HudSettings->TextPixels, WithAlpha(White, *Opacity));
		}
		GhostHits.Add({C, G.Squad});
	}
}

void AContentionHUD::DrawEngageLines(const UContentionSimSubsystem& Sim)
{
	// hud.md 7.3: a red line, 1.5 px, from the leader to the focus squad's enemy icon if it has one, else to its ghost
	// (dashed), else none (a focus on a squad the player never saw: the card still says "Engaging enemy").
	const AContentionPlayerController* PC = Cast<AContentionPlayerController>(PlayerOwner);
	const AContentionBattleView* View = Sim.GetBattleView();
	if (!PC || !View)
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const FLinearColor Red = Lin(HudSettings->BrokenColour);
	const float Thickness = FMath::Max(1.f, Px(1.5f));
	for (uint32 Q : PC->GetSelection())
	{
		FVector Leader;
		if (Q >= World.squads().size() || World.squads()[Q].focusSquad == simcore::kNoSquad
			|| World.squads()[Q].leader == simcore::kNoSoldier || !View->GetSoldierLocation(World.squads()[Q].leader, Leader))
		{
			continue;
		}
		const uint32 Focus = World.squads()[Q].focusSquad;
		const FVector From = Project(Leader, false);
		if (From.Z <= 0.f)
		{
			continue;
		}
		TOptional<FVector2D> To;
		bool bDashed = false;
		for (const FHitArea& Icon : EnemyIconHits)
		{
			if (Icon.Hit.Squads.Num() == 1 && Icon.Hit.Squads[0] == Focus)
			{
				To = Icon.Rect.GetCenter();
			}
		}
		if (!To)
		{
			for (const ContentionSelection::FScreenMark& Ghost : GhostHits)
			{
				if (Ghost.Squad == Focus)
				{
					To = Ghost.Pixel;
					bDashed = true;
				}
			}
		}
		if (To)
		{
			DrawScreenLine(FVector2D(From.X, From.Y), *To, Red, Thickness, bDashed ? Px(6.f) : 0.f, bDashed ? Px(4.f) : 0.f);
		}
	}
}

void AContentionHUD::DrawIcons(const TArray<FSquadView>& Squads)
{
	const FVector2D OwnFrame = HudSettings->IconFramePixels * Scale;
	const FVector2D EnemyFrame = HudSettings->EnemyFramePixels * Scale;
	TArray<FIconBox> Boxes;
	TArray<const FSquadView*> Shown;
	for (const FSquadView& Q : Squads)
	{
		if (Q.Mount == EMount::Aboard)
		{
			continue; // passengers are not drawn (transport.md 13): the card is how to reach them
		}
		const FVector S = Project(Q.Anchor, false);
		if (S.Z <= 0.f) // behind the camera
		{
			continue;
		}
		Boxes.Add({FVector2D(S.X, S.Y), Q.bEnemy ? EnemyFrame : OwnFrame, Q.bSelected, Q.Index});
		Shown.Add(&Q);
	}
	const TArray<FVector2D> At = Declutter(Boxes, Px(HudSettings->DeclutterGapPixels), HudSettings->DeclutterMaxMoves);
	for (int32 I = 0; I < Shown.Num(); ++I)
	{
		const FSquadView& Q = *Shown[I];
		const FVector2D Frame = Boxes[I].Size;
		const FVector2D Bottom = At[I];
		const FBox2D Rect(Bottom - FVector2D(Frame.X * 0.5, Frame.Y), Bottom + FVector2D(Frame.X * 0.5, 0.0));
		if (!Bottom.Equals(Boxes[I].Anchor, 0.5))
		{
			DrawLine(Bottom.X, Bottom.Y, Boxes[I].Anchor.X, Boxes[I].Anchor.Y, White, 1.f); // moved: tie it to its squad
		}
		const FLinearColor Colour =
			PlayerColours.IsValidIndex(static_cast<int32>(Q.Owner)) ? PlayerColours[Q.Owner] : Lin(HudSettings->NoFactionColour);
		if (Q.bEnemy)
		{
			// hud.md 7.1: diamond, glyph only (no number, no strength), state over the spotted members.
			DrawDiamond(Rect, WithAlpha(Colour, HudSettings->FrameOpacity), White, FMath::Max(1.f, Px(1.f)));
			const FVector2D C = Rect.GetCenter();
			const FVector2D E = Rect.GetExtent() * 0.45;
			DrawGlyph(Glyphs[Q.Index], FBox2D(C - E, C + E), White);
			DrawStateGlyph(Q.State, FVector2D(Bottom.X, Rect.Min.Y - Px(3.f)));
			FContentionHudHit Hit;
			Hit.Kind = FContentionHudHit::EKind::Icon;
			Hit.Squads = {Q.Index};
			EnemyIconHits.Add({Rect, Hit});
			continue;
		}
		DrawUnitFrame(Rect, Glyphs[Q.Index], Names[Q.Index].Short, Colour);
		if (Q.bSelected)
		{
			const float O = Px(2.f);
			DrawBox(FBox2D(Rect.Min - O, Rect.Max + O), SelectionGreen, Px(2.f));
		}
		if (Q.SetUpRing.IsSet())
		{
			DrawSetUpRing(Rect, Q.SetUpRing.GetValue(), Colour);
		}
		if (ReaimFlashUntil.IsValidIndex(static_cast<int32>(Q.Index)) && GetWorld()->GetRealTimeSeconds() < ReaimFlashUntil[Q.Index]
			&& FMath::Frac(GetWorld()->GetRealTimeSeconds() * 6.f) < 0.5f)
		{
			const float O = Px(5.f); // H-5: the icon flashes once the team turns to face its shooter
			DrawBox(FBox2D(Rect.Min - O, Rect.Max + O), White, Px(2.f));
		}
		if (Q.bUnderFire)
		{
			// Brackets either side of the frame: this squad is being shot at.
			const float Gap = Px(4.f);
			const float Arm = Px(3.f);
			const float T = FMath::Max(1.f, Px(1.5f));
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				const float X = Side < 0 ? Rect.Min.X - Gap : Rect.Max.X + Gap;
				DrawLine(X, Rect.Min.Y, X, Rect.Max.Y, White, T);
				DrawLine(X, Rect.Min.Y, X - Side * Arm, Rect.Min.Y, White, T);
				DrawLine(X, Rect.Max.Y, X - Side * Arm, Rect.Max.Y, White, T);
			}
		}
		DrawCoverPip(Q.CoverPip, FVector2D(Rect.Max.X + Px(7.f), Rect.GetCenter().Y)); // clear of the brackets
		if (Q.Order.BoundPhase != 0)
		{
			DrawBoundGlyph(FVector2D(Rect.Max.X + Px(17.f), Rect.GetCenter().Y)); // drills.md 10 H-4, right of the cover pip
		}
		if (Q.bScreenOn)
		{
			// drills.md 10 H-7: the SCREEN option's cloud, left of the frame and clear of the under-fire brackets.
			const float Now = GetWorld()->GetRealTimeSeconds();
			const bool bFlash = ScreenFlashUntil.IsValidIndex(static_cast<int32>(Q.Index)) && Now < ScreenFlashUntil[Q.Index];
			DrawScreenGlyph(FVector2D(Rect.Min.X - Px(7.f), Rect.GetCenter().Y), bFlash);
		}
		if (Q.Seats > 0)
		{
			// Own carriers only (enemy views never get here): aboard / seats on a chip of the owner's colour, left of the
			// frame and clear of the under-fire brackets.
			const FString Badge = SeatsBadge(Q.Passengers, Q.Seats);
			const FVector2D Size = TextSizePx(Badge, HudSettings->TextPixels);
			const float Pad = Px(2.f);
			const FVector2D Min(Rect.Min.X - Px(9.f) - Size.X - 2.f * Pad, Rect.GetCenter().Y - Size.Y * 0.5f - Pad);
			DrawRect(WithAlpha(Colour, HudSettings->FrameOpacity), Min.X, Min.Y, Size.X + 2.f * Pad, Size.Y + 2.f * Pad);
			DrawTextPx(Badge, Min.X + Pad, Min.Y + Pad, HudSettings->TextPixels, White);
		}
		DrawStrength(Q, Bottom.X, Bottom.Y + Px(2.f), 1.f);
		const float GlyphBottom = Rect.Min.Y - Px(3.f);
		DrawStateGlyph(Q.State, FVector2D(Bottom.X, GlyphBottom));
		DrawVehicleMarks(Q.Marks, FVector2D(Bottom.X, GlyphBottom)); // a vehicle has no state glyph: the same place
		if (Q.bHover)
		{
			DrawBox(FBox2D(Rect.Min - 1.f, Rect.Max + 1.f), White, 1.f);
			const FString& Name = Names[Q.Index].Name;
			const FVector2D Size = TextSizePx(Name, HudSettings->NamePixels);
			const float NameBottom = GlyphBottom
				- (Q.State == ESquadState::Ok && !Q.Marks.Any() ? 0.f : Px(HudSettings->StateGlyphPixels + 2.f));
			DrawTextPx(Name, Bottom.X - Size.X * 0.5f, NameBottom - Size.Y, HudSettings->NamePixels, White);
		}
		FContentionHudHit Hit;
		Hit.Kind = FContentionHudHit::EKind::Icon;
		Hit.Squads = {Q.Index};
		Hits.Add({Rect, Hit});
	}
}

void AContentionHUD::DrawDashedFrame(const FBox2D& Rect, bool bDiamond, const FLinearColor& Colour, float Thickness)
{
	const FVector2D C = Rect.GetCenter();
	const FVector2D Corners[4] = {FVector2D(Rect.Min.X, Rect.Min.Y), FVector2D(Rect.Max.X, Rect.Min.Y),
		FVector2D(Rect.Max.X, Rect.Max.Y), FVector2D(Rect.Min.X, Rect.Max.Y)};
	const FVector2D Diamond[4] = {FVector2D(C.X, Rect.Min.Y), FVector2D(Rect.Max.X, C.Y), FVector2D(C.X, Rect.Max.Y),
		FVector2D(Rect.Min.X, C.Y)};
	const FVector2D* Ring = bDiamond ? Diamond : Corners;
	const float Dash = Px(HudSettings->SymbolDashPixels);
	for (int32 I = 0; I < 4; ++I)
	{
		const FVector2D A = Ring[I];
		const FVector2D B = Ring[(I + 1) % 4];
		const float Length = static_cast<float>(FVector2D::Distance(A, B));
		const FVector2D Step = (B - A) / FMath::Max(Length, 1.f);
		for (float At = 0.f; At < Length; At += 2.f * Dash)
		{
			const FVector2D From = A + Step * At;
			const FVector2D To = A + Step * FMath::Min(At + Dash, Length);
			DrawLine(From.X, From.Y, To.X, To.Y, Colour, Thickness);
		}
	}
}

void AContentionHUD::DrawSymbols(const TArray<FSquadView>& Squads)
{
	// campaign-battles.md 11 (#330): own = rectangle, enemy = diamond, glyph by unit type, the men left as a number; symbols
	// of one side and type closer than SymbolMergePixels become one with "xN"; clicking a merged own one selects them all.
	// Every squad the player sees is here (own, spotted enemy, the ghosts in DrawGhosts): nothing is read from the picture.
	struct FShown
	{
		const FSquadView* Q;
		FVector2D Anchor;
	};
	TArray<FShown> Shown;
	TArray<FSymbolItem> Items;
	for (const FSquadView& Q : Squads)
	{
		if (Q.Mount == EMount::Aboard)
		{
			continue; // carried: the carrier's symbol stands for the group (transport.md 13)
		}
		const FVector S = Project(Q.Anchor, false);
		if (S.Z <= 0.f)
		{
			continue;
		}
		Shown.Add({&Q, FVector2D(S.X, S.Y)});
		Items.Add({FVector2D(S.X, S.Y), Q.bEnemy ? 1000u + Q.Owner : Q.Owner, Q.UnitType, Q.bSelected});
	}
	const TArray<TArray<int32>> Groups = MergeSymbols(Items, Px(HudSettings->SymbolMergePixels));

	TArray<FIconBox> Boxes;
	for (const TArray<int32>& G : Groups)
	{
		const FSquadView& First = *Shown[G[0]].Q;
		FVector2D Mean = FVector2D::ZeroVector;
		bool bSel = false;
		for (int32 I : G)
		{
			Mean += Shown[I].Anchor;
			bSel |= Shown[I].Q->bSelected;
		}
		Mean /= G.Num();
		const FVector2D Size = (First.bEnemy ? HudSettings->SymbolEnemyPixels : HudSettings->SymbolPixels) * Scale;
		// FIconBox wants the bottom centre: the symbol is centred on the anchor.
		Boxes.Add({Mean + FVector2D(0.0, Size.Y * 0.5), Size, bSel, First.Index});
	}
	const TArray<FVector2D> At = Declutter(Boxes, Px(HudSettings->DeclutterGapPixels), HudSettings->DeclutterMaxMoves);

	for (int32 K = 0; K < Groups.Num(); ++K)
	{
		const TArray<int32>& G = Groups[K];
		const FSquadView& First = *Shown[G[0]].Q;
		const FVector2D Size = Boxes[K].Size;
		const FBox2D Rect(At[K] - FVector2D(Size.X * 0.5, Size.Y), At[K] + FVector2D(Size.X * 0.5, 0.0));
		const FVector2D C = Rect.GetCenter();
		if (!At[K].Equals(Boxes[K].Anchor, 0.5))
		{
			DrawLine(C.X, C.Y, Boxes[K].Anchor.X, Boxes[K].Anchor.Y - Size.Y * 0.5f, White, 1.f); // moved: tie it to its squad
		}
		const FLinearColor Colour = PlayerColours.IsValidIndex(static_cast<int32>(First.Owner))
			? PlayerColours[First.Owner]
			: Lin(HudSettings->NoFactionColour);
		int32 Men = 0;
		bool bUnderFire = false;
		bool bHover = false;
		ESquadState Worst = ESquadState::Ok;
		TArray<uint32> Squad;
		for (int32 I : G)
		{
			const FSquadView& Q = *Shown[I].Q;
			Men += Q.Living;
			bUnderFire |= Q.bUnderFire;
			bHover |= Q.bHover;
			Worst = static_cast<uint8>(Q.State) > static_cast<uint8>(Worst) ? Q.State : Worst;
			Squad.Add(Q.Index);
		}
		// The number under the symbol: "x3" for a merge; else an own infantry squad's men left. A vehicle is one, and an enemy's strength is
		// not known to the player (hud.md 7.1).
		FString Label;
		if (G.Num() > 1)
		{
			Label = FString::Printf(TEXT("\u00D7%d"), G.Num());
		}
		else if (!First.bEnemy && !First.bVehicle)
		{
			Label = FString::FromInt(Men);
		}
		const FGlyph& Glyph = SymbolGlyphs[First.Index];
		if (!Label.IsEmpty())
		{
			// The number sits under the symbol, so the frame is all glyph: it is 28 px, not wide enough for both.
			const FVector2D Text = TextSizePx(Label, HudSettings->TextPixels);
			DrawTextPx(Label, C.X - Text.X * 0.5f, Rect.Max.Y + Px(1.f), HudSettings->TextPixels, White);
		}
		if (First.bEnemy)
		{
			DrawDiamond(Rect, WithAlpha(Colour, HudSettings->FrameOpacity), White, FMath::Max(1.f, Px(1.f)));
			const FVector2D E = Rect.GetExtent() * 0.4;
			DrawGlyph(Glyph, FBox2D(C - E, C + E), White);
			DrawStateGlyph(Worst, FVector2D(C.X, Rect.Min.Y - Px(3.f)));
			FContentionHudHit Hit;
			Hit.Kind = FContentionHudHit::EKind::Icon;
			Hit.Squads = {First.Index};
			EnemyIconHits.Add({Rect, Hit});
			continue;
		}
		DrawUnitFrame(Rect, Glyph, FString(), Colour);
		if (First.bSelected)
		{
			const float O = Px(2.f);
			DrawBox(FBox2D(Rect.Min - O, Rect.Max + O), SelectionGreen, Px(2.f));
		}
		if (bUnderFire)
		{
			const float Gap = Px(4.f);
			const float Arm = Px(3.f);
			const float T = FMath::Max(1.f, Px(1.5f));
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				const float X = Side < 0 ? Rect.Min.X - Gap : Rect.Max.X + Gap;
				DrawLine(X, Rect.Min.Y, X, Rect.Max.Y, White, T);
				DrawLine(X, Rect.Min.Y, X - Side * Arm, Rect.Min.Y, White, T);
				DrawLine(X, Rect.Max.Y, X - Side * Arm, Rect.Max.Y, White, T);
			}
		}
		DrawStateGlyph(Worst, FVector2D(C.X, Rect.Min.Y - Px(3.f)));
		if (bHover)
		{
			DrawBox(FBox2D(Rect.Min - 1.f, Rect.Max + 1.f), White, 1.f);
		}
		FContentionHudHit Hit;
		Hit.Kind = FContentionHudHit::EKind::Icon;
		Hit.Squads = Squad;
		Hits.Add({Rect, Hit});
	}
}

void AContentionHUD::DrawCoverPip(ECoverPip Pip, FVector2D LeftCentre)
{
	if (Pip == ECoverPip::None)
	{
		return;
	}
	// A shield: flat top, straight sides to just past half way, then a point at the bottom.
	const FVector2D Size = HudSettings->CoverPipPixels * Scale;
	const FVector2D TL(LeftCentre.X, LeftCentre.Y - Size.Y * 0.5);
	const FVector2D Outline[] = {TL, TL + FVector2D(Size.X, 0.0), TL + FVector2D(Size.X, Size.Y * 0.55),
		TL + FVector2D(Size.X * 0.5, Size.Y), TL + FVector2D(0.0, Size.Y * 0.55)};
	constexpr int32 N = UE_ARRAY_COUNT(Outline);
	if (Pip == ECoverPip::Filled)
	{
		const FVector2D Centre = TL + Size * FVector2D(0.5, 0.45);
		for (int32 I = 0; I < N; ++I)
		{
			FCanvasTriangleItem Tri(Centre, Outline[I], Outline[(I + 1) % N], GWhiteTexture);
			Tri.SetColor(White);
			Canvas->DrawItem(Tri);
		}
	}
	DrawPolyline(Outline, White, FMath::Max(1.f, Px(1.2f)), true);
}

void AContentionHUD::DrawCoverDots(const AContentionBattleView& View, const TArray<FSquadView>& Squads)
{
	// formations.md 11.7: only at the close band (the first band), where the player reads individual men.
	const AContentionCameraPawn* Camera = PlayerOwner ? Cast<AContentionCameraPawn>(PlayerOwner->GetPawn()) : nullptr;
	if (!Camera || Camera->GetBand() != 0)
	{
		return;
	}
	const float R = Px(HudSettings->CoverDotPixels) * 0.5f;
	for (const FSquadView& Q : Squads)
	{
		for (uint32 M : Q.CoverDots)
		{
			FVector Feet;
			if (!View.GetSoldierLocation(M, Feet))
			{
				continue;
			}
			const FVector S = Project(Feet, false);
			if (S.Z <= 0.f) // behind the camera
			{
				continue;
			}
			FCanvasNGonItem Dot(FVector2D(S.X, S.Y), FVector2D(R, R), 12, White);
			Canvas->DrawItem(Dot);
		}
	}
}

// --- Drills (drills.md 10, #840) ---------------------------------------------------------------------------------

void AContentionHUD::DrawDrillGround(const UContentionSimSubsystem& Sim)
{
	const AContentionBattleView* View = Sim.GetBattleView();
	if (!View)
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const ContentionFog::FFogMemory& Fog = Sim.GetFog();
	const AContentionCameraPawn* Camera = PlayerOwner ? Cast<AContentionCameraPawn>(PlayerOwner->GetPawn()) : nullptr;
	// H-5: the crosses at the close and tactical bands only (the strategic symbols carry the men as a number).
	const bool bCrosses = !bStrategic && (!Camera || Camera->GetBand() <= 1);
	const FLinearColor Red = Lin(HudSettings->BrokenColour);
	const float Arm = Px(2.f); // a 4 px cross
	const float T = FMath::Max(1.f, Px(1.5f));
	const uint32 Soldiers = static_cast<uint32>(World.soldierCount());
	if (!bStrategic)
	{
		DrawBoundMarks(Sim);
	}
	for (uint32 M = 0; M < Soldiers; ++M)
	{
		const bool bWounded = World.soldierWounded(M);
		const uint32 Dragged = World.soldierAlive(M) ? World.soldierDragging(M) : simcore::kNoSoldier;
		if ((!bWounded || !bCrosses) && Dragged == simcore::kNoSoldier)
		{
			continue;
		}
		FVector Feet;
		if (!ContentionFog::IsShown(World, Fog, Local, M) || !View->GetSoldierLocation(M, Feet))
		{
			continue; // an enemy the player is not shown (hud.md 8.1)
		}
		if (Dragged < Soldiers && ContentionFog::IsShown(World, Fog, Local, Dragged))
		{
			// H-6: the dragger and his wounded man share one 1 px white line on the ground.
			FVector Other;
			if (View->GetSoldierLocation(Dragged, Other))
			{
				DrawWorldLine(Feet, Other, White, 0.f, 0.f, 1.f);
			}
		}
		if (bWounded && bCrosses)
		{
			const FVector S = Project(Feet, false);
			if (S.Z > 0.f)
			{
				DrawLine(S.X - Arm, S.Y, S.X + Arm, S.Y, Red, T);
				DrawLine(S.X, S.Y - Arm, S.X, S.Y + Arm, Red, T);
			}
		}
	}
}

void AContentionHUD::DrawBoundMarks(const UContentionSimSubsystem& Sim)
{
	const AContentionBattleView* ViewPtr = Sim.GetBattleView();
	if (!ViewPtr)
	{
		return;
	}
	const AContentionBattleView& View = *ViewPtr;
	const simcore::World& World = *Sim.GetSim();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const ContentionFog::FFogMemory& Fog = Sim.GetFog();
	// drills.md 10 H-4, sim state only (soldierRushing, squadBoundPhase, squadCoverThreat): each rusher a 6 px white chevron on
	// the ground just ahead of his feet along his move (toward his goal); each man of the team on the ground an 8 px line
	// from his feet toward the squad's cover threat (his arc of fire). Both are drawn on the ground, never over the icon.
	constexpr float ChevronAheadMetres = 1.2f; // the chevron's apex, ahead of his feet
	constexpr float ChevronArmPx = 6.f;
	constexpr float ChevronSpreadDeg = 40.f; // each arm, either side of straight back
	constexpr float ArcLinePx = 8.f;
	const float T = FMath::Max(1.f, Px(1.f));
	const uint32 Soldiers = static_cast<uint32>(World.soldierCount());
	for (uint32 M = 0; M < Soldiers; ++M)
	{
		const uint32 Squad = World.soldierSquad(M);
		if (!World.soldierAlive(M) || Squad >= World.squads().size() || World.squadBoundPhase(Squad) == 0)
		{
			continue;
		}
		FVector Feet;
		if (!ContentionFog::IsShown(World, Fog, Local, M) || !View.GetSoldierLocation(M, Feet))
		{
			continue;
		}
		const simcore::Vec2 At = World.soldierPosition(M);
		const bool bRushing = World.soldierRushing(M);
		simcore::Vec2 Way{};
		if (bRushing)
		{
			Way = {World.soldierGoal(M).x - At.x, World.soldierGoal(M).y - At.y};
		}
		else if (const std::optional<simcore::Vec2> Q = World.squadCoverThreat(Squad))
		{
			Way = {Q->x - At.x, Q->y - At.y};
		}
		const FVector2f Dir = FVector2f(Way.x, Way.y).GetSafeNormal();
		if (Dir.IsNearlyZero())
		{
			continue;
		}
		// A metre step along the way (ContentionCoords: world y is the sim's -y), projected, gives the screen direction at any
		// camera.
		const FVector Ahead = Feet + FVector(Dir.X, -Dir.Y, 0.f) * ContentionCoords::CmPerMetre;
		const FVector S0 = Project(Feet, false);
		const FVector S1 = Project(Ahead, false);
		if (S0.Z <= 0.f || S1.Z <= 0.f)
		{
			continue;
		}
		const FVector2D Screen = FVector2D(S1.X - S0.X, S1.Y - S0.Y).GetSafeNormal();
		if (Screen.IsNearlyZero())
		{
			continue;
		}
		if (bRushing)
		{
			const FVector2D Apex = FVector2D(S0.X, S0.Y) + FVector2D(S1.X - S0.X, S1.Y - S0.Y) * ChevronAheadMetres;
			const float Arm = Px(ChevronArmPx);
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				const FVector2D Back = (-Screen).GetRotated(Side * ChevronSpreadDeg);
				DrawLine(Apex.X, Apex.Y, Apex.X + Back.X * Arm, Apex.Y + Back.Y * Arm, White, T);
			}
		}
		else
		{
			const FVector2D From(S0.X, S0.Y);
			const FVector2D To = From + Screen * Px(ArcLinePx);
			DrawLine(From.X, From.Y, To.X, To.Y, White, T);
		}
	}
}

void AContentionHUD::DrawBoundGlyph(FVector2D Centre)
{
	// Two arrows, one up and one down (the squad leaps in halves), about 10 px tall, light grey, right of the frame.
	const FLinearColor Colour(0.75f, 0.75f, 0.75f, 1.f);
	const float T = FMath::Max(1.f, Px(1.2f));
	const float H = Px(5.f);
	const float Head = Px(2.f);
	const float Gap = Px(2.f);
	for (int32 Dir = -1; Dir <= 1; Dir += 2) // -1: up arrow on the left, +1: down arrow on the right
	{
		const float X = Centre.X + Dir * Gap;
		const float Tip = Centre.Y + Dir * H;
		const float Tail = Centre.Y - Dir * H;
		DrawLine(X, Tail, X, Tip, Colour, T);
		DrawLine(X, Tip, X - Head, Tip - Dir * Head, Colour, T);
		DrawLine(X, Tip, X + Head, Tip - Dir * Head, Colour, T);
	}
}

TOptional<FBox2D> AContentionHUD::IconRectOf(uint32 Squad, bool bEnemy) const
{
	for (const FHitArea& Area : bEnemy ? EnemyIconHits : Hits)
	{
		if (Area.Hit.Kind == FContentionHudHit::EKind::Icon && Area.Hit.Squads.Num() == 1 && Area.Hit.Squads[0] == Squad)
		{
			return Area.Rect;
		}
	}
	return {};
}

void AContentionHUD::DrawContactMarks(const UContentionSimSubsystem& Sim, const TArray<FSquadView>& Squads)
{
	const AContentionBattleView* View = Sim.GetBattleView();
	if (!View)
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const bool bFog = ContentionFog::IsFogOn();
	const float Now = GetWorld()->GetRealTimeSeconds();
	const FLinearColor Red = Lin(HudSettings->BrokenColour);
	const float LineT = FMath::Max(1.f, Px(1.5f));
	// drills.md 10 H-3's sizes (reference pixels): the ring on the enemy, the wedge's circle round the icon, the chevron.
	constexpr float RingPx = 12.f, WedgeCirclePx = 48.f, ChevronHalfPx = 12.f, ChevronDepthPx = 6.f, QueryGapPx = 16.f;
	constexpr int32 ContactRingSegments = 24;
	TArray<ContentionDrillHud::FSpottedEnemy> Spotted; // filled on the first mark that needs it
	bool bSpottedBuilt = false;
	for (const FSquadView& Q : Squads)
	{
		// Every own squad's clock runs, drawn or not, so a mark never starts late when its icon comes back on screen.
		const std::optional<simcore::World::Contact> Contact = World.squadContact(Q.Index);
		const bool bShow = ContactClock.Update(Q.Index, Contact ? TOptional<uint32>(Contact->tick) : TOptional<uint32>(),
			Now, HudSettings->ContactShowSeconds);
		const TOptional<FBox2D> Icon = IconRectOf(Q.Index, false);
		if (!bShow || !Icon || Q.Leader == simcore::kNoSoldier)
		{
			continue;
		}
		if (!bSpottedBuilt)
		{
			bSpottedBuilt = true;
			for (uint32 M = 0; M < static_cast<uint32>(World.soldierCount()); ++M)
			{
				if (World.soldierOwner(M) != Local && World.soldierAlive(M) && (!bFog || World.spottedBy(Local, M)))
				{
					const simcore::Vec2 At = World.soldierPosition(M);
					Spotted.Add({M, FVector2f(At.x, At.y)});
				}
			}
		}
		const simcore::Vec2 L = World.soldierPosition(Q.Leader);
		const FVector2f LeaderAt(L.x, L.y);
		const ContentionDrillHud::FContactMark Mark = ContentionDrillHud::ContactMarkFor(LeaderAt,
			FVector2f(static_cast<float>(Contact->point.x), static_cast<float>(Contact->point.y)), Spotted);
		const FVector2D From = Icon->GetCenter();
		if (Mark.Enemy != INDEX_NONE)
		{
			// On the enemy's icon if it has one, else on the man himself.
			const uint32 Enemy = Spotted[Mark.Enemy].Soldier;
			TOptional<FVector2D> To;
			if (const TOptional<FBox2D> EnemyIcon = IconRectOf(World.soldierSquad(Enemy), true))
			{
				To = EnemyIcon->GetCenter();
			}
			else if (FVector Where; View->GetSoldierLocation(Enemy, Where))
			{
				const FVector S = Project(Where, false);
				if (S.Z > 0.f)
				{
					To = FVector2D(S.X, S.Y);
				}
			}
			if (To)
			{
				TArray<FVector2D> Ring;
				for (int32 K = 0; K < ContactRingSegments; ++K)
				{
					const float A = UE_TWO_PI * static_cast<float>(K) / static_cast<float>(ContactRingSegments);
					Ring.Add(*To + FVector2D(FMath::Cos(A), FMath::Sin(A)) * Px(RingPx));
				}
				DrawPolyline(Ring, Red, LineT, true);
				DrawScreenLine(From, *To, Red, LineT);
				continue;
			}
		}
		// The bearing wedge: a 24 px chevron on the 48 px circle round the icon, pointing along contact - leader on screen.
		FVector LeaderWorld;
		if (Mark.Bearing.IsNearlyZero() || !View->GetSoldierLocation(Q.Leader, LeaderWorld))
		{
			continue;
		}
		const FVector A = Project(LeaderWorld, false);
		const FVector B = Project(LeaderWorld + FVector(ContentionCoords::ToWorld(Mark.Bearing.X, Mark.Bearing.Y, 0.f)) * 10.0, false);
		FVector2D Dir(B.X - A.X, B.Y - A.Y);
		if (A.Z <= 0.f || B.Z <= 0.f || !Dir.Normalize())
		{
			continue;
		}
		const FVector2D Side(-Dir.Y, Dir.X);
		const FVector2D Tip = From + Dir * Px(WedgeCirclePx + ChevronDepthPx);
		const FVector2D Back = From + Dir * Px(WedgeCirclePx - ChevronDepthPx);
		const float ChevronT = FMath::Max(1.5f, Px(2.f));
		DrawScreenLine(Back + Side * Px(ChevronHalfPx), Tip, Red, ChevronT);
		DrawScreenLine(Back - Side * Px(ChevronHalfPx), Tip, Red, ChevronT);
		const FVector2D Mark2 = From + Dir * Px(WedgeCirclePx + QueryGapPx);
		const FVector2D Size = TextSizePx(TEXT("?"), HudSettings->TextPixels);
		DrawTextPx(TEXT("?"), Mark2.X - Size.X * 0.5f, Mark2.Y - Size.Y * 0.5f, HudSettings->TextPixels, Red);
	}
}

void AContentionHUD::DrawScreenGlyph(FVector2D RightCentre, bool bFlash)
{
	// A small cloud: three puffs, about 12 x 8 px, light grey. After a drill throw (drills.md 10 H-7) it flashes between
	// white and the suppressed yellow, 4 times a second: never hidden, so a still always shows it. Opaque: the puffs overlap.
	FLinearColor Colour(0.75f, 0.75f, 0.75f, 1.f);
	if (bFlash)
	{
		Colour = WarningLit(GetWorld()->GetRealTimeSeconds(), ScreenFlashHz) ? White : Lin(HudSettings->SuppressedColour);
	}
	const float W = Px(12.f);
	const FVector2D Base(RightCentre.X - W, RightCentre.Y + Px(3.f)); // bottom left
	const auto Puff = [&](FVector2D C, float R) {
		TArray<FVector2D> Ring;
		for (int32 K = 0; K < 12; ++K)
		{
			const float A = UE_TWO_PI * static_cast<float>(K) / 12.f;
			Ring.Add(C + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R);
		}
		FillPolygon(Ring, C, Colour);
	};
	Puff(Base + FVector2D(Px(3.f), -Px(2.5f)), Px(2.5f));
	Puff(Base + FVector2D(Px(6.5f), -Px(4.f)), Px(3.5f));
	Puff(Base + FVector2D(Px(9.5f), -Px(2.5f)), Px(2.5f));
}

// --- Selection panel (hud.md 5) and order bar (6.1) ------------------------------------------------------------------

void AContentionHUD::DrawPanel(const TArray<FSquadView>& Squads)
{
	TArray<const FSquadView*> Selected;
	for (const FSquadView& Q : Squads)
	{
		if (Q.bSelected)
		{
			Selected.Add(&Q); // squad index order: Squads is
		}
	}
	if (Selected.IsEmpty())
	{
		return;
	}
	const float M = Px(HudSettings->MarginPixels);
	const float Bottom = Canvas->ClipY - M;
	if (Selected.Num() == 1)
	{
		DrawBigCard(*Selected[0], FVector2D(M, Bottom - Px(HudSettings->BigCardPixels.Y)));
	}
	else if (Selected.Num() <= HudSettings->MaxSmallCards)
	{
		// Rows of SmallCardsPerRow, first row on top, so the cards stay clear of the order bar in the middle.
		const int32 PerRow = HudSettings->SmallCardsPerRow;
		for (int32 I = 0; I < Selected.Num(); ++I)
		{
			// Reference px (hud.md 5.4, tested in T-HUD-11), scaled to the viewport.
			DrawSmallCard(*Selected[I],
				SmallCardTopLeft(I, Selected.Num(), PerRow, HudSettings->SmallCardPixels, HudSettings->SmallCardGapPixels,
					HudSettings->MarginPixels, HudSettings->ReferenceHeightPixels) * Scale);
		}
	}
	else
	{
		DrawSummary(Selected, FVector2D(M, Bottom));
	}
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Sim || !Sim->IsMatchOver())
	{
		DrawOrderBar(Selected); // hud.md 9.3: the order bar goes once the match is over
	}
}

void AContentionHUD::DrawBigCard(const FSquadView& Q, FVector2D TopLeft)
{
	const FVector2D Size = HudSettings->BigCardPixels * Scale;
	const FBox2D Card(TopLeft, TopLeft + Size);
	DrawRect(Lin(HudSettings->PanelColour), Card.Min.X, Card.Min.Y, Size.X, Size.Y);
	DrawBox(Card, WithAlpha(White, 0.35f), 1.f);
	const float Pad = Px(CardPadPixels);
	const float Left = Card.Min.X + Pad;
	const FLinearColor Colour =
		PlayerColours.IsValidIndex(static_cast<int32>(Q.Owner)) ? PlayerColours[Q.Owner] : Lin(HudSettings->NoFactionColour);

	// 1. glyph, name, faction short id.
	const FVector2D Frame = HudSettings->IconFramePixels * Scale;
	float Y = Card.Min.Y + Pad;
	DrawUnitFrame(FBox2D(FVector2D(Left, Y), FVector2D(Left, Y) + Frame), Glyphs[Q.Index], Names[Q.Index].Short, Colour);
	const float TitleY = Y + (Frame.Y - TextSizePx(TEXT("A"), HudSettings->CardTitlePixels).Y) * 0.5f;
	DrawTextPx(Names[Q.Index].Name, Left + Frame.X + Px(CardPadPixels), TitleY, HudSettings->CardTitlePixels, White);
	if (PlayerShortIds.IsValidIndex(static_cast<int32>(Q.Owner)))
	{
		const FString& Id = PlayerShortIds[Q.Owner];
		DrawTextPx(Id, Card.Max.X - Pad - TextSizePx(Id, HudSettings->TextPixels).X, TitleY, HudSettings->TextPixels,
			Colour);
	}
	Y += Frame.Y + Px(SmallPadPixels);

	// 2. strength: pips or hp bar, then the count.
	const float PipScale = 2.f;
	const float StrengthWidth = Q.bVehicle || Q.Total > HudSettings->MaxPips
		? Px(HudSettings->HpBarPixels.X * PipScale)
		: Px((HudSettings->PipPixels.X + HudSettings->PipGapPixels) * PipScale) * Q.Total;
	DrawStrength(Q, Left + StrengthWidth * 0.5f, Y + Px(1.f), PipScale);
	const FString Count = Q.bVehicle ? FString::Printf(TEXT("%d %%"), FMath::RoundToInt(Q.HpFraction * 100.f))
									 : FString::Printf(TEXT("%d/%d"), Q.Living, Q.Total) + ContentionDrillHud::WoundedSuffix(Q.Wounded);
	DrawTextPx(Count, Left + StrengthWidth + Px(CardPadPixels), Y - Px(1.f), HudSettings->TextPixels, White);
	Y += Px(CardRowPixels);

	// 3. state word, then the members that are not OK.
	const float StateWidth = DrawTextPx(StateWord(Q.State), Left, Y, HudSettings->TextPixels, StateColour(Q.State));
	TArray<FString> Parts;
	if (Q.bVehicle)
	{
		// Vehicles are not suppressible (combat.md 4): their damage marks instead (#151), or a dash.
		Parts.Add(Q.Marks.Any() ? VehicleMarksText(Q.Marks) : FString(TEXT("—")));
	}
	else
	{
		if (Q.Counts.Pinned > 0)
		{
			Parts.Add(FString::Printf(TEXT("%d pinned"), Q.Counts.Pinned));
		}
		if (Q.Counts.Suppressed > 0)
		{
			Parts.Add(FString::Printf(TEXT("%d suppressed"), Q.Counts.Suppressed));
		}
		if (Q.InCover > 0)
		{
			Parts.Add(FString::Printf(TEXT("%d in cover"), Q.InCover)); // formations.md 11.7
		}
		if (!Q.SetUpLine.IsEmpty())
		{
			Parts.Add(Q.SetUpLine); // arcs.md 10 H-4: SETTING UP 2 s / PACKING / READY
		}
	}
	DrawTextPx(FString::Join(Parts, TEXT(" · ")), Left + StateWidth + Px(ColumnGapPixels), Y, HudSettings->TextPixels,
		Q.Marks.Any() ? Lin(HudSettings->BrokenColour) : WithAlpha(White, 0.8f));
	Y += Px(CardRowPixels);

	// 4. order label (or the mount label, transport.md 13), fire mode.
	const FString BreachText = ContentionBreach::StateLabel(Q.Breach, Q.BreachProgress, Q.BreachTicks, false);
	const FString MountText = BreachText.IsEmpty()
		? MountLabel(Q.Mount, Q.Aboard, Q.Living, CarrierName(Q.Carrier), false)
		: BreachText; // a squad on a breach is not mounted (the sim refuses one at a time): the breach reads first
	DrawTextPx(MountText.IsEmpty() ? OrderLabel(Q.Order, HudSettings->ContactHaltTicks) : MountText, Left, Y,
		HudSettings->TextPixels, White);
	const FString Mode = FireModeWord(Q.FireMode);
	const FLinearColor ModeColour = Q.FireMode == EFireMode::ReturnFire ? Lin(HudSettings->ReturnFireColour)
		: Q.FireMode == EFireMode::HoldFire								 ? Lin(HudSettings->HoldFireColour)
																		 : White;
	DrawTextPx(Mode, Card.Max.X - Pad - TextSizePx(Mode, HudSettings->TextPixels).X, Y, HudSettings->TextPixels,
		ModeColour);
	Y += Px(CardRowPixels);

	// 5. engaging (the squad has a focus, orders.md 4.3); an engineer squad's charges at the right (#450).
	if (Q.bEngaging)
	{
		DrawTextPx(TEXT("Engaging enemy"), Left, Y, HudSettings->TextPixels, Lin(HudSettings->BrokenColour));
	}
	else if (!Q.MissionText.IsEmpty())
	{
		DrawTextPx(Q.MissionText, Left, Y, HudSettings->TextPixels, White); // a mortar section's mission (indirect-fire.md 9, combat.md 6.8)
	}
	// The right of the row: charges (engineers), then smoke left (any squad that carries it).
	// Each part is drawn on its own, right to left, dimmed when its own count is zero.
	float RightEdge = Card.Max.X - Pad;
	const auto DrawRight = [&](const FString& Text, bool bDim) {
		if (Text.IsEmpty())
		{
			return;
		}
		RightEdge -= TextSizePx(Text, HudSettings->TextPixels).X;
		DrawTextPx(Text, RightEdge, Y, HudSettings->TextPixels, bDim ? WithAlpha(White, 0.6f) : White);
		RightEdge -= Px(ColumnGapPixels);
	};
	DrawRight(ContentionSmoke::CardLabel(Q.SmokeSource, Q.SmokeCharges, false), Q.SmokeCharges == 0);
	if (Q.bEngineer)
	{
		DrawRight(ContentionBreach::ChargesLabel(Q.Charges), Q.Charges == 0);
	}
	GreyIfAboard(Q, Card);

	FContentionHudHit Hit;
	Hit.Kind = FContentionHudHit::EKind::Card;
	Hit.Squads = {Q.Index};
	Hits.Add({Card, Hit});
}

FString AContentionHUD::CarrierName(uint32 Carrier) const
{
	return Names.IsValidIndex(static_cast<int32>(Carrier)) ? Names[Carrier].Name : FString();
}

void AContentionHUD::GreyIfAboard(const FSquadView& Q, const FBox2D& Card)
{
	if (Q.Mount == EMount::Aboard)
	{
		// transport.md 13: the card stays (and selects the squad, to order it out), greyed while everyone rides.
		const FVector2D Size = Card.GetSize();
		DrawRect(WithAlpha(Lin(HudSettings->PanelColour), HudSettings->AboardCardDim), Card.Min.X, Card.Min.Y, Size.X,
			Size.Y);
	}
}

void AContentionHUD::DrawSmallCard(const FSquadView& Q, FVector2D TopLeft)
{
	const FVector2D Size = HudSettings->SmallCardPixels * Scale;
	const FBox2D Card(TopLeft, TopLeft + Size);
	DrawRect(Lin(HudSettings->PanelColour), Card.Min.X, Card.Min.Y, Size.X, Size.Y);
	// The state on the border, in its colour (OK: a quiet outline).
	DrawBox(Card, Q.State == ESquadState::Ok ? WithAlpha(White, 0.35f) : StateColour(Q.State),
		Q.State == ESquadState::Ok ? 1.f : Px(2.f));
	const float Pad = Px(SmallPadPixels);
	const FLinearColor Colour =
		PlayerColours.IsValidIndex(static_cast<int32>(Q.Owner)) ? PlayerColours[Q.Owner] : Lin(HudSettings->NoFactionColour);
	const FVector2D Frame = HudSettings->IconFramePixels * Scale;
	const FVector2D FrameAt(Card.Min.X + Pad, Card.Min.Y + Pad);
	DrawUnitFrame(FBox2D(FrameAt, FrameAt + Frame), Glyphs[Q.Index], Names[Q.Index].Short, Colour);
	DrawStateGlyph(Q.State, FVector2D(Card.Max.X - Pad - Px(HudSettings->StateGlyphPixels * 0.6f),
								 Card.Min.Y + Pad + Px(HudSettings->StateGlyphPixels)));
	// A vehicle's marks along the card's top edge, right of the frame (it has no state glyph there).
	DrawVehicleMarks(Q.Marks, FVector2D((FrameAt.X + Frame.X + Card.Max.X) * 0.5f,
								   Card.Min.Y + Pad + Px(HudSettings->StateGlyphPixels)));
	DrawStrength(Q, Card.GetCenter().X, FrameAt.Y + Frame.Y + Px(5.f), 1.f);
	const FString BreachWord = ContentionBreach::StateLabel(Q.Breach, Q.BreachProgress, Q.BreachTicks, true);
	const FString MountWord = BreachWord.IsEmpty() ? MountLabel(Q.Mount, Q.Aboard, Q.Living, FString(), true) : BreachWord;
	const FString Word = MountWord.IsEmpty() ? OrderWord(Q.Order, HudSettings->ContactHaltTicks) : MountWord;
	DrawTextPx(Word, Card.Min.X + Pad, Card.Max.Y - Pad - Px(HudSettings->TextPixels), HudSettings->TextPixels, White);
	if (const FString Smoke = ContentionSmoke::CardLabel(Q.SmokeSource, Q.SmokeCharges, true); !Smoke.IsEmpty())
	{
		// "S2": smoke left, bottom right (combat.md 6.8); dim once none is left.
		DrawTextPx(Smoke, Card.Max.X - Pad - TextSizePx(Smoke, HudSettings->TextPixels).X,
			Card.Max.Y - Pad - Px(HudSettings->TextPixels), HudSettings->TextPixels,
			Q.SmokeCharges == 0 ? WithAlpha(White, 0.6f) : White);
	}
	GreyIfAboard(Q, Card);

	FContentionHudHit Hit;
	Hit.Kind = FContentionHudHit::EKind::Card;
	Hit.Squads = {Q.Index};
	Hits.Add({Card, Hit});
}

void AContentionHUD::DrawSummary(const TArray<const FSquadView*>& Selected, FVector2D BottomLeft)
{
	// One line per unit type, in order of first appearance (squad index order).
	TArray<uint32> Types;
	TMap<uint32, TArray<const FSquadView*>> ByType;
	for (const FSquadView* Q : Selected)
	{
		if (!ByType.Contains(Q->UnitType))
		{
			Types.Add(Q->UnitType);
		}
		ByType.FindOrAdd(Q->UnitType).Add(Q);
	}
	const float LineH = Px(HudSettings->SummaryLinePixels);
	const auto RefWidth = [this](const FString& Text, float PxRef) { return TextSizePx(Text, PxRef).X / Scale; };
	const float Pad = Px(SmallPadPixels);
	const float Width = Px(HudSettings->SummaryMaxWidthPixels);
	const float Height = LineH * Types.Num() + Pad * 2.f;
	const FBox2D Panel(FVector2D(BottomLeft.X, BottomLeft.Y - Height), FVector2D(BottomLeft.X + Width, BottomLeft.Y));
	DrawRect(Lin(HudSettings->PanelColour), Panel.Min.X, Panel.Min.Y, Width, Height);
	DrawBox(Panel, WithAlpha(White, 0.35f), 1.f);
	FContentionHudHit PanelHit;
	PanelHit.Kind = FContentionHudHit::EKind::Panel;
	Hits.Add({Panel, PanelHit});

	float Y = Panel.Min.Y + Pad;
	const FVector2D Frame = HudSettings->IconFramePixels * Scale * 0.8f;
	for (uint32 Type : Types)
	{
		const TArray<const FSquadView*>& Group = ByType[Type];
		const FSquadView& First = *Group[0];
		int32 Living = 0;
		int32 Total = 0;
		int32 PerState[4] = {};
		FContentionHudHit Hit;
		Hit.Kind = FContentionHudHit::EKind::SummaryLine;
		for (const FSquadView* Q : Group)
		{
			Living += Q->Living;
			Total += Q->Total;
			++PerState[static_cast<int32>(Q->State)];
			Hit.Squads.Add(Q->Index);
		}
		const FLinearColor Colour = PlayerColours.IsValidIndex(static_cast<int32>(First.Owner))
			? PlayerColours[First.Owner]
			: Lin(HudSettings->NoFactionColour);
		const float X = Panel.Min.X + Pad;
		const float FrameY = Y + (LineH - Frame.Y) * 0.5f;
		DrawUnitFrame(FBox2D(FVector2D(X, FrameY), FVector2D(X, FrameY) + Frame), Glyphs[First.Index], FString(), Colour);
		// The type's name without the ordinal: the first squad's name if it had none, else the units.csv name.
		FString TypeName = Names[First.Index].Name;
		if (!Names[First.Index].Short.IsEmpty())
		{
			TypeName.LeftChopInline(Names[First.Index].Short.Len() + 1);
		}
		TArray<FString> States;
		const ESquadState Order[] = {ESquadState::Suppressed, ESquadState::Pinned, ESquadState::Broken};
		for (ESquadState St : Order)
		{
			if (PerState[static_cast<int32>(St)] > 0)
			{
				States.Add(FString::Printf(TEXT("%d %s"), PerState[static_cast<int32>(St)], *FString(StateWord(St)).ToLower()));
			}
		}
		const float TextY = Y + (LineH - Px(HudSettings->TextPixels)) * 0.5f;
		float TX = X + Frame.X + Px(CardPadPixels);
		TX += DrawTextPx(FString::Printf(TEXT("%s × %d"), *TypeName, Group.Num()), TX, TextY, HudSettings->TextPixels,
				  White) + Px(ColumnGapPixels);
		// The counts after the name are cut from the right to fit the panel (hud.md 5.4), never the name.
		FString Counts = FString::Printf(TEXT("%d/%d"), Living, Total);
		if (!States.IsEmpty())
		{
			Counts += TEXT("  ") + FString::Join(States, TEXT(" · "));
		}
		const float Room = (Panel.Max.X - Pad - TX) / Scale;
		DrawTextPx(CutWithEllipsis(Counts, HudSettings->TextPixels, Room, RefWidth), TX, TextY, HudSettings->TextPixels, White);
		Hits.Add({FBox2D(FVector2D(Panel.Min.X, Y), FVector2D(Panel.Max.X, Y + LineH)), Hit});
		Y += LineH;
	}
}

void AContentionHUD::DrawOrderBar(const TArray<const FSquadView*>& Selected)
{
	const UContentionOrderSettings* Orders = GetDefault<UContentionOrderSettings>();
	const AContentionPlayerController* PC = Cast<AContentionPlayerController>(PlayerOwner);
	const float H = Px(HudSettings->ButtonHeightPixels);
	const float Pad = Px(HudSettings->ButtonPaddingPixels);
	const float KeyPx = HudSettings->TextPixels * 0.85f;
	const float LabelPx = HudSettings->TextPixels;

	auto KeyText = [Orders](EOrderButton B) { return OrderButtonKey(*Orders, B); };
	// Fire mode shown lit when every selected squad has it.
	// SCREEN (drills.md 10 H-7): shown while a selected squad carries grenades, lit while every selected squad has it on.
	TArray<ContentionDrillHud::FScreenSquad> ScreenSquads;
	for (const FSquadView* Q : Selected)
	{
		ScreenSquads.Add({Q->bGrenades, Q->bScreenOn});
	}
	const ContentionDrillHud::FScreenButton Screen = ContentionDrillHud::ScreenButtonFor(ScreenSquads);
	// CARRY (crossing.md 5.2, #1257): shown while a selected squad has wounded to carry or the option on, lit while every such
	// squad has it on. The same rule the order uses (ContentionCrossingHud::CarrySquadFor).
	const UContentionSimSubsystem* CarrySim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	TArray<ContentionCrossingHud::FCarrySquad> CarrySquads;
	for (const FSquadView* Q : Selected)
	{
		if (CarrySim && CarrySim->GetSim())
		{
			CarrySquads.Add(ContentionCrossingHud::CarrySquadFor(*CarrySim->GetSim(), Q->Index));
		}
	}
	const ContentionCrossingHud::FCarryButton Carry = ContentionCrossingHud::CarryButtonFor(CarrySquads);
	auto IsLit = [&Selected, &Screen, &Carry](EOrderButton B) {
		if (B == EOrderButton::Screen)
		{
			return Screen.bLit;
		}
		if (B == EOrderButton::Carry)
		{
			return Carry.bLit;
		}
		if (B != EOrderButton::FireAtWill && B != EOrderButton::ReturnFire && B != EOrderButton::HoldFire)
		{
			return false; // SMOKE is lit while armed (below), not by a fire mode
		}
		const EFireMode Mode = B == EOrderButton::FireAtWill ? EFireMode::FireAtWill
			: B == EOrderButton::ReturnFire				   ? EFireMode::ReturnFire
														   : EFireMode::HoldFire;
		return !Selected.IsEmpty()
			&& !Selected.ContainsByPredicate([Mode](const FSquadView* Q) { return Q->FireMode != Mode; });
	};
	const TOptional<EPace> Armed = PC ? PC->GetArmedPace() : TOptional<EPace>();

	// Two rows, each centred, row 0 on top: laid out in reference px (ContentionHud::LayoutOrderBar, hud.md 6.1 and 5.4, tested
	// in T-HUD-11), then scaled to the viewport.
	const auto RefWidth = [this](const FString& Text, float PxRef) { return TextSizePx(Text, PxRef).X / Scale; };
	FOrderBarMetrics Metrics;
	Metrics.ButtonHeight = HudSettings->ButtonHeightPixels;
	Metrics.Padding = HudSettings->ButtonPaddingPixels;
	Metrics.Gap = HudSettings->ButtonGapPixels;
	Metrics.KeyGap = OrderKeyGapPixels;
	Metrics.LabelPx = LabelPx;
	Metrics.KeyPx = KeyPx;
	Metrics.Margin = HudSettings->MarginPixels;
	// SMOKE shows when a selected squad has smoke charges or is a mortar with a smoke shell (combat.md 6.8); a squad's own
	// state is read from the sim, as for the cards.
	const UContentionSimSubsystem* SmokeSim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	TArray<uint32> SelectedIds;
	for (const FSquadView* Q : Selected)
	{
		SelectedIds.Add(Q->Index);
	}
	const bool bSmokeShown = SmokeSim && SmokeSim->GetSim() && ContentionSmoke::ShowsButton(*SmokeSim->GetSim(), SelectedIds);
	const bool bFireMissionShown = SmokeSim && SmokeSim->GetSim() && ContentionFireMission::ShowsButton(*SmokeSim->GetSim(), SelectedIds);
	const TArray<FOrderButtonRect> Layout = LayoutOrderBar(
		Canvas->ClipX / Scale, HudSettings->ReferenceHeightPixels, Metrics, RefWidth, KeyText, bSmokeShown, bFireMissionShown,
		Screen.bShown, Carry.bShown);
	FBox2D BarRect(ForceInit);
	for (const FOrderButtonRect& Placed : Layout)
	{
		const EOrderButton B = Placed.Button;
		const FBox2D Rect(Placed.Rect.Min * Scale, Placed.Rect.Max * Scale);
		const float Y = Rect.Min.Y;
		BarRect += Rect;
		const bool bAvailable = IsButtonAvailable(B);
		const bool bLit = (ButtonRow(B) == 1 && IsLit(B))
			|| (Armed.IsSet() && ((B == EOrderButton::Move && Armed.GetValue() == EPace::Normal)
				|| (B == EOrderButton::Fast && Armed.GetValue() == EPace::Fast)
				|| (B == EOrderButton::Careful && Armed.GetValue() == EPace::Careful)))
			|| (B == EOrderButton::Smoke && PC && PC->IsSmokeArmed())
			|| (B == EOrderButton::FireMission && PC && PC->IsFireMissionArmed());
		DrawRect(Lin(HudSettings->PanelColour), Rect.Min.X, Rect.Min.Y, Rect.Max.X - Rect.Min.X, H);
		FLinearColor Edge = bLit ? SelectionGreen : WithAlpha(White, bAvailable ? 0.5f : 0.2f);
		if (B == EOrderButton::FallBack)
		{
			Edge = Lin(HudSettings->BrokenColour); // always red-outlined: found in a hurry (hud.md 6.1)
		}
		DrawBox(Rect, Edge, bLit || B == EOrderButton::FallBack ? Px(2.f) : 1.f);
		const FLinearColor TextColour = bAvailable || bLit ? White : Lin(HudSettings->DisabledColour);
		DrawTextPx(ButtonLabel(B), Rect.Min.X + Pad, Y + (H - Px(LabelPx)) * 0.5f, LabelPx, TextColour);
		const FString Key = KeyText(B);
		if (!Key.IsEmpty())
		{
			const FVector2D KS = TextSizePx(Key, KeyPx);
			DrawTextPx(Key, Rect.Max.X - Px(3.f) - KS.X, Rect.Max.Y - Px(2.f) - KS.Y, KeyPx, WithAlpha(White, 0.6f));
		}
		FContentionHudHit Hit;
		Hit.Kind = FContentionHudHit::EKind::Button;
		Hit.Button = B;
		Hits.Add({Rect, Hit});
	}
	// Clicks in the gaps between buttons are swallowed too (added first: buttons are on top).
	FContentionHudHit BarHit;
	BarHit.Kind = FContentionHudHit::EKind::Panel;
	Hits.Insert({BarRect, BarHit}, 0);
}

void AContentionHUD::DrawCursorText()
{
	const AContentionPlayerController* PC = Cast<AContentionPlayerController>(PlayerOwner);
	float X = 0.f;
	float Y = 0.f;
	if (!PC || !PC->GetPointerPixel(X, Y))
	{
		return;
	}
	const float Offset = Px(HudSettings->CursorTextOffsetPixels);
	const UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	if (const int32 Carrier = PC->GetMountHover(); Carrier != INDEX_NONE && Sim && Sim->GetSim())
	{
		// transport.md 13: over an own carrier with riders selected, aboard / seats; red FULL when the selected riders'
		// living men exceed the free seats (a hint: the sim decides at the ramp). It replaces the other cursor texts on
		// purpose: a right click here mounts (no engage on an own squad; an armed pace is spent by the mount click).
		const simcore::World& World = *Sim->GetSim();
		const int32 Seats = static_cast<int32>(World.carrierSeats(static_cast<uint32>(Carrier)));
		const int32 Aboard = static_cast<int32>(World.carrierPassengers(static_cast<uint32>(Carrier)));
		const bool bFull = MountFull(PC->SelectedRidersLiving(static_cast<uint32>(Carrier)), Aboard, Seats);
		const FString Badge = SeatsBadge(Aboard, Seats) + (bFull ? TEXT(" FULL") : TEXT(""));
		DrawTextPx(Badge, X + Offset, Y + Offset, HudSettings->TextPixels, bFull ? Lin(HudSettings->EngageColour) : White);
		return;
	}
	if (const TOptional<ContentionBuildingHud::FEnterCursor> Enter = PC->GetEnterHover())
	{
		// buildings.md 13: "6 room" over a building the selected infantry could enter, red with FULL when they do not fit.
		DrawTextPx(Enter->Text, X + Offset, Y + Offset, HudSettings->TextPixels, Enter->bFull ? Lin(HudSettings->EngageColour) : White);
		return;
	}
	const FString Text = PC->GetCursorText();
	if (!Text.IsEmpty())
	{
		// ENGAGE is red over a spotted enemy, dim red over a ghost (hud.md 6.3).
		const AContentionPlayerController::EEngageHover Engage = PC->GetEngageHover();
		const FLinearColor Colour = Engage == AContentionPlayerController::EEngageHover::None
			? White
			: WithAlpha(Lin(HudSettings->EngageColour),
				  Engage == AContentionPlayerController::EEngageHover::Ghost ? HudSettings->EngageDimOpacity : 1.f);
		const float O = Px(HudSettings->CursorTextOffsetPixels);
		DrawTextPx(Text, X + O, Y + O, HudSettings->TextPixels, Colour);
	}
}
