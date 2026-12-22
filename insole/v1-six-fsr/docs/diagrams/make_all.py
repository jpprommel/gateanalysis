"""Regenerate every figure used by the build manual.

Usage:  python3 make_all.py
"""

import gen_01_pinout_card
import gen_02_breadboard_one_sensor
import gen_03_breadboard_all_six
import gen_04_insole_placement
import gen_05_wearable_assembly
import gen_06_voltage_divider

for mod in (gen_01_pinout_card, gen_02_breadboard_one_sensor,
            gen_03_breadboard_all_six, gen_04_insole_placement,
            gen_05_wearable_assembly, gen_06_voltage_divider):
    mod.draw()
