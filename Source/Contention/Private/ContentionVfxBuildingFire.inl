// Building fire (#1035, docs/design/building-fire.md 12): included at the end of ContentionVfxComponent.cpp, whose file-local
// constants (BookArt, FlipFlashGain, FireballGlow, ...) it uses. Everything drawn here is read from the sim every frame:
// buildingFireStage(b) and buildingFireTick(b) for the stage and its age, smokeClouds() for the fire cloud's density, the drawn
// building's footprint and storeys, or its drawn ruin kit's openings (#1073), for where the windows and the roof are. Nothing is
// read back (CLAUDE.md rule 3). The look (flame and smoke materials, the burnt kit) is Codex's; these are the engine's parts using
// the wreck fire's clips.

namespace
{
// Parts of a building's fire, the index into FBuildingFireFx::Carry.
enum EFirePart : int32
{
	PartWindowSmoke = 0,
	PartWindowFlame,
	PartRoofSmoke,
	PartRoofFlame,
	PartColumn,
	PartSmoulder,
	PartEmbers,
};
constexpr int32 MaxFireEmitPerFrame = 24; // per part per building: a long hitch must not dump a minute of smoke at once
constexpr int32 MaxRoofPoints = 10;
constexpr float WindowSillM = 1.4f;       // a window anchor's height over its storey's floor
constexpr float RoofAboveEavesM = 1.f;    // smoke and flames through an intact roof start this far over the eaves
constexpr float FireMaxDtS = 0.25f;       // the longest frame the emission catches up on
// A footprint window's smoke starts this far over its anchor, jittered this far across; its flame's foot drops a quarter of its
// size. A kit opening's anchors are measured (RUIN_FIRE.md step 4): none of these apply to it.
constexpr float WindowSmokeLiftCm = 60.f;
constexpr float WindowSmokeJitterCm = 40.f;
constexpr float WindowFlameDrop = 0.25f;
} // namespace

bool UContentionVfxComponent::BuildingFireAnchors(FBuildingFireFx& F) const
{
	const AContentionMapView* MapView = Subsystem ? Subsystem->GetMapView() : nullptr;
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const ContentionBuildingMesh::FBuildingSpec* Spec = MapView ? MapView->GetBuildingSpec(static_cast<int32>(F.Building)) : nullptr;
	if (!Sim || !Spec || Spec->Polygon.Num() < 3 || F.Building >= Sim->buildingCount())
	{
		return false;
	}
	const float LiftCm = ContentionMapMesh::GroundLiftCm;
	const int32 Index = static_cast<int32>(F.Building);
	const int32 Drawn = MapView->GetBuildingStateDrawn(Index);
	const bool bRuin = Drawn >= ContentionBuildingMesh::StateRuined;
	const int32 Storeys = bRuin ? 0 : FMath::Clamp(Spec->FloorsKept, 1, FMath::Max(1, Spec->Floors));
	F.FloorsKept = bRuin ? 0 : Spec->FloorsKept; // as EmitBuildingFires compares it: the anchors are remade when the drawn storeys change
	F.DrawSerial = MapView->GetBuildingDrawSerial(Index); // and when the building is drawn anew (a new kit, the same storeys)
	F.Windows.Reset();
	F.WindowSmoke.Reset();
	F.WindowOut.Reset();
	F.WindowIndex.Reset();
	F.WindowKit.Reset();
	// Walls drawn by the ruin kit (#1073): the window fire stands in the kit's real openings, and the footprint's windows apply only
	// to the intact body under the kit (FBuildingSpec::KitBodyM). A solid kit wall gets no guessed window; a full ruin burns low on
	// its rubble with no window fire at all. An intact model or the procedural shell keeps the footprint's windows.
	TArray<ContentionRuinFire::FAnchor> Kit;
	const bool bKitWalls = !bRuin && MapView->GetKitOpenings(Index, Kit);
	const float FootprintTopM = bKitWalls ? Spec->KitBodyM : Spec->HeightM;
	const TArray<ContentionBuildingFire::FWindow> Windows =
		ContentionBuildingFire::WindowPoints(Spec->Polygon, FireLook.WindowSpacingM, FireLook.WindowOutsetM);
	for (int32 S = 0; S < Storeys; ++S)
	{
		const float ZCm = (Spec->BaseM + static_cast<float>(S) * Spec->StoreyM + WindowSillM) * CmPerMetre + LiftCm;
		if (ZCm > (Spec->BaseM + FootprintTopM) * CmPerMetre + LiftCm)
		{
			break; // a storey over the eaves (a loft under the roof) or in the kit's walls has no footprint windows
		}
		for (int32 W = 0; W < Windows.Num(); ++W)
		{
			const FVector At = ContentionCoords::ToWorld(Windows[W].AtM, ZCm);
			F.Windows.Add(At);
			F.WindowSmoke.Add(At + FVector(0.f, 0.f, WindowSmokeLiftCm));
			F.WindowOut.Add((ContentionCoords::ToWorld(Windows[W].AtM + Windows[W].Normal, 0.f) - ContentionCoords::ToWorld(Windows[W].AtM, 0.f)).GetSafeNormal());
			F.WindowIndex.Add(W);
			F.WindowKit.Add(0);
		}
	}
	for (int32 K = 0; K < Kit.Num(); ++K)
	{
		F.Windows.Add(Kit[K].FlameAt);
		F.WindowSmoke.Add(Kit[K].SmokeAt);
		F.WindowOut.Add(Kit[K].Out);
		F.WindowIndex.Add(Windows.Num() + K);
		F.WindowKit.Add(1);
	}
	UE_LOG(LogContention, Display, TEXT("Fire: building %u anchors at stage %d (draw %d): %d kit openings, %d footprint windows%s"), F.Building,
		F.Stage, F.DrawSerial, Kit.Num(), F.Windows.Num() - Kit.Num(), bKitWalls ? TEXT(", kit walls") : TEXT(""));
	// Over the roof, or once the roof is in (stage 3) on the top of the walls left standing; a ruin burns low on its rubble.
	const bool bRoofGone = ContentionBuildingFire::RoofGone(F.Stage);
	const float TopM = bRuin ? 0.6f
		: bRoofGone ? FMath::Min(Spec->HeightM, static_cast<float>(Storeys) * Spec->StoreyM)
					: Spec->HeightM + RoofAboveEavesM;
	const float RoofZCm = (Spec->BaseM + TopM) * CmPerMetre + LiftCm;
	F.RoofPoints.Reset();
	const std::vector<simcore::CellXY>& Cells = Sim->buildingInfo(F.Building).cells;
	const int32 Step = FMath::Max(1, FMath::DivideAndRoundUp(static_cast<int32>(Cells.size()), MaxRoofPoints));
	for (int32 I = 0; I < static_cast<int32>(Cells.size()); I += Step)
	{
		const simcore::Vec2 C = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cells[I].x), static_cast<uint32>(Cells[I].y));
		F.RoofPoints.Add(ContentionCoords::ToWorld(FVector2f(C.x, C.y), RoofZCm));
	}
	F.CloudCell = ContentionBuildingFire::CloudCentreCell(Spec->Polygon);
	const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(FMath::Max(0, F.CloudCell.X)),
		static_cast<uint32>(FMath::Max(0, F.CloudCell.Y)));
	F.Column = ContentionCoords::ToWorld(FVector2f(Centre.x, Centre.y), RoofZCm + 100.f);
	// #1106: the volume column's root. Codex's measured root (ROOF_SMOKE.md) while a listed model stands intact (the drawn mesh is
	// SM_<model> itself, at state 0 or under state 1's soot and debris) on the footprint it was measured on: the cloud cell's centre,
	// east_m east (2 m only for the L-shaped village_house_2), base + root_m high (the model's 10 cm sink is in root_m; no
	// GroundLiftCm, no extra metre, no jitter). Otherwise (a damage state's SM_<model>_s<N>, the procedural building, a ruin kit, an
	// unknown model or a changed footprint) the #1035 point without the puffs' extra metre, which follows the storeys left standing
	// and then the rubble. The sim's cloud (cell, density, footprint) is not moved.
	F.ColumnModel = nullptr;
	F.ColumnRoot = F.Column - FVector(0.f, 0.f, 100.f);
	const UStaticMeshComponent* Model = MapView->GetBuildingModel(Index);
	const UStaticMesh* Mesh = Model ? Model->GetStaticMesh() : nullptr;
	if (const ContentionRoofColumn::FRoot* Root = Mesh ? ContentionRoofColumn::RootOf(Mesh->GetName()) : nullptr)
	{
		const FVector2f CellCentreM(Centre.x, Centre.y);
		if (ContentionRoofColumn::FitsFootprint(*Root, CellCentreM, ContentionBuildingModel::PolygonCentroid(Spec->Polygon)))
		{
			F.ColumnModel = Root->Model;
			F.ColumnRoot = ContentionCoords::ToWorld(CellCentreM + FVector2f(Root->EastM, 0.f), (Spec->BaseM + Root->RootM) * CmPerMetre);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Fire: building %u's model %s stands on a footprint column_roots.json was not measured on; "
				"its column rises from the #1035 point"), F.Building, Root->Model);
		}
	}
	UE_LOG(LogContention, Display, TEXT("Fire: building %u column root (%.0f, %.0f, %.0f) cm, %s"), F.Building, F.ColumnRoot.X, F.ColumnRoot.Y,
		F.ColumnRoot.Z, F.ColumnModel ? *FString::Printf(TEXT("measured for %s"), F.ColumnModel) : TEXT("the #1035 point"));
	return true;
}

ContentionBuildingFire::FLevels UContentionVfxComponent::BuildingFireLevels(uint32 Building, int32 Stage) const
{
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	const int32 Class = Sim.buildingFireClass(Building);
	if (!Data || !Data->combat || !Data->combat->buildingFire.enabled || Class <= 0
		|| Class > static_cast<int32>(simcore::kFireClassCount) || Sim.buildingFireTick(Building) < 0)
	{
		return {};
	}
	const simcore::FireClassRule& Rule = Data->combat->buildingFire.cls(static_cast<simcore::FireClass>(Class));
	const float AgeS = static_cast<float>(static_cast<int64>(Sim.tick()) - Sim.buildingFireTick(Building)) / simcore::kTicksPerSecond;
	const float StageAgeS = AgeS - ContentionBuildingFire::StageStartS(Stage, Rule.untenableS, Rule.fallS, Rule.burnS);
	return ContentionBuildingFire::LevelsAt(Stage, StageAgeS, FireLook);
}

void UContentionVfxComponent::EmitBuildingFires(float Now)
{
	ColumnXf.Reset();
	ColumnData.Reset();
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	if (!Sim || !Sim->fireOn() || CVarBuildingFireFx.GetValueOnGameThread() == 0)
	{
		BuildingFires.Reset();
		return;
	}
	using namespace ContentionBuildingFire;
	// The fire clouds' densities by centre cell (building-fire.md 9: one per burning building, at its bbox centre's cell).
	TMap<FIntPoint, float> CloudDensity;
	for (const simcore::SmokeCloudView& C : Sim->smokeClouds())
	{
		if (C.source == simcore::SmokeSource::Fire)
		{
			CloudDensity.Add(FIntPoint(C.centre.x, C.centre.y), static_cast<float>(C.density));
		}
	}
	// Follow the sim: a building with a stage gets an entry (ascending building), one with none, or out and done, loses it.
	const uint32 Count = static_cast<uint32>(Sim->buildingCount());
	TArray<FBuildingFireFx> Next;
	int32 Old = 0;
	for (uint32 B = 0; B < Count; ++B)
	{
		while (BuildingFires.IsValidIndex(Old) && BuildingFires[Old].Building < B)
		{
			++Old;
		}
		const int32 Stage = Sim->buildingFireStage(B);
		if (Stage == StageNone || (Stage == StageOut && BuildingFireLevels(B, Stage).Smoulder <= 0.f))
		{
			continue;
		}
		if (BuildingFires.IsValidIndex(Old) && BuildingFires[Old].Building == B)
		{
			Next.Add(MoveTemp(BuildingFires[Old]));
		}
		else
		{
			FBuildingFireFx& F = Next.AddDefaulted_GetRef();
			F.Building = B;
			F.Seed = HashCombine(B, 0xF1BEu);
			F.Random.Initialize(static_cast<int32>(F.Seed));
		}
	}
	BuildingFires = MoveTemp(Next);
	PeakBuildingFires = FMath::Max(PeakBuildingFires, BuildingFires.Num());
	const bool bFlips = FlipsReady();
	const FVector Wind = WindCmps();
	const bool bColumnVolume = RoofColumnMaterial() != nullptr; // #1106: the volume column instead of the column puffs, never both
	const bool bNoColumn = CVarRoofColumn.GetValueOnGameThread() < 0; // look-dev: neither (the cost baseline)
	int32 Columns = 0, Measured = 0;
	for (FBuildingFireFx& F : BuildingFires)
	{
		const int32 Stage = Sim->buildingFireStage(F.Building);
		const bool bFell = F.Stage != StageNone && F.Stage < StageFallen && Stage == StageFallen; // seen falling, not loaded fallen
		const int32 Drawn = Subsystem->GetMapView() ? Subsystem->GetMapView()->GetBuildingStateDrawn(static_cast<int32>(F.Building)) : -1;
		const ContentionBuildingMesh::FBuildingSpec* Spec =
			Subsystem->GetMapView() ? Subsystem->GetMapView()->GetBuildingSpec(static_cast<int32>(F.Building)) : nullptr;
		const int32 Floors = Drawn >= ContentionBuildingMesh::StateRuined ? 0 : (Spec ? Spec->FloorsKept : -1);
		const int32 Serial = Subsystem->GetMapView() ? Subsystem->GetMapView()->GetBuildingDrawSerial(static_cast<int32>(F.Building)) : -1;
		const bool bRemake = F.Stage != Stage || F.FloorsKept != Floors || F.DrawSerial != Serial;
		const int32 WasStage = F.Stage;
		F.Stage = Stage; // BuildingFireAnchors reads it
		if (bRemake && !BuildingFireAnchors(F))
		{
			// Not drawn yet (no spec): keep the last stage so the next frame tries again, instead of an entry that never gets anchors.
			F.Stage = WasStage;
			F.Light = 0.f;
			continue;
		}
		const float Dt = F.LastNow < 0.f ? 0.f : FMath::Clamp(Now - F.LastNow, 0.f, FireMaxDtS);
		F.LastNow = Now;
		const FLevels L = BuildingFireLevels(F.Building, Stage);
		F.Light = L.Light;
		FRandomStream& R = F.Random;
		auto Due = [&](EFirePart Part, float Rate) {
			F.Carry[Part] += FMath::Max(0.f, Rate) * Dt;
			const int32 N = FMath::Min(FMath::FloorToInt(F.Carry[Part]), MaxFireEmitPerFrame);
			F.Carry[Part] = FMath::Min(F.Carry[Part] - static_cast<float>(N), 1.f);
			return N;
		};
		auto Smoke = [&](const FVector& At, const FVector& Out, float SizeM, const FLinearColor& Colour, float Alpha, float RiseMps,
						 float JitterCm = WindowSmokeJitterCm) {
			const float Size = SizeM * CmPerMetre * R.FRandRange(0.8f, 1.2f);
			FParticle& P = Add(EKind::Puff, At + FVector(R.FRandRange(-JitterCm, JitterCm), R.FRandRange(-JitterCm, JitterCm), 0.f), Now,
				FireLook.SmokeLifeS * R.FRandRange(0.8f, 1.2f), Size, Size * FireLook.SmokeGrow, Colour, 0);
			P.Vel = Wind * 0.6f + Out * 80.f + FVector(R.FRandRange(-40.f, 40.f), R.FRandRange(-40.f, 40.f), RiseMps * CmPerMetre);
			P.Drag = 0.15f;
			P.Alpha0 = Alpha;
			P.FadeIn = 0.1f;
			P.Cell = static_cast<uint8>(R.RandRange(0, 3));
			P.Roll = R.FRandRange(0.f, 360.f);
			P.Spin = R.FRandRange(-10.f, 10.f);
			P.Read = Config.ReadSecondary;
		};
		// Flames: Codex's wreck fire clip (#907) standing on the anchor, else short glows licking upward. Effect 0: outside the
		// impact budget, as a wreck's fire.
		const float ClipS = BookArt[static_cast<int32>(EBook::WreckFire)].ClipS;
		const FLinearColor FlipGain = FLinearColor(1.f, 0.8f, 0.6f) * (FlipFlashGain * 0.8f);
		// bInOpening: a ruin kit opening's measured foot (#1073), drawn where it is: no drop and no slide toward the camera, so the
		// opening's surround hides its base.
		auto Flame = [&](const FVector& At, const FVector& Out, float SizeM, float Level, bool bInOpening = false) {
			const float Size = SizeM * CmPerMetre * R.FRandRange(0.75f, 1.1f) * FMath::Lerp(0.6f, 1.f, Level);
			if (bFlips)
			{
				const FVector Foot = bInOpening ? At : At - FVector(0, 0, Size * WindowFlameDrop);
				FParticle& P = AddFlip(EBook::WreckFire, Foot, (FVector::UpVector + Out * 0.35f).GetSafeNormal(), Now,
					ClipS * R.FRandRange(0.9f, 1.1f), Size, Size, FlipGain, 0);
				P.Alpha0 = FMath::Min(1.f, 0.4f + Level);
				P.MinPx = Config.FlashMinPx;
				P.Read = Config.ReadSecondary;
				P.bNoPull = bInOpening;
			}
			else
			{
				FParticle& P = Add(EKind::Glow, At + Out * 30.f, Now, 0.6f * R.FRandRange(0.7f, 1.2f), Size, Size * 0.4f,
					FireLook.FlameColour * FireballGlow, 0);
				P.Vel = Out * 60.f + FVector(0, 0, R.FRandRange(150.f, 320.f));
				P.MinPx = Config.FlashMinPx;
				P.Read = Config.ReadSecondary;
			}
		};
		// One flame per lit anchor about every 0.6 clip (overlapping clips read as a steady fire), or FlamesPerS glows.
		const float FlameRate = bFlips ? 1.6f / FMath::Max(0.1f, ClipS) : FireLook.FlamesPerS;
		// The roof falls in (stage 3 begins, seen live): a burst of embers and a gout of dark smoke over the roof.
		if (bFell && F.RoofPoints.Num() > 0)
		{
			++NumRoofFalls;
			for (int32 K = 0; K < FireLook.FallSparks; ++K)
			{
				const FVector At = F.RoofPoints[R.RandRange(0, F.RoofPoints.Num() - 1)];
				FParticle& P = Add(EKind::Glow, At, Now + R.FRandRange(0.f, 0.4f), R.FRandRange(1.2f, 3.f), 30.f, 10.f,
					SparkColour * SparkGlow, 0);
				const FVector Dir = FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), R.FRandRange(0.6f, 1.6f)).GetSafeNormal();
				P.Vel = Dir * FireLook.FallSparkSpeedCm * R.FRandRange(0.5f, 1.f);
				P.Gravity = 350.f;
				P.Drag = 0.6f;
				P.MinPx = 1.5f;
				P.Read = Config.ReadSecondary;
			}
			for (const FVector& At : F.RoofPoints)
			{
				Smoke(At, FVector::ZeroVector, FireLook.SmokeM * 1.6f, FireLook.SmokeColour, 0.7f, FireLook.SmokeRiseMps * 2.f);
			}
		}
		// Smoke out of the windows (1, 2, less in 3), from the top of the window, leaning out and up.
		if (F.Windows.Num() > 0)
		{
			for (int32 K = Due(PartWindowSmoke, FireLook.WindowSmokePerS * F.Windows.Num() * L.WindowSmoke); K > 0; --K)
			{
				const int32 W = R.RandRange(0, F.Windows.Num() - 1);
				Smoke(F.WindowSmoke[W], F.WindowOut[W], FireLook.SmokeM * 0.7f, FireLook.SmokeColour, 0.5f, FireLook.SmokeRiseMps,
					F.WindowKit[W] ? 0.f : WindowSmokeJitterCm);
			}
			// Flames at the lit windows: the first few in stage 1, all of them from 2 (the same windows on every storey).
			int32 Lit = 0;
			for (int32 W = 0; W < F.Windows.Num(); ++W)
			{
				Lit += WindowAlight(F.Seed, F.WindowIndex[W], L.FlameShare) ? 1 : 0;
			}
			for (int32 K = Lit > 0 ? Due(PartWindowFlame, FlameRate * Lit * (L.WindowFlame > 0.f ? 1.f : 0.f)) : 0; K > 0; --K)
			{
				int32 Pick = R.RandRange(0, Lit - 1);
				for (int32 W = 0; W < F.Windows.Num(); ++W)
				{
					if (WindowAlight(F.Seed, F.WindowIndex[W], L.FlameShare) && Pick-- == 0)
					{
						Flame(F.Windows[W], F.WindowOut[W], FireLook.FlameM, L.WindowFlame, F.WindowKit[W] != 0);
						break;
					}
				}
			}
		}
		if (F.RoofPoints.Num() > 0)
		{
			// Smoke through the roof (1, 2), flames through it once it is in (3), embers rising off them.
			for (int32 K = Due(PartRoofSmoke, FireLook.RoofSmokePerS * F.RoofPoints.Num() * L.RoofSmoke); K > 0; --K)
			{
				Smoke(F.RoofPoints[R.RandRange(0, F.RoofPoints.Num() - 1)], FVector::ZeroVector, FireLook.SmokeM, FireLook.SmokeColour, 0.55f,
					FireLook.SmokeRiseMps * 1.3f);
			}
			for (int32 K = Due(PartRoofFlame, FlameRate * F.RoofPoints.Num() * 0.6f * (L.RoofFlame > 0.f ? 1.f : 0.f)); K > 0; --K)
			{
				Flame(F.RoofPoints[R.RandRange(0, F.RoofPoints.Num() - 1)], FVector::ZeroVector, FireLook.FlameM * FireLook.RoofFlameScale, L.RoofFlame);
			}
			for (int32 K = Due(PartEmbers, 8.f * L.RoofFlame); K > 0; --K)
			{
				FParticle& P = Add(EKind::Glow, F.RoofPoints[R.RandRange(0, F.RoofPoints.Num() - 1)], Now, R.FRandRange(1.5f, 3.f), 14.f, 6.f,
					SparkColour * SparkGlow, 0);
				P.Vel = Wind * 0.5f + FVector(R.FRandRange(-60.f, 60.f), R.FRandRange(-60.f, 60.f), R.FRandRange(250.f, 550.f));
				P.Drag = 0.4f;
				P.MinPx = 1.f;
				P.Read = Config.ReadSecondary;
			}
			// Stage 4: a thin grey thread off the ashes, dying away.
			for (int32 K = Due(PartSmoulder, 1.2f * L.Smoulder); K > 0; --K)
			{
				Smoke(F.RoofPoints[R.RandRange(0, F.RoofPoints.Num() - 1)], FVector::ZeroVector, FireLook.SmokeM * 0.6f, FireLook.SmoulderColour,
					0.35f * L.Smoulder + 0.1f, FireLook.SmokeRiseMps * 0.6f);
			}
		}
		// The dark column over the fire cloud's centre, as strong as the cloud is dense (it builds over its first 30 s); drawn
		// freely above the ground: the sim's smoke does not block above it (building-fire.md 9, 12). #1106: Codex's volume column
		// when its material is built and Contention.RoofColumn is on, else #1035's puffs.
		const float* Density = CloudDensity.Find(F.CloudCell);
		if (bColumnVolume)
		{
			if (AddRoofColumn(F, Stage, L.Column, L.Light, Density, Now))
			{
				++Columns;
				Measured += F.ColumnModel ? 1 : 0;
			}
		}
		else if (!bNoColumn) // #1035 puffs (an else, not a continue: code added after this runs for the volume too)
		{
			const float ColumnLevel = L.Column * (Density ? FMath::Max(0.25f, *Density) : 0.25f);
			for (int32 K = Due(PartColumn, FireLook.ColumnPerS * ColumnLevel); K > 0; --K)
			{
				const float Size = FireLook.ColumnM * CmPerMetre * R.FRandRange(0.8f, 1.2f);
				FParticle& P = Add(EKind::Puff, F.Column + FVector(R.FRandRange(-150.f, 150.f), R.FRandRange(-150.f, 150.f), 0.f), Now,
					FireLook.ColumnLifeS * R.FRandRange(0.85f, 1.15f), Size, Size * FireLook.ColumnGrow, FireLook.SmokeColour, 0);
				P.Vel = Wind + FVector(R.FRandRange(-50.f, 50.f), R.FRandRange(-50.f, 50.f), FireLook.ColumnRiseMps * CmPerMetre);
				P.Drag = 0.05f;
				P.Alpha0 = 0.6f * FMath::Min(1.f, ColumnLevel + 0.2f);
				P.FadeIn = 0.1f;
				P.Cell = static_cast<uint8>(R.RandRange(0, 3));
				P.Roll = R.FRandRange(0.f, 360.f);
				P.Spin = R.FRandRange(-8.f, 8.f);
				P.Read = Config.ReadSecondary;
			}
		}
	}
	PeakColumns = FMath::Max(PeakColumns, Columns);
	PeakColumnsMeasured = FMath::Max(PeakColumnsMeasured, Measured);
}

UMaterialInterface* UContentionVfxComponent::RoofColumnMaterial() const
{
	if (!RoofColumn)
	{
		return nullptr;
	}
	switch (CVarRoofColumn.GetValueOnGameThread())
	{
	case 1:
		return RoofPlumeMaterial;
	case 2:
		return RoofSmokeMaterial;
	default:
		return nullptr;
	}
}

bool UContentionVfxComponent::AddRoofColumn(const FBuildingFireFx& F, int32 Stage, float ColumnLevel, float Ember, const float* Density,
	float Now)
{
	using namespace ContentionRoofColumn;
	// The fire's age from the sim's tick and t_i (a loaded game draws the same column), and how long it has been out (stage 4).
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	const int32 Class = Sim.buildingFireClass(F.Building);
	if (!Data || !Data->combat || Class <= 0 || Class > static_cast<int32>(simcore::kFireClassCount) || Sim.buildingFireTick(F.Building) < 0)
	{
		return false;
	}
	const simcore::FireClassRule& Rule = Data->combat->buildingFire.cls(static_cast<simcore::FireClass>(Class));
	const float AgeS = static_cast<float>(static_cast<int64>(Sim.tick()) - Sim.buildingFireTick(F.Building)) / simcore::kTicksPerSecond;
	const float OutAgeS = Stage == ContentionBuildingFire::StageOut
		? AgeS - ContentionBuildingFire::StageStartS(Stage, Rule.untenableS, Rule.fallS, Rule.burnS)
		: -1.f;
	FPayload P;
	P.Span = SpanAt(AgeS, OutAgeS, FireLook.ColumnRiseMps);
	P.Heading = HeadingFor(WindCmps(), FireLook.ColumnRiseMps);
	const float Fade = CVarRoofColumnNearFade.GetValueOnGameThread() != 0
		? NearFade(AxisDistanceM(CameraView.Location, F.ColumnRoot, P.Heading, P.Span))
		: 1.f;
	P.Load01 = Load(Stage, ColumnLevel, Density) * Fade;
	if (P.Span.IsEmpty() || !(P.Load01 > 0.f))
	{
		return false;
	}
	P.Cycle = Cycle(Now, F.Seed);
	// Toward the sun (the level's directional light), dimmed to nothing as the weather dims the sun (ROOF_SMOKE.md: zero in full
	// overcast); the sky's ambient at FLook's gain.
	const simcore::WeatherConfig* Schedule = Subsystem->GetWeather();
	const float SunDim = Schedule
		? FMath::Clamp(ContentionWeather::LookAt(*Schedule, Sim.tick(), Config.Weather, Config.WeatherDefault).SunDim, 0.f, 1.f)
		: 0.f;
	P.Sun = SunAxes(BoreSunDir() * (1.f - SunDim), P.Heading);
	P.Skylight = FireLook.ColumnSkylight;
	P.Ember = FMath::Clamp(Ember, 0.f, 1.f);
	ColumnXf.Add(CubeTransform(F.ColumnRoot, P.Heading));
	Pack(P, ColumnData);
	return true;
}
