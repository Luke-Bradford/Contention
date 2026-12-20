#pragma once

#include "CoreMinimal.h"

// Codex's detached-turret ground contact (#1236; tools/art/court/KEEL.md, keel_flight.h CourtDoor::TurretFlight): a brewed-up ADC
// tank's Wreck13 top, thrown with the launch the battle already gives it (ContentionUnitArt::TurretThrow, the sim's brew-up), meets
// the drawn ground as a rigid body on Codex's 874 supports (his ring table, compiled in from Saved/Court/Keel916Kit/ring.txt by
// tools/unreal/keel_table.py) at 240 Hz, and the contacts its impulses make time the dust, the sound and the ground mark.
// Presentation only (rule 3): nothing here is read by the sim, and the throw is not in World::stateHash().
namespace ContentionKeel
{
inline constexpr int32 Hz = 240; // keel_flight.h: TurretFlight is RigidFlight<Turret, 240>
// keel_take.py Landing: a strike above this (normal impulse per unit mass, cm/s) is a contact, and a stronger one within
// ContactMergeTicks of it replaces it (the same contact, heard and marked once).
inline constexpr double ContactImpulse = 45.0;
inline constexpr int32 ContactMergeTicks = 16;
// The solver runs this many ticks ahead of the drawn pose, so a contact is final (no stronger strike can still replace it) before
// the drawn turret reaches it: its effects start on the contact's own tick.
inline constexpr int32 Lookahead = ContactMergeTicks;
// A throw not at rest after this many ticks (10 s; Codex's five checked launches settled by tick 973) stops where it is.
inline constexpr int32 MaxTicks = 10 * Hz;
// Contacts drawn later than this after their own time (a long hitch, or a throw first advanced well into its flight) make no effects.
inline constexpr double StaleS = 0.5;
// keel_study.py: a mark's and its dust's strength, min(1, impulse / 525); brew_sound.py: a contact's gain, min(1, sqrt(impulse / 600)).
inline constexpr double ForceImpulse = 525.0;
inline constexpr double GainImpulse = 600.0;
// The dust a contact kicks up, metres across (vfx.json's surface impact scaled to it), from the lightest contact to a full-force one.
// Engine-side starting values for Codex to judge (KEEL.md: "The housing and gun each drive a separate soil mark, clods and dust").
inline constexpr float DustMinM = 1.5f;
inline constexpr float DustMaxM = 4.f;
// The drawn ground the turret meets is sampled once per node of a LatticeCm lattice (bilinear between nodes; its normal from the
// same cell), so a throw reads each piece of ground once however long it lies on it.
inline constexpr double LatticeCm = 25.0;

// Codex's ring table: the turret_off body's and the detached top's Turret sockets (each mesh's own frame, cm).
CONTENTION_API FVector BodySocket();
CONTENTION_API FVector TopSocket();
// True when a Wreck13 pair's sockets are where the ring was measured (within 0.05 cm): the table belongs to those meshes only.
CONTENTION_API bool Matches(const FVector& BodySocketCm, const FVector& TopSocketCm);

// The spin the battle's throw gives the top (rad/s, the hull's frame): the old throw's turn from the mount to its resting rotation
// (ContentionUnitArt::FTurretThrow: Rest and its whole Turns of yaw) spread evenly over FlightS, as the old arc drew it. Air spin
// then stays constant (KEEL.md), and the ground decides where it ends.
CONTENTION_API FVector Spin(const FRotator& Rest, int32 Turns, float FlightS);

// One contact: a strike above ContactImpulse, merged as keel_take.py does.
struct FContact
{
	int32 Tick = 0;          // 240 Hz ticks after release
	double Impulse = 0.0;    // normal impulse per unit mass, cm/s
	FVector Point = FVector::ZeroVector;    // world cm, on the ground
	FVector Normal = FVector::UpVector;     // the ground's
	FVector Incoming = FVector::ZeroVector; // the support's velocity into it, cm/s
	double Seconds() const { return static_cast<double>(Tick) / Hz; }
	double Force() const { return FMath::Min(1.0, Impulse / ForceImpulse); }
	double Gain() const { return FMath::Min(1.0, FMath::Sqrt(FMath::Max(0.0, Impulse) / GainImpulse)); }
};

struct FStats
{
	int64 Ticks = 0;          // solver ticks run
	int64 GroundNodes = 0;    // lattice nodes read from the ground
	int32 Strikes = 0;        // ticks with a strike above ContactImpulse
	int32 Contacts = 0;       // contacts after merging
	int32 Replays = 0;        // rewinds replayed from the release
	double SolverSeconds = 0; // in the solver and its ground reads
};

// One thrown turret. Release once; then Advance and MeshAt every frame with the throw's age.
class CONTENTION_API FThrow
{
public:
	// The drawn ground's height at a world point (cm), NaN where there is none (off the map: the throw stops where it is).
	using FHeight = TFunction<double(double X, double Y)>;
	enum class EState : uint8
	{
		Flying,
		Resting,
		Stopped, // no ground under a support, or MaxTicks
	};

	FThrow();
	~FThrow();
	FThrow(const FThrow&) = delete;
	FThrow& operator=(const FThrow&) = delete;

	// Releases the top from its mounted pose: Mesh is the detached top's mesh transform at separation (its Turret socket on the
	// ring; unit scale), Velocity world cm/s, Spin world rad/s. False (logged by the caller; the old throw is drawn) when Codex's
	// release refuses the inputs or there is no ground under the ring or the centre.
	bool Release(const FTransform& Mesh, const FVector& VelocityCmps, const FVector& SpinRadps, FHeight Height);
	// Runs the solver far enough to draw AgeS (seconds since release), and appends each contact at or before AgeS once, in order.
	// An age earlier than one already drawn (a rewind) replays the throw from its release.
	void Advance(double AgeS, TArray<FContact>& OutContacts);
	// The top's mesh transform at AgeS (between the two 240 Hz poses around it), within what Advance has run.
	FTransform MeshAt(double AgeS) const;
	EState State() const;
	// The tick it came to rest or stopped (0 while flying).
	int32 EndTick() const;
	const FStats& Stats() const;
	// The throw's own memory: the solver, its pose ring and the ground lattice.
	SIZE_T Bytes() const;

private:
	struct FState;
	TUniquePtr<FState> Impl;
};
} // namespace ContentionKeel
