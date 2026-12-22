#pragma once

#include "CoreMinimal.h"

struct FReferenceSkeleton;

// A dead soldier's body falling and coming to rest (#818): a presentation-only ragdoll. Eighteen points at his joints, held
// together by sticks (Verlet integration, Jakobsen's method), fall under gravity onto the ground plane under him; once
// they stop moving the body is settled and never moves again. The skeleton's bones are then turned to follow the points.
//
// Why not the engine's physics asset: the soldier skeletons carry a 100x scale on their root bone (the Blender export),
// which the importer's physics asset gets wrong (centimetre-sized bodies, #380). These points are taken from the bones'
// world positions, so the scale never matters; the ground is the map's drawn height, which needs no collision mesh.
//
// Presentation only (CLAUDE.md rule 3): the sim never reads any of it. A corpse does not block, hide or protect anyone.
namespace ContentionRagdoll
{
enum EPoint : uint8
{
	Pelvis,
	Chest,
	Neck,
	Head,
	ShoulderL,
	ElbowL,
	HandL,
	ShoulderR,
	ElbowR,
	HandR,
	HipL,
	KneeL,
	AnkleL,
	ToeL,
	HipR,
	KneeR,
	AnkleR,
	ToeR,
	PointCount
};

// The bone each point sits on. Chest is the uppermost spine bone the skeleton has (spine_05 on the template mannequin,
// spine_03 on the soldier models).
CONTENTION_API const TCHAR* PointBoneName(EPoint Point);

// The ground under a body: a plane through three heights the battle view samples around him (centimetres, world).
struct FGround
{
	FVector Origin = FVector::ZeroVector; // a point on the plane
	float SlopeX = 0.f;                   // dz/dx
	float SlopeY = 0.f;                   // dz/dy
	float HeightAt(float X, float Y) const { return Origin.Z + SlopeX * (X - Origin.X) + SlopeY * (Y - Origin.Y); }
};

// A stick keeps two points between Min and Max apart (equal: rigid).
struct FStick
{
	uint8 A = 0;
	uint8 B = 0;
	float Min = 0.f;
	float Max = 0.f;
};

inline constexpr float StepSeconds = 1.f / 60.f;   // fixed substep
inline constexpr int32 MaxStepsPerFrame = 4;       // a slow frame falls behind rather than spending more
inline constexpr int32 Iterations = 6;             // constraint passes per substep
inline constexpr float GravityCmPerS2 = 980.f;
inline constexpr float StillCm = 0.15f;            // a substep moving no point further than this is still (9 cm/s)
inline constexpr float SettleSeconds = 0.5f;       // still this long: settled
inline constexpr float MaxSeconds = 6.f;           // settled by now whatever happens

// The falling body: points (world, cm), their last positions (velocity is the difference), the sticks.
struct CONTENTION_API FBody
{
	FVector P[PointCount];
	FVector Prev[PointCount];
	TArray<FStick> Sticks;
	float Accumulated = 0.f; // time not yet stepped
	float StillFor = 0.f;
	float Age = 0.f;
	bool bSettled = false;

	// Points where the bones are now; every point moves at Velocity (cm/s, his own movement), the upper body also at Push
	// (cm/s, the round or blast that killed him), the pelvis at half of it. The sticks take their lengths from these
	// positions, so the body keeps its proportions.
	void Init(const FVector (&Points)[PointCount], const FVector& Velocity, const FVector& Push);
	// Advances by DeltaSeconds in fixed substeps (at most MaxStepsPerFrame); nothing once settled.
	void Advance(float DeltaSeconds, const FGround& Ground);
	// One substep: gravity, damping, sticks, the knees' hinge, the ground and its friction.
	void Step(const FGround& Ground);
};

// #1345: how an HE blast throws the man it killed. Within ThrowInnerX times the round's inner_m (combat_rules.json he.weapons, where
// the sim kills outright) he leaves the ground: Body moves all of him (cm/s), most beside the round, none at that edge. Further out
// Push knocks him over, away from the blast. A bigger round throws harder (the root of inner_m over a 120 mm mortar's 5 m, 0.5-1.3).
struct FBlastThrow
{
	FVector Body = FVector::ZeroVector;
	FVector Push = FVector::ZeroVector;
};
inline constexpr float ThrowInnerX = 2.f;
inline constexpr float ThrowOutCmPerSec = 480.f;
inline constexpr float ThrowUpCmPerSec = 460.f;
inline constexpr float BlastKnockCmPerSec = 260.f;
// A death this long after the blast's Hit is the blast's own (a direct HE round's Hit comes up to its flight before it lands, at
// most vfx.json's max_flight_s, 1.5 s for agl_40); a wounded man who dies later just goes limp.
inline constexpr float BlastDeathWindowS = 1.75f;
// A living or wounded man a blast knocks down (#1345): he falls as a ragdoll for KnockFallS, then eases into his lying clip over KnockEaseS
// (at once when he runs on, or is dragged or carried off). The sim owns his place, so he is only lifted (this share of the throw's lift).
inline constexpr float KnockFallS = 1.3f;
inline constexpr float KnockEaseS = 0.7f;
inline constexpr float KnockLiftX = 0.2f;
// How much of the ragdoll is drawn AgeS after the knock: 1 while he falls, 0 once his clip has him.
constexpr float KnockWeight(float AgeS)
{
	return AgeS <= KnockFallS ? 1.f : AgeS >= KnockFallS + KnockEaseS ? 0.f : 1.f - (AgeS - KnockFallS) / KnockEaseS;
}
// Away: along the ground from the blast to him (unit). ClearCm: the open ground that way before a wall or a building; he is thrown no
// further than that.
CONTENTION_API FBlastThrow BlastThrow(const FVector& Away, float DistM, float InnerM, float ClearCm);
// How far (cm) BlastThrow's body carries him before he is back at the height he left (no drag).
CONTENTION_API float ThrowReachCm(const FVector& Body);

// Radius of each point above the ground (cm): the flesh around the joint.
CONTENTION_API float PointRadius(EPoint Point);

// A skeleton's bones for the ragdoll: the bone of each point, every bone's parent and reference pose, and which bones the
// solve turns. Built once per skeletal mesh; invalid (IsValid false) if any point's bone is missing.
struct CONTENTION_API FRig
{
	int32 PointBone[PointCount];
	TArray<int32> Parent;            // mesh bone index -> parent (INDEX_NONE for the root)
	TArray<int32> SpineBetween;      // bones from the pelvis (exclusive) to the chest (exclusive), pelvis side first
	bool bValid = false;

	FRig();
	void Build(const FReferenceSkeleton& Skeleton);
	bool IsValid() const { return bValid; }
};

// Each bone's local transform (mesh bone order) for the body's pose: Start is the pose he died in (component space, per
// mesh bone), StartPoints where the points were then (component space), Points where they are now (component space).
// Torso and head turn with the frames their points span; arms and legs swing to aim at the next point down the limb;
// every other bone keeps its place under its parent.
CONTENTION_API void SolvePose(const FRig& Rig, const TArray<FTransform>& Start, const FVector (&StartPoints)[PointCount],
	const FVector (&Points)[PointCount], TArray<FTransform>& OutLocal);
} // namespace ContentionRagdoll
