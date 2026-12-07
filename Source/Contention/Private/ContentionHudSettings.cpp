#include "ContentionHudSettings.h"

FString UContentionHudSettings::Validate() const
{
	if (ReferenceHeightPixels <= 0.f)
	{
		return TEXT("ReferenceHeightPixels must be positive");
	}
	const FColor Colours[] = {SuppressedColour, PinnedColour, BrokenColour, FastColour, CarefulColour, FallBackColour,
		ReturnFireColour, HoldFireColour, NoFactionColour, PanelColour, DisabledColour};
	for (const FColor& C : Colours)
	{
		if (C.A == 0)
		{
			return TEXT("every colour needs a non-zero alpha (a missing colour reads as transparent)");
		}
	}
	if (FrameOpacity <= 0.f || FrameOpacity > 1.f || AllLinesOpacity <= 0.f || AllLinesOpacity > 1.f)
	{
		return TEXT("FrameOpacity and AllLinesOpacity must be in (0, 1]");
	}
	const FVector2D Sizes[] = {IconFramePixels, PipPixels, HpBarPixels, BigCardPixels, SmallCardPixels};
	for (const FVector2D& S : Sizes)
	{
		if (S.X <= 0.0 || S.Y <= 0.0)
		{
			return TEXT("IconFramePixels, PipPixels, HpBarPixels, BigCardPixels and SmallCardPixels must be positive");
		}
	}
	const float Positive[] = {StateGlyphPixels, TextPixels, NamePixels, CardTitlePixels, MarginPixels,
		SummaryLinePixels, ButtonHeightPixels, BrokenFlashHz, DoubleClickSeconds};
	for (float V : Positive)
	{
		if (!(V > 0.f))
		{
			return TEXT("StateGlyphPixels, TextPixels, NamePixels, CardTitlePixels, MarginPixels, SummaryLinePixels, "
						"ButtonHeightPixels, BrokenFlashHz and DoubleClickSeconds must be positive");
		}
	}
	const float NotNegative[] = {PipGapPixels, AnchorUpMetres, VehicleAnchorUpMetres, DeclutterGapPixels,
		SmallCardGapPixels, ButtonPaddingPixels, ButtonGapPixels, CursorTextOffsetPixels};
	for (float V : NotNegative)
	{
		if (!(V >= 0.f))
		{
			return TEXT("gaps, paddings, offsets and anchor heights must not be negative");
		}
	}
	if (MaxPips < 1 || MaxSmallCards < 1 || SmallCardsPerRow < 1 || DeclutterMaxMoves < 0 || UnderFireTicks < 1
		|| ContactHaltTicks < 1)
	{
		return TEXT("MaxPips, MaxSmallCards, SmallCardsPerRow, UnderFireTicks and ContactHaltTicks must be at least 1; "
					"DeclutterMaxMoves must not be negative");
	}
	return FString();
}
