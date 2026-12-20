#include "ContentionHudModel.h"
#include "ContentionOrderSettings.h"
#include "InputCoreTypes.h"

namespace ContentionHud
{
FGlyph GlyphFor(simcore::UnitClass Class, simcore::UnitRole Role)
{
	using simcore::UnitClass;
	using simcore::UnitRole;
	switch (Class)
	{
	case UnitClass::Infantry:
		if (Role == UnitRole::MachineGun)
		{
			return {EGlyph::MachineGun};
		}
		if (Role == UnitRole::AntiTank)
		{
			return {EGlyph::AntiTank};
		}
		return {EGlyph::Infantry}; // rifle, recon, mortar, air defence, and any role the table lacks
	case UnitClass::Engineer:
		return {EGlyph::Engineer};
	case UnitClass::Mbt:
		return {EGlyph::Tracked};
	case UnitClass::Ifv:
	case UnitClass::Apc:
		return {EGlyph::Armoured};
	case UnitClass::Truck:
		return {EGlyph::Letter, TEXT('T')};
	case UnitClass::Artillery:
		return {EGlyph::Letter, TEXT('A')};
	case UnitClass::AirDefence:
		return {EGlyph::Letter, TEXT('A')}; // class id "air_defence"
	case UnitClass::Helicopter:
		return {EGlyph::Letter, TEXT('H')};
	case UnitClass::Drone:
		return {EGlyph::Letter, TEXT('D')};
	}
	return {EGlyph::Infantry};
}

FGlyph StrategicGlyphFor(simcore::UnitClass Class, simcore::UnitRole Role)
{
	using simcore::UnitClass;
	using simcore::UnitRole;
	if (Class == UnitClass::Infantry && Role == UnitRole::Recon)
	{
		return {EGlyph::Recon};
	}
	if (Class == UnitClass::Infantry && Role == UnitRole::Mortar)
	{
		return {EGlyph::Mortar};
	}
	if (Class == UnitClass::Truck && Role == UnitRole::Ltv)
	{
		return {EGlyph::Wheeled};
	}
	return GlyphFor(Class, Role);
}

bool IsStrategicZoom(float HeightMetres, float ThresholdMetres)
{
	return HeightMetres >= ThresholdMetres;
}

TArray<TArray<int32>> MergeSymbols(TConstArrayView<FSymbolItem> Items, float MergePixels)
{
	TArray<TArray<int32>> Groups;
	TArray<bool> Taken;
	Taken.Init(false, Items.Num());
	const double MergeSq = static_cast<double>(MergePixels) * MergePixels;
	for (int32 I = 0; I < Items.Num(); ++I)
	{
		if (Taken[I])
		{
			continue;
		}
		TArray<int32>& Group = Groups.AddDefaulted_GetRef();
		Group.Add(I);
		Taken[I] = true;
		for (int32 J = I + 1; J < Items.Num(); ++J)
		{
			if (!Taken[J] && Items[J].Owner == Items[I].Owner && Items[J].UnitType == Items[I].UnitType
				&& Items[J].bSelected == Items[I].bSelected
				&& FVector2D::DistSquared(Items[J].Anchor, Items[I].Anchor) < MergeSq)
			{
				Group.Add(J);
				Taken[J] = true;
			}
		}
	}
	return Groups;
}

TArray<FSquadName> DisplayNames(TConstArrayView<FSquadKey> Squads, TFunctionRef<FString(uint32 UnitType)> UnitName)
{
	// How many squads each owner has of each type, then hand out ordinals in index order.
	TMap<TPair<uint32, uint32>, int32> Total;
	for (const FSquadKey& Key : Squads)
	{
		if (Key.UnitType != simcore::kNoUnitType)
		{
			++Total.FindOrAdd({Key.Owner, Key.UnitType});
		}
	}
	TMap<TPair<uint32, uint32>, int32> Seen;
	TArray<FSquadName> Out;
	Out.Reserve(Squads.Num());
	for (int32 Q = 0; Q < Squads.Num(); ++Q)
	{
		const FSquadKey& Key = Squads[Q];
		if (Key.UnitType == simcore::kNoUnitType)
		{
			Out.Add({FString::Printf(TEXT("Squad %d"), Q), FString()});
			continue;
		}
		const TPair<uint32, uint32> Pair(Key.Owner, Key.UnitType);
		const FString Name = UnitName(Key.UnitType);
		if (Total[Pair] > 1)
		{
			const int32 Ordinal = ++Seen.FindOrAdd(Pair);
			Out.Add({FString::Printf(TEXT("%s %d"), *Name, Ordinal), FString::FromInt(Ordinal)});
		}
		else
		{
			Out.Add({Name, FString()});
		}
	}
	return Out;
}

ESquadState SquadState(bool bBroken, const FStateCounts& Counts)
{
	if (bBroken)
	{
		return ESquadState::Broken;
	}
	if (Counts.Living <= 0)
	{
		return ESquadState::Ok; // a vehicle: not suppressible
	}
	if (2 * Counts.Pinned >= Counts.Living)
	{
		return ESquadState::Pinned;
	}
	if (2 * (Counts.Pinned + Counts.Suppressed) >= Counts.Living)
	{
		return ESquadState::Suppressed;
	}
	return ESquadState::Ok;
}

const TCHAR* StateWord(ESquadState State)
{
	switch (State)
	{
	case ESquadState::Suppressed:
		return TEXT("SUPPRESSED");
	case ESquadState::Pinned:
		return TEXT("PINNED");
	case ESquadState::Broken:
		return TEXT("BROKEN");
	case ESquadState::Ok:
		break;
	}
	return TEXT("OK");
}

const TCHAR* FireModeWord(EFireMode Mode)
{
	switch (Mode)
	{
	case EFireMode::ReturnFire:
		return TEXT("RETURN FIRE");
	case EFireMode::HoldFire:
		return TEXT("HOLD FIRE");
	case EFireMode::FireAtWill:
		break;
	}
	return TEXT("FIRE AT WILL");
}

namespace
{
enum class ELabel : uint8
{
	BrokenRunning,
	Broken,
	FallingBack,
	Contact,
	Bounding,
	Dragging,
	Entering,
	Garrisoned,
	Exiting,
	Moving,
	ContactHalt,
	TakingCover,
	Holding
};

ELabel Classify(const FOrderInputs& In, uint32 ContactHaltTicks)
{
	if (In.bBroken)
	{
		return In.bMoving ? ELabel::BrokenRunning : ELabel::Broken;
	}
	if (In.bFallingBack)
	{
		return ELabel::FallingBack;
	}
	// drills.md 10 H-2: after falling back, before the garrison and move labels.
	if (In.bReacting)
	{
		return ELabel::Contact;
	}
	if (In.BoundPhase != 0)
	{
		return ELabel::Bounding;
	}
	if (In.bDragging && !In.bMoving)
	{
		return ELabel::Dragging;
	}
	// buildings.md 13: after falling back, before moving (a squad walking to the door or out of it is not "Moving").
	switch (In.Garrison)
	{
	case EGarrison::Entering:
		return ELabel::Entering;
	case EGarrison::Garrisoned:
		return ELabel::Garrisoned;
	case EGarrison::Exiting:
		return ELabel::Exiting;
	case EGarrison::None:
		break;
	}
	if (In.bMoving)
	{
		return ELabel::Moving;
	}
	if (In.TicksSinceContactHalt != NoContactHalt && In.TicksSinceContactHalt <= ContactHaltTicks)
	{
		return ELabel::ContactHalt;
	}
	if (In.bTakingCover)
	{
		return ELabel::TakingCover;
	}
	return ELabel::Holding;
}
} // namespace

FString OrderLabel(const FOrderInputs& In, uint32 ContactHaltTicks)
{
	switch (Classify(In, ContactHaltTicks))
	{
	case ELabel::BrokenRunning:
		return TEXT("Broken: running");
	case ELabel::Broken:
		return TEXT("Broken");
	case ELabel::FallingBack:
		return TEXT("Falling back");
	case ELabel::Contact:
		return TEXT("Contact!");
	case ELabel::Bounding:
		return In.BoundPhase == 1 ? TEXT("Bounding: team A up") : TEXT("Bounding: team B up");
	case ELabel::Dragging:
		return TEXT("Dragging wounded");
	case ELabel::Entering:
		return FString::Printf(TEXT("Entering %d/%d"), In.GarrisonInside, In.GarrisonLiving);
	case ELabel::Garrisoned:
		return In.GarrisonKind.IsEmpty() ? FString(TEXT("Garrisoned")) : FString::Printf(TEXT("Garrisoned · %s"), *In.GarrisonKind);
	case ELabel::Exiting:
		return FString::Printf(TEXT("Exiting %d inside"), In.GarrisonInside);
	case ELabel::Moving:
		return In.Pace == EPace::Fast ? TEXT("Moving fast") : In.Pace == EPace::Careful ? TEXT("Moving careful") : TEXT("Moving");
	case ELabel::ContactHalt:
		return TEXT("Halted: contact");
	case ELabel::TakingCover:
		return TEXT("Taking cover");
	case ELabel::Holding:
		break;
	}
	return TEXT("Holding");
}

FString OrderWord(const FOrderInputs& In, uint32 ContactHaltTicks)
{
	switch (Classify(In, ContactHaltTicks))
	{
	case ELabel::BrokenRunning:
	case ELabel::Broken:
		return TEXT("Broken");
	case ELabel::FallingBack:
		return TEXT("Back");
	case ELabel::Contact:
		return TEXT("Contact");
	case ELabel::Bounding:
		return TEXT("Bound");
	case ELabel::Dragging:
		return TEXT("Drag");
	case ELabel::Entering:
		return TEXT("Enter");
	case ELabel::Garrisoned:
		return TEXT("Garr.");
	case ELabel::Exiting:
		return TEXT("Exit");
	case ELabel::Moving:
		return In.Pace == EPace::Fast ? TEXT("Fast") : In.Pace == EPace::Careful ? TEXT("Careful") : TEXT("Move");
	case ELabel::ContactHalt:
		return TEXT("Halt");
	case ELabel::TakingCover:
		return TEXT("Cover");
	case ELabel::Holding:
		break;
	}
	return TEXT("Hold");
}

FString GarrisonEnteredText(const FString& Squad, const FString& Kind)
{
	return FString::Printf(TEXT("%s entered the %s"), *Squad, *Kind);
}

FString GarrisonLeftText(const FString& Squad, const FString& Kind)
{
	return FString::Printf(TEXT("%s left the %s"), *Squad, *Kind);
}

FString MountLabel(EMount Mount, int32 Aboard, int32 Living, const FString& Carrier, bool bSmall)
{
	switch (Mount)
	{
	case EMount::Mounting:
		return bSmall ? FString(TEXT("Mount")) : FString::Printf(TEXT("Mounting %d/%d"), Aboard, Living);
	case EMount::Aboard:
		return bSmall ? FString(TEXT("Abrd")) : FString::Printf(TEXT("Aboard %s"), *Carrier);
	case EMount::Dismounting:
		return bSmall ? FString(TEXT("Dism")) : FString::Printf(TEXT("Dismounting %d aboard"), Aboard);
	case EMount::None:
		break;
	}
	return FString();
}

FString SeatsBadge(int32 Aboard, int32 Seats)
{
	return FString::Printf(TEXT("%d/%d"), Aboard, Seats);
}

bool MountFull(int32 RidersLiving, int32 Aboard, int32 Seats)
{
	return RidersLiving > FMath::Max(0, Seats - Aboard);
}

EPace PaceOf(simcore::MovePace Pace)
{
	return Pace == simcore::MovePace::Fast ? EPace::Fast : Pace == simcore::MovePace::Careful ? EPace::Careful : EPace::Normal;
}

simcore::MovePace ToSim(EPace Pace)
{
	return Pace == EPace::Fast ? simcore::MovePace::Fast : Pace == EPace::Careful ? simcore::MovePace::Careful : simcore::MovePace::Normal;
}

EFireMode FireModeOf(simcore::FireMode Mode)
{
	return Mode == simcore::FireMode::HoldFire ? EFireMode::HoldFire
		: Mode == simcore::FireMode::ReturnFire ? EFireMode::ReturnFire
												: EFireMode::FireAtWill;
}

simcore::FireMode ToSim(EFireMode Mode)
{
	return Mode == EFireMode::HoldFire ? simcore::FireMode::HoldFire
		: Mode == EFireMode::ReturnFire ? simcore::FireMode::ReturnFire
										: simcore::FireMode::FireAtWill;
}

EPace GroundClickPace(TOptional<EPace> Armed, bool bCarefulHeld, bool bAddHeld, bool bSecondClick)
{
	if (Armed)
	{
		return *Armed;
	}
	if (bCarefulHeld)
	{
		return EPace::Careful;
	}
	return bSecondClick && !bAddHeld ? EPace::Fast : EPace::Normal;
}

EMoveLine MoveLineFor(const FOrderInputs& In)
{
	if (In.bFallingBack || In.bBroken)
	{
		return EMoveLine::FallBack;
	}
	switch (In.Pace)
	{
	case EPace::Fast:
		return EMoveLine::Fast;
	case EPace::Careful:
		return EMoveLine::Careful;
	case EPace::Normal:
		break;
	}
	return EMoveLine::Normal;
}

bool IsDashed(EMoveLine Line)
{
	return Line == EMoveLine::Careful || Line == EMoveLine::FallBack;
}

const TCHAR* ButtonLabel(EOrderButton Button)
{
	switch (Button)
	{
	case EOrderButton::Move:
		return TEXT("MOVE");
	case EOrderButton::Fast:
		return TEXT("FAST");
	case EOrderButton::Careful:
		return TEXT("CAREFUL");
	case EOrderButton::Stop:
		return TEXT("STOP");
	case EOrderButton::Face:
		return TEXT("FACE");
	case EOrderButton::FallBack:
		return TEXT("FALL BACK");
	case EOrderButton::FireMission:
		return TEXT("FIRE MISSION");
	case EOrderButton::FireAtWill:
		return TEXT("FIRE AT WILL");
	case EOrderButton::ReturnFire:
		return TEXT("RETURN FIRE");
	case EOrderButton::HoldFire:
		return TEXT("HOLD FIRE");
	case EOrderButton::Smoke:
		return TEXT("SMOKE");
	case EOrderButton::Screen:
		return TEXT("SCREEN");
	case EOrderButton::Carry:
		return TEXT("CARRY");
	case EOrderButton::Count:
		break;
	}
	return TEXT("");
}

int32 ButtonRow(EOrderButton Button)
{
	return Button >= EOrderButton::FireAtWill ? 1 : 0;
}

bool IsButtonAvailable(EOrderButton Button)
{
	switch (Button)
	{
	case EOrderButton::Move:
	case EOrderButton::Stop:
		return true;
	case EOrderButton::Fast:
	case EOrderButton::Careful:
		return true; // arm the pace for the next right click on ground (#122)
	case EOrderButton::Face:
	case EOrderButton::FallBack:
		return true; // #123
	case EOrderButton::FireMission:
		return true; // #188
	case EOrderButton::FireAtWill:
	case EOrderButton::ReturnFire:
	case EOrderButton::HoldFire:
		return true; // #122
	case EOrderButton::Smoke:
		return true; // #197
	case EOrderButton::Screen:
		return true; // #838 (SetScreen), #840
	case EOrderButton::Carry:
		return true; // #1256 (SetCarry), #1257
	case EOrderButton::Count:
		break;
	}
	return false;
}

bool IsWalkingToCover(FVector2f At, FVector2f Goal, FVector2f CoverCellCentre, float ArriveRadius)
{
	return FVector2f::DistSquared(Goal, CoverCellCentre) <= GoalToleranceMetres * GoalToleranceMetres
		&& FVector2f::DistSquared(At, CoverCellCentre) > ArriveRadius * ArriveRadius;
}

ECoverPip CoverPip(bool bMoving, bool bHasCoverThreat, const FCoverCounts& Counts)
{
	if (bMoving || !bHasCoverThreat || Counts.Seekers <= 0)
	{
		return ECoverPip::None;
	}
	// "At least half", as the squad state (hud.md 5.2): one man in cover does not paint a section in cover.
	if (2 * Counts.Rank2 >= Counts.Seekers)
	{
		return ECoverPip::Filled;
	}
	if (2 * (Counts.Rank2 + Counts.Rank1) >= Counts.Seekers)
	{
		return ECoverPip::Outlined;
	}
	return ECoverPip::None;
}

bool ClipSegment(FVector2D A, FVector2D B, const FBox2D& Box, double& OutEnter, double& OutLeave)
{
	double Enter = 0.0;
	double Leave = 1.0;
	const FVector2D D = B - A;
	// Each edge: P * t <= Q keeps the point inside.
	const double P[4] = {-D.X, D.X, -D.Y, D.Y};
	const double Q[4] = {A.X - Box.Min.X, Box.Max.X - A.X, A.Y - Box.Min.Y, Box.Max.Y - A.Y};
	for (int32 I = 0; I < 4; ++I)
	{
		if (P[I] == 0.0)
		{
			if (Q[I] < 0.0)
			{
				return false; // parallel to this edge and outside it
			}
			continue;
		}
		const double T = Q[I] / P[I];
		if (P[I] < 0.0)
		{
			Enter = FMath::Max(Enter, T);
		}
		else
		{
			Leave = FMath::Min(Leave, T);
		}
	}
	if (Enter > Leave)
	{
		return false;
	}
	OutEnter = Enter;
	OutLeave = Leave;
	return true;
}

TArray<FVector2D> Declutter(TConstArrayView<FIconBox> Icons, float GapPixels, int32 MaxMoves)
{
	TArray<int32> Order;
	Order.Reserve(Icons.Num());
	for (int32 I = 0; I < Icons.Num(); ++I)
	{
		Order.Add(I);
	}
	Order.StableSort([&Icons](int32 A, int32 B) {
		const FIconBox& IA = Icons[A];
		const FIconBox& IB = Icons[B];
		if (IA.bSelected != IB.bSelected)
		{
			return IA.bSelected;
		}
		if (IA.Anchor.Y != IB.Anchor.Y)
		{
			return IA.Anchor.Y > IB.Anchor.Y;
		}
		return IA.Squad < IB.Squad;
	});

	// A box from its bottom centre and size.
	auto BoxAt = [](FVector2D BottomCentre, FVector2D Size) {
		return FBox2D(FVector2D(BottomCentre.X - Size.X * 0.5, BottomCentre.Y - Size.Y),
			FVector2D(BottomCentre.X + Size.X * 0.5, BottomCentre.Y));
	};
	// Strict overlap: boxes that only touch do not collide.
	auto Overlaps = [](const FBox2D& A, const FBox2D& B) {
		return A.Min.X < B.Max.X && B.Min.X < A.Max.X && A.Min.Y < B.Max.Y && B.Min.Y < A.Max.Y;
	};

	TArray<FVector2D> Out;
	Out.SetNum(Icons.Num());
	TArray<TPair<FBox2D, bool>> Placed; // box, selected
	for (int32 I : Order)
	{
		const FIconBox& Icon = Icons[I];
		FVector2D At = Icon.Anchor;
		for (int32 Move = 0;; ++Move)
		{
			const FBox2D Box = BoxAt(At, Icon.Size);
			const bool bHit = Placed.ContainsByPredicate([&](const TPair<FBox2D, bool>& P) {
				return (!Icon.bSelected || P.Value) && Overlaps(Box, P.Key);
			});
			if (!bHit || Move >= MaxMoves)
			{
				Placed.Add({Box, Icon.bSelected});
				break;
			}
			At.Y -= Icon.Size.Y + GapPixels;
		}
		Out[I] = At;
	}
	return Out;
}
// --- Victory -------------------------------------------------------------------------------------------------------

namespace
{
FString MinutesSeconds(uint32 Seconds)
{
	return FString::Printf(TEXT("%u:%02u"), Seconds / 60, Seconds % 60);
}
} // namespace

FString ClockText(uint32 TicksRemaining)
{
	const uint32 PerSecond = static_cast<uint32>(simcore::kTicksPerSecond);
	return MinutesSeconds(TicksRemaining / PerSecond + (TicksRemaining % PerSecond != 0 ? 1 : 0)); // rounded up
}

FString ElapsedText(uint32 Tick)
{
	return MinutesSeconds(Tick / static_cast<uint32>(simcore::kTicksPerSecond)); // rounded down
}

bool IsClockRed(uint32 TicksRemaining, uint32 RedBelowTicks)
{
	return TicksRemaining < RedBelowTicks;
}

ELean MeterLean(int32 Meter)
{
	return Meter > 0 ? ELean::A : Meter < 0 ? ELean::B : ELean::None;
}

float MeterFill(int32 Meter, uint32 CaptureTicks)
{
	if (CaptureTicks == 0)
	{
		return 0.f;
	}
	const double Abs = FMath::Abs(static_cast<double>(Meter));
	return static_cast<float>(FMath::Clamp(Abs / static_cast<double>(CaptureTicks), 0.0, 1.0));
}

FBleed BleedFor(uint32 OwnedByA, uint32 OwnedByB)
{
	// scenarios.md 4: only the side holding fewer points bleeds, by the difference.
	if (OwnedByA > OwnedByB)
	{
		return {1, OwnedByA - OwnedByB};
	}
	if (OwnedByB > OwnedByA)
	{
		return {0, OwnedByB - OwnedByA};
	}
	return {};
}

FString BleedText(uint32 Rate, uint32 IntervalTicks)
{
	const uint32 PerSecond = static_cast<uint32>(simcore::kTicksPerSecond);
	const FString Interval = IntervalTicks % PerSecond == 0
		? FString::Printf(TEXT("%us"), IntervalTicks / PerSecond)
		: FString::Printf(TEXT("%.2fs"), static_cast<double>(IntervalTicks) / PerSecond);
	return FString::Printf(TEXT("▼-%u/%s"), Rate, *Interval);
}

FPointToast CapturedToast(const FString& PointName, bool bByUs)
{
	return bByUs ? FPointToast{PointName + TEXT(" captured"), true}
				 : FPointToast{TEXT("Enemy captured ") + PointName, false};
}

FPointToast NeutralisedToast(const FString& PointName, bool bWasOurs)
{
	return bWasOurs ? FPointToast{PointName + TEXT(" lost"), false}
					: FPointToast{PointName + TEXT(" neutralised"), true};
}

FString FeedLineText(const FFeedLine& Line)
{
	return Line.Count > 1 ? FString::Printf(TEXT("%s \u00D7%d"), *Line.Text, Line.Count) : Line.Text;
}

void FToastFeed::Reset()
{
	Shown.Reset();
	Recent.Reset();
}

void FToastFeed::Push(const FFeedLine& Line, int32 MaxLines, float MergeSeconds)
{
	FFeedLine New = Line; // a copy: Line may be an element of Shown
	const float Now = New.BornSeconds;
	Recent.RemoveAll([Now, MergeSeconds](const FRecent& R) { return Now - R.LastSeconds >= MergeSeconds; });
	FRecent* Seen = Recent.FindByPredicate([&New](const FRecent& R) { return R.Text == New.Text; });
	if (Seen)
	{
		++Seen->Count;
		Seen->LastSeconds = Now;
	}
	else
	{
		Seen = &Recent.Add_GetRef({New.Text, Now, 1});
	}
	New.Count = Seen->Count;
	Shown.RemoveAll([&New](const FFeedLine& L) { return L.Text == New.Text; });
	Shown.Insert(MoveTemp(New), 0);
	const int32 Keep = FMath::Max(1, MaxLines);
	if (Shown.Num() > Keep)
	{
		Shown.SetNum(Keep); // the oldest go
	}
}

void FToastFeed::Expire(float Now, float LifeSeconds)
{
	Shown.RemoveAll([Now, LifeSeconds](const FFeedLine& L) { return Now - L.BornSeconds >= LifeSeconds; });
}

TOptional<FVector2f> FToastFeed::NewestJump() const
{
	return Shown.IsEmpty() ? TOptional<FVector2f>() : Shown[0].Jump;
}

int32 ShakenTicksLeft(uint32 Now, uint32 Until)
{
	return Until > Now ? static_cast<int32>(FMath::Min<uint32>(Until - Now, static_cast<uint32>(MAX_int32))) : 0;
}

FString VehicleMarksText(const FVehicleMarks& Marks)
{
	TArray<FString> Parts;
	const int32 PerSecond = static_cast<int32>(simcore::kTicksPerSecond);
	if (Marks.MissileTicks > 0)
	{
		Parts.Add(FString::Printf(TEXT("Missile %d s"), (Marks.MissileTicks + PerSecond - 1) / PerSecond));
	}
	if (Marks.bImmobilised)
	{
		Parts.Add(TEXT("Immobilised"));
	}
	if (Marks.bDisarmed)
	{
		Parts.Add(TEXT("Gun out"));
	}
	if (Marks.ShakenTicks > 0)
	{
		Parts.Add(FString::Printf(TEXT("Shaken %d s"), (Marks.ShakenTicks + PerSecond - 1) / PerSecond));
	}
	return FString::Join(Parts, TEXT(" · "));
}

bool WarningLit(float RealSeconds, float PulseHz)
{
	return PulseHz > 0.f && FMath::Frac(RealSeconds * PulseHz) < 0.5f;
}

FString VehicleDamageLine(simcore::VehicleOutcome Outcome)
{
	switch (Outcome)
	{
	case simcore::VehicleOutcome::Shaken: return TEXT("Crew shaken");
	case simcore::VehicleOutcome::Mobility: return TEXT("Tracks hit");
	case simcore::VehicleOutcome::Firepower: return TEXT("Main gun knocked out");
	case simcore::VehicleOutcome::KnockedOut: return TEXT("Knocked out");
	case simcore::VehicleOutcome::BrewedUp: return TEXT("Brewed up");
	case simcore::VehicleOutcome::NoEffect: break;
	}
	return FString();
}

FString EnemyVehicleWord(simcore::UnitClass Class)
{
	switch (Class)
	{
	case simcore::UnitClass::Mbt: return TEXT("Enemy tank");
	case simcore::UnitClass::Ifv: return TEXT("Enemy IFV");
	case simcore::UnitClass::Apc: return TEXT("Enemy APC");
	default: return TEXT("Enemy vehicle");
	}
}

TOptional<FPointToast> VehicleDamageToast(const FString& Who, simcore::VehicleOutcome Outcome, bool bOurs)
{
	const FString Line = VehicleDamageLine(Outcome);
	if (Line.IsEmpty())
	{
		return {};
	}
	return FPointToast{Who + TEXT(": ") + Line, !bOurs};
}

TOptional<FPointToast> CrewLostToast(const FString& Who, uint32 Survived, bool bOurs)
{
	if (Survived > 0)
	{
		return {};
	}
	return FPointToast{Who + TEXT(": Crew lost"), !bOurs};
}

TOptional<FBanner> BannerFor(const simcore::MatchOutcome& Outcome, uint32 LocalPlayer)
{
	using simcore::MatchEndReason;
	using simcore::MatchState;
	if (Outcome.state == MatchState::Running)
	{
		return {};
	}
	// Reason words by result: annihilation, tickets, else time. hud.md 9.3 gives the winner's; the others follow it.
	auto Pick = [&Outcome](const TCHAR* Annihilation, const TCHAR* Tickets) -> FString {
		switch (Outcome.reason)
		{
		case MatchEndReason::Annihilation:
			return Annihilation;
		case MatchEndReason::Tickets:
			return Tickets;
		case MatchEndReason::Time:
		case MatchEndReason::None:
			break;
		}
		return TEXT("Time");
	};
	if (Outcome.state == MatchState::Draw)
	{
		return FBanner{EBannerResult::Draw, TEXT("Draw"), Pick(TEXT("Both sides beaten"), TEXT("Both out of tickets"))};
	}
	if (Outcome.winner == LocalPlayer)
	{
		return FBanner{EBannerResult::Victory, TEXT("Victory"), Pick(TEXT("Enemy destroyed"), TEXT("Held more ground"))};
	}
	return FBanner{EBannerResult::Defeat, TEXT("Defeat"), Pick(TEXT("Our force destroyed"), TEXT("Enemy held more ground"))};
}
FVector2D SmallCardTopLeft(int32 Index, int32 Count, int32 PerRow, FVector2D Card, float Gap, float Margin, float ScreenHeight)
{
	const int32 Rows = (Count + PerRow - 1) / PerRow;
	const int32 Row = Index / PerRow;
	return FVector2D(Margin + (Index % PerRow) * (Card.X + Gap),
		ScreenHeight - Margin - Card.Y - (Rows - 1 - Row) * (Card.Y + Gap));
}

FString CutWithEllipsis(const FString& Text, float PxRef, float MaxWidth, FTextWidth Width)
{
	if (Width(Text, PxRef) <= MaxWidth)
	{
		return Text;
	}
	const FString Ellipsis = TEXT("\u2026");
	for (int32 Len = Text.Len() - 1; Len >= 0; --Len)
	{
		FString Cut = Text.Left(Len);
		Cut.TrimEndInline();
		Cut += Ellipsis;
		if (Width(Cut, PxRef) <= MaxWidth)
		{
			return Cut;
		}
	}
	return FString();
}

FString OrderButtonKey(const UContentionOrderSettings& Orders, EOrderButton Button)
{
	const TArray<FKey>* Keys = Button == EOrderButton::Move ? &Orders.MoveKeys
		: Button == EOrderButton::Careful					? &Orders.CarefulKeys
		: Button == EOrderButton::Stop						? &Orders.StopKeys
		: Button == EOrderButton::FireAtWill				? &Orders.FireAtWillKeys
		: Button == EOrderButton::ReturnFire				? &Orders.ReturnFireKeys
		: Button == EOrderButton::HoldFire					? &Orders.HoldFireKeys
		: Button == EOrderButton::Smoke						? &Orders.SmokeKeys
		: Button == EOrderButton::Screen					? &Orders.ScreenKeys
		: Button == EOrderButton::Carry						? &Orders.CarryKeys
		: Button == EOrderButton::FireMission				? &Orders.FireMissionKeys
															: nullptr;
	return Keys && !Keys->IsEmpty() ? (*Keys)[0].GetDisplayName(false).ToString() : FString();
}

TArray<FOrderButtonRect> LayoutOrderBar(float ScreenWidth, float ScreenHeight, const FOrderBarMetrics& Metrics, FTextWidth Width,
	TFunctionRef<FString(EOrderButton)> KeyText, bool bSmokeShown, bool bFireMissionShown, bool bScreenShown, bool bCarryShown)
{
	TArray<FOrderButtonRect> Out;
	const float BarTop = ScreenHeight - Metrics.Margin - 2.f * Metrics.ButtonHeight - Metrics.Gap;
	for (int32 Row = 0; Row < 2; ++Row)
	{
		TArray<EOrderButton> Buttons;
		for (int32 I = 0; I < static_cast<int32>(EOrderButton::Count); ++I)
		{
			if (ButtonRow(static_cast<EOrderButton>(I)) == Row && (bSmokeShown || static_cast<EOrderButton>(I) != EOrderButton::Smoke)
				&& (bFireMissionShown || static_cast<EOrderButton>(I) != EOrderButton::FireMission)
				&& (bScreenShown || static_cast<EOrderButton>(I) != EOrderButton::Screen)
				&& (bCarryShown || static_cast<EOrderButton>(I) != EOrderButton::Carry))
			{
				Buttons.Add(static_cast<EOrderButton>(I));
			}
		}
		TArray<float> Widths;
		float Total = Metrics.Gap * (Buttons.Num() - 1);
		for (EOrderButton B : Buttons)
		{
			const FString Key = KeyText(B);
			const float KeyW = Key.IsEmpty() ? 0.f : Width(Key, Metrics.KeyPx) + Metrics.KeyGap;
			Widths.Add(Width(ButtonLabel(B), Metrics.LabelPx) + KeyW + Metrics.Padding * 2.f);
			Total += Widths.Last();
		}
		float X = (ScreenWidth - Total) * 0.5f;
		const float Y = BarTop + Row * (Metrics.ButtonHeight + Metrics.Gap);
		for (int32 I = 0; I < Buttons.Num(); ++I)
		{
			Out.Add({Buttons[I], FBox2D(FVector2D(X, Y), FVector2D(X + Widths[I], Y + Metrics.ButtonHeight))});
			X += Widths[I] + Metrics.Gap;
		}
	}
	return Out;
}
} // namespace ContentionHud
