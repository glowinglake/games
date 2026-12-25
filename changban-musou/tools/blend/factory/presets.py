"""Slot defaults used when an appearance block leaves a slot out."""
PRESETS = {
    "bare": {"face": {"style": "default"}, "body": {"style": "default"}, "hair": {"style": "avatar"}},
    "zhao_yun": {"face": {"style": "default"}, "body": {"style": "default"}, "hair": {"style": "avatar"}, "legs": {"style": "greaves"}, "torso": {"style": "scale_cuirass"},
                 "skirt": {"style": "tassets"}, "shoulders": {"style": "lames"}, "arms": {"style": "bracers"}, "cloak": {"style": "cape"}, "headgear": {"style": "band_topknot"},
                 "extras": [{"style": "sash_tails"}]},
    "soldier": {"face": {"style": "default"}, "body": {"style": "default"}, "hair": None, "legs": {"style": "soldier_greaves"}, "torso": {"style": "lamellar_cuirass"},
                "skirt": {"style": "soldier_tassets"}, "shoulders": {"style": "soldier_lames"}, "arms": {"style": "leather_bracers"}, "cloak": {"style": "soldier_cloak"}, "headgear": {"style": "iron_helmet"}},
}
