"""Build data/gamedata.json: upgrade costs, times and Town Hall requirements.

Usage: python3 scripts/build_gamedata.py <node_modules dir> data/gamedata.json

Sources (both open-source npm packages, installed fresh by the workflow):
  clashofclans.js     dist/util/units.json  troops, spells, heroes, pets, equipment (includes TH19)
  clash-of-clans-data data/home/**           defenses, traps, walls, guardians, other buildings
                                             (TH18 at the time of writing; TH19 levels appear
                                             automatically once the package adds them)
"""
import glob
import json
import os
import sys

nm = sys.argv[1]
out = sys.argv[2]


def secs(t):
    if isinstance(t, (int, float)):
        return int(t)
    if not t:
        return 0
    return int(t.get("days", 0)) * 86400 + int(t.get("hours", 0)) * 3600 + int(t.get("minutes", 0)) * 60 + int(t.get("seconds", 0))


units = {}
src = json.load(open(os.path.join(nm, "clashofclans.js/dist/util/units.json")))
for group, kind in [("troops", "troop"), ("spells", "spell"), ("heroes", "hero"), ("pets", "pet"), ("equipment", "equipment")]:
    for u in src.get(group, []):
        if u.get("village_type", "home") != "home":
            continue
        levels = []
        for lv in u.get("levels", []):
            cost = lv.get("upgrade_cost", 0)
            if isinstance(cost, dict):  # equipment ore
                cost = [cost.get("shiny_ore", 0), cost.get("glowy_ore", 0), cost.get("starry_ore", 0)]
            levels.append([lv["level"], cost, lv.get("upgrade_time", 0), lv.get("required_townhall") or 0])
        units.setdefault(u["name"], []).append({
            "id": u["id"], "kind": kind, "building": u.get("production_building", ""),
            "resource": "Ore" if kind == "equipment" else u.get("upgrade_resource", ""),
            "rarity": u.get("rarity", ""), "levels": levels})

buildings = {}
cocd = os.path.join(nm, "clash-of-clans-data/data/home")
for f in sorted(glob.glob(os.path.join(cocd, "*/*.json"))):
    j = json.load(open(f))
    if not isinstance(j, dict) or not j.get("dataId") or not j.get("levels"):
        continue
    if j.get("category") not in ("defense", "trap", "wall", "guardian", "army", "research", "resource", "other", "town-hall"):
        continue
    levels = []
    for lv in j["levels"]:
        if "buildCost" not in lv:
            continue
        if levels and lv["level"] <= levels[-1][0]:
            break  # later entries are supercharge levels, not regular upgrades
        levels.append([lv["level"], lv.get("buildCost", 0), lv.get("buildCostResource", ""),
                       secs(lv.get("buildTime")), lv.get("townHallRequired", lv["level"] - 1 if j["category"] == "town-hall" else 0)])
    counts = {str(c["townHallLevel"]): c.get("count", 0) for c in j.get("availablePerTownHall") or []}
    buildings[str(j["dataId"])] = {"name": j["name"], "category": j["category"], "levels": levels, "counts": counts}

ver = lambda p: json.load(open(os.path.join(nm, p, "package.json")))["version"]
data = {"sources": {"clashofclans.js": ver("clashofclans.js"), "clash-of-clans-data": ver("clash-of-clans-data")},
        "units": units, "buildings": buildings}
with open(out, "w") as fh:
    json.dump(data, fh, separators=(",", ":"), sort_keys=True)
print(f"{len(units)} units, {len(buildings)} buildings -> {out}")
