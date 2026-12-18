// Included at the end of ContentionVfxComponent.cpp: Codex's tank gun dust ring and muzzle gas (#1081, tools/art/court/MUZZLE.md;
// the rules are ContentionBore). One dust box laid on the drawn ground under the barrel's lip along its bearing, one gas box along
// the barrel from the lip, fixed where the gun fired; volume flipbooks the materials march themselves. Cosmetic only (rule 3).

namespace
{
// The share of the volumes' light that is the sun's (MUZZLE.md: the materials' light gain is 1 at test daylight, "reduce for
// shade and dark conditions"): the weather's sun dimming takes off this much of it, the sky's half stays.
constexpr float BoreSunShare = 0.5f;
// Toward the sun when the level has no directional light: high in the south-east, about MUZZLE.md's default (0.6, 0.3) laid flat.
const FVector BoreDefaultSun = FVector(0.6, 0.3, 0.74).GetSafeNormal();

FVector2f BoreLocal2(const FTransform& Frame, const FVector& World)
{
	const FVector L = Frame.InverseTransformVectorNoScale(World);
	return FVector2f(static_cast<float>(L.X), static_cast<float>(L.Y));
}
} // namespace

FVector UContentionVfxComponent::BoreSunDir()
{
	if (!BoreSun.IsValid() && GetWorld())
	{
		for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
		{
			BoreSun = *It;
			break;
		}
	}
	const ADirectionalLight* Sun = BoreSun.Get();
	const ULightComponent* Light = Sun ? Sun->GetLightComponent() : nullptr;
	return Light ? -Light->GetDirection().GetSafeNormal(UE_SMALL_NUMBER, -BoreDefaultSun) : BoreDefaultSun;
}

float UContentionVfxComponent::BoreLight() const
{
	const simcore::WeatherConfig* Schedule = Subsystem ? Subsystem->GetWeather() : nullptr;
	if (!Schedule || !Subsystem->GetSim())
	{
		return 1.f;
	}
	const ContentionVfx::FWeatherLook Look =
		ContentionWeather::LookAt(*Schedule, Subsystem->GetSim()->tick(), Config.Weather, Config.WeatherDefault);
	return 1.f - BoreSunShare * FMath::Clamp(Look.SunDim, 0.f, 1.f);
}

void UContentionVfxComponent::UploadBoreTile(int32 Slot, const TArray<uint8>& Tile)
{
	using namespace ContentionBore;
	check(BoreAtlas && Slot >= 0 && Slot < AtlasSlots && Tile.Num() == ProfileSide * ProfileSide);
	// Slots in row order, 8 to a row of the atlas (muzzle_shader.py: tileOrigin = 32 x (slot mod 8, slot / 8)); the tile's rows
	// are its Y samples, X fastest.
	const int32 PerRow = AtlasSide / ProfileSide;
	FUpdateTextureRegion2D* Region =
		new FUpdateTextureRegion2D((Slot % PerRow) * ProfileSide, (Slot / PerRow) * ProfileSide, 0, 0, ProfileSide, ProfileSide);
	uint8* Copy = static_cast<uint8*>(FMemory::Malloc(Tile.Num()));
	FMemory::Memcpy(Copy, Tile.GetData(), Tile.Num());
	// The render thread copies it in later: the bytes and the region are freed there.
	BoreAtlas->UpdateTextureRegions(0, 1, Region, ProfileSide, 1, Copy, [](uint8* Data, const FUpdateTextureRegion2D* Regions) {
		FMemory::Free(Data);
		delete Regions;
	});
}

void UContentionVfxComponent::Bore(const FVector& Pivot, const FVector& Lip, float Time, uint32 Seed, uint32 Effect)
{
	using namespace ContentionBore;
	const FVector Along = (Lip - Pivot).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Flat = FVector(Along.X, Along.Y, 0.0).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector2f Lip2 = ContentionCoords::ToSim(Lip);
	const double GroundCm = BattleView ? BattleView->GroundAt(Lip2) : Lip.Z - MuzzleUpCm[1];
	FBoreShot& S = BoreShots.AddDefaulted_GetRef();
	S.Born = Time;
	S.Seed = Seed;
	S.Effect = Effect;
	// The dust's frame: the bearing laid flat on the ground under the lip; the gas's: along the barrel from the lip.
	S.DustFrame = FTransform(Flat.Rotation(), FVector(Lip.X, Lip.Y, GroundCm));
	S.GasFrame = FTransform(Along.Rotation(), Lip);
	++NumBore;

	// The ground's pigment from the sim's terrain class under the lip (off the map: grass).
	const TCHAR* PigmentName = TEXT("dry_grass");
	if (const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr)
	{
		const simcore::CellXY C = simcore::cellOf({Lip2.X, Lip2.Y});
		if (Grid->inBounds(C.x, C.y))
		{
			PigmentName = PigmentFor(Grid->terrainAt(C.x, C.y));
		}
	}
	S.Pigment = Pigment(PigmentName).Get(FPigment());
	S.bDust = S.Pigment.Amount > 0.f;
	NumBoreWater += S.bDust ? 0 : 1;

	if (S.bDust)
	{
		// The drawn ground in the dust's frame (m, relative to the ground under the lip), sampled once: only the material's texture
		// coordinates move after this.
		auto HeightM = [&](FVector2f LocalM) {
			if (!BattleView)
			{
				return 0.f;
			}
			const FVector W = S.DustFrame.TransformPosition(FVector(LocalM.X * CmPerMetre, LocalM.Y * CmPerMetre, 0.0));
			return static_cast<float>((BattleView->GroundAt(ContentionCoords::ToSim(W)) - GroundCm) / CmPerMetre);
		};
		float Nine[9];
		for (int32 I = 0; I < 9; ++I)
		{
			Nine[I] = HeightM(SampleM(I));
		}
		TArray<float> Profile;
		Profile.SetNumUninitialized(ProfileSide * ProfileSide);
		for (int32 J = 0; J < ProfileSide; ++J)
		{
			for (int32 I = 0; I < ProfileSide; ++I)
			{
				Profile[J * ProfileSide + I] = HeightM(ProfileSampleM(I, J));
			}
		}
		const bool bNine = PackNine(Nine, S.Ground);
		// Banks and ditches: the 32 x 32 profile in a slot of the shared atlas, held until the dust has played; with every slot
		// taken (or no atlas), the nine heights (kept within their range).
		if (!bNine || NineMissM(Nine, Profile) > RoughMissM)
		{
			const int32 Slot = BoreAtlas ? TakeSlot(BoreSlots) : INDEX_NONE;
			TArray<uint8> Tile;
			if (Slot != INDEX_NONE && PackProfile(Profile, Slot, S.Ground, Tile))
			{
				UploadBoreTile(Slot, Tile);
				S.Slot = Slot;
				++NumBoreProfiles;
			}
			else
			{
				FreeSlot(BoreSlots, Slot);
				++NumBoreNoSlot;
				if (!bNine)
				{
					// Out of range or not finite: clamped (PackNineClamped); a shot whose heights still do not pack lays no dust.
					S.bDust = PackNineClamped(Nine, S.Ground);
				}
			}
		}
	}

	// Light: toward the sun in each frame, and the weather's dimming, for the materials' precomputed lighting.
	const FVector Sun = BoreSunDir();
	auto Clamp1 = [](FVector2f V) { return FVector2f(FMath::Clamp(V.X, -1.f, 1.f), FMath::Clamp(V.Y, -1.f, 1.f)); };
	S.DustSun = Clamp1(BoreLocal2(S.DustFrame, Sun));
	S.GasSun = Clamp1(BoreLocal2(S.GasFrame, Sun));
	S.Light = BoreLight();
}

void UContentionVfxComponent::DrawBore(float Now, TArray<FTransform>& LiftXf, TArray<float>& LiftData, TArray<FTransform>& JetXf,
	TArray<float>& JetData)
{
	using namespace ContentionBore;
	const float LiftLife = LifeS(EPart::Lift);
	const float JetLife = LifeS(EPart::Jet);
	// Spent: both clips played (a gas-only shot over water once its gas has); their atlas slots go back.
	BoreShots.RemoveAll([&](const FBoreShot& S) {
		const bool bDone = Now - S.Born > (S.bDust ? FMath::Max(LiftLife, JetLife) : JetLife);
		if (bDone)
		{
			FreeSlot(BoreSlots, S.Slot);
		}
		return bDone;
	});
	PeakBoreLive = FMath::Max(PeakBoreLive, BoreShots.Num());
	const FVector WindMps = WindCmps() / CmPerMetre;
	auto Emit = [](const FTransform& Frame, const FPose& P, TArray<FTransform>& Xf, TArray<float>& Data) {
		// The 100 cm cube scaled to the box (metres = the cube's scale), centred where the pose puts it in the frame.
		Xf.Emplace(Frame.GetRotation(), Frame.TransformPosition(P.CentreM * CmPerMetre), P.ScaleM);
		Data.Append(P.Data, P.NumData);
	};
	for (const FBoreShot& S : BoreShots)
	{
		const float Age = Now - S.Born;
		if (Age < 0.f)
		{
			continue; // born later in this frame's steps
		}
		FPose P;
		if (S.bDust && Age <= LiftLife
			&& Pose(EPart::Lift, Age, S.Pigment, S.Seed, &S.Ground, BoreLocal2(S.DustFrame, WindMps), S.DustSun, S.Light, P))
		{
			Emit(S.DustFrame, P, LiftXf, LiftData);
		}
		if (Age <= JetLife && Pose(EPart::Jet, Age, S.Pigment, S.Seed, nullptr, BoreLocal2(S.GasFrame, WindMps), S.GasSun, S.Light, P))
		{
			Emit(S.GasFrame, P, JetXf, JetData);
		}
	}
}
