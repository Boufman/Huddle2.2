"""
Complico Standards Definitions
-------------------------------
Defines test schemas, pass/fail limits, and industry categories
for AS/NZS 3551 (biomedical), AS/NZS 3760 (test & tag),
and umbrella categories: HVAC, Plumbing, Electrical.
"""

# =============================================================================
# AS/NZS 3760 TEST & TAG - Device type schemas
# =============================================================================

ASNZS3760_DEVICE_TYPES = {
    "class1": {
        "label": "Class 1 Appliance",
        "description": "Earthed appliances — toasters, kettles, heaters",
        "standard": "AS/NZS 3760",
        "tests": [
            {"key": "visual_inspection",   "label": "Visual Inspection",              "unit": "pass/fail", "required": True},
            {"key": "earth_continuity",     "label": "Earth Continuity (Ω)",           "unit": "Ω",         "required": True,  "limit": "<1Ω"},
            {"key": "insulation_500v",      "label": "Insulation Resistance 500V DC (MΩ)", "unit": "MΩ",    "required": True,  "limit": ">1MΩ"},
            {"key": "leakage_current",      "label": "Current Leakage 230V (mA)",      "unit": "mA",        "required": True,  "limit": "<5mA"},
            {"key": "polarity",             "label": "Polarity",                        "unit": "pass/fail", "required": False},
        ],
    },
    "class2": {
        "label": "Class 2 Appliance",
        "description": "Double-insulated — drills, hairdryers, IT equipment",
        "standard": "AS/NZS 3760",
        "tests": [
            {"key": "visual_inspection",   "label": "Visual Inspection",              "unit": "pass/fail", "required": True},
            {"key": "insulation_500v",      "label": "Insulation Resistance 500V DC (MΩ)", "unit": "MΩ",    "required": True,  "limit": ">1MΩ"},
            {"key": "leakage_current",      "label": "Current Leakage 230V (mA)",      "unit": "mA",        "required": True,  "limit": "<1mA"},
        ],
    },
    "extension_lead": {
        "label": "Extension Lead / IEC Lead",
        "description": "Extension leads, IEC clover leads, power boards",
        "standard": "AS/NZS 3760",
        "tests": [
            {"key": "visual_inspection",   "label": "Visual Inspection",              "unit": "pass/fail", "required": True},
            {"key": "earth_continuity",     "label": "Earth Continuity (Ω)",           "unit": "Ω",         "required": True,  "limit": "<1Ω"},
            {"key": "insulation_500v",      "label": "Insulation Resistance 500V DC (MΩ)", "unit": "MΩ",    "required": True,  "limit": ">1MΩ"},
            {"key": "polarity",             "label": "Polarity",                        "unit": "pass/fail", "required": True},
        ],
    },
    "epod": {
        "label": "EPOD / Power Board",
        "description": "Powerboards and EPODs",
        "standard": "AS/NZS 3760",
        "tests": [
            {"key": "visual_inspection",   "label": "Visual Inspection",              "unit": "pass/fail", "required": True},
            {"key": "earth_continuity",     "label": "Earth Continuity (Ω)",           "unit": "Ω",         "required": True,  "limit": "<1Ω"},
            {"key": "insulation_500v",      "label": "Insulation Resistance 500V DC (MΩ)", "unit": "MΩ",    "required": True,  "limit": ">1MΩ"},
            {"key": "polarity",             "label": "Polarity",                        "unit": "pass/fail", "required": True},
        ],
    },
    "lead_surge": {
        "label": "Lead Class - Surge (MOV)",
        "description": "Surge protected equipment with MOVs",
        "standard": "AS/NZS 3760",
        "tests": [
            {"key": "visual_inspection",   "label": "Visual Inspection",              "unit": "pass/fail", "required": True},
            {"key": "earth_continuity",     "label": "Earth Continuity (Ω)",           "unit": "Ω",         "required": True,  "limit": "<1Ω"},
            {"key": "insulation_250v",      "label": "Insulation Resistance 250V DC (MΩ)", "unit": "MΩ",   "required": True,  "limit": ">1MΩ"},
            {"key": "polarity",             "label": "Polarity",                        "unit": "pass/fail", "required": True},
        ],
    },
    "portable_rcd_switch": {
        "label": "Portable RCD (Switch Type)",
        "description": "Power latching switch type RCD",
        "standard": "AS/NZS 3760",
        "tests": [
            {"key": "visual_inspection",   "label": "Visual Inspection",              "unit": "pass/fail", "required": True},
            {"key": "earth_continuity",     "label": "Earth Continuity (Ω)",           "unit": "Ω",         "required": True,  "limit": "<1Ω"},
            {"key": "leakage_current",      "label": "Current Leakage 230V (mA)",      "unit": "mA",        "required": True,  "limit": "<1mA"},
            {"key": "trip_time_0deg",       "label": "Trip Time 0° (ms)",              "unit": "ms",        "required": True,  "limit": "Record highest"},
            {"key": "trip_time_180deg",     "label": "Trip Time 180° (ms)",            "unit": "ms",        "required": True,  "limit": "Record highest"},
            {"key": "push_button_test",     "label": "Push Button Test",               "unit": "pass/fail", "required": True},
        ],
    },
    "portable_rcd_epod": {
        "label": "Portable RCD (EPOD Type)",
        "description": "EPOD type RCD",
        "standard": "AS/NZS 3760",
        "tests": [
            {"key": "visual_inspection",   "label": "Visual Inspection",              "unit": "pass/fail", "required": True},
            {"key": "earth_continuity",     "label": "Earth Continuity (Ω)",           "unit": "Ω",         "required": True,  "limit": "<1Ω"},
            {"key": "insulation_500v",      "label": "Insulation Resistance 500V DC (MΩ)", "unit": "MΩ",    "required": True,  "limit": ">1MΩ"},
            {"key": "polarity",             "label": "Polarity",                        "unit": "pass/fail", "required": True},
            {"key": "trip_time_0deg",       "label": "Trip Time 0° (ms)",              "unit": "ms",        "required": True,  "limit": "Record highest"},
            {"key": "trip_time_180deg",     "label": "Trip Time 180° (ms)",            "unit": "ms",        "required": True,  "limit": "Record highest"},
            {"key": "push_button_test",     "label": "Push Button Test",               "unit": "pass/fail", "required": True},
        ],
    },
}

# =============================================================================
# AS/NZS 3551 - Biomedical (existing, now named)
# =============================================================================

ASNZS3551_TESTS = {
    "class1_biomedical": {
        "label": "Class 1 Biomedical",
        "description": "Earthed medical equipment",
        "standard": "AS/NZS 3551",
        "tests": [
            {"key": "zero_m",               "label": "Earth Continuity ZERO-M (Ω)",    "unit": "Ω",         "required": True,  "limit": "<0.1Ω"},
            {"key": "pere",                 "label": "Protective Earth Resistance (Ω)", "unit": "Ω",         "required": True,  "limit": "<0.2Ω"},
            {"key": "insm_pe",              "label": "Insulation Resistance (MΩ)",      "unit": "MΩ",        "required": True,  "limit": ">2MΩ"},
            {"key": "le_open_acdc_pnnc",    "label": "Leakage NC Normal (µA)",         "unit": "µA",        "required": True,  "limit": "<500µA"},
            {"key": "lenc_open_acdc_pnecnc","label": "Enclosure Leakage NC (µA)",      "unit": "µA",        "required": True,  "limit": "<100µA"},
            {"key": "lenc_open_acdc_pneonc","label": "Enclosure Leakage Open NC (µA)", "unit": "µA",        "required": True,  "limit": "<500µA"},
            {"key": "le_open_acdc_pnno",    "label": "Leakage NO Normal (µA)",         "unit": "µA",        "required": True,  "limit": "<1000µA"},
            {"key": "lenc_open_acdc_pnecno","label": "Enclosure Leakage NO (µA)",      "unit": "µA",        "required": True,  "limit": "<500µA"},
            {"key": "volts_ln",             "label": "Supply Voltage L-N (V)",          "unit": "V",         "required": False},
            {"key": "visual_inspection",    "label": "Visual Inspection",               "unit": "pass/fail", "required": True},
        ],
    },
}

# =============================================================================
# UMBRELLA INDUSTRY CATEGORIES
# =============================================================================

INDUSTRY_CATEGORIES = {
    "biomedical": {
        "label": "Biomedical / Healthcare",
        "icon": "🏥",
        "standards": ["AS/NZS 3551", "AS/NZS 3760"],
        "default_standard": "AS/NZS 3551",
        "device_types": list(ASNZS3551_TESTS.keys()),
        "demo_readings": {
            "zero_m": "0.000",
            "pere": "0.103",
            "insm_pe": "999",
            "le_open_acdc_pnnc": "161.3",
            "le_open_acdc_pnno": "296",
        },
    },
    "test_and_tag": {
        "label": "Test & Tag / Electrical Safety",
        "icon": "🔌",
        "standards": ["AS/NZS 3760"],
        "default_standard": "AS/NZS 3760",
        "device_types": list(ASNZS3760_DEVICE_TYPES.keys()),
        "demo_readings": {
            "earth_continuity": "0.05",
            "insulation_500v": "7200",
            "leakage_current": "0.02",
            "polarity": "pass",
        },
    },
    "hvac": {
        "label": "HVAC / Refrigeration",
        "icon": "❄️",
        "standards": ["AS/NZS 1677", "AS/NZS 3000"],
        "default_standard": "AS/NZS 3000",
        "device_types": ["split_system", "ducted", "chiller", "vrf"],
        "demo_readings": {
            "refrigerant_charge": "TBC",
            "supply_air_temp": "TBC",
            "return_air_temp": "TBC",
            "static_pressure": "TBC",
            "electrical_check": "pass",
        },
        "demo_note": "Specific measurements depend on equipment type and refrigerant. Demo shows field structure only.",
    },
    "plumbing": {
        "label": "Plumbing / Gas",
        "icon": "🔧",
        "standards": ["AS/NZS 3500", "AS 5601"],
        "default_standard": "AS/NZS 3500",
        "device_types": ["hot_water", "gas_appliance", "backflow", "drainage"],
        "demo_readings": {
            "pressure_test": "TBC",
            "flow_rate": "TBC",
            "temperature": "TBC",
            "visual_inspection": "pass",
        },
        "demo_note": "Specific measurements depend on appliance type and local authority requirements.",
    },
    "electrical": {
        "label": "Electrical / Switchboard",
        "icon": "⚡",
        "standards": ["AS/NZS 3000", "AS/NZS 3017"],
        "default_standard": "AS/NZS 3000",
        "device_types": ["switchboard", "circuit", "rcd", "powerpoint"],
        "demo_readings": {
            "insulation_resistance": "TBC",
            "earth_fault_loop": "TBC",
            "rcd_trip_time": "TBC",
            "visual_inspection": "pass",
        },
        "demo_note": "Specific measurements depend on circuit type and installation requirements.",
    },
}

# =============================================================================
# ESA615 field mapping (from raw tester output)
# =============================================================================

ESA615_FIELD_MAP = {
    "ZERO-M":                   "zero_m",
    "PERE":                     "pere",
    "INSM-PE":                  "insm_pe",
    "LE-OPEN-ACDC-PNNC":        "le_open_acdc_pnnc",
    "LENC-OPEN-ACDC-PNECNC":    "lenc_open_acdc_pnecnc",
    "LENC-OPEN-ACDC-PNEONC":    "lenc_open_acdc_pneonc",
    "LE-OPEN-ACDC-PNNO":        "le_open_acdc_pnno",
    "LENC-OPEN-ACDC-PNECNO":    "lenc_open_acdc_pnecno",
    "VOLTSLN":                  "volts_ln",
    "VOLTSNE":                  "volts_ne",
    "VOLTSLE":                  "volts_le",
}

