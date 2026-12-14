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
	const FVector2D Sizes[] = {IconFramePixels, PipPixels, HpBarPixels, CoverPipPixels, BigCardPixels, SmallCardPixels};
	for (const FVector2D& S : Sizes)
	{
		if (S.X <= 0.0 || S.Y <= 0.0)
		{
			return TEXT("IconFramePixels, PipPixels, HpBarPixels, CoverPipPixels, BigCardPixels and SmallCardPixels must "
						"be positive");
		}
	}
	const float Positive[] = {StateGlyphPixels, CoverDotPixels, TextPixels, NamePixels, CardTitlePixels, MarginPixels,
		SummaryLinePixels, SummaryMaxWidthPixels, ButtonHeightPixels, BrokenFlashHz, DoubleClickSeconds};
	for (float V : Positive)
	{
		if (!(V > 0.f))
		{
			return TEXT("StateGlyphPixels, CoverDotPixels, TextPixels, NamePixels, CardTitlePixels, MarginPixels, "
						"SummaryLinePixels, SummaryMaxWidthPixels, ButtonHeightPixels, BrokenFlashHz and DoubleClickSeconds must be positive");
		}
	}
	if (OrderDroppedFlashTicks <= 0)
	{
		return TEXT("OrderDroppedFlashTicks must be positive");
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

	// Strategic zoom (#330).
	if (!(StrategicHeightMetres > 0.f) || !(SymbolMergePixels > 0.f) || !(SymbolDashPixels > 0.f) || !(SymbolPixels.X > 0.0)
		|| !(SymbolPixels.Y > 0.0) || !(SymbolEnemyPixels.X > 0.0) || !(SymbolEnemyPixels.Y > 0.0))
	{
		return TEXT("StrategicHeightMetres, SymbolPixels, SymbolEnemyPixels, SymbolMergePixels and SymbolDashPixels must be "
					"positive");
	}

	// Victory HUD (#129).
	if (NeutralPointColour.A == 0)
	{
		return TEXT("NeutralPointColour needs a non-zero alpha");
	}
	if (!(PointFillOpacity >= 0.f && PointFillOpacity <= 1.f) || !(MeterRingInset >= 0.f && MeterRingInset < 1.f))
	{
		return TEXT("PointFillOpacity must be in [0, 1] and MeterRingInset in [0, 1)");
	}
	if (TicketBarPixels.X <= 0.0 || TicketBarPixels.Y <= 0.0 || ToastPixels.X <= 0.0 || ToastPixels.Y <= 0.0)
	{
		return TEXT("TicketBarPixels and ToastPixels must be positive");
	}
	if (!(ContactShowSeconds > 0.f))
	{
		return TEXT("ContactShowSeconds must be positive");
	}
	const float VictoryPositive[] = {PointLinePixels, ContestedFlashHz, TopBarPixels, ChipRowPixels, ClockPixels,
		ChipPixels, BleedPulseSeconds, ToastSeconds, BannerTitlePixels, BannerReasonPixels};
	for (float V : VictoryPositive)
	{
		if (!(V > 0.f))
		{
			return TEXT("PointLinePixels, ContestedFlashHz, TopBarPixels, ChipRowPixels, ClockPixels, ChipPixels, "
						"BleedPulseSeconds, ToastSeconds, BannerTitlePixels and BannerReasonPixels must be positive");
		}
	}
	if (!(PointLabelUpMetres >= 0.f) || !(ChipGapPixels >= 0.f) || !(ToastTopPixels >= 0.f)
		|| !(ToastFadeSeconds >= 0.f && ToastFadeSeconds <= ToastSeconds))
	{
		return TEXT("PointLabelUpMetres, ChipGapPixels and ToastTopPixels must not be negative; ToastFadeSeconds must be "
					"in [0, ToastSeconds]");
	}
	if (ClockRedTicks < 0 || MaxToasts < 1)
	{
		return TEXT("ClockRedTicks must not be negative and MaxToasts must be at least 1");
	}
	if (!(ToastMergeSeconds >= 0.f) || UnderFireQuietTicks < 1 || EnemyVehicleUnspottedTicks < 1)
	{
		return TEXT("ToastMergeSeconds must not be negative; UnderFireQuietTicks and EnemyVehicleUnspottedTicks must be "
					"at least 1");
	}

	// Fog of war (#139).
	if (!(GhostStartOpacity > 0.f && GhostStartOpacity <= 1.f) || !(GhostFadeOpacity >= 0.f)
		|| !(GhostFadeOpacity < GhostStartOpacity))
	{
		return TEXT("GhostStartOpacity must be in (0, 1] and GhostFadeOpacity in [0, GhostStartOpacity): a ghost must "
					"not fade to nothing before it is removed");
	}
	if (GhostFadeTicks < 1 || GhostLifeTicks < GhostFadeTicks)
	{
		return TEXT("GhostFadeTicks must be at least 1 and GhostLifeTicks at least GhostFadeTicks");
	}
	if (!(GhostPickPixels > 0.f) || !(TracerClipMetres > 0.f) || !(EnemyFramePixels.X > 0.0)
		|| !(EnemyFramePixels.Y > 0.0))
	{
		return TEXT("EnemyFramePixels, GhostPickPixels and TracerClipMetres must be positive");
	}
	if (EngageColour.A == 0 || !(EngageDimOpacity > 0.f && EngageDimOpacity <= 1.f))
	{
		return TEXT("EngageColour needs a non-zero alpha and EngageDimOpacity must be in (0, 1]");
	}
	if (!(AboardCardDim > 0.f && AboardCardDim < 1.f))
	{
		return TEXT("AboardCardDim must be in (0, 1): an aboard squad's card is greyed, not hidden");
	}

	// Soldier side tint (#380).
	if (!(SoldierTintNearMetres >= 0.f) || !(SoldierTintFarMetres > SoldierTintNearMetres)
		|| !(SoldierTintOpacity >= 0.f && SoldierTintOpacity <= 1.f)
		|| !(SoldierTintRimOpacity >= 0.f && SoldierTintRimOpacity <= 1.f)
		|| !(SoldierTintTopOpacity >= 0.f && SoldierTintTopOpacity <= 1.f) || !(SoldierTintGlow > 0.f))
	{
		return TEXT("SoldierTintNearMetres must not be negative, SoldierTintFarMetres must be beyond it, "
					"SoldierTintOpacity, SoldierTintRimOpacity and SoldierTintTopOpacity must be in [0, 1] and "
					"SoldierTintGlow positive");
	}
	return FString();
}
