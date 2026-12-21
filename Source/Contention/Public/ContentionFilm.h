#pragma once

#include "CoreMinimal.h"
#include "HAL/FileManager.h"
#include "Templates/UniquePtr.h"
#include "simcore/types.h"

class AContentionBattleView;
class AContentionCameraPawn;
class UContentionSimSubsystem;
namespace simcore
{
struct CombatEvent;
class World;
} // namespace simcore

// The film of a fight (#1321, ADR-0013): a dense frame sequence over minutes, for the lead to judge a fight in play
// (tools/unreal/run_film.ps1 starts it; tools/unreal/film_sheets.py turns it into contact sheets and an mp4).
//
// -ContentionFilm=<dir> writes, from -ContentionFilmFrom=<sim s> to -ContentionFilmTo=<sim s>, one frame every
// 20 / -ContentionFilmFps sim ticks (default 5 fps: every 4 ticks) as <dir>/frame_NNNNN.png, and one line per frame in
// <dir>/film.txt: the frame, the sim tick, the sim time, the camera, and the sim events since the frame before (kills,
// building damage, hits on vehicles, fire missions, smoke; shots and hits counted). Frames are timed by the sim's tick, so
// a frame shows the sim at a known tick whatever the frame rate. When the match ends inside the film the sim stops
// stepping; frames go on at the same rate in game time for MatchTailSeconds (the shot that ended it plays out), their
// camera marked "after the match ended", and then the film ends.
//
// The camera: -ContentionFilmCamera=<file.json> plays a camera script (ParseCameraScript: timed keys, each a point or a
// squad to follow by force index, a height, a pitch, a cut or an ease); without one, the auto-director (FDirector) cuts to
// the most recent notable sim event and holds each for 4 s (before the first one it follows the squad nearest the enemy,
// NearestToEnemy). -ContentionFilmHud puts the HUD in the frames.
//
// The film reads the sim and never drives it (CLAUDE.md rule 3): it reads the subsystem's film copy of the events and moves
// the camera. A run with the film has the same "Battle end ... hash" line as the same run without it (run_film.ps1 -CheckHash).
namespace ContentionFilm
{
inline constexpr uint32 TicksPerSecond = simcore::kTicksPerSecond;
inline constexpr uint32 HoldTicks = 4 * TicksPerSecond;      // the auto-director holds each event this long
inline constexpr uint32 LeadTicks = TicksPerSecond;          // the camera starts this long before the first frame
inline constexpr float AutoHeightMetres = 45.f;              // the auto-director's camera height (the bands' pitch)
inline constexpr float CutMetres = 60.f;                     // a new shot further than this from the last is a cut, else an ease
inline constexpr float EaseSeconds = 1.f;                    // the auto-director's ease between near shots
inline constexpr float MinHeightMetres = 20.f, MaxHeightMetres = 150.f; // a camera script's heights (#1344: to the RTS view's 150)
inline constexpr int32 MaxDetails = 10;                      // event details on one film.txt line before "+N more"
inline constexpr double MatchTailSeconds = 3.0;              // frames go on this long (game time) after the match ends

// The switches. Dir empty = no film.
struct FSettings
{
	FString Dir;
	double FromSeconds = 0.0;
	double ToSeconds = 0.0;
	int32 Fps = 5;
	FString CameraFile; // empty = the auto-director
	bool bHud = false;
};
// Reads the switches from a command line. Returns false with Error set when -ContentionFilm is given with a bad value
// (an fps that does not divide 20, To not after From, a negative From); true otherwise (Out.Dir empty without -ContentionFilm).
CONTENTION_API bool ParseSettings(const TCHAR* CommandLine, FSettings& Out, FString& Error);
// Sim ticks between frames: 20 / fps.
CONTENTION_API uint32 TicksPerFrame(int32 Fps);
// The first tick at or after a sim time.
CONTENTION_API uint32 TickAt(double Seconds);

// What the film says about one sim event. Kinds the film does not name are not kept.
enum class EKind : uint8
{
	Shot,            // counted
	Hit,             // counted (on men; hits on vehicles are Bounce / Penetration)
	Kill,
	BuildingHit,     // counted
	BuildingDamaged, // a building's damage state rose
	SectionDamaged,  // counted
	FloorLost,
	BuildingFire,    // a building fire reached a stage
	Bounce,
	Penetration,
	VehicleDamaged,  // an outcome (shaken .. brewed up)
	CrewBailed,
	RoundLaunched,   // counted
	FireImpact,      // an indirect round landing (a fire mission)
	Blast,           // counted: a direct HE blast, a grenade, a charge
	Smoke,           // smoke launched (thrown, fired or a vehicle's)
	Breached,
	WoundedLost,     // a wounded man died of his wounds (crossing.md 5.5, 4.2)
	WoundedTreated,  // a listed wounded man reached the exit zone (crossing.md 4.2)
	Count
};
CONTENTION_API const TCHAR* KindName(EKind Kind);
// The kinds the auto-director cuts to: kills, building damage, fire missions landing, breaches, hits that hurt a vehicle,
// a building catching fire, a wounded man lost or brought out.
CONTENTION_API bool IsNotable(EKind Kind);
// Among events of one tick, the one the auto-director prefers (higher first).
CONTENTION_API int32 Priority(EKind Kind);
// The kinds film.txt counts rather than lists.
CONTENTION_API bool IsCounted(EKind Kind);

struct FFilmEvent
{
	EKind Kind = EKind::Shot;
	uint32 Tick = 0;
	uint32 Seq = 0;
	bool bHasAt = false;
	FVector2f At = FVector2f::ZeroVector; // sim metres: where the camera looks for it
	FString Text;                         // the detail film.txt lists ("sq 7 edp_rifle_squad by sq 2 ...")
};
// The events part of a film.txt line: the counted kinds as "shots 14, hits 2", then each listed event as
// "kill: <text>", at most MaxDetail of them, then "+N more"; "-" when there are none.
CONTENTION_API FString EventsLine(TConstArrayView<FFilmEvent> Events, int32 MaxDetail = MaxDetails);
// Sim time as m:ss.s (61.2 s is "1:01.2").
CONTENTION_API FString Clock(uint32 Tick);

// One key of a camera script: from sim time T, the camera goes to a point (sim metres) or follows a squad (by force
// index: scenario forces spawn in file order, force k = squad k) at an offset, at a height, a pitch (the bands' own, or a
// value), a yaw (unset: the current one), by a cut (EaseSeconds 0) or an ease.
struct FCameraKey
{
	double T = 0.0;
	bool bFollow = false;
	int32 Squad = INDEX_NONE;
	FVector2f At = FVector2f::ZeroVector; // the point, or the offset from the followed squad
	float Height = 40.f;
	bool bBandsPitch = true;
	float Pitch = -45.f;
	TOptional<float> Yaw;
	float EaseSeconds = 0.f;
};
// A camera script: {"keys": [{"t": s, "at": [x, y]} or {"t": s, "follow": k, "offset": [dx, dy]}, plus "height" (20..150,
// default 40), "pitch" (-89..-2 or "bands", default "bands"), "yaw" (degrees, -90 looks north; default: keep), "move"
// ("cut", default, or "ease") and "ease_s" (0.2..10, default 2)]}. Keys in rising t. False with Error naming the key.
CONTENTION_API bool ParseCameraScript(const FString& Json, TArray<FCameraKey>& Out, FString& Error);
CONTENTION_API FString DescribeKey(const FCameraKey& Key);

// The auto-director: offered the notable events as they are stepped, it holds each shot HoldTicks, then cuts to the most
// recent notable event (the later tick; in one tick, the higher Priority, then the first) if there is one newer than the shot.
class CONTENTION_API FDirector
{
public:
	void Offer(const FFilmEvent& E);
	// True when the camera should go to Current() now (the first event, or a newer one once the hold is over).
	bool Update(uint32 NowTick);
	bool HasShot() const { return bHasShot; }
	const FFilmEvent& Current() const { return Shot; }

private:
	bool bHasLatest = false;
	bool bHasShot = false;
	FFilmEvent Latest;
	FFilmEvent Shot;
	uint32 ShotSince = 0;
};
// Before the first notable event the auto-director follows the squad nearest the enemy (re-chosen every HoldTicks): of every
// squad with a living man, the one whose centroid is closest to a squad of another player; Current (the one followed now) is kept
// while it is alive and no more than KeepMetres further from an enemy than that one, so two squads side by side do not swap the camera
// every few seconds. INDEX_NONE with no two sides.
struct FSquadAt
{
	int32 Owner = 0;
	bool bAlive = false;
	FVector2f At = FVector2f::ZeroVector; // the centroid of its living men, sim metres
};
inline constexpr float KeepMetres = 25.f;
CONTENTION_API int32 NearestToEnemy(TConstArrayView<FSquadAt> Squads, int32 Current = INDEX_NONE);

// The auto-director's move from one shot to the next: a cut (0) when the new point is further than CutMetres, else an ease.
CONTENTION_API float MoveSeconds(FVector2f From, FVector2f To);

// The engine side: owned by the battle view, updated once a frame after the sim has stepped.
class CONTENTION_API FRecorder
{
public:
	// Null without -ContentionFilm. With a bad switch or camera script it logs an error and returns null (and the run goes on
	// without a film: the caller sees no frames and fails).
	static TUniquePtr<FRecorder> FromCommandLine(UContentionSimSubsystem& Subsystem);
	~FRecorder();
	void Update(UWorld& World, UContentionSimSubsystem& Subsystem, AContentionBattleView& View);
	// The film is over (past To, or MatchTailSeconds after the match ended): the run can end.
	bool IsDone() const { return bDone; }
	// Frames written so far (#1344: a frame's line in the log is matched to it by this count).
	int32 FramesWritten() const { return Frames; }
	// "Film: N frames ... in <dir>" for the run's summary.
	FString Summary() const;

private:
	FRecorder() = default;
	void Note(const simcore::World& Sim, const UContentionSimSubsystem& Subsystem, const simcore::CombatEvent& E);
	void ApplyKey(const FCameraKey& Key, AContentionCameraPawn& Cam, AContentionBattleView& View);
	void ApplyShot(const FFilmEvent& E, AContentionCameraPawn& Cam);
	void FollowNearest(const simcore::World& Sim, const UContentionSimSubsystem& Subsystem, AContentionCameraPawn& Cam, uint32 Now);
	void WriteLine(const FString& Line);
	void Finish(const simcore::World& Sim, const TCHAR* Why);
	FString CameraText(const AContentionCameraPawn* Cam) const;

	FSettings Settings;
	TArray<FCameraKey> Keys;
	int32 NextKey = 0;
	FDirector Director;
	int32 NearestSquad = INDEX_NONE; // the squad followed before the first event
	uint32 NearestSince = 0;
	FString Mode;      // what the camera is doing, for film.txt
	uint32 FromTick = 0, ToTick = 0, Step = 4;
	uint32 NextFrameTick = 0;
	int32 Frames = 0;
	int32 Cuts = 0;
	TArray<FFilmEvent> Pending; // events since the last frame
	TMap<uint8, int32> Totals; // by EKind, over the film
	TUniquePtr<FArchive> Text; // film.txt
	bool bDone = false;
	double TailStart = 0.0, TailEnd = -1.0, NextTailFrame = 0.0; // world seconds; TailEnd < 0 until the match ends
};
} // namespace ContentionFilm
