// Include once on the private side of the presentation module. Generated
// geometry stays outside the public repository. See HIT_CONTINUITY.md.
#pragma once

#include "hit_continuity.h"
#include "door_surfaces.h"
#include "door_profiles.h"
#include "plate_sheets.h"

namespace CourtDoor::Damage
{
inline constexpr Model adc{
    Side::adc_ltv_intact, Side::adc_ltv_damaged,
    Paint::adc_ltv_driving, Paint::adc_ltv_burnt, Paint::adc_ltv_disabled, Paint::adc_ltv_turret_off,
    {&adc_ltv_neg_front,&adc_ltv_neg_rear,&adc_ltv_pos_front,&adc_ltv_pos_rear}};

inline constexpr Model edp{
    Side::edp_ltv_intact, Side::edp_ltv_damaged,
    Paint::edp_ltv_driving, Paint::edp_ltv_burnt, Paint::edp_ltv_disabled, Paint::edp_ltv_turret_off,
    {&edp_ltv_neg_front,&edp_ltv_neg_rear,&edp_ltv_pos_front,&edp_ltv_pos_rear}};
} // namespace CourtDoor::Damage
