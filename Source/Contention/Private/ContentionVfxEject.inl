// Included at the end of ContentionVfxComponent.cpp: Codex's surface impact bursts (#1116, tools/art/court/EJECT.md; the rules are
// ContentionEject). One dust volume and one fragment batch per qualifying HE hit, in the frame fitted to the drawn ground at the hit,
// held at their settled state until the hit's scorch decal goes. Cosmetic only (rule 3): the sim's Impact event is the cause.

uint32 UContentionVfxComponent::TryEject(const FString& WeaponId, const FBlast& B, const FVector& At, float Time, uint32 Seed)
{
	using namespace ContentionEject;
	if (!EjectReady() || !BattleView || !Subsystem)
	{
		return 0;
	}
	const FVector2f ContactM = ContentionCoords::ToSim(At);
	ECue Cue = ECue::Verge;
	FFit Fit;
	// The hit's own crater cells (the sim stamps an indirect round's crater before the presentation sees its Impact; a direct round
	// never stamps one): the plane test reads the ground the burst was thrown from, without them, and the retire check ignores them.
	const FIntPoint HitCell = CellOfM(ContactM);
	const simcore::DataTables* Data = Subsystem->GetData();
	const int32 Splash = Data && Data->combat ? SplashCellsOf(Data->combat->destruction, WeaponId) : 0;
	// The tests in order, cheapest first; the first that fails is the reason counted.
	const EReject Why = [&] {
		if (!WeaponQualifies(BlastSizeOf(WeaponId, Config.ClassOf(WeaponId).Name), B.ColumnM))
		{
			return EReject::Weapon;
		}
		if (const EReject Surface = CheckSurface(Subsystem->GetLiveGrid(), ContactM, Cue); Surface != EReject::None)
		{
			return Surface;
		}
		if (VehicleNear(ContactM, ArmourClearM))
		{
			return EReject::Armour;
		}
		if (EjectShots.Num() >= MaxLive)
		{
			return EReject::Full;
		}
		return CheckGround([this, HitCell, Splash](FVector2f GroundM) { return EjectGroundCm(GroundM, HitCell, Splash); }, ContactM, Cue,
			YawOf(Seed), Fit);
	}();
	// Contention.FxEjectPlane 0 (look-dev): a fitted plane the tolerances refuse is drawn anyway, to judge them on real ground.
	const bool bPastPlane = (Why == EReject::InnerRing || Why == EReject::OuterRing || Why == EReject::Landing) && Fit.bFitted &&
							CVarFxEjectPlane.GetValueOnGameThread() == 0;
	UE_LOG(LogContention, Log, TEXT("Contention.Eject %s at (%.1f, %.1f): %s%s%s; plane misses inner %.3f m, outer %.3f m, landing %.3f m"),
		*WeaponId, ContactM.X, ContactM.Y, Why == EReject::None || bPastPlane ? CueName(Cue) : RejectName(Why),
		bPastPlane ? TEXT(" past a refused fit: ") : TEXT(""), bPastPlane ? RejectName(Why) : TEXT(""), Fit.InnerMissM, Fit.OuterMissM,
		Fit.PivotMissM);
	if (bPastPlane)
	{
		++NumEjectPastPlane;
	}
	else if (Why != EReject::None)
	{
		++NumEjectKept[static_cast<int32>(Why)];
		return 0;
	}

	FEjectShot& S = EjectShots.AddDefaulted_GetRef();
	S.Id = NextEject++;
	if (NextEject == 0)
	{
		NextEject = 1; // 0 is "no burst" in FScheduledDecal::Eject
	}
	S.Born = Time;
	S.DecalS = B.DecalS;
	S.ContactM = ContactM;
	S.Cue = Cue;
	S.Fit = Fit;
	S.Seed01 = Seed01Of(Seed);
	// Busy: other shots still in the air near this one, and the camera close (fixed for the shot's life, EJECT.md).
	int32 Airborne = 0;
	for (const FEjectShot& O : EjectShots)
	{
		if (O.Id != S.Id && FMath::Abs(Time - O.Born) < SettleS && FVector2f::Distance(O.ContactM, ContactM) < BusyRangeM)
		{
			++Airborne;
		}
	}
	const FVector Contact = ContactCm(ContactM, Fit);
	const float CameraM = CameraView.bValid ? static_cast<float>(FVector::Dist(Contact, CameraView.Location) / CmPerMetre) : BusyNearM;
	S.bBusy = BusyOf(Airborne, CameraM);
	// Light toward the sun and the wind's drift in the shot's frame; the weather's dimming (the tank gun dust's rule, BoreLight).
	const FVector Sun = Fit.Frame.UnrotateVector(BoreSunDir());
	S.Sun = FVector2f(static_cast<float>(Sun.X), static_cast<float>(Sun.Y)).GetClampedToMaxSize(1.f);
	S.Light = BoreLight();
	const FVector Wind = Fit.Frame.UnrotateVector(WindCmps() / CmPerMetre);
	S.Drift = DriftOf(FVector2f(static_cast<float>(Wind.X), static_cast<float>(Wind.Y)));
	// The ground as the plane test read it: a change from here on (another crater, a wall's spill) retires the shot in DrawEject.
	// The hit's own crater cells are left out, so its crater retires nothing whether the sim stamped it before this call or after.
	CellsWithin(ContactM, PatchM, S.GroundCells);
	S.GroundCells.RemoveAll([HitCell, Splash](const FIntPoint& C) { return InOwnCrater(HitCell, Splash, C.X, C.Y); });
	ReadEjectGround(S, S.GroundCm);
	++NumEject[static_cast<int32>(Cue)];
	PeakEjectLive = FMath::Max(PeakEjectLive, EjectShots.Num());
	return S.Id;
}

bool UContentionVfxComponent::VehicleNear(FVector2f AtM, float RadiusM) const
{
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	if (!Sim || !Data)
	{
		return false;
	}
	const uint32 Soldiers = static_cast<uint32>(Sim->soldierCount());
	for (uint32 I = 0; I < Soldiers; ++I)
	{
		if (!IsVehicleUnit(*Data, Sim->soldierUnitType(I)))
		{
			continue;
		}
		const simcore::Vec2 P = Sim->soldierPosition(I);
		if (FVector2f::DistSquared(FVector2f(P.x, P.y), AtM) <= RadiusM * RadiusM)
		{
			return true; // alive or a wreck: either hull crosses the patch
		}
	}
	return false;
}

double UContentionVfxComponent::EjectGroundCm(FVector2f AtM, FIntPoint HitCell, int32 SplashCells) const
{
	const double DrawnCm = BattleView->GroundAt(AtM);
	const AContentionMapView* Map = Subsystem ? Subsystem->GetMapView() : nullptr;
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	if (!Map || !Sim)
	{
		return DrawnCm; // no map (the look-dev plain): no ground offsets either
	}
	// The map view's copy of the offsets may lag the sim by a frame (it reads changed cells in its next Tick): swap it for the sim's
	// own, the same blend (ContentionGroundDamage::BlendOffsetM), with the hit's crater cells at 0.
	const float ViewM = Map->GetGroundField().OffsetM(AtM.X, AtM.Y);
	const float SimM = ContentionGroundDamage::BlendOffsetM(AtM.X, AtM.Y, [Sim, HitCell, SplashCells](int32 X, int32 Y) {
		return ContentionEject::InOwnCrater(HitCell, SplashCells, X, Y) ? 0 : Sim->groundOffsetCm({X, Y}); // 0 outside the grid
	});
	return DrawnCm + static_cast<double>(SimM - ViewM) * CmPerMetre;
}

void UContentionVfxComponent::ReadEjectGround(const FEjectShot& S, TArray<int32>& Out) const
{
	Out.Reset();
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	for (const FIntPoint& C : S.GroundCells)
	{
		Out.Add(Sim ? Sim->groundOffsetCm({C.X, C.Y}) : 0); // 0 outside the grid (World::groundOffsetCm)
	}
}

void UContentionVfxComponent::DrawEject(float Now, TArray<FTransform> (&VolXf)[2], TArray<float> (&VolData)[2],
	TArray<FTransform> (&ChipXf)[2], TArray<float> (&ChipData)[2])
{
	using namespace ContentionEject;
	// The sim's ground offsets moved since the last frame (a crater, a fallen wall's spill): settled shots compare their patch.
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const uint32 Rev = Sim ? Sim->groundRevision() : 0u;
	const bool bGroundMoved = Rev != EjectGroundRev;
	EjectGroundRev = Rev;
	if (CVarFxEject.GetValueOnGameThread() == 0)
	{
		EjectShots.Reset(); // Contention.FxEject 0: the Niagara impact whole, nothing of the bursts left
	}
	TArray<int32> Offsets;
	EjectShots.RemoveAll([&](FEjectShot& S) {
		const float Since = Now - S.Born;
		// The scorch decal's life is the shot's: gone with it (faded out, or dropped at decals_live), or past decal_s if it never spawned.
		const UDecalComponent* D = S.Decal.Get();
		if (Since > S.DecalS || (S.bDecalSpawned && (!IsValid(D) || D->IsBeingDestroyed())))
		{
			return true;
		}
		if (bGroundMoved)
		{
			ReadEjectGround(S, Offsets);
			if (Offsets != S.GroundCm)
			{
				++NumEjectRetired; // the fragments and the deposit would float over, or sink into, the new ground
				return true;
			}
		}
		return false;
	});
	for (const FEjectShot& S : EjectShots)
	{
		const float Since = Now - S.Born;
		if (Since <= 0.f)
		{
			continue; // a shell still in flight
		}
		FInputs In;
		In.AgeS = AgeOf(Since);
		In.Seed = S.Seed01;
		In.Bed = BedOf(Since, S.DecalS);
		In.Light = S.Light;
		In.Sun = S.Sun;
		In.Drift = S.Drift;
		In.bBusy = S.bBusy;
		float V[Floats];
		if (!Payload(In, V))
		{
			continue;
		}
		const int32 C = static_cast<int32>(S.Cue);
		VolXf[C].Add(CubeTransform(S.ContactM, S.Fit));
		VolData[C].Append(V, Floats);
		ChipXf[C].Add(ChipsTransform(S.ContactM, S.Fit));
		ChipData[C].Append(V, ChipFloats); // AgeS, Seed: the payload's first two
	}
}
