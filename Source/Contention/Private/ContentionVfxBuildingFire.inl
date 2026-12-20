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
	F.FloorsKept = bRuin ? 0 : Spec->FloorsKept; // as EmitBuildingFires compares it: the anchors are remade when the drawn storeys change
	F.DrawSerial = MapView->GetBuildingDrawSerial(Index); // and when the building is drawn anew (a new kit, the same storeys)
	F.Windows.Reset();
	F.WindowSmoke.Reset();
	F.WindowOut.Reset();
	F.WindowIndex.Reset();
	F.WindowKit.Reset();
	F.WindowCube.Reset();
	F.WindowRatio.Reset();
	F.WindowSlot.Reset();
	F.KitInstances.Reset();
	auto AddWindow = [&F](const FVector& Foot, const FVector& SmokeAt, const FVector& Out, int32 Ordinal, uint8 Kind) {
		F.Windows.Add(Foot);
		F.WindowSmoke.Add(SmokeAt);
		F.WindowOut.Add(Out);
		F.WindowIndex.Add(Ordinal);
		F.WindowKit.Add(Kind);
		F.WindowCube.Add(FTransform::Identity);
		F.WindowRatio.Add(FVector2f::UnitVector);
		F.WindowSlot.Add(FIntVector(INDEX_NONE));
	};
	// Walls drawn by the ruin kit (#1073): the window fire stands in the kit's real openings. The procedural mesh's windows (#1105)
	// are its real frames (FFacadeWriter::Window: every storey it draws, entrances skipped, the kit body's windows under a kit), so a
	// fire never stands on a pier or a door. An intact model or the grey box keeps the footprint's points; a solid kit wall gets no
	// guessed window; a full ruin burns low on its rubble with no window fire at all.
	TArray<ContentionRuinFire::FAnchor> Kit;
	const bool bKitWalls = !bRuin && MapView->GetKitOpenings(Index, Kit);
	// #1226: at state 3 the half that fell is rubble (its half-down model, or the shell's ruined faces): no footprint window stands
	// there, and the body and roof fire over its cells burn low on the rubble as a ruin's does. The sim's cells and cloud are not moved.
	const uint8 Fallen = MapView->GetBuildingFallenHalfDrawn(Index);
	const auto OnFallenHalf = [&](FVector2f AtM) {
		return Fallen != ContentionBuildingModel::HalfNone && ContentionBuildingModel::HalfAt(Spec->Polygon, AtM) == Fallen;
	};
	const float RubbleZCm = (Spec->BaseM + 0.6f) * CmPerMetre + LiftCm; // a ruin's fire height (TopM below)
	int32 FallenSkipped = 0;
	// #1226: a half-down model's standing openings are its Window_ sockets (the garrison's panes, #1202): the window fire stands in them
	// as Codex's panes, as in the shell's drawn frames, not at footprint points out on the walls.
	const TArray<ContentionBuildingMesh::FWindowFrame>* Frames = MapView->GetWindowFrames(Index);
	TArray<ContentionGarrisonWindows::FPane> SocketPanes;
	if (!Frames && Fallen != ContentionBuildingModel::HalfNone)
	{
		MapView->GetBuildingModelPanes(Index, SocketPanes); // empty when the shell and ruin kit draw it
	}
	int32 Points = 0;
	if (Frames)
	{
		for (int32 K = 0; K < Frames->Num(); ++K)
		{
			const ContentionBuildingMesh::FWindowFrame& Fr = (*Frames)[K];
			const FVector2f SillM = Fr.A + Fr.U * Fr.AlongM;
			const float SillCm = (Fr.BaseM + Fr.SillM) * CmPerMetre + LiftCm;
			const FVector Out = (ContentionCoords::ToWorld(SillM + Fr.N, 0.f) - ContentionCoords::ToWorld(SillM, 0.f)).GetSafeNormal();
			// The #1073 flame (no pack): a quarter up the window, out of the wall as the footprint points stood; smoke from the head.
			const FVector Foot = ContentionCoords::ToWorld(SillM + Fr.N * FireLook.WindowOutsetM, SillCm + 0.25f * Fr.HeightM * CmPerMetre);
			AddWindow(Foot, Foot + FVector(0.f, 0.f, WindowSmokeLiftCm), Out, K, 2);
			// Codex's pane (HEARTH.md): +X along the wall, +Y out of it, +Z up, from the sill's midpoint on the wall plane.
			ContentionHearth::FPane Pane;
			if (ContentionHearth::Panel(Fr.WidthM, Fr.HeightM, Fr.SideM, Fr.AboveM, Pane))
			{
				// Along from out and up, so the frame is a rotation whichever way the facade was walked (the church tower's run clockwise).
				const FVector Along = FVector::CrossProduct(Out, FVector::UpVector).GetSafeNormal();
				const FMatrix Basis(Along, Out, FVector::UpVector, ContentionCoords::ToWorld(SillM, SillCm));
				F.WindowCube.Last() = ContentionHearth::CubeToWorld(Pane.Cube, FTransform(Basis));
				F.WindowRatio.Last() = FVector2f(Pane.WidthRatio, Pane.HeightRatio);
			}
		}
	}
	else if (!bRuin && !SocketPanes.IsEmpty())
	{
		for (int32 K = 0; K < SocketPanes.Num(); ++K)
		{
			const ContentionGarrisonWindows::FPane& P = SocketPanes[K];
			const FVector Out = (ContentionCoords::ToWorld(P.AtM + P.OutM, 0.f) - ContentionCoords::ToWorld(P.AtM, 0.f)).GetSafeNormal();
			// As a drawn frame's: the #1073 flame a quarter up the glass and out of the wall, smoke from its head.
			const FVector Foot = ContentionCoords::ToWorld(P.AtM + P.OutM * FireLook.WindowOutsetM, P.BottomCm + 0.25f * P.HeightM * CmPerMetre);
			AddWindow(Foot, Foot + FVector(0.f, 0.f, WindowSmokeLiftCm), Out, K, 2);
			ContentionHearth::FPane Pane;
			if (ContentionHearth::Panel(P.WidthM, P.HeightM, 0.f, 0.f, Pane)) // the socket is the glass: no wall margin is known
			{
				const FVector Along = FVector::CrossProduct(Out, FVector::UpVector).GetSafeNormal();
				const FMatrix Basis(Along, Out, FVector::UpVector, ContentionCoords::ToWorld(P.AtM, P.BottomCm));
				F.WindowCube.Last() = ContentionHearth::CubeToWorld(Pane.Cube, FTransform(Basis));
				F.WindowRatio.Last() = FVector2f(Pane.WidthRatio, Pane.HeightRatio);
			}
		}
		Points = SocketPanes.Num();
	}
	else
	{
		const int32 Storeys = bRuin ? 0 : FMath::Clamp(Spec->FloorsKept, 1, FMath::Max(1, Spec->Floors));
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
				if (OnFallenHalf(Windows[W].AtM))
				{
					++FallenSkipped;
					continue;
				}
				const FVector At = ContentionCoords::ToWorld(Windows[W].AtM, ZCm);
				AddWindow(At, At + FVector(0.f, 0.f, WindowSmokeLiftCm),
					(ContentionCoords::ToWorld(Windows[W].AtM + Windows[W].Normal, 0.f) - ContentionCoords::ToWorld(Windows[W].AtM, 0.f)).GetSafeNormal(),
					W, 0);
			}
		}
		Points = Windows.Num();
	}
	const int32 Before = F.Windows.Num();
	const int32 KitOrdinal0 = Frames ? Frames->Num() : Points; // the kit openings' WindowAlight ordinals follow the others'
	for (int32 K = 0; K < Kit.Num(); ++K)
	{
		AddWindow(Kit[K].FlameAt, Kit[K].SmokeAt, Kit[K].Out, KitOrdinal0 + K, 1);
		ContentionHearth::FCube Box;
		if (ContentionHearth::Bounds(Kit[K].Opening, Box))
		{
			F.WindowCube.Last() = ContentionHearth::CubeToWorld(Box, Kit[K].InstanceToWorld);
		}
		F.WindowSlot.Last() = FIntVector(Kit[K].Group, Kit[K].Instance, Kit[K].Slot);
		if (F.KitInstances.Num() <= Kit[K].Group)
		{
			F.KitInstances.SetNumZeroed(Kit[K].Group + 1);
		}
		F.KitInstances[Kit[K].Group] = FMath::Max(F.KitInstances[Kit[K].Group], Kit[K].Instance + 1);
	}
	UE_LOG(LogContention, Display, TEXT("Fire: building %u anchors at stage %d (draw %d): %d kit openings, %d %s%s%s"), F.Building,
		F.Stage, F.DrawSerial, Kit.Num(), Before,
		Frames ? TEXT("drawn window frames") : !bRuin && !SocketPanes.IsEmpty() ? TEXT("model window sockets") : TEXT("footprint windows"),
		bKitWalls ? TEXT(", kit walls") : TEXT(""),
		Fallen != ContentionBuildingModel::HalfNone
			? *FString::Printf(TEXT(", %s half fallen (%d footprint windows there skipped)"), Fallen == ContentionBuildingModel::HalfLow ? TEXT("low") : TEXT("high"), FallenSkipped)
			: TEXT(""));
	GableBays(F, *Spec);
	const int32 Storeys = bRuin ? 0 : FMath::Clamp(Spec->FloorsKept, 1, FMath::Max(1, Spec->Floors));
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
		const FVector2f AtM(C.x, C.y);
		F.RoofPoints.Add(ContentionCoords::ToWorld(AtM, OnFallenHalf(AtM) ? FMath::Min(RoofZCm, RubbleZCm) : RoofZCm));
	}
	// #1207: the fire's body from the sim's cells, never the drawn roof pieces: in the roof under the eaves while it stands, a metre
	// under the tops of the walls left standing once it is in (the walls hide the flames' foot), on the rubble of a ruin.
	TArray<FVector2f> CellsM;
	CellsM.Reserve(static_cast<int32>(Cells.size()));
	for (const simcore::CellXY& Cell : Cells)
	{
		const simcore::Vec2 C = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cell.x), static_cast<uint32>(Cell.y));
		CellsM.Add(FVector2f(C.x, C.y));
	}
	const float BodyZCm = bRuin ? RoofZCm
		: bRoofGone ? FMath::Max(RoofZCm - 100.f, (Spec->BaseM + 0.3f) * CmPerMetre + LiftCm)
					: (Spec->BaseM + Spec->HeightM) * CmPerMetre + LiftCm;
	F.FlamePoints.Reset();
	int32 FlamesOnRubble = 0;
	for (const int32 I : ContentionBuildingFire::FlamePoints(CellsM, FireLook.FlamePointSpacingM, FireLook.MaxFlamePoints))
	{
		const bool bRubble = OnFallenHalf(CellsM[I]);
		FlamesOnRubble += bRubble ? 1 : 0;
		F.FlamePoints.Add(ContentionCoords::ToWorld(CellsM[I], bRubble ? FMath::Min(BodyZCm, RubbleZCm) : BodyZCm));
	}
	UE_LOG(LogContention, Display, TEXT("Fire: building %u flame points at stage %d: %d over %d cells, %.0f cm high (%d on the fallen half's rubble)"),
		F.Building, F.Stage, F.FlamePoints.Num(), CellsM.Num(), BodyZCm, FlamesOnRubble);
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

ContentionBuildingFire::FFlameCover UContentionVfxComponent::BuildingFlameCover(const FBuildingFireFx& F, int32 Stage, bool& bOutClock,
	float& OutAgeS, float& OutUntenableS, float& OutFallS) const
{
	OutAgeS = 0.f;
	OutUntenableS = 0.f;
	OutFallS = 0.f;
	bOutClock = BuildingFireClock(F.Building, OutAgeS, OutUntenableS); // the class is valid past this (and Data, its combat rules)
	if (!bOutClock)
	{
		return {};
	}
	const simcore::FireClassRule& Rule = Subsystem->GetData()->combat->buildingFire.cls(
		static_cast<simcore::FireClass>(Subsystem->GetSim()->buildingFireClass(F.Building)));
	OutFallS = static_cast<float>(Rule.fallS);
	return ContentionBuildingFire::FlameCoverAt(Stage, OutAgeS, OutUntenableS, OutFallS, static_cast<float>(Rule.burnS), FireLook);
}

bool UContentionVfxComponent::AddBodyFire(FBuildingFireFx& F, int32 Stage, const ContentionBuildingFire::FFlameCover& Cover, float AgeS,
	float UntenableS, float FallS)
{
	using namespace ContentionBuildingFire;
	const bool bOn = CVarBuildingFlames.GetValueOnGameThread() != 0;
	const bool bVolume = HullFire != nullptr && CVarHullFire.GetValueOnGameThread() != 0;
	const int32 N = F.FlamePoints.Num();
	const FIntPoint Level = DrawnLevel(Cover, N);
	if (Level != F.DrawnLevel)
	{
		UE_LOG(LogContention, Display, TEXT("Fire: building %u flames: %d of %d points alight at heat %.1f (stage %d, %.1f s after ignition), %s"),
			F.Building, Level.X, N, static_cast<float>(Level.Y) / 10.f, Stage, AgeS,
			!bOn ? TEXT("not drawn (Contention.BuildingFlames 0)") : bVolume ? TEXT("hull fire volumes") : TEXT("flame clips"));
		F.DrawnLevel = Level;
	}
	if (!bOn)
	{
		return true; // nothing drawn, and no flame clips either
	}
	if (!bVolume || Level.X == 0)
	{
		return bVolume;
	}
	// HULL_FIRE.md's presenter contract per point: the flame at the point's own heat; on the first SmokePoints points the black smoke
	// at BodySmoke of it, rising from when the point lit (a loaded game draws the same: every age is from the sim's t_i); the phase
	// fixed per building and point.
	const FBrewUp& Look = Config.BrewUp;
	const FVector Wind = WindCmps() / CmPerMetre;
	const FVector2f Sun = HullSunXY();
	for (int32 K = 0; K < N; ++K)
	{
		const float Heat = FMath::Min(1.f, PointHeat(Cover, K, N));
		if (!(Heat > 0.f))
		{
			continue;
		}
		ContentionHullFire::FLevels Gas;
		Gas.Heat = Heat;
		if (K < FireLook.SmokePoints)
		{
			Gas.Oil = FMath::Clamp(Heat * FireLook.BodySmoke, 0.f, 1.f);
			Gas.TopM = FMath::Clamp(Look.SmokeRiseMps * (AgeS - PointLitAtS(K, N, UntenableS, FallS, FireLook)), 0.f, ContentionHullFire::HeightM);
		}
		ContentionHullFire::FCue Placed;
		if (ContentionHullFire::Cue(F.FlamePoints[K], AgeS, WindowRank(HashCombine(F.Seed, 0xB0D7u), K), Gas, FVector2f(Wind.X, Wind.Y),
				Look.SmokeRiseMps, Sun, Placed))
		{
			// Scaled about the fuel point, so the flame keeps its foot there (the shader works in the cube's own unit space: OPEN_RAY).
			const float Scale = FMath::Max(0.1f, FireLook.BodyVolumeScale);
			Placed.CentreCm = F.FlamePoints[K] + (Placed.CentreCm - F.FlamePoints[K]) * Scale;
			Placed.Scale *= Scale;
			HullXf.Add(ContentionHullFire::CubeTransform(Placed));
			ContentionHullFire::Pack(Placed, HullData);
		}
	}
	return true;
}

bool UContentionVfxComponent::BuildingFireClock(uint32 Building, float& OutAgeS, float& OutUntenableS) const
{
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	const int32 Class = Sim.buildingFireClass(Building);
	if (!Data || !Data->combat || Class <= 0 || Class > static_cast<int32>(simcore::kFireClassCount) || Sim.buildingFireTick(Building) < 0)
	{
		return false;
	}
	const simcore::FireClassRule& Rule = Data->combat->buildingFire.cls(static_cast<simcore::FireClass>(Class));
	// The view draws between the last tick and this one (GetAlpha): the clock the panes and volumes animate by, from the sim's t_i, so
	// a loaded game draws the same.
	const double Ticks = static_cast<double>(static_cast<int64>(Sim.tick()) - Sim.buildingFireTick(Building)) - 1.0 + Subsystem->GetAlpha();
	OutAgeS = static_cast<float>(FMath::Max(0.0, Ticks) / simcore::kTicksPerSecond);
	OutUntenableS = static_cast<float>(Rule.untenableS);
	return true;
}

void UContentionVfxComponent::GableBays(FBuildingFireFx& F, const ContentionBuildingMesh::FBuildingSpec& Spec) const
{
	F.BayCube.Reset();
	F.BayTile.Reset();
	F.BayMirror.Reset();
	F.BaySources.Reset();
	const AContentionMapView* MapView = Subsystem->GetMapView();
	const int32 Index = static_cast<int32>(F.Building);
	// The roof bays the kit lays from state 2 are the fallen roof (GABLE.md: use the actual fallen instances); state 1's burnt bays
	// lie under holes in a standing roof and are left alone.
	if (!MapView || MapView->GetBuildingStateDrawn(Index) < ContentionBuildingMesh::StateStructural)
	{
		return;
	}
	TArray<ContentionRuinFire::FKitGroup> Groups;
	MapView->GetKitPieces(Index, Groups);
	TArray<const ContentionHearth::FGableContact*> Contacts;
	TArray<FTransform> Placed;
	TArray<FVector2f> Centres;
	for (const ContentionRuinFire::FKitGroup& G : Groups)
	{
		const ContentionHearth::FGableContact* C = ContentionHearth::FindContact(G.PieceId);
		if (!C)
		{
			continue; // not a fallen roof piece
		}
		for (const FTransform& Xf : G.Instances)
		{
			Contacts.Add(C);
			Placed.Add(Xf);
			Centres.Add(ContentionCoords::ToSim(Xf.TransformPosition(C->CentreM * 100.0)));
		}
	}
	for (int32 I : ContentionHearth::KeepBays(Spec.Polygon, Centres))
	{
		const int32 Bay = F.BayCube.Num();
		const bool bMirror = ContentionHearth::GableMirror(F.Seed, Bay);
		F.BayCube.Add(ContentionHearth::CubeToWorld({Contacts[I]->CentreM, Contacts[I]->SizeM}, Placed[I]));
		F.BayTile.Add(Contacts[I]->Tile);
		F.BayMirror.Add(bMirror ? 1 : 0);
		for (const FVector& P : Contacts[I]->SourcesM[bMirror ? 1 : 0])
		{
			F.BaySources.Add(Placed[I].TransformPosition(P * 100.0) + FVector(0.f, 0.f, ContentionHearth::GableLiftCm));
		}
	}
	if (Centres.Num() > 0 || F.BayCube.Num() > 0)
	{
		UE_LOG(LogContention, Display, TEXT("Fire: building %u gable bays: %d of %d fallen roof pieces"), F.Building, F.BayCube.Num(), Centres.Num());
	}
}

bool UContentionVfxComponent::HearthDraws(const FBuildingFireFx& F, int32 W) const
{
	if (!ContentionHearth::Enabled())
	{
		return false;
	}
	switch (F.WindowKit[W])
	{
	case 1:
		return HearthHoles != nullptr && F.WindowSlot[W].X != INDEX_NONE;
	case 2:
		return HearthPanes != nullptr && !F.WindowCube[W].Equals(FTransform::Identity, 0.0);
	default:
		return false; // a model's footprint point: the #1073 flipbook
	}
}

bool UContentionVfxComponent::GableDraws(const FBuildingFireFx& F) const
{
	// From the fire's roof fall on (GABLE.md is stage 3): a roof shelled into the kit's fallen bays before then keeps the roof flame.
	return ContentionHearth::Enabled() && Gables != nullptr && F.Stage >= ContentionBuildingFire::StageFallen && F.BayCube.Num() > 0;
}

void UContentionVfxComponent::AddHearth(FBuildingFireFx& F, int32 Stage, const ContentionBuildingFire::FLevels& L)
{
	using namespace ContentionHearth;
	float AgeS = 0.f, UntenableS = 0.f;
	if (!BuildingFireClock(F.Building, AgeS, UntenableS))
	{
		return;
	}
	// The kit walls' soot (M_Streak) in stages 1 and 2; from stage 3 the walls are burnt (CharBuilding puts the kit's own back first).
	// The map view's record is the only one: a redraw or CharBuilding can drop the soot between frames, so compare with it each frame.
	AContentionMapView* MapView = Subsystem->GetMapViewForPresentation();
	const int32 Index = static_cast<int32>(F.Building);
	const bool bStreak = Enabled() && (Stage == ContentionBuildingFire::StageBurning || Stage == ContentionBuildingFire::StageUntenable)
		&& !F.KitInstances.IsEmpty();
	if (MapView && bStreak != MapView->HasKitStreak(Index))
	{
		PeakStreakGroups = FMath::Max(PeakStreakGroups, MapView->SetKitStreak(Index, bStreak)); // on again only where M_Streak is built
	}
	F.bStreak = MapView && MapView->HasKitStreak(Index);
	TArray<TArray<float>> Walls; // by kit group: every instance's ten floats
	if (F.bStreak)
	{
		Walls.SetNum(F.KitInstances.Num());
		for (int32 G = 0; G < F.KitInstances.Num(); ++G)
		{
			Walls[G].SetNumZeroed(F.KitInstances[G] * WallFloats);
		}
	}
	float Ten[WallFloats];
	TArray<FFlame> Flames;
	TArray<TOptional<FSource>> Group;
	for (int32 W = 0; W < F.Windows.Num();)
	{
		if (!HearthDraws(F, W))
		{
			++W;
			continue;
		}
		// One window (a pane), or one kit piece instance's openings in slot order (consecutive in KitAnchors' order).
		int32 End = W + 1;
		if (F.WindowKit[W] == 1)
		{
			while (End < F.Windows.Num() && F.WindowKit[End] == 1 && F.WindowSlot[End].X == F.WindowSlot[W].X && F.WindowSlot[End].Y == F.WindowSlot[W].Y)
			{
				++End;
			}
		}
		Group.Reset();
		for (int32 K = W; K < End; ++K)
		{
			const int32 Slot = F.WindowKit[K] == 1 ? F.WindowSlot[K].Z : 0;
			if (Group.Num() <= Slot)
			{
				Group.SetNum(Slot + 1);
			}
			const bool bAlight = L.WindowFlame > 0.f && ContentionBuildingFire::WindowAlight(F.Seed, F.WindowIndex[K], L.FlameShare);
			Group[Slot] = SourceAt(F.Seed, F.WindowIndex[K], AgeS, bAlight, L.WindowFlame, FireLook, UntenableS);
		}
		if (!Payload(AgeS, Stage, Group, Ten, Flames))
		{
			UE_LOG(LogContention, Warning, TEXT("Fire: building %u window %d: the window fire's clock disagrees with the sim's (age %.3f s)"),
				F.Building, W, AgeS);
			W = End;
			continue;
		}
		if (F.WindowKit[W] == 2)
		{
			// The pane: its flame (if alight), its own coat and heat, its shape and the streak template it borrows.
			const FFlame* Lit = Flames.IsEmpty() ? nullptr : &Flames[0];
			if (Lit || Ten[0] > 0.f)
			{
				const FTemplate& T = TemplateFor(F.Building, F.WindowIndex[W]);
				PaneXf.Add(F.WindowCube[W]);
				PaneData.Append({Lit ? Lit->Cycle : 0.f, Lit ? Lit->Level : 0.f, Lit ? Lit->Mirror : 0.f, Ten[0], Ten[Slots],
					F.WindowRatio[W].X, F.WindowRatio[W].Y, static_cast<float>(T.Tile), T.XM, T.TopM});
			}
		}
		else
		{
			for (const FFlame& Fl : Flames)
			{
				const int32 K = W + Fl.Slot; // the openings of one instance are consecutive, slot 0 first
				if (K < End && F.WindowSlot[K].Z == Fl.Slot)
				{
					HoleXf.Add(F.WindowCube[K]);
					HoleData.Append({Fl.Cycle, Fl.Level, Fl.Mirror});
				}
			}
			const FIntVector& At = F.WindowSlot[W];
			if (F.bStreak && Walls.IsValidIndex(At.X) && At.Y < F.KitInstances[At.X])
			{
				FMemory::Memcpy(&Walls[At.X][At.Y * WallFloats], Ten, sizeof(Ten));
			}
		}
		W = End;
	}
	if (F.bStreak && MapView)
	{
		for (int32 G = 0; G < Walls.Num(); ++G)
		{
			if (!Walls[G].IsEmpty())
			{
				MapView->SetKitStreakData(Index, G, Walls[G]); // once per group, after all its writes
			}
		}
	}
	// The fallen roof's fire in its bays while the roof burns (stage 3), one bay from far off (GABLE.md: begin with one at distance).
	if (GableDraws(F) && L.RoofFlame > 0.f)
	{
		const float GameS = static_cast<float>((static_cast<double>(Subsystem->GetSim()->tick()) - 1.0 + Subsystem->GetAlpha()) / simcore::kTicksPerSecond);
		const int32 Bays = IsFar() ? 1 : F.BayCube.Num();
		for (int32 B = 0; B < Bays; ++B)
		{
			GableXf.Add(F.BayCube[B]);
			GableData.Append({GableCycle(GameS, F.Seed, B), FMath::Clamp(L.RoofFlame, 0.f, 1.f), static_cast<float>(F.BayMirror[B]),
				static_cast<float>(F.BayTile[B])});
		}
		// The ground light follows the gas's own flux (GABLE.md: normalised light per phase frame).
		F.Light = L.Light * Sample(GableFlux(), GableCycle(GameS, F.Seed, 0));
	}
}

void UContentionVfxComponent::EmitBuildingFires(float Now)
{
	ColumnXf.Reset();
	ColumnData.Reset();
	for (TArray<FTransform>* Xf : {&HoleXf, &PaneXf, &GableXf})
	{
		Xf->Reset();
	}
	for (TArray<float>* Data : {&HoleData, &PaneData, &GableData})
	{
		Data->Reset();
	}
	// A fire no longer drawn gives its kit walls their own materials back (#1105).
	auto Release = [this](const FBuildingFireFx& F) {
		if (Subsystem && Subsystem->GetMapViewForPresentation()) // a no-op unless the kit wears it (HasKitStreak)
		{
			Subsystem->GetMapViewForPresentation()->SetKitStreak(static_cast<int32>(F.Building), false);
		}
	};
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	if (!Sim || !Sim->fireOn() || CVarBuildingFireFx.GetValueOnGameThread() == 0)
	{
		for (const FBuildingFireFx& F : BuildingFires)
		{
			Release(F);
		}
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
			Release(BuildingFires[Old++]);
		}
		const int32 Stage = Sim->buildingFireStage(B);
		if (Stage == StageNone || (Stage == StageOut && BuildingFireLevels(B, Stage).Smoulder <= 0.f))
		{
			continue;
		}
		if (BuildingFires.IsValidIndex(Old) && BuildingFires[Old].Building == B)
		{
			Next.Add(MoveTemp(BuildingFires[Old++]));
		}
		else
		{
			FBuildingFireFx& F = Next.AddDefaulted_GetRef();
			F.Building = B;
			F.Seed = HashCombine(B, 0xF1BEu);
			F.Random.Initialize(static_cast<int32>(F.Seed));
		}
	}
	while (BuildingFires.IsValidIndex(Old))
	{
		Release(BuildingFires[Old++]);
	}
	BuildingFires = MoveTemp(Next);
	PeakBuildingFires = FMath::Max(PeakBuildingFires, BuildingFires.Num());
	const int32 HullBefore = HullXf.Num(); // EmitHullFires' wreck cubes; the buildings' are appended after them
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
		// #1207: how much flame the building shows is FlameCoverAt's, from the sim's fire state alone. Once the roof is in, the
		// windows', the gable bays' and the ground light's flames die down with it, whatever roof, shell or model is drawn.
		// Without a fire clock (no class or t_i yet) the cover is empty but the fire is not out: the windows keep the stage's levels.
		float AgeS = 0.f, UntenableS = 0.f, FallS = 0.f;
		bool bClock = false;
		const FFlameCover Cover = BuildingFlameCover(F, Stage, bClock, AgeS, UntenableS, FallS);
		FLevels L = BuildingFireLevels(F.Building, Stage);
		if (Stage == StageFallen && bClock)
		{
			L.WindowFlame *= Cover.Heat;
			L.RoofFlame *= Cover.Heat;
			L.Light *= Cover.Heat;
		}
		F.Light = L.Light;
		AddHearth(F, Stage, L); // #1105: Codex's panes, opening volumes, kit soot and gable bays (it may set F.Light from the gas)
		const bool bBodyVolume = AddBodyFire(F, Stage, Cover, AgeS, UntenableS, FallS);
		const int32 Points = F.FlamePoints.Num();
		TArray<int32, TInlineAllocator<8>> Alight; // the flame points alight, in rank order (none with Contention.BuildingFlames 0)
		for (int32 K = 0; K < Points && CVarBuildingFlames.GetValueOnGameThread() != 0; ++K)
		{
			if (PointHeat(Cover, K, Points) > 0.f)
			{
				Alight.Add(K);
			}
		}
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
			// Flames at the lit windows: the first few in stage 1, all of them from 2. A window Codex's pack draws (#1105: a pane, a
			// kit opening's volume) has no flipbook flame: only the others (a model's footprint points, or no pack) get one.
			auto Flipped = [&](int32 W) { return WindowAlight(F.Seed, F.WindowIndex[W], L.FlameShare) && !HearthDraws(F, W); };
			int32 Lit = 0;
			for (int32 W = 0; W < F.Windows.Num(); ++W)
			{
				Lit += Flipped(W) ? 1 : 0;
			}
			for (int32 K = Lit > 0 ? Due(PartWindowFlame, FlameRate * Lit * (L.WindowFlame > 0.f ? 1.f : 0.f)) : 0; K > 0; --K)
			{
				int32 Pick = R.RandRange(0, Lit - 1);
				for (int32 W = 0; W < F.Windows.Num(); ++W)
				{
					if (Flipped(W) && Pick-- == 0)
					{
						Flame(F.Windows[W], F.WindowOut[W], FireLook.FlameM, L.WindowFlame, F.WindowKit[W] != 0);
						break;
					}
				}
			}
		}
		// #1207: the fire's body over the footprint: the hull fire volumes (AddBodyFire), else the flame clips at the points alight, each
		// at its own heat. The gable bays' fire (#1105) draws on top where the drawn kit has fallen roof pieces; it changes nothing here.
		if (!bBodyVolume && !Alight.IsEmpty())
		{
			++NumBodyClipFrames;
			for (int32 K = Due(PartRoofFlame, FlameRate * static_cast<float>(Alight.Num()) * 0.6f); K > 0; --K)
			{
				const int32 P = Alight[R.RandRange(0, Alight.Num() - 1)];
				Flame(F.FlamePoints[P], FVector::ZeroVector, FireLook.FlameM * FireLook.RoofFlameScale, PointHeat(Cover, P, Points));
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
			// The embers rise off the flame points alight (#1207: the fire's body, not the drawn roof), else the roof points; the smoulder
			// off the flame points, else the roof points.
			const TArray<FVector>& Fuel = F.FlamePoints.IsEmpty() ? F.RoofPoints : F.FlamePoints; // non-empty either way (the if above)
			for (int32 K = Due(PartEmbers, 8.f * L.RoofFlame); K > 0; --K)
			{
				const FVector& From = Alight.IsEmpty() ? Fuel[R.RandRange(0, Fuel.Num() - 1)] : F.FlamePoints[Alight[R.RandRange(0, Alight.Num() - 1)]];
				FParticle& P = Add(EKind::Glow, From, Now, R.FRandRange(1.5f, 3.f), 14.f, 6.f, SparkColour * SparkGlow, 0);
				P.Vel = Wind * 0.5f + FVector(R.FRandRange(-60.f, 60.f), R.FRandRange(-60.f, 60.f), R.FRandRange(250.f, 550.f));
				P.Drag = 0.4f;
				P.MinPx = 1.f;
				P.Read = Config.ReadSecondary;
			}
			// Stage 4: a thin grey thread off the ashes, dying away.
			for (int32 K = Due(PartSmoulder, 1.2f * L.Smoulder); K > 0; --K)
			{
				Smoke(Fuel[R.RandRange(0, Fuel.Num() - 1)], FVector::ZeroVector, FireLook.SmokeM * 0.6f, FireLook.SmoulderColour,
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
	PeakBodyVolumes = FMath::Max(PeakBodyVolumes, HullXf.Num() - HullBefore);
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
