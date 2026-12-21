#include "Contention.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "ContentionMapView.h"
#include "ContentionPasture.h"
#include "ContentionSimSubsystem.h"
#include "DynamicRHI.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RHIStats.h"
#include "simcore/map.h"

// Field entrances and cut pasture on Brodek Vale (#1188): the map view's side of ContentionPasture. The turnouts and their wheel
// paths come from the map's own shapes (ContentionDressing::GroundVectors: fields, roads, tracks, hedge and wall lines), the
// ground's wetness from Codex's substrate (tools/unreal/import_vale_moisture.py), the slope from the drawn ground's triangles
// (DrawnGroundM), the trees from the sim's map. Presentation only (rule 3).
//
// -ContentionNoTurnoutGround: the ground material's traffic pass starts off (Contention.ValeTraffic 1 turns it on).
// -ContentionNoPasture: no plant pass: the cover and the planting are drawn as before.
// -ContentionValeGround=<tag>: the ground draws a trial delivery's maps, imported under that variant tag (#1234; below).

using ContentionCoords::CmPerMetre;
namespace CP = ContentionPasture;

struct AContentionMapView::FPastureState
{
	CP::FTraffic Traffic;
	CP::FMoisture Moisture;
	CP::FSegmentIndex Hedges{8.f, 4.5f};
	CP::FSegmentIndex Trees{8.f, 3.5f};
	TArray<CP::FSpacing> Spacing; // per layer
	struct FTally
	{
		int32 Seen = 0, Kept = 0, Shaped = 0, Spaced = 0, Leaning = 0;
		int32 Dropped[5] = {}; // by CP::EDrop
		double HeightSum = 0.0; // over the shaped ones
	};
	FTally Tally[3];
	float SlopeWorstDeg = 0.f;
};

namespace
{
const TCHAR* const MoistureFile = TEXT("Environment/Vale/moisture.bin");
const FName TrafficOnName(TEXT("TrafficOn"));
// #1234: M_ValeGround's two maps as parameters (tools/unreal/import_vale_ground.py), and the tints its traffic pass multiplies by.
const FName ValeAlbedoName(TEXT("ValeAlbedo"));
const FName ValeSubstrateName(TEXT("ValeSubstrate"));
const TCHAR* const ValeGroundFolder = TEXT("/Game/Environment/Vale");
const FName RutTintName(TEXT("RutTint"));
const FName ApronTintName(TEXT("ApronTint"));
// "default" on the command line or the console is the material's own maps (the empty tag).
FString VariantTag(const FString& Arg) { return Arg == TEXT("default") ? FString() : Arg; }
// A console number: a plain decimal only, digits with at most one '.' and no sign or exponent (LexTryParseString alone takes "1x"
// as 1), finite, within [Lo, Hi].
bool ParseNumber(const FString& Arg, float Lo, float Hi, float& Out)
{
	int32 Dots = 0, Digits = 0;
	for (const TCHAR Ch : Arg)
	{
		Dots += Ch == TEXT('.') ? 1 : 0;
		Digits += (Ch >= TEXT('0') && Ch <= TEXT('9')) ? 1 : 0;
	}
	return Arg.Len() <= 16 && Digits > 0 && Dots <= 1 && Digits + Dots == Arg.Len() && LexTryParseString(Out, *Arg) && FMath::IsFinite(Out)
		&& Out >= Lo && Out <= Hi;
}

UTexture2D* MaskTexture(int32 Size, const TArray<FColor>& Texels)
{
	if (Size <= 0 || Texels.Num() != Size * Size) // the copy below writes exactly Size x Size texels
	{
		return nullptr;
	}
	UTexture2D* Tex = UTexture2D::CreateTransient(Size, Size, PF_B8G8R8A8);
	if (!Tex || !Tex->GetPlatformData() || Tex->GetPlatformData()->Mips.Num() == 0)
	{
		return nullptr;
	}
	Tex->SRGB = false;
	Tex->Filter = TF_Bilinear;
	Tex->AddressX = TA_Clamp;
	Tex->AddressY = TA_Clamp;
#if WITH_EDITORONLY_DATA // a transient texture made here has one mip anyway; the setting exists only with editor data (#798)
	Tex->MipGenSettings = TMGS_NoMipmaps;
#endif
	FTexture2DMipMap& Mip = Tex->GetPlatformData()->Mips[0];
	void* Data = Mip.BulkData.Lock(LOCK_READ_WRITE);
	FMemory::Memcpy(Data, Texels.GetData(), Texels.Num() * sizeof(FColor));
	Mip.BulkData.Unlock();
	Tex->UpdateResource();
	return Tex;
}

const TCHAR* LayerName(int32 L) { return L == 0 ? TEXT("grass") : L == 1 ? TEXT("shrubs") : TEXT("trees"); }

FAutoConsoleCommandWithWorldAndArgs ValeTrafficCommand(TEXT("Contention.ValeTraffic"),
	TEXT("Contention.ValeTraffic <0|1>: Brodek Vale's ground material pass (#1188: the turnouts' wheel paths and broken turf) off or "
		 "on. Presentation only."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		if (!World || Args.Num() != 1 || (Args[0] != TEXT("0") && Args[0] != TEXT("1")))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.ValeTraffic <0|1> (in a game on Brodek Vale)"));
			return;
		}
		int32 Set = 0;
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			Set += It->SetValeTrafficOn(Args[0] == TEXT("1")) ? 1 : 0;
		}
		UE_LOG(LogContention, Display, TEXT("Contention.ValeTraffic %s: %s"), *Args[0],
			Set > 0 ? TEXT("set") : TEXT("no Vale ground with the traffic mask in this world"));
	}));

#if !UE_BUILD_SHIPPING
// #1234: the ground trial's switches. Look-dev only: presentation, nothing the sim reads.
FAutoConsoleCommandWithWorldAndArgs ValeGroundCommand(TEXT("Contention.ValeGround"),
	TEXT("Contention.ValeGround [<tag>|default] | hold <tag>|default <seconds>: Brodek Vale's ground maps (#1234). No argument logs the "
		 "maps drawn, their resident mips and the texture memory; a tag draws the maps imported under it (import_vale_ground.py with "
		 "CONTENTION_VALE_GROUND_VARIANT), default the material's own; hold loads a variant and keeps every mip resident for that long."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		float HoldS = 0.f;
		const bool bHold = Args.Num() == 3 && Args[0] == TEXT("hold");
		// "hold" alone is the command missing its arguments, never a tag.
		if (!World || !(Args.Num() <= 1 || bHold) || (Args.Num() == 1 && Args[0] == TEXT("hold"))
			|| (bHold && (!ParseNumber(Args[2], 0.f, 3600.f, HoldS) || HoldS <= 0.f)))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.ValeGround [<tag>|default] | hold <tag>|default <seconds 0..3600>"));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			FString Error;
			if (Args.Num() == 0)
			{
				UE_LOG(LogContention, Display, TEXT("Contention.ValeGround: %s"), *It->DescribeValeGround());
			}
			else if (It->SetValeGroundVariant(VariantTag(Args[bHold ? 1 : 0]), !bHold, HoldS, Error))
			{
				// After a hold the mips are still streaming in: the report would show a count from before they arrive.
				const FString Said = bHold ? FString(TEXT("loaded, every mip held resident (they stream in over the next frames; "
														  "Contention.ValeGround reports them)"))
										   : It->DescribeValeGround();
				UE_LOG(LogContention, Display, TEXT("Contention.ValeGround %s: %s"), *FString::Join(Args, TEXT(" ")), *Said);
			}
			else
			{
				UE_LOG(LogContention, Warning, TEXT("Contention.ValeGround %s: %s"), *FString::Join(Args, TEXT(" ")), *Error);
			}
		}
	}));

FAutoConsoleCommandWithWorldAndArgs ValeGroundTintCommand(TEXT("Contention.ValeGroundTint"),
	TEXT("Contention.ValeGroundTint <RutTint|ApronTint> <r> <g> <b>: the colour the Vale ground's traffic pass multiplies a wheel path "
		 "(RutTint) or broken turf (ApronTint) by, each 0..4 (#1234 trial; the material's defaults are import_vale_ground.py's)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		float Rgb[3] = {};
		bool bOk = World && Args.Num() == 4 && (Args[0] == RutTintName.ToString() || Args[0] == ApronTintName.ToString());
		for (int32 I = 0; bOk && I < 3; ++I)
		{
			bOk = ParseNumber(Args[I + 1], 0.f, 4.f, Rgb[I]);
		}
		if (!bOk)
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.ValeGroundTint <RutTint|ApronTint> <r> <g> <b> (each 0..4)"));
			return;
		}
		int32 Set = 0;
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			Set += It->SetValeGroundTint(FName(*Args[0]), FLinearColor(Rgb[0], Rgb[1], Rgb[2], 1.f)) ? 1 : 0;
		}
		UE_LOG(LogContention, Display, TEXT("Contention.ValeGroundTint %s %.3f %.3f %.3f: %s"), *Args[0], Rgb[0], Rgb[1], Rgb[2],
			Set > 0 ? TEXT("set") : TEXT("no Vale ground instance in this world"));
	}));
#endif
} // namespace

void AContentionMapView::BuildValeTraffic(const simcore::GameplayGrid& Grid)
{
	// Everything this owns, reset first: a second BeginPlay on this actor must not keep the last map's.
	Pasture.Reset();
	bPasture = false;
	Wetness.Reset();
	ValeTrafficTexture = nullptr;
	ValeGroundMid = nullptr;
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Sim || !Sim->GetMap() || Sim->GetMap()->id != TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId))
	{
		return;
	}
	if (!bDressed)
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: Vale turnouts need the dressing plan (the map's shapes); none drawn"));
		return;
	}
	const double Start = FPlatformTime::Seconds();
	const ContentionGroundMask::FVectorLayers Vectors = ContentionDressing::GroundVectors(Plan, Layout, Grid, Paint);
	TArray<CP::FPolyline> Ways = Vectors.Roads;
	Ways.Append(Vectors.Tracks);
	Pasture = MakeShared<FPastureState>();
	Pasture->Traffic.Build(Vectors.FieldPolys, Ways, Vectors.Hedges, static_cast<uint32>(Plan.Seed));
	for (const CP::FTurnout& T : Pasture->Traffic.Turnouts())
	{
		UE_LOG(LogContention, Display, TEXT("Map view: Vale turnout at (%.1f, %.1f) into the field heading (%.2f, %.2f), %.1f m open, from the way at (%.1f, %.1f)"),
			T.At.X, T.At.Y, T.In.X, T.In.Y, T.WidthM, T.LaneAt.X, T.LaneAt.Y);
	}
	const float MapM = static_cast<float>(Grid.width()) * static_cast<float>(simcore::kCellSizeM);
	int32 Size = 0;
	const TArray<FColor> Texels = Pasture->Traffic.Rasterise(MapM, Size);
	ValeTrafficTexture = MaskTexture(Size, Texels);
	if (!ValeTrafficTexture)
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: the Vale traffic mask (%dx%d) could not be made; the ground draws no wheel paths"), Size, Size);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: Vale traffic: %d turnouts, %d wheel paths, mask %dx%d texels of %.2f m (%.0f MiB) in %.0f ms"),
		Pasture->Traffic.Turnouts().Num(), Pasture->Traffic.Wheels().Num(), Size, Size, CP::MaskTexelM,
		Size * Size * 4.0 / (1024.0 * 1024.0), (FPlatformTime::Seconds() - Start) * 1000.0);

	bPasture = !FParse::Param(FCommandLine::Get(), TEXT("ContentionNoPasture"));
	if (!bPasture)
	{
		UE_LOG(LogContention, Display, TEXT("Map view: Vale pasture plant pass off (-ContentionNoPasture)"));
		return;
	}
	// The ground's wetness, one byte a metre (import_vale_moisture.py); without it the plants read dry ground everywhere and say so.
	TArray<uint8> Bytes;
	const FString File = FPaths::ProjectContentDir() / MoistureFile;
	if (!FFileHelper::LoadFileToArray(Bytes, *File, FILEREAD_Silent) || !Pasture->Moisture.Set(MoveTemp(Bytes), MapM))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: %s missing or not square (tools/unreal/import_vale_moisture.py); the pasture reads no wet ground"), *File);
	}
	else
	{
		Wetness = MakeShared<const CP::FMoisture>(Pasture->Moisture); // GroundWetness (#1229) outlives the plant pass
	}
	for (const CP::FPolyline& H : Vectors.Hedges)
	{
		Pasture->Hedges.AddLine(H);
	}
	for (const simcore::MapTree& T : Sim->GetMap()->trees)
	{
		const FVector2f At(static_cast<float>(T.x), static_cast<float>(T.y));
		Pasture->Trees.Add(At, At, 0.f);
	}
	for (int32 L = 0; L < 3; ++L)
	{
		Pasture->Spacing.Emplace(CP::LayerSpacingM[L]);
	}
}

UMaterialInterface* AContentionMapView::ValeGroundWithTraffic(UMaterialInterface* ValeGround)
{
	if (!ValeGround || !ValeTrafficTexture)
	{
		return ValeGround;
	}
	float Probe = 0.f;
	if (!ValeGround->GetScalarParameterValue(FHashedMaterialParameterInfo(TrafficOnName), Probe))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: %s has no TrafficOn (rebuild it with tools/unreal/import_vale_ground.py); no turnout wheel paths drawn"),
			*ValeGround->GetPathName());
		return ValeGround;
	}
	ValeGroundMid = UMaterialInstanceDynamic::Create(ValeGround, this);
	bTreadPassProbe = -1; // #1235: asked again of this instance's material
	ValeGroundMid->SetTextureParameterValue(TEXT("ValeTraffic"), ValeTrafficTexture);
	ValeGroundMid->SetScalarParameterValue(TEXT("TrafficMapM"), ValeTrafficTexture->GetSizeX() * CP::MaskTexelM);
	const bool bOn = !FParse::Param(FCommandLine::Get(), TEXT("ContentionNoTurnoutGround"));
	ValeGroundMid->SetScalarParameterValue(TrafficOnName, bOn ? 1.f : 0.f);
	UE_LOG(LogContention, Display, TEXT("Map view: Vale ground traffic pass %s"), bOn ? TEXT("on") : TEXT("off (-ContentionNoTurnoutGround)"));
	ValeGroundTag.Reset();
	FString Tag;
	if (FParse::Value(FCommandLine::Get(), TEXT("ContentionValeGround="), Tag)) // #1234: a trial delivery's maps from the start
	{
		FString Error;
		if (SetValeGroundVariant(VariantTag(Tag), true, 0.f, Error))
		{
			UE_LOG(LogContention, Display, TEXT("Map view: Vale ground maps %s (-ContentionValeGround)"), Tag.IsEmpty() ? TEXT("default") : *Tag);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: -ContentionValeGround=%s not used: %s"), *Tag, *Error);
		}
	}
	return ValeGroundMid;
}

bool AContentionMapView::SetValeGroundVariant(const FString& Tag, bool bApply, float HoldS, FString& Error)
{
	FString AlbedoName, SubstrateName;
	if (!CP::GroundVariantNames(Tag, AlbedoName, SubstrateName))
	{
		Error = FString::Printf(TEXT("'%s' is not a variant tag (letters and digits, at most %d)"), *Tag, CP::GroundVariantMax);
		return false;
	}
	if (!ValeGroundMid)
	{
		Error = TEXT("no Vale ground instance in this view (not Vale, or the ground material without the traffic reader)");
		return false;
	}
	UTexture* Probe = nullptr;
	if (!ValeGroundMid->GetTextureParameterValue(FHashedMaterialParameterInfo(ValeAlbedoName), Probe)
		|| !ValeGroundMid->GetTextureParameterValue(FHashedMaterialParameterInfo(ValeSubstrateName), Probe))
	{
		Error = TEXT("the Vale ground material has no ValeAlbedo and ValeSubstrate parameters (rebuild it with tools/unreal/import_vale_ground.py)");
		return false;
	}
	UTexture2D* Albedo = ValeGroundAlbedos.FindRef(Tag);
	UTexture2D* Substrate = ValeGroundSubstrates.FindRef(Tag);
	if (!Albedo || !Substrate)
	{
		const auto Load = [](const FString& Name) {
			return LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("%s/%s.%s"), ValeGroundFolder, *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
		};
		Albedo = Load(AlbedoName);
		Substrate = Load(SubstrateName);
		if (!Albedo || !Substrate)
		{
			Error = FString::Printf(TEXT("%s/%s or %s is not imported (import_vale_ground.py with CONTENTION_VALE_GROUND_VARIANT=%s)"),
				ValeGroundFolder, *AlbedoName, *SubstrateName, *Tag);
			return false;
		}
		ValeGroundAlbedos.Add(Tag, Albedo);
		ValeGroundSubstrates.Add(Tag, Substrate);
	}
	if (HoldS > 0.f)
	{
		Albedo->SetForceMipLevelsToBeResident(HoldS);
		Substrate->SetForceMipLevelsToBeResident(HoldS);
	}
	if (bApply)
	{
		for (UMaterialInstanceDynamic* Mid : {ValeGroundMid.Get(), AlloyMid.Get()}) // #1284: the Alloy trial draws the same maps
		{
			if (Mid)
			{
				Mid->SetTextureParameterValue(ValeAlbedoName, Albedo);
				Mid->SetTextureParameterValue(ValeSubstrateName, Substrate);
			}
		}
		ValeGroundTag = Tag;
	}
	return true;
}

bool AContentionMapView::SetValeGroundTint(FName Parameter, const FLinearColor& Tint)
{
	if (!ValeGroundMid || (Parameter != RutTintName && Parameter != ApronTintName))
	{
		return false;
	}
	ValeGroundMid->SetVectorParameterValue(Parameter, Tint);
	if (AlloyMid)
	{
		AlloyMid->SetVectorParameterValue(Parameter, Tint); // #1284
	}
	return true;
}

FString AContentionMapView::DescribeValeGround() const
{
	if (!ValeGroundMid)
	{
		return TEXT("no Vale ground instance");
	}
	constexpr double MiB = 1024.0 * 1024.0;
	FString Out = FString::Printf(TEXT("maps %s"), ValeGroundTag.IsEmpty() ? TEXT("default") : *ValeGroundTag);
	for (const FName Name : {ValeAlbedoName, ValeSubstrateName})
	{
		UTexture* Tex = nullptr;
		const UTexture2D* Tex2D = ValeGroundMid->GetTextureParameterValue(FHashedMaterialParameterInfo(Name), Tex) ? Cast<UTexture2D>(Tex) : nullptr;
		if (!Tex2D)
		{
			Out += FString::Printf(TEXT("; %s none"), *Name.ToString());
			continue;
		}
		Out += FString::Printf(TEXT("; %s %s %dx%d, %d of %d mips resident, %.1f of %.1f MiB"), *Name.ToString(), *Tex2D->GetName(),
			Tex2D->GetSizeX(), Tex2D->GetSizeY(), Tex2D->GetNumResidentMips(), Tex2D->GetNumMips(),
			Tex2D->CalcTextureMemorySizeEnum(TMC_ResidentMips) / MiB, Tex2D->CalcTextureMemorySizeEnum(TMC_AllMips) / MiB);
	}
	FTextureMemoryStats Stats;
	RHIGetTextureMemoryStats(Stats);
	Out += FString::Printf(TEXT("; RHI textures streaming %.0f MiB, non-streaming %.0f MiB; process %.0f MiB"), Stats.StreamingMemorySize / MiB,
		Stats.NonStreamingMemorySize / MiB, FPlatformMemory::GetStats().UsedPhysical / MiB);
	return Out;
}

bool AContentionMapView::SetValeTrafficOn(bool bOn)
{
	if (!ValeGroundMid)
	{
		return false;
	}
	ValeGroundMid->SetScalarParameterValue(TrafficOnName, bOn ? 1.f : 0.f);
	if (AlloyMid)
	{
		AlloyMid->SetScalarParameterValue(TrafficOnName, bOn ? 1.f : 0.f); // #1284
	}
	return true;
}

bool AContentionMapView::ShapePasturePlant(uint8 Layer, bool bShape, const FVector2f& AtM, uint32 Hash, FQuat& InOutRotation, FVector& InOutScale)
{
	if (!bPasture || !Pasture.IsValid() || Layer > static_cast<uint8>(CP::ELayer::Tree))
	{
		return true;
	}
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::GameplayGrid* Grid = Sim ? Sim->GetGrid() : nullptr;
	FPastureState& P = *Pasture;
	FPastureState::FTally& T = P.Tally[Layer];
	++T.Seen;
	CP::FSite S;
	S.ClearM = P.Traffic.ClearM(AtM);
	S.TreeM = P.Trees.EdgeDistance(AtM);
	if (!bShape)
	{
		// Only the root clearances: reeds, stubble and the planting's trees keep their own look.
		const int32 L = Layer;
		if (S.ClearM < CP::RootClearM[L] || S.TreeM < CP::TreeClearM[L])
		{
			++T.Dropped[static_cast<int32>(S.ClearM < CP::RootClearM[L] ? CP::EDrop::Traffic : CP::EDrop::Tree)];
			return false;
		}
		++T.Kept;
		return true;
	}
	if (Grid)
	{
		const int32 CX = FMath::FloorToInt32(AtM.X / static_cast<float>(simcore::kCellSizeM));
		const int32 CY = FMath::FloorToInt32(AtM.Y / static_cast<float>(simcore::kCellSizeM));
		if (CX >= 0 && CY >= 0 && CX < static_cast<int32>(Grid->width()) && CY < static_cast<int32>(Grid->height()))
		{
			const simcore::TerrainClass C = Grid->terrainAt(static_cast<uint32>(CX), static_cast<uint32>(CY));
			S.Land = C == simcore::TerrainClass::Field ? CP::ELand::Field
				: (C == simcore::TerrainClass::Marsh || C == simcore::TerrainClass::Water) ? CP::ELand::Wet
																						   : CP::ELand::Open;
		}
	}
	S.Apron = P.Traffic.ApronAt(AtM);
	// The slope of the drawn ground (its triangles, relief and craters included) across 1.5 m.
	constexpr float D = 0.75f;
	const FVector2f Grad((DrawnGroundM(AtM.X + D, AtM.Y) - DrawnGroundM(AtM.X - D, AtM.Y)) / (2.f * D),
		(DrawnGroundM(AtM.X, AtM.Y + D) - DrawnGroundM(AtM.X, AtM.Y - D)) / (2.f * D));
	S.SlopeDeg = FMath::RadiansToDegrees(FMath::Atan(Grad.Size()));
	S.Downhill = Grad.Size() > 1e-3f ? -Grad.GetSafeNormal() : FVector2f::ZeroVector;
	P.SlopeWorstDeg = FMath::Max(P.SlopeWorstDeg, S.SlopeDeg);
	S.Moisture = P.Moisture.At(AtM);
	S.HedgeM = P.Hedges.EdgeDistance(AtM);
	const CP::FShape Shape = CP::Shape(static_cast<CP::ELayer>(Layer), S, Hash);
	if (!Shape.bKeep)
	{
		++T.Dropped[static_cast<int32>(Shape.Drop)];
		return false;
	}
	if (!P.Spacing[Layer].TryAdd(AtM))
	{
		++T.Spaced;
		return false;
	}
	InOutRotation = CP::LeanQuat(Shape.LeanTo, Shape.LeanDeg) * InOutRotation;
	InOutScale.Z *= Shape.HeightScale;
	++T.Kept;
	++T.Shaped;
	T.HeightSum += Shape.HeightScale;
	T.Leaning += Shape.LeanDeg >= 3.f ? 1 : 0;
	return true;
}

void AContentionMapView::LogPasture() const
{
	if (!bPasture || !Pasture.IsValid())
	{
		return;
	}
	for (int32 L = 0; L < 3; ++L)
	{
		const FPastureState::FTally& T = Pasture->Tally[L];
		if (T.Seen == 0)
		{
			continue;
		}
		UE_LOG(LogContention, Display, TEXT("Map view: Vale pasture %s: %d seen, %d kept (%d shaped); left out: off traffic %d, off sim trees %d, "
			"broken turf %d, dry ground %d, spacing %d; shaped: mean height %.2f of their own, %d leaning 3 deg or more"),
			LayerName(L), T.Seen, T.Kept, T.Shaped, T.Dropped[static_cast<int32>(CP::EDrop::Traffic)], T.Dropped[static_cast<int32>(CP::EDrop::Tree)],
			T.Dropped[static_cast<int32>(CP::EDrop::Turf)], T.Dropped[static_cast<int32>(CP::EDrop::Dry)], T.Spaced,
			T.Shaped > 0 ? T.HeightSum / T.Shaped : 0.0, T.Leaning);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: Vale pasture: steepest drawn slope under a shaped plant %.1f deg"), Pasture->SlopeWorstDeg);
}
