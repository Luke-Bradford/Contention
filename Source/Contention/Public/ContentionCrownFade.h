#pragma once

#include "CoreMinimal.h"

// Crown fade (#309, docs/design/map01-dressing.md 2.7): a tree crown between the camera and a unit the player can see is
// drawn see-through, so the crown never hides the unit. Presentation only: the units are the ones the battle view draws
// (own units, and enemies the local side spots: ContentionFog::IsShown), the trees are the drawn instances, and the test
// is a line from the camera, never a trace against meshes (CLAUDE.md rule 3: nothing here feeds the sim).
//
// The view swaps a hiding tree's instance for one of the same mesh in a see-through material (M_CrownFade, made by
// tools/unreal/setup_crown_fade.py) whose crown, above CrownFrom of the tree's height, dithers to FadedOpacity; the
// trunk below stays solid. These are the pure rules, apart so the automation tests can check them (ContentionCrownFadeTests.cpp).
namespace ContentionCrownFade
{
struct FRules
{
	float CrownFrom = 0.35f;    // the crown starts this share of the tree's height above its foot
	float CrownWidth = 0.85f;   // the crown's radius is this share of the mesh's half-width (its bounds are a box round the twigs)
	float MarginCm = 150.f;     // a unit counts as hidden this far outside the crown (his body and the ring under him)
	float MaxRiseCm = 4000.f;   // no crown reaches higher than this above a unit: the search window toward the camera stops there
	float FadedOpacity = 0.3f;  // the crown's opacity while it hides someone
	float FadeSeconds = 0.25f;  // from solid to FadedOpacity, and back
	float HoldSeconds = 0.6f;   // a crown stays faded this long after it last hid someone (no flicker as men walk past a trunk)
	int32 MaxFaded = 96;        // at most this many trees are faded at once (nearest to the units first: see the view)
};

// One tree's crown in world space (cm): a vertical cylinder round the tree's axis from CrownFrom of its height to its top.
struct FCrown
{
	FVector Foot = FVector::ZeroVector; // the tree's foot (its instance's location)
	float HeightCm = 0.f;               // foot to top
	float RadiusCm = 0.f;
};

// The crown of a tree drawn as one instance of a mesh whose local bounds are MeshBox, under the instance transform At.
// A tree is drawn upright from its foot (the dressing meshes stand on z = 0), so the scaled box gives height and width.
CONTENTION_API FCrown CrownOf(const FBox& MeshBox, const FTransform& At, const FRules& Rules);

// Whether Crown hides Target (world cm) from Camera: the line from the target to the camera passes within
// Crown.RadiusCm + Rules.MarginCm of the crown's axis while it is between the crown's base and its top.
CONTENTION_API bool Hides(const FVector& Camera, const FVector& Target, const FCrown& Crown, const FRules& Rules);

// The ground rectangle (world cm, x and y) a crown hiding Target from Camera must stand in: the line toward the camera up
// to MaxRiseCm above the target, widened by MaxRadiusCm + MarginCm. The view looks only at trees in it.
CONTENTION_API FBox2D Window(const FVector& Camera, const FVector& Target, float MaxRadiusCm, const FRules& Rules);

// One frame of a crown's opacity: toward FadedOpacity while it hides someone (bWanted), back toward 1 otherwise, at the
// rate that takes FadeSeconds for the whole way. Never outside FadedOpacity..1.
CONTENTION_API float StepOpacity(float Opacity, bool bWanted, float DeltaSeconds, const FRules& Rules);

// Contention.CrownFade (on by default): 0 draws every crown solid, for before/after shots.
CONTENTION_API bool IsOn();
} // namespace ContentionCrownFade
