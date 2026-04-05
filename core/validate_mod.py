import os
from pathlib import Path


def validate_mod(mod_data, mod_path):
    """
    Returns a list of problems found in the mod.
    """
    issues = []

    # Provinces in definition.csv without history file
    hist_dir = Path(mod_path) / 'history' / 'provinces'
    if not hist_dir.exists():
        issues.append("Directory history/provinces does not exist")
    else:
        for pid, prov in mod_data.provinces.items():
            matches = list(hist_dir.glob(f"{pid}*"))
            if not matches:
                issues.append(f"Province {pid} ({prov.name}): has no history file")

    # Duplicate IDs in definition.csv
    ids = [p.id for p in mod_data.provinces.values()]
    if len(ids) != len(set(ids)):
        duplicates = [x for x in ids if ids.count(x) > 1]
        issues.append(f"Duplicate IDs in definition.csv: {set(duplicates)}")

    # Countries referenced as owner that do not exist in common/countries
    for province in mod_data.provinces.values():
        if province.owner and province.owner not in mod_data.countries:
            issues.append(f"Province {province.id} has owner {province.owner} which does not exist in common/countries")

    # Duplicate colors in definition.csv
    colors = [prov.color for prov in mod_data.provinces.values()]
    if len(colors) != len(set(colors)):
        issues.append("Duplicate colors in definition.csv")

    # max_provinces is less than the highest ID
    if mod_data.provinces:
        max_id = max(mod_data.provinces.keys())
        if mod_data.max_provinces <= max_id:
            issues.append(f"max_provinces ({mod_data.max_provinces}) is less than or equal to the highest ID ({max_id})")

    # Verify that provinces.bmp exists and has a reasonable size
    bmp_path = os.path.join(mod_path, 'map', 'provinces.bmp')
    if not os.path.exists(bmp_path):
        issues.append("map/provinces.bmp does not exist")
    else:
        size = os.path.getsize(bmp_path)
        if size < 1000:  # too small
            issues.append("map/provinces.bmp seems corrupt (too small)")

    return issues
