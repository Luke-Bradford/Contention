#include "Contention.h"
#include "ContentionBattleView.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

// #1284, Codex's Alloy ADC paint (tools/art/court/ALLOY.md, alloy_material.py COAT, ROUGH and NORMAL): the battle view's side of the
// Alloy trial (Contention.Alloy bit 2; the ground is the map view's, ContentionMapViewAlloy.cpp). Presentation only.

namespace
{
// tools/unreal/setup_vale_alloy.py makes the trial material from the ADC one (setup_vehicles_r13.py).
const TCHAR* const AdcPaintPath = TEXT("/Game/Units/Vehicles/Run13/M_Vehicle_adc.M_Vehicle_adc");
const TCHAR* const AlloyPaintPath = TEXT("/Game/Units/Vehicles/Run13/M_Vehicle_adc_Alloy.M_Vehicle_adc_Alloy");
const FName OnTurretName(TEXT("OnTurret")); // Codex's paint reads a turret's height above its ring (gun_material.WEAR)
} // namespace

bool AContentionBattleView::SetAlloyPaint(bool bOn, FString& Error)
{
	if (bOn && (!AlloyPaintFrom || !AlloyPaintTo))
	{
		AlloyPaintFrom = LoadObject<UMaterialInterface>(nullptr, AdcPaintPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
		AlloyPaintTo = LoadObject<UMaterialInterface>(nullptr, AlloyPaintPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!AlloyPaintFrom || !AlloyPaintTo)
		{
			Error = FString::Printf(TEXT("%s or %s is not imported (tools/unreal/setup_vale_alloy.py)"), AdcPaintPath, AlloyPaintPath);
			return false;
		}
	}
	if (bOn == bAlloyPaint)
	{
		return true;
	}
	bAlloyPaint = bOn;
	for (FSoldierView& V : Views)
	{
		ApplyAlloyPaint(V);
	}
	return true;
}

int32 AContentionBattleView::ApplyAlloyPaint(FSoldierView& V)
{
	if (!V.bModelPaint || !AlloyPaintFrom || !AlloyPaintTo)
	{
		return 0;
	}
	UMaterialInterface* From = bAlloyPaint ? AlloyPaintFrom.Get() : AlloyPaintTo.Get();
	UMaterialInterface* To = bAlloyPaint ? AlloyPaintTo.Get() : AlloyPaintFrom.Get();
	int32 Swapped = 0;
	for (UStaticMeshComponent* C : {V.Hull, Cast<UStaticMeshComponent>(V.Turret), V.Fitting[0], V.Fitting[1]})
	{
		for (int32 M = 0; C && M < C->GetNumMaterials(); ++M)
		{
			UMaterialInstanceDynamic* Old = Cast<UMaterialInstanceDynamic>(C->GetMaterial(M));
			const int32 At = Old ? V.Paint.Find(Old) : INDEX_NONE;
			if (At == INDEX_NONE || Old->Parent != From)
			{
				continue;
			}
			UMaterialInstanceDynamic* New = UMaterialInstanceDynamic::Create(To, C);
			New->CopyParameterOverrides(Old); // the distance driven, the gun's pitch, a burnt or damaged look
			if (C == V.Turret)
			{
				New->SetScalarParameterValue(OnTurretName, 1.f);
			}
			C->SetMaterial(M, New);
			V.Paint[At] = New;
			++Swapped;
		}
	}
	return Swapped;
}

FString AContentionBattleView::AlloyPaintSummary() const
{
	int32 Drawn = 0, Vehicles = 0;
	for (const FSoldierView& V : Views)
	{
		int32 Here = 0;
		for (const UMaterialInstanceDynamic* MID : V.Paint)
		{
			Here += MID && AlloyPaintTo && MID->Parent == AlloyPaintTo ? 1 : 0;
		}
		Drawn += Here;
		Vehicles += Here > 0 ? 1 : 0;
	}
	return FString::Printf(TEXT("%s; %d instances on %d vehicles draw %s"), bAlloyPaint ? TEXT("on") : TEXT("off"), Drawn, Vehicles,
		AlloyPaintTo ? *AlloyPaintTo->GetName() : TEXT("(not loaded)"));
}
