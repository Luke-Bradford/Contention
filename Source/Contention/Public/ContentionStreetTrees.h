#pragma once

#include "CoreMinimal.h"

// Which of the look-dev street's own winter trees (the run-5 set, #573/#621: bark, branching, three LODs, Nanite) draws a
// dressing tree on the battle map (#692). Presentation only: the sim's tree is where and as tall as the map says, this
// picks the picture. Plain functions, no mesh is read here (the view passes each model's height in).
//
// Size classes (metres, the models' own heights): winter_poplar 19.7, winter_poplar_young 13.3, winter_maple 14.2,
// winter_maple_young 10.8, winter_pollard 9.1, winter_snag 9.3. A model is only used within MinRatio..MaxRatio of its own
// height: a 20 m tree is never squeezed to a 5 m fruit tree, so tree_fruit and tree_pine (no model) keep the old meshes.
namespace ContentionStreetTrees
{
constexpr float MinRatio = 0.72f;
constexpr float MaxRatio = 1.45f;

// True for a street model name (winter_*), false for a dressing mesh name (tree_oak_1).
bool IsStreetModel(FName Mesh);

// Asset paths of a street model: its static mesh and the bark override material (may not exist).
FString MeshPath(FName Model);
FString OverridePath(FName Model);

// The models a dressing asset (tree_lime_avenue, hedge_standard, ...) may be drawn as, empty when it has none.
TArray<FName> ModelsFor(const FString& Asset);

struct FChoice
{
	FName Model;        // NAME_None: no model fits, keep the dressing mesh
	float Scale = 1.f;  // uniform scale to apply to the model, WantedHeightM / model height times the jitter
	float LeanPitchDeg = 0.f;
	float LeanRollDeg = 0.f;
};

// Picks a model for a tree wanting WantedHeightM. `Key` is any stable hash of the tree (its id or cell): the same tree is
// the same model, lean and size jitter in every run. ModelHeightM(Model) is the model's height. `JitterScale` is false for a
// sim tree whose height the map gives exactly (no size jitter); the model and the lean still vary.
FChoice Choose(const FString& Asset, float WantedHeightM, uint32 Key, bool bJitterScale, TFunctionRef<float(FName)> ModelHeightM);

// The standing rotation of a leaning tree: yaw about Z first, then the lean in the mesh's own frame.
FQuat LeanRotation(float YawDeg, float LeanPitchDeg, float LeanRollDeg);
} // namespace ContentionStreetTrees
