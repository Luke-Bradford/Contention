"""The value of the run-13 wreck material (#633): no `unreal` import, so tests run anywhere.

The burnt-out wrecks of #634 read ash-white at 150 m (D:/Contention/work/634/fight/vd_06_burnt_out.png) where the Blender sheet
(D:/Contention/work/assets-r13-army/evidence/states) has them rust-brown and soot-black. tune_wreck_material.py and setup_vehicles_r13.py
multiply the wreck atlas material's base colour by WRECK_VALUE, through the scalar parameter PARAMETER.
"""
PARAMETER = "WreckValue"
WRECK_VALUE = 0.3
MIN_VALUE, MAX_VALUE = 0.05, 1.0


def parse_value(text):
    """The multiplier from an environment value (None or empty: WRECK_VALUE); a ValueError outside 0.05 to 1 or not a finite number."""
    if text is None or text.strip() == "":
        return WRECK_VALUE
    value = float(text)
    if not (MIN_VALUE <= value <= MAX_VALUE):  # also false for nan
        raise ValueError(f"wreck value {text!r}: expected {MIN_VALUE} to {MAX_VALUE}")
    return value
