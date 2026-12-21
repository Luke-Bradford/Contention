// The right-drag order preview (#911, formations.md 11.7): see AContentionHUD::DrawOrderPreview. Every position is the
// sim's (World::planHalts through the controller's preview; the approach cue's route and verdicts, #1257, from
// World::previewRoute and knownEnemySees); only where on screen to draw is measured from the scene.

#include "ContentionApproachCue.h"
#include "ContentionBattleView.h"
#include "ContentionCoords.h"
#include "ContentionHUD.h"
#include "ContentionHudSettings.h"
#include "ContentionPlayerController.h"
#include "Engine/Canvas.h"

namespace
{
using ContentionSelection::ECoverGhost;

// Canvas lines ignore alpha, so these are opaque. Green heavy, yellow light, red none, blue hidden.
FLinearColor GhostColour(ECoverGhost Cover)
{
	switch (Cover)
	{
	case ECoverGhost::Heavy:
		return FLinearColor(0.3f, 0.9f, 0.4f, 1.f);
	case ECoverGhost::Light:
		return FLinearColor(0.95f, 0.85f, 0.3f, 1.f);
	case ECoverGhost::Hidden:
		return FLinearColor(0.4f, 0.6f, 1.f, 1.f);
	case ECoverGhost::None:
		break;
	}
	return FLinearColor(0.9f, 0.35f, 0.3f, 1.f);
}

const FLinearColor LineColour(0.95f, 0.86f, 0.35f, 1.f);
// The approach cue (#1257): the route pale where no known enemy would see the vehicle, red where one would.
const FLinearColor CueClearColour(0.82f, 0.84f, 0.86f, 1.f);
const FLinearColor CueSeenColour(1.f, 0.18f, 0.12f, 1.f);
constexpr float LiftCm = 20.f;
constexpr float GhostHeightCm = 150.f;
constexpr float ArrowMetres = 6.f;
} // namespace

void AContentionHUD::DrawOrderPreview(const AContentionPlayerController& PC, const AContentionBattleView& View)
{
	const AContentionPlayerController::FOrderPreview* P = PC.GetOrderPreview();
	if (!P || !Canvas || !LoadHudSettings())
	{
		return;
	}
	const float Scaled = Canvas->ClipY / HudSettings->ReferenceHeightPixels;
	const auto OnGround = [&View](FVector2f M, float UpCm) {
		return ContentionCoords::ToWorld(M.X, M.Y, View.GroundAt(M) + UpCm);
	};
	if (const TArray<AContentionPlayerController::FCueLine>* Cue = PC.GetApproachCue())
	{
		for (const AContentionPlayerController::FCueLine& L : *Cue)
		{
			for (const ContentionApproachCue::FCueRun& R : ContentionApproachCue::Runs(L.Seen))
			{
				// One line a cell so it follows the ground; seen stretches thicker. (A dash pattern would restart every cell.)
				const FLinearColor& Colour = R.bSeen ? CueSeenColour : CueClearColour;
				const float Thick = R.bSeen ? 3.f : 1.5f;
				for (int32 I = R.First; I < R.Last; ++I)
				{
					DrawWorldLine(OnGround(L.Samples[I], LiftCm), OnGround(L.Samples[I + 1], LiftCm), Colour, 0.f, 0.f, Thick);
				}
			}
		}
	}
	if (P->bLine)
	{
		DrawWorldLine(OnGround(P->A, LiftCm), OnGround(P->B, LiftCm), LineColour, 8.f * Scaled, 5.f * Scaled, 2.f);
	}
	for (const AContentionPlayerController::FGhostSquad& S : P->Squads)
	{
		for (const AContentionPlayerController::FGhostMan& M : S.Men)
		{
			// A ghost man: a ring where his feet will be and a line up to head height.
			const FLinearColor Colour = GhostColour(M.Cover);
			const FVector Feet = OnGround(M.Stand, LiftCm);
			DrawGroundRing(Feet, 4.f * Scaled, 30.f, Colour, 1.5f);
			DrawWorldLine(Feet, Feet + FVector(0.f, 0.f, GhostHeightCm), Colour, 0.f, 0.f, 2.f);
		}
		if (P->bDragging)
		{
			// The facing arrow from the squad's destination (the sim's heading is the arrow's direction).
			const FVector2f Tip = S.Destination + S.Facing * ArrowMetres;
			const FVector From = OnGround(S.Destination, LiftCm);
			const FVector To = OnGround(Tip, LiftCm);
			DrawWorldLine(From, To, LineColour, 0.f, 0.f, 2.f);
			const FVector2f Side(-S.Facing.Y, S.Facing.X);
			DrawWorldLine(To, OnGround(Tip - S.Facing * 1.2f + Side * 0.7f, LiftCm), LineColour, 0.f, 0.f, 2.f);
			DrawWorldLine(To, OnGround(Tip - S.Facing * 1.2f - Side * 0.7f, LiftCm), LineColour, 0.f, 0.f, 2.f);
		}
		// The shield (formations.md 11.7's cover pip, planned): filled when at least half the seekers would stand at rank 2,
		// outlined when at least half at rank 1 or better, nothing otherwise.
		const bool bFilled = S.Seekers > 0 && S.Heavy * 2 >= S.Seekers;
		const bool bOutline = S.Seekers > 0 && S.Covered * 2 >= S.Seekers;
		const FVector Head = Project(OnGround(S.Destination, 300.f), false);
		if (Head.Z > 0.f && (bFilled || bOutline))
		{
			const FLinearColor Colour = GhostColour(bFilled ? ECoverGhost::Heavy : ECoverGhost::Light);
			const float W = 5.f * Scaled; // half width
			const float H = 11.f * Scaled;
			const FVector2D TL(Head.X - W, Head.Y - H), TR(Head.X + W, Head.Y - H);
			const FVector2D ML(Head.X - W, Head.Y - H * 0.3f), MR(Head.X + W, Head.Y - H * 0.3f);
			const FVector2D Bottom(Head.X, Head.Y);
			DrawScreenLine(TL, TR, Colour, 1.5f);
			DrawScreenLine(TL, ML, Colour, 1.5f);
			DrawScreenLine(TR, MR, Colour, 1.5f);
			DrawScreenLine(ML, Bottom, Colour, 1.5f);
			DrawScreenLine(MR, Bottom, Colour, 1.5f);
			if (bFilled)
			{
				for (float Y = TL.Y + 1.f; Y < Bottom.Y; Y += 1.5f)
				{
					const float Half = Y < ML.Y ? W : W * (Bottom.Y - Y) / (Bottom.Y - ML.Y);
					DrawLine(Head.X - Half, Y, Head.X + Half, Y, Colour, 1.5f);
				}
			}
		}
	}
}
