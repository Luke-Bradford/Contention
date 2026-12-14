#include "ContentionAppearance.h"

#include "Components/PrimitiveComponent.h"
#include "Contention.h"
#include "ContentionUnitArt.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Hash/CityHash.h"
#include "simcore/data.h"
#include "simcore/world.h"

#include <cmath>

namespace
{
// BLAKE2s (RFC 7693), unkeyed, with the digest length as a parameter: Python's hashlib.blake2s(digest_size=N).
constexpr uint32 Iv[8] = {0x6A09E667u, 0xBB67AE85u, 0x3C6EF372u, 0xA54FF53Au,
	0x510E527Fu, 0x9B05688Cu, 0x1F83D9ABu, 0x5BE0CD19u};
constexpr uint8 Sigma[10][16] = {
	{0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15},
	{14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3},
	{11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4},
	{7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8},
	{9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13},
	{2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9},
	{12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11},
	{13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10},
	{6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5},
	{10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0},
};

uint32 Rotr(uint32 X, int32 N)
{
	return (X >> N) | (X << (32 - N));
}

void Compress(uint32 (&H)[8], const uint8* Block, uint64 Counter, bool bLast)
{
	uint32 M[16];
	for (int32 I = 0; I < 16; ++I)
	{
		M[I] = static_cast<uint32>(Block[4 * I]) | (static_cast<uint32>(Block[4 * I + 1]) << 8)
			| (static_cast<uint32>(Block[4 * I + 2]) << 16) | (static_cast<uint32>(Block[4 * I + 3]) << 24);
	}
	uint32 V[16];
	for (int32 I = 0; I < 8; ++I)
	{
		V[I] = H[I];
		V[I + 8] = Iv[I];
	}
	V[12] ^= static_cast<uint32>(Counter);
	V[13] ^= static_cast<uint32>(Counter >> 32);
	if (bLast)
	{
		V[14] = ~V[14];
	}
	auto G = [&V](int32 A, int32 B, int32 C, int32 D, uint32 X, uint32 Y) {
		V[A] = V[A] + V[B] + X;
		V[D] = Rotr(V[D] ^ V[A], 16);
		V[C] = V[C] + V[D];
		V[B] = Rotr(V[B] ^ V[C], 12);
		V[A] = V[A] + V[B] + Y;
		V[D] = Rotr(V[D] ^ V[A], 8);
		V[C] = V[C] + V[D];
		V[B] = Rotr(V[B] ^ V[C], 7);
	};
	for (int32 R = 0; R < 10; ++R)
	{
		const uint8* S = Sigma[R];
		G(0, 4, 8, 12, M[S[0]], M[S[1]]);
		G(1, 5, 9, 13, M[S[2]], M[S[3]]);
		G(2, 6, 10, 14, M[S[4]], M[S[5]]);
		G(3, 7, 11, 15, M[S[6]], M[S[7]]);
		G(0, 5, 10, 15, M[S[8]], M[S[9]]);
		G(1, 6, 11, 12, M[S[10]], M[S[11]]);
		G(2, 7, 8, 13, M[S[12]], M[S[13]]);
		G(3, 4, 9, 14, M[S[14]], M[S[15]]);
	}
	for (int32 I = 0; I < 8; ++I)
	{
		H[I] ^= V[I] ^ V[I + 8];
	}
}

// The first four digest bytes, little-endian, of BLAKE2s-32 over Bytes.
uint32 Blake2s32(TConstArrayView<uint8> Bytes)
{
	constexpr uint32 DigestBytes = 4;
	uint32 H[8];
	for (int32 I = 0; I < 8; ++I)
	{
		H[I] = Iv[I];
	}
	H[0] ^= 0x01010000u ^ DigestBytes; // parameter block: depth 1, fanout 1, no key, digest length
	uint8 Block[64];
	int32 Done = 0;
	const int32 Total = Bytes.Num();
	// Every full block but the last is compressed as it is; the last (possibly empty, zero-padded) is flagged.
	while (Total - Done > 64)
	{
		FMemory::Memcpy(Block, Bytes.GetData() + Done, 64);
		Done += 64;
		Compress(H, Block, static_cast<uint64>(Done), false);
	}
	FMemory::Memzero(Block, sizeof(Block));
	if (Total > Done)
	{
		FMemory::Memcpy(Block, Bytes.GetData() + Done, Total - Done);
	}
	Compress(H, Block, static_cast<uint64>(Total), true);
	return H[0]; // the digest is H in little-endian byte order; its first four bytes read little-endian are H[0]
}

FString KitOf(const FString& Team, int32 Index)
{
	const TArray<FString> Kits = ContentionAppearance::KitsFor(Team);
	return Kits.IsValidIndex(Index) ? Kits[Index] : FString(TEXT("plain"));
}

bool KeyLess(const FString& A, const FString& B)
{
	// Python sorts str by code point; FString's operator< ignores case.
	return A.Compare(B, ESearchCase::CaseSensitive) < 0;
}
} // namespace

uint32 ContentionAppearance::Seed(const FString& Address, const FString& Channel)
{
	const FTCHARToUTF8 A(*Address);
	const FTCHARToUTF8 C(*Channel);
	TArray<uint8> Bytes;
	Bytes.Reserve(A.Length() + 1 + C.Length());
	Bytes.Append(reinterpret_cast<const uint8*>(A.Get()), A.Length());
	Bytes.Add(0);
	Bytes.Append(reinterpret_cast<const uint8*>(C.Get()), C.Length());
	return Blake2s32(Bytes);
}

double ContentionAppearance::Draw(const FString& Address, const FString& Channel)
{
	return static_cast<double>(Seed(Address, Channel)) / 4294967296.0;
}

namespace
{
// A [0, 1) double as a float still below 1: a plain cast rounds draws above 1 - 2^-25 up to 1.0f.
float BelowOne(double V)
{
	return FMath::Min(static_cast<float>(V), 0.99999994f); // the largest float below 1
}
} // namespace

double ContentionAppearance::Round4(double V)
{
	// std::nearbyint rounds half to even in the default rounding mode, as Python's round does.
	return std::nearbyint(V * 10000.0) / 10000.0;
}

TArray<FString> ContentionAppearance::KitsFor(const FString& Team)
{
	if (Team == TEXT("adc"))
	{
		return {TEXT("plain"), TEXT("bedroll"), TEXT("drybag")};
	}
	if (Team == TEXT("edp"))
	{
		return {TEXT("plain"), TEXT("wrap"), TEXT("pannier")};
	}
	return {TEXT("plain")};
}

bool ContentionAppearance::IsRosterKey(const FString& Key)
{
	if (Key.IsEmpty() || Key.TrimStartAndEnd() != Key)
	{
		return false;
	}
	for (const TCHAR C : Key)
	{
		if (C == TEXT('/') || C == 0)
		{
			return false;
		}
	}
	return true;
}

FString ContentionAppearance::FSoldierLook::Model() const
{
	return Kit.IsEmpty() || Kit == TEXT("plain") ? FString() : FString::Printf(TEXT("SM_%s_%s"), *Team, *Kit);
}

bool ContentionAppearance::FSoldierLook::Matches(const FSoldierLook& Other) const
{
	return Id == Other.Id && Team == Other.Team && Role == Other.Role && Key == Other.Key && Kit == Other.Kit
		&& LookVersion == Other.LookVersion && Cut.Equals(Other.Cut, 1e-6) && Weather.Equals(Other.Weather, 1e-6);
}

FString ContentionAppearance::SoldierAddress(const FString& Team, int32 Role, const FString& Key)
{
	return FString::Printf(TEXT("%s/%d/%s"), *Team, Role, *Key);
}

ContentionAppearance::FSoldierLook ContentionAppearance::SoldierLook(const FString& Team, int32 Role, const FString& Key,
	const FString& Kit)
{
	FSoldierLook L;
	L.Team = Team;
	L.Role = Role;
	L.Key = Key;
	L.Kit = Kit;
	L.Id = SoldierAddress(Team, Role, Key);
	// Finish (fabric_cut.py cut): print offset, canvas dye, fading, each its own channel.
	L.Cut = FVector3d(Round4(8.0 + 64.0 * Draw(L.Id, TEXT("bolt/offset"))), Round4(Draw(L.Id, TEXT("bolt/canvas"))),
		Round4(Draw(L.Id, TEXT("bolt/bleach"))));
	// Wear (march_cast.py appearance): damp, soil, tone.
	L.Weather = FVector3d(Round4(0.16 + 0.74 * Draw(L.Id, TEXT("march/rain"))), Round4(0.10 + 0.65 * Draw(L.Id, TEXT("march/soil"))),
		Round4(0.74 + 0.36 * Draw(L.Id, TEXT("march/dye"))));
	return L;
}

FString ContentionAppearance::SoldierRosterKey(uint32 SimSoldier)
{
	return FString::Printf(TEXT("%u"), SimSoldier);
}

int32 ContentionAppearance::FSoldierLookBook::Assign(const FString& Team, TConstArrayView<FPerson> People)
{
	TArray<FPerson> Sorted;
	Sorted.Reserve(People.Num());
	TSet<FString> Seen;
	for (const FPerson& P : People)
	{
		bool bDuplicate = false;
		Seen.Add(P.Key, &bDuplicate);
		if (!IsRosterKey(P.Key) || bDuplicate)
		{
			UE_LOG(LogContention, Warning, TEXT("Appearance: skipped roster key '%s' of %s (%s)"), *P.Key, *Team,
				bDuplicate ? TEXT("listed twice") : TEXT("not a roster key"));
			continue;
		}
		Sorted.Add(P);
	}
	Sorted.Sort([](const FPerson& A, const FPerson& B) { return KeyLess(A.Key, B.Key); });
	TMap<FString, FSoldierLook>& Book = Teams.FindOrAdd(Team);
	const TArray<FString> Kits = KitsFor(Team);
	// How often each kit is worn by the listed people who have a record (march_cast.py `used`).
	TArray<int32> Used;
	Used.Init(0, Kits.Num());
	for (const FPerson& P : Sorted)
	{
		if (const FSoldierLook* L = Book.Find(P.Key))
		{
			const int32 K = Kits.IndexOfByKey(L->Kit);
			if (K != INDEX_NONE)
			{
				++Used[K];
			}
		}
	}
	int32 Added = 0;
	for (int32 Index = 0; Index < Sorted.Num(); ++Index)
	{
		const FPerson& P = Sorted[Index];
		if (Book.Contains(P.Key))
		{
			continue;
		}
		TArray<FString, TInlineAllocator<2>> Near;
		for (const int32 J : {Index - 1, Index + 1})
		{
			if (const FSoldierLook* L = Sorted.IsValidIndex(J) ? Book.Find(Sorted[J].Key) : nullptr)
			{
				Near.Add(L->Kit);
			}
		}
		// Lowest (use + near, near, draw, name) wins, as march_cast.py rank().
		const FString CarryAddress = Team + TEXT("/") + P.Key;
		int32 Best = 0;
		struct FRank
		{
			int32 Load = 0; // use, plus one if a neighbour wears it
			int32 Near = 0;
			uint32 Draw = 0;
		};
		auto Rank = [&](int32 K) {
			const bool bNear = Near.Contains(Kits[K]);
			return FRank{Used[K] + (bNear ? 1 : 0), bNear ? 1 : 0, Seed(CarryAddress, TEXT("carry/") + Kits[K])};
		};
		auto Less = [&](int32 A, int32 B) {
			const FRank RA = Rank(A);
			const FRank RB = Rank(B);
			if (RA.Load != RB.Load)
			{
				return RA.Load < RB.Load;
			}
			if (RA.Near != RB.Near)
			{
				return RA.Near < RB.Near;
			}
			if (RA.Draw != RB.Draw)
			{
				return RA.Draw < RB.Draw;
			}
			return KeyLess(Kits[A], Kits[B]);
		};
		for (int32 K = 1; K < Kits.Num(); ++K)
		{
			Best = Less(K, Best) ? K : Best;
		}
		Book.Add(P.Key, SoldierLook(Team, P.Role, P.Key, Kits[Best]));
		++Used[Best];
		++Added;
	}
	return Added;
}

const ContentionAppearance::FSoldierLook* ContentionAppearance::FSoldierLookBook::Find(const FString& Team, const FString& Key) const
{
	const TMap<FString, FSoldierLook>* Book = Teams.Find(Team);
	return Book ? Book->Find(Key) : nullptr;
}

ContentionAppearance::FSoldierLook ContentionAppearance::FSoldierLookBook::Resolve(const FString& Team, const FString& Key,
	int32 Role)
{
	if (const FSoldierLook* L = Find(Team, Key))
	{
		return *L;
	}
	// Alone, he balances against nobody: march_cast.py assign with one person. A bad key still gets a look (not kept).
	const FPerson Me{Key, Role};
	Assign(Team, MakeArrayView(&Me, 1));
	const FSoldierLook* L = Find(Team, Key);
	return L ? *L : SoldierLook(Team, Role, Key, KitOf(Team, 0));
}

int32 ContentionAppearance::FSoldierLookBook::Num() const
{
	int32 N = 0;
	for (const TPair<FString, TMap<FString, FSoldierLook>>& T : Teams)
	{
		N += T.Value.Num();
	}
	return N;
}

TMap<FString, TMap<FString, int32>> ContentionAppearance::FSoldierLookBook::KitCounts() const
{
	TMap<FString, TMap<FString, int32>> Out;
	for (const TPair<FString, TMap<FString, FSoldierLook>>& T : Teams)
	{
		TMap<FString, int32>& Counts = Out.FindOrAdd(T.Key);
		for (const TPair<FString, FSoldierLook>& P : T.Value)
		{
			++Counts.FindOrAdd(P.Value.Kit);
		}
		Counts.KeySort([](const FString& A, const FString& B) { return KeyLess(A, B); });
	}
	Out.KeySort([](const FString& A, const FString& B) { return KeyLess(A, B); });
	return Out;
}

uint64 ContentionAppearance::FSoldierLookBook::Fingerprint() const
{
	TArray<FString> Lines;
	for (const TPair<FString, TMap<FString, FSoldierLook>>& T : Teams)
	{
		for (const TPair<FString, FSoldierLook>& P : T.Value)
		{
			const FSoldierLook& L = P.Value;
			Lines.Add(FString::Printf(TEXT("%s|%s|%s|%s|%.4f,%.4f,%.4f|%.4f,%.4f,%.4f|%d"), *L.Team, *L.Key, *L.Id, *L.Kit, L.Cut.X,
				L.Cut.Y, L.Cut.Z, L.Weather.X, L.Weather.Y, L.Weather.Z, L.LookVersion));
		}
	}
	Lines.Sort([](const FString& A, const FString& B) { return KeyLess(A, B); });
	const FTCHARToUTF8 Bytes(*FString::Join(Lines, TEXT("\n")));
	return CityHash64(Bytes.Get(), Bytes.Length());
}

TSharedRef<FJsonObject> ContentionAppearance::FSoldierLookBook::ToJson() const
{
	auto Vec = [](const FVector3d& V) {
		return TArray<TSharedPtr<FJsonValue>>{MakeShared<FJsonValueNumber>(V.X), MakeShared<FJsonValueNumber>(V.Y),
			MakeShared<FJsonValueNumber>(V.Z)};
	};
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	for (const TPair<FString, TMap<FString, FSoldierLook>>& T : Teams)
	{
		TSharedRef<FJsonObject> Team = MakeShared<FJsonObject>();
		for (const TPair<FString, FSoldierLook>& P : T.Value)
		{
			const FSoldierLook& L = P.Value;
			TSharedRef<FJsonObject> R = MakeShared<FJsonObject>();
			R->SetStringField(TEXT("id"), L.Id);
			R->SetStringField(TEXT("team"), L.Team);
			R->SetNumberField(TEXT("role"), L.Role);
			R->SetStringField(TEXT("kit"), L.Kit);
			R->SetArrayField(TEXT("cut"), Vec(L.Cut));
			R->SetArrayField(TEXT("weather"), Vec(L.Weather));
			const FString Model = L.Model();
			if (Model.IsEmpty())
			{
				R->SetField(TEXT("model"), MakeShared<FJsonValueNull>());
			}
			else
			{
				R->SetStringField(TEXT("model"), Model);
			}
			R->SetNumberField(TEXT("version"), L.LookVersion);
			Team->SetObjectField(P.Key, R);
		}
		Root->SetObjectField(T.Key, Team);
	}
	return Root;
}

int32 ContentionAppearance::FSoldierLookBook::FromJson(const FJsonObject& Json)
{
	auto ReadVec = [](const FJsonObject& R, const TCHAR* Field, FVector3d& Out) {
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (!R.TryGetArrayField(Field, A) || A->Num() != 3)
		{
			return false;
		}
		for (int32 I = 0; I < 3; ++I)
		{
			if (!(*A)[I].IsValid() || !(*A)[I]->TryGetNumber(Out[I]))
			{
				return false;
			}
		}
		return true;
	};
	Reset();
	int32 Kept = 0;
	int32 Dropped = 0;
	for (const TPair<FString, TSharedPtr<FJsonValue>>& T : Json.Values)
	{
		const TSharedPtr<FJsonObject>* Team = nullptr;
		if (!T.Value.IsValid() || !T.Value->TryGetObject(Team))
		{
			++Dropped;
			continue;
		}
		const TArray<FString> Kits = KitsFor(T.Key);
		for (const TPair<FString, TSharedPtr<FJsonValue>>& P : (*Team)->Values)
		{
			const TSharedPtr<FJsonObject>* R = nullptr;
			FSoldierLook L;
			int32 SavedVersion = 0;
			// A saved record is kept only if it is exactly what this build resolves for it (march_cast.py assign's check).
			const bool bRead = P.Value.IsValid() && P.Value->TryGetObject(R) && IsRosterKey(P.Key)
				&& (*R)->TryGetStringField(TEXT("id"), L.Id) && (*R)->TryGetStringField(TEXT("team"), L.Team)
				&& (*R)->TryGetNumberField(TEXT("role"), L.Role) && (*R)->TryGetStringField(TEXT("kit"), L.Kit)
				&& ReadVec(**R, TEXT("cut"), L.Cut) && ReadVec(**R, TEXT("weather"), L.Weather)
				&& (*R)->TryGetNumberField(TEXT("version"), SavedVersion);
			L.Key = P.Key;
			L.LookVersion = SavedVersion;
			if (!bRead || L.Team != T.Key || !Kits.Contains(L.Kit) || !L.Matches(SoldierLook(T.Key, L.Role, P.Key, L.Kit)))
			{
				++Dropped;
				continue;
			}
			Teams.FindOrAdd(T.Key).Add(P.Key, L);
			++Kept;
		}
	}
	if (Dropped > 0)
	{
		UE_LOG(LogContention, Warning, TEXT("Appearance: %d saved look(s) dropped (corrupt, or not version %d); kept %d"),
			Dropped, Version, Kept);
	}
	return Kept;
}

bool ContentionAppearance::SoldierOnFoot(const simcore::World& Sim, const simcore::DataTables& Data, uint32 Soldier,
	FString& OutFaction)
{
	if (Soldier >= Sim.soldierCount())
	{
		return false;
	}
	const uint32 Type = Sim.soldierUnitType(Soldier);
	const simcore::UnitDef* Unit = Type < Data.units.size() ? &Data.units[Type] : nullptr; // kNoUnitType fails
	if (!Unit || (Unit->unitClass != simcore::UnitClass::Infantry && Unit->unitClass != simcore::UnitClass::Engineer))
	{
		return false;
	}
	OutFaction = UTF8_TO_TCHAR(Unit->faction.c_str());
	return true;
}

int32 ContentionAppearance::SoldierRole(const simcore::World& Sim, const simcore::DataTables& Data, uint32 Soldier)
{
	const uint32 SquadIndex = Sim.soldierSquad(Soldier);
	const bool bLeader = SquadIndex < Sim.squads().size() && Sim.squads()[SquadIndex].leader == Soldier;
	const uint32 WeaponIndex = Sim.soldierWeapon(Soldier);
	const simcore::WeaponKind Kind =
		WeaponIndex < Data.weapons.size() ? Data.weapons[WeaponIndex].kind : simcore::WeaponKind::SmallArms;
	return static_cast<int32>(ContentionUnitArt::ChooseSoldierRole(
		bLeader, Kind == simcore::WeaponKind::MachineGun, Kind == simcore::WeaponKind::Atgm));
}

int32 ContentionAppearance::AssignBattle(FSoldierLookBook& Book, const simcore::World& Sim, const simcore::DataTables& Data)
{
	TMap<FString, TArray<FSoldierLookBook::FPerson>> ByFaction;
	const uint32 Count = static_cast<uint32>(Sim.soldierCount());
	for (uint32 S = 0; S < Count; ++S)
	{
		FString Faction;
		if (SoldierOnFoot(Sim, Data, S, Faction))
		{
			ByFaction.FindOrAdd(Faction).Add({SoldierRosterKey(S), SoldierRole(Sim, Data, S)});
		}
	}
	int32 Added = 0;
	for (const TPair<FString, TArray<FSoldierLookBook::FPerson>>& F : ByFaction)
	{
		Added += Book.Assign(F.Key, F.Value);
	}
	return Added;
}

FString ContentionAppearance::PlacementAddress(const FString& MapId, const FString& PlacementId)
{
	return MapId + TEXT("/") + PlacementId;
}

ContentionAppearance::FPlacementLook ContentionAppearance::PlacementLook(const FString& MapId, const FString& PlacementId)
{
	const FString A = PlacementAddress(MapId, PlacementId);
	FPlacementLook L;
	L.Finish = FVector3f(BelowOne(Draw(A, TEXT("finish/palette"))), BelowOne(Draw(A, TEXT("finish/tone"))),
		BelowOne(Draw(A, TEXT("finish/variant"))));
	L.Wear = FVector3f(BelowOne(Draw(A, TEXT("wear/grime"))), BelowOne(Draw(A, TEXT("wear/damp"))), BelowOne(Draw(A, TEXT("wear/fade"))));
	L.Fittings = Seed(A, TEXT("fittings"));
	return L;
}

void ContentionAppearance::PlacementData(const FPlacementLook& Look, float (&Out)[PlacementDataFloats])
{
	Out[0] = Look.Finish.X;
	Out[1] = Look.Finish.Y;
	Out[2] = Look.Finish.Z;
	Out[3] = Look.Wear.X;
	Out[4] = Look.Wear.Y;
	Out[5] = Look.Wear.Z;
	Out[6] = BelowOne(static_cast<double>(Look.Fittings) / 4294967296.0);
}

void ContentionAppearance::SoldierData(const FSoldierLook& Look, float (&Out)[SoldierDataFloats])
{
	Out[0] = static_cast<float>(Look.Cut.X / 72.0);
	Out[1] = static_cast<float>(Look.Cut.Y);
	Out[2] = static_cast<float>(Look.Cut.Z);
	Out[3] = static_cast<float>(Look.Weather.X);
	Out[4] = static_cast<float>(Look.Weather.Y);
	Out[5] = static_cast<float>(Look.Weather.Z);
}

void ContentionAppearance::SetPlacementData(UPrimitiveComponent& Component, const FString& MapId, const FString& PlacementId)
{
	float Data[PlacementDataFloats];
	PlacementData(PlacementLook(MapId, PlacementId), Data);
	for (int32 I = 0; I < PlacementDataFloats; ++I)
	{
		Component.SetCustomPrimitiveDataFloat(I, Data[I]);
	}
}

FString ContentionAppearance::KitModelPath(const FSoldierLook& Look)
{
	// Team and kit are data ids that end up in a package path: each made safe (AssetId) before the SM_ prefix.
	const FString Team = ContentionUnitArt::AssetId(Look.Team);
	const FString Kit = ContentionUnitArt::AssetId(Look.Kit);
	if (Team.IsEmpty() || Kit.IsEmpty() || Kit == TEXT("plain"))
	{
		return FString();
	}
	const FString Name = FString::Printf(TEXT("SM_%s_%s"), *Team, *Kit);
	return FString::Printf(TEXT("/Game/Units/Kits/%s.%s"), *Name, *Name);
}
