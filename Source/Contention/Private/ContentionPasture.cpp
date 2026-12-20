#include "ContentionPasture.h"

#include "ContentionCoords.h"

// Field entrances and cut pasture (#1188). See ContentionPasture.h.

namespace ContentionPasture
{
namespace
{
uint8 ToByte(float V01) { return static_cast<uint8>(FMath::Clamp(FMath::RoundToInt32(V01 * 255.f), 0, 255)); }

// Positive when the ring runs anticlockwise (x east, y north): its inside is then to the left of every edge, concave or not.
float RingSignedArea(const TArray<FVector2f>& Ring)
{
	double Twice = 0.0;
	for (int32 I = 0; I < Ring.Num(); ++I)
	{
		const FVector2f& A = Ring[I];
		const FVector2f& B = Ring[(I + 1) % Ring.Num()];
		Twice += static_cast<double>(A.X) * B.Y - static_cast<double>(B.X) * A.Y;
	}
	return static_cast<float>(Twice * 0.5);
}

FVector2f Bezier(FVector2f P0, FVector2f P1, FVector2f P2, FVector2f P3, float T)
{
	const float U = 1.f - T;
	return P0 * (U * U * U) + P1 * (3.f * U * U * T) + P2 * (3.f * U * T * T) + P3 * (T * T * T);
}

FVector2f Left(FVector2f Dir) { return FVector2f(-Dir.Y, Dir.X); }
} // namespace

uint32 PlaceHash(FVector2f P, uint32 Salt)
{
	const uint32 X = static_cast<uint32>(FMath::RoundToInt32(P.X * 100.f));
	const uint32 Y = static_cast<uint32>(FMath::RoundToInt32(P.Y * 100.f));
	// Murmur3's finaliser over the combined words, so neighbouring centimetres give unrelated bits.
	uint32 H = HashCombineFast(HashCombineFast(::GetTypeHash(X), ::GetTypeHash(Y)), ::GetTypeHash(Salt));
	H ^= H >> 16;
	H *= 0x85ebca6bu;
	H ^= H >> 13;
	H *= 0xc2b2ae35u;
	H ^= H >> 16;
	return H;
}

float SegmentDistance(FVector2f P, FVector2f A, FVector2f B, float& OutT)
{
	const FVector2f AB = B - A;
	const float L2 = AB.SizeSquared();
	OutT = L2 > 1e-8f ? FMath::Clamp(FVector2f::DotProduct(P - A, AB) / L2, 0.f, 1.f) : 0.f;
	return FVector2f::Distance(P, A + AB * OutT);
}

// FSegmentIndex

FIntPoint FSegmentIndex::Bucket(FVector2f P) const
{
	return FIntPoint(FMath::FloorToInt32(P.X / BucketM), FMath::FloorToInt32(P.Y / BucketM));
}

void FSegmentIndex::Add(FVector2f A, FVector2f B, float HalfWidthM, float WearA, float WearB)
{
	const int32 Index = Segs.Add({A, B, HalfWidthM, WearA, WearB});
	const float Grow = FMath::Max(0.f, HalfWidthM) + ReachM;
	const FIntPoint Lo = Bucket(FVector2f(FMath::Min(A.X, B.X) - Grow, FMath::Min(A.Y, B.Y) - Grow));
	const FIntPoint Hi = Bucket(FVector2f(FMath::Max(A.X, B.X) + Grow, FMath::Max(A.Y, B.Y) + Grow));
	for (int32 Y = Lo.Y; Y <= Hi.Y; ++Y)
	{
		for (int32 X = Lo.X; X <= Hi.X; ++X)
		{
			Buckets.FindOrAdd(FIntPoint(X, Y)).Add(Index);
		}
	}
}

void FSegmentIndex::AddLine(const FPolyline& Line)
{
	for (int32 I = 0; I + 1 < Line.Pts.Num(); ++I)
	{
		Add(Line.Pts[I], Line.Pts[I + 1], Line.HalfWidthM);
	}
}

void FSegmentIndex::AddPath(const FPath& Path, float HalfWidthM)
{
	for (int32 I = 0; I + 1 < Path.Pts.Num(); ++I)
	{
		const float WA = Path.Wear.IsValidIndex(I) ? Path.Wear[I] : 1.f;
		const float WB = Path.Wear.IsValidIndex(I + 1) ? Path.Wear[I + 1] : 1.f;
		Add(Path.Pts[I], Path.Pts[I + 1], HalfWidthM, WA, WB);
	}
}

float FSegmentIndex::EdgeDistance(FVector2f P, float* OutWear) const
{
	float Best = ReachM;
	float Wear = 0.f;
	if (const TArray<int32>* In = Buckets.Find(Bucket(P)))
	{
		for (const int32 I : *In)
		{
			const FSeg& S = Segs[I];
			float T = 0.f;
			const float D = SegmentDistance(P, S.A, S.B, T) - S.Half;
			if (D < Best)
			{
				Best = D;
				Wear = FMath::Lerp(S.WearA, S.WearB, T);
			}
		}
	}
	if (OutWear)
	{
		*OutWear = Wear;
	}
	return Best;
}

// Turnouts

TArray<FTurnout> FindTurnouts(const TArray<TArray<FVector2f>>& Fields, const TArray<FPolyline>& Ways, const TArray<FPolyline>& Hedges)
{
	FSegmentIndex WayIndex(8.f, TrackReachM + 1.f);
	for (const FPolyline& W : Ways)
	{
		WayIndex.AddLine(W);
	}
	FSegmentIndex HedgeIndex(8.f, HedgeClearM + 1.f);
	for (const FPolyline& H : Hedges)
	{
		HedgeIndex.AddLine(H);
	}
	TArray<FTurnout> Out;
	for (int32 F = 0; F < Fields.Num(); ++F)
	{
		const TArray<FVector2f>& Ring = Fields[F];
		const float SignedArea = Ring.Num() < 3 ? 0.f : RingSignedArea(Ring);
		if (FMath::Abs(SignedArea) < MinFieldAreaM2)
		{
			continue;
		}
		const float InSide = SignedArea > 0.f ? 1.f : -1.f; // the edge's left (anticlockwise ring) or right is the inside
		// Samples at the middle of each EdgeStepM piece of every edge (so a corner is never sampled twice).
		struct FSample
		{
			FVector2f P;
			FVector2f EdgeDir;
			float LengthM;
			bool bOpen;
		};
		TArray<FSample> Samples;
		for (int32 I = 0; I < Ring.Num(); ++I)
		{
			const FVector2f A = Ring[I];
			const FVector2f B = Ring[(I + 1) % Ring.Num()];
			const float Len = FVector2f::Distance(A, B);
			if (Len < 1e-3f)
			{
				continue;
			}
			const int32 N = FMath::Max(1, FMath::CeilToInt32(Len / EdgeStepM));
			for (int32 K = 0; K < N; ++K)
			{
				const FVector2f P = A + (B - A) * ((K + 0.5f) / N);
				const bool bOpen = WayIndex.EdgeDistance(P) <= TrackReachM && HedgeIndex.EdgeDistance(P) > HedgeClearM;
				Samples.Add({P, (B - A) / Len, Len / N, bOpen});
			}
		}
		// Runs of open samples round the ring: start after a closed one, so a run that wraps past the first sample is one run.
		int32 Start = Samples.IndexOfByPredicate([](const FSample& S) { return !S.bOpen; });
		if (Start == INDEX_NONE)
		{
			Start = 0; // open all round: one run of the whole edge
		}
		const int32 N = Samples.Num();
		for (int32 K = 0; K < N;)
		{
			const int32 First = (Start + K) % N;
			if (!Samples[First].bOpen)
			{
				++K;
				continue;
			}
			TArray<int32> Run;
			float RunM = 0.f;
			while (K < N && Samples[(Start + K) % N].bOpen)
			{
				Run.Add((Start + K) % N);
				RunM += Samples[(Start + K) % N].LengthM;
				++K;
			}
			if (RunM < MinOpenM)
			{
				continue;
			}
			// The sample at half the run's length (Run holds at least First, which is open).
			int32 Mid = Run[0];
			for (float Walked = 0.f; const int32 S : Run)
			{
				Mid = S;
				Walked += Samples[S].LengthM;
				if (Walked >= RunM * 0.5f)
				{
					break;
				}
			}
			const FSample& M = Samples[Mid];
			FTurnout T;
			T.At = M.P;
			T.Field = F;
			T.WidthM = FMath::Min(RunM, MouthMaxM);
			// Into the field by the ring's winding, not by probing a point beside the edge: a probe can land outside a sliver.
			T.In = Left(M.EdgeDir) * InSide;
			// The way that reaches it: the nearest point of any way, and the way's direction there.
			float Best = MAX_flt;
			for (int32 W = 0; W < Ways.Num(); ++W)
			{
				const TArray<FVector2f>& Pts = Ways[W].Pts;
				for (int32 I = 0; I + 1 < Pts.Num(); ++I)
				{
					float Along = 0.f;
					const float D = SegmentDistance(M.P, Pts[I], Pts[I + 1], Along) - Ways[W].HalfWidthM;
					if (D < Best && (Pts[I + 1] - Pts[I]).SizeSquared() > 1e-6f)
					{
						Best = D;
						T.Way = W;
						T.LaneAt = Pts[I] + (Pts[I + 1] - Pts[I]) * Along;
						T.Along = (Pts[I + 1] - Pts[I]).GetSafeNormal();
					}
				}
			}
			if (T.Way >= 0)
			{
				Out.Add(T);
			}
		}
	}
	return Out;
}

TArray<FPath> CentrePaths(const FTurnout& T, uint32 Seed)
{
	const uint32 H = PlaceHash(T.At, Seed);
	const float MainSide = (H & 1u) ? 1.f : -1.f;
	const float D = FVector2f::Distance(T.At, T.LaneAt);
	TArray<FPath> Out;
	for (const float Side : {1.f, -1.f})
	{
		// Coming along the lane in direction Side * Along: leave it TurnLeadM before the gateway, tangent to it, and come into the
		// gateway square to the field's edge.
		const FVector2f P0 = T.LaneAt - T.Along * (Side * TurnLeadM);
		const FVector2f P1 = P0 + T.Along * (Side * TurnLeadM * 0.6f);
		const FVector2f P2 = T.At - T.In * FMath::Max(2.f, D * 0.7f);
		const FVector2f P3 = T.At;
		const float Approx = FVector2f::Distance(P0, P1) + FVector2f::Distance(P1, P2) + FVector2f::Distance(P2, P3);
		const int32 Steps = FMath::Max(4, FMath::CeilToInt32(Approx / StepM));
		FPath& Turn = Out.AddDefaulted_GetRef();
		Turn.bTurn = true;
		const float Wear = Side == MainSide ? 1.f : SideTurnWear;
		for (int32 I = 0; I <= Steps; ++I)
		{
			const float U = static_cast<float>(I) / Steps;
			Turn.Pts.Add(Bezier(P0, P1, P2, P3, U));
			Turn.Wear.Add(Wear * FMath::Lerp(0.5f, 1.f, FMath::SmoothStep(0.f, 0.35f, U))); // blends in from the lane's own marks
		}
	}
	// The run into the field: square to the edge, wandering a little, fading out.
	FPath& Run = Out.AddDefaulted_GetRef();
	const float Phase = static_cast<float>((H >> 8) & 1023u) / 1024.f * UE_TWO_PI;
	const int32 Steps = FMath::CeilToInt32(FieldRunM / StepM);
	for (int32 I = 0; I <= Steps; ++I)
	{
		const float S = I * StepM;
		const float Side = WanderM * FMath::Sin(UE_TWO_PI * S / WanderWaveM + Phase) * (S / FieldRunM);
		Run.Pts.Add(T.At + T.In * S + Left(T.In) * Side);
		Run.Wear.Add(1.f - FMath::SmoothStep(0.25f * FieldRunM, FieldRunM, S));
	}
	return Out;
}

TArray<FPath> WheelPaths(const FPath& Centre)
{
	TArray<FPath> Out;
	const int32 N = Centre.Pts.Num();
	if (N < 2)
	{
		return Out;
	}
	for (const float Side : {0.5f, -0.5f})
	{
		FPath& W = Out.AddDefaulted_GetRef();
		W.bTurn = Centre.bTurn;
		W.Wear = Centre.Wear;
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2f Dir = (Centre.Pts[FMath::Min(I + 1, N - 1)] - Centre.Pts[FMath::Max(I - 1, 0)]).GetSafeNormal();
			W.Pts.Add(Centre.Pts[I] + Left(Dir) * (Side * GaugeM));
		}
	}
	return Out;
}

float ApronFromCentre(float D, float W)
{
	const float Inner = GaugeM * 0.5f + RutHalfM; // the outer wheel path's outer edge
	if (D < GaugeM * 0.5f - RutHalfM)
	{
		return 0.3f * W; // the crown between the wheels: a trace
	}
	if (D <= Inner)
	{
		return W; // under the wheel path itself (the rut covers it)
	}
	return W * (1.f - FMath::SmoothStep(Inner, Inner + ApronM, D));
}

// FTraffic

void FTraffic::Build(const TArray<TArray<FVector2f>>& Fields, const TArray<FPolyline>& Ways, const TArray<FPolyline>& Hedges, uint32 Seed)
{
	Gates = FindTurnouts(Fields, Ways, Hedges);
	CentreLines.Reset();
	WheelLines.Reset();
	Clear = FSegmentIndex(4.f, 3.f);
	Aprons = FSegmentIndex(4.f, GaugeM * 0.5f + RutHalfM + ApronM + 0.5f);
	for (int32 G = 0; G < Gates.Num(); ++G)
	{
		for (const FPath& C : CentrePaths(Gates[G], Seed ^ static_cast<uint32>(G)))
		{
			CentreLines.Add(C);
			if (C.bTurn)
			{
				Aprons.AddPath(C, 0.f);
			}
			for (const FPath& W : WheelPaths(C))
			{
				Clear.AddPath(W, RutHalfM);
				WheelLines.Add(W);
			}
		}
	}
	for (const FPolyline& W : Ways)
	{
		Clear.AddLine(W);
	}
}

float FTraffic::ClearM(FVector2f P) const { return Clear.EdgeDistance(P); }

float FTraffic::ApronAt(FVector2f P) const
{
	float Wear = 0.f;
	const float D = Aprons.EdgeDistance(P, &Wear);
	return D >= Aprons.Reach() ? 0.f : ApronFromCentre(D, Wear);
}

TArray<FColor> FTraffic::Rasterise(float MapM, int32& OutSize) const
{
	const int32 N = FMath::Max(1, FMath::CeilToInt32(MapM / MaskTexelM));
	OutSize = N;
	TArray<float> Dist, Wear, Apron;
	Dist.Init(MaskReachM, N * N);
	Wear.Init(0.f, N * N);
	Apron.Init(0.f, N * N);
	// Every texel within Reach of a segment's box, its centre measured against the segment.
	const auto Visit = [N](FVector2f A, FVector2f B, float Reach, auto&& Fn) {
		const int32 X0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.X, B.X) - Reach) / MaskTexelM));
		const int32 X1 = FMath::Min(N - 1, FMath::FloorToInt32((FMath::Max(A.X, B.X) + Reach) / MaskTexelM));
		const int32 Y0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.Y, B.Y) - Reach) / MaskTexelM));
		const int32 Y1 = FMath::Min(N - 1, FMath::FloorToInt32((FMath::Max(A.Y, B.Y) + Reach) / MaskTexelM));
		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			for (int32 X = X0; X <= X1; ++X)
			{
				float T = 0.f;
				const float D = SegmentDistance(FVector2f((X + 0.5f) * MaskTexelM, (Y + 0.5f) * MaskTexelM), A, B, T);
				Fn(Y * N + X, D, T);
			}
		}
	};
	for (const FPath& W : WheelLines)
	{
		for (int32 I = 0; I + 1 < W.Pts.Num(); ++I)
		{
			const float WA = W.Wear[I], WB = W.Wear[I + 1];
			Visit(W.Pts[I], W.Pts[I + 1], MaskReachM, [&](int32 K, float D, float T) {
				if (D < Dist[K])
				{
					Dist[K] = D;
					Wear[K] = FMath::Lerp(WA, WB, T);
				}
			});
		}
	}
	const float ApronReach = GaugeM * 0.5f + RutHalfM + ApronM;
	for (const FPath& C : CentreLines)
	{
		if (!C.bTurn)
		{
			continue;
		}
		for (int32 I = 0; I + 1 < C.Pts.Num(); ++I)
		{
			const float WA = C.Wear[I], WB = C.Wear[I + 1];
			Visit(C.Pts[I], C.Pts[I + 1], ApronReach, [&](int32 K, float D, float T) {
				Apron[K] = FMath::Max(Apron[K], ApronFromCentre(D, FMath::Lerp(WA, WB, T)));
			});
		}
	}
	TArray<FColor> Out;
	Out.SetNumUninitialized(N * N);
	for (int32 K = 0; K < N * N; ++K)
	{
		Out[K] = FColor(ToByte(Dist[K] / MaskReachM), ToByte(Dist[K] < MaskReachM ? Wear[K] : 0.f), ToByte(Apron[K]), 0);
	}
	return Out;
}

// The plant pass

ERole CoverRole(const FString& Asset)
{
	for (const TCHAR* Shaped : {TEXT("grass_rough"), TEXT("grass_verge"), TEXT("field_fallow"), TEXT("hedge_weeds")})
	{
		if (Asset == Shaped)
		{
			return ERole::Shape;
		}
	}
	for (const TCHAR* Kept : {TEXT("field_stubble"), TEXT("bracken_dead"), TEXT("reeds_low"), TEXT("sedge_tussock")})
	{
		if (Asset == Kept)
		{
			return ERole::ClearOnly;
		}
	}
	return ERole::Untouched;
}

float Longness(const FSite& S)
{
	const float Bank = FMath::SmoothStep(4.f, 14.f, S.SlopeDeg);
	const float HedgeFoot = 1.f - FMath::SmoothStep(0.5f, 3.f, S.HedgeM);
	const float Wet = FMath::SmoothStep(WetFrom, WetFull, S.Moisture);
	// Short beside the wheels and the lane, so a rut, and what lies in it, stays in view (PASTURE.md: thinner growth beside traffic).
	const float Beside = FMath::SmoothStep(RootClearM[0], 1.2f, S.ClearM);
	return FMath::Max3(Bank, HedgeFoot, Wet) * Beside;
}

FShape Shape(ELayer Layer, const FSite& S, uint32 Hash)
{
	FShape Out;
	const int32 L = static_cast<int32>(Layer);
	if (S.ClearM < RootClearM[L] || S.TreeM < TreeClearM[L])
	{
		Out.bKeep = false;
		Out.Drop = S.ClearM < RootClearM[L] ? EDrop::Traffic : EDrop::Tree;
		return Out;
	}
	const float H0 = static_cast<float>(Hash & 0xffffu) / 65535.f;
	const float H1 = static_cast<float>((Hash >> 16) & 0xffffu) / 65535.f;
	switch (Layer)
	{
	case ELayer::Grass:
	{
		if (H0 < S.Apron * 0.85f)
		{
			Out.bKeep = false; // broken turf beside the turns
			Out.Drop = EDrop::Turf;
			return Out;
		}
		const float Base = S.Land == ELand::Field ? GrassFieldHeight : S.Land == ELand::Open ? GrassOpenHeight : 1.f;
		Out.HeightScale = FMath::Min(1.f, FMath::Lerp(Base, 1.f, Longness(S)) * (0.92f + 0.08f * H1));
		if (S.SlopeDeg > 0.f && !S.Downhill.IsNearlyZero())
		{
			Out.LeanDeg = FMath::Min(MaxLeanDeg, S.SlopeDeg * 0.8f);
			Out.LeanTo = S.Downhill.GetSafeNormal();
		}
		if (Out.LeanDeg < 3.f)
		{
			// A little wobble anywhere, so the clumps are not all plumb.
			const float A = H1 * UE_TWO_PI;
			Out.LeanDeg = 3.f * H0;
			Out.LeanTo = FVector2f(FMath::Cos(A), FMath::Sin(A));
		}
		break;
	}
	case ELayer::Shrub:
	{
		const bool bRegrows = S.Land != ELand::Field || S.Moisture >= WetFrom || S.SlopeDeg >= 6.f || S.HedgeM <= 4.f;
		if (!bRegrows && H0 >= ShrubDryKeep)
		{
			Out.bKeep = false; // no woody regrowth on dry, flat, worked field ground
			Out.Drop = EDrop::Dry;
			return Out;
		}
		const float Grows = FMath::Max(FMath::SmoothStep(WetFrom, WetFull, S.Moisture), FMath::SmoothStep(4.f, 14.f, S.SlopeDeg));
		Out.HeightScale = FMath::Lerp(ShrubDryHeight, 1.f, Grows);
		break;
	}
	case ELayer::Tree:
		break;
	}
	return Out;
}

FQuat LeanQuat(FVector2f LeanTo, float LeanDeg)
{
	const FVector2f Dir = LeanTo.GetSafeNormal();
	if (Dir.IsNearlyZero() || LeanDeg <= 0.f)
	{
		return FQuat::Identity;
	}
	const FVector World = ContentionCoords::ToWorld(Dir, 0.f).GetSafeNormal(); // sim y north is world -Y
	const FVector Axis = FVector::CrossProduct(FVector::UpVector, World).GetSafeNormal();
	return FQuat(Axis, FMath::DegreesToRadians(LeanDeg));
}

// FSpacing

FIntPoint FSpacing::Bucket(FVector2f P) const
{
	return FIntPoint(FMath::FloorToInt32(P.X / SpacingM), FMath::FloorToInt32(P.Y / SpacingM));
}

bool FSpacing::IsFree(FVector2f P) const
{
	const FIntPoint B = Bucket(P);
	const float S2 = SpacingM * SpacingM;
	for (int32 DY = -1; DY <= 1; ++DY)
	{
		for (int32 DX = -1; DX <= 1; ++DX)
		{
			if (const TArray<FVector2f>* In = Buckets.Find(FIntPoint(B.X + DX, B.Y + DY)))
			{
				for (const FVector2f& Q : *In)
				{
					if (FVector2f::DistSquared(P, Q) < S2)
					{
						return false;
					}
				}
			}
		}
	}
	return true;
}

void FSpacing::Add(FVector2f P)
{
	Buckets.FindOrAdd(Bucket(P)).Add(P);
	++Count;
}

bool FSpacing::TryAdd(FVector2f P)
{
	if (!IsFree(P))
	{
		return false;
	}
	Add(P);
	return true;
}

// FMoisture

bool FMoisture::Set(TArray<uint8>&& Bytes, float MapM)
{
	const int32 N = FMath::RoundToInt32(FMath::Sqrt(static_cast<float>(Bytes.Num())));
	if (N <= 0 || N * N != Bytes.Num() || !(MapM > 0.f) || !FMath::IsFinite(MapM))
	{
		return false;
	}
	Size = N;
	CellM = MapM / N;
	Cells = MoveTemp(Bytes);
	return true;
}

float FMoisture::At(FVector2f P) const
{
	if (Size <= 0)
	{
		return 0.f;
	}
	const float U = FMath::Clamp(P.X / CellM - 0.5f, 0.f, Size - 1.f);
	const float V = FMath::Clamp(P.Y / CellM - 0.5f, 0.f, Size - 1.f);
	const int32 X0 = FMath::Min(FMath::FloorToInt32(U), Size - 1), Y0 = FMath::Min(FMath::FloorToInt32(V), Size - 1);
	const int32 X1 = FMath::Min(X0 + 1, Size - 1), Y1 = FMath::Min(Y0 + 1, Size - 1);
	const float FU = U - X0, FV = V - Y0;
	const auto C = [this](int32 X, int32 Y) { return Cells[Y * Size + X] / 255.f; };
	return FMath::Lerp(FMath::Lerp(C(X0, Y0), C(X1, Y0), FU), FMath::Lerp(C(X0, Y1), C(X1, Y1), FU), FV);
}

bool GroundVariantNames(const FString& Tag, FString& OutAlbedo, FString& OutSubstrate)
{
	if (Tag.Len() > GroundVariantMax)
	{
		return false;
	}
	for (const TCHAR Ch : Tag)
	{
		if (!((Ch >= TEXT('A') && Ch <= TEXT('Z')) || (Ch >= TEXT('a') && Ch <= TEXT('z')) || (Ch >= TEXT('0') && Ch <= TEXT('9'))))
		{
			return false;
		}
	}
	OutAlbedo = Tag.IsEmpty() ? FString(TEXT("T_ValeGround_Albedo")) : TEXT("T_ValeGround_Albedo_") + Tag;
	OutSubstrate = Tag.IsEmpty() ? FString(TEXT("T_ValeGround_Substrate")) : TEXT("T_ValeGround_Substrate_") + Tag;
	return true;
}
} // namespace ContentionPasture
