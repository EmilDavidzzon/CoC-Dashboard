"""Turn one Clash of Clans API player response into the dashboard's data files.

Usage: python3 scripts/build_coc.py raw.json data/
Reads data/history.json (if it exists), appends a snapshot, and rewrites
data/units.json, data/profile.json, data/achievements.json and data/history.json.
"""
import datetime
import json
import os
import sys

raw = json.load(open(sys.argv[1]))
out = sys.argv[2] if len(sys.argv) > 2 else "data"
hist_path = os.path.join(out, "history.json")
old = json.load(open(hist_path))["rows"] if os.path.exists(hist_path) else []
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# Category lists. Edit these if Supercell adds new siege machines, pets or super troops.
SIEGE = {"Wall Wrecker", "Battle Blimp", "Stone Slammer", "Siege Barracks", "Log Launcher",
         "Flame Flinger", "Battle Drill", "Troop Launcher"}
PETS = {"L.A.S.S.I", "Mighty Yak", "Electro Owl", "Unicorn", "Phoenix", "Poison Lizard", "Diggy",
        "Frosty", "Spirit Fox", "Angry Jelly", "Sneezy", "Greedy Raven"}
SUPER = {"Sneaky Goblin", "Rocket Balloon", "Inferno Dragon", "Ice Hound"}


def cat(u):
    n = u["name"]
    if u.get("village") == "builderBase":
        return "builder"
    if n in SIEGE:
        return "siege"
    if n in PETS:
        return "pet"
    if n in SUPER or n.startswith("Super "):
        return "super"
    return "troop"


def unit(x, category, equipped_on=""):
    return {"name": x["name"], "category": category, "village": x["village"], "level": x["level"],
            "maxLevel": x["maxLevel"], "equippedOn": equipped_on}


equipped = {e["name"]: h["name"] for h in raw.get("heroes", []) for e in h.get("equipment", [])}
units = [unit(t, cat(t)) for t in raw.get("troops", [])]
units += [unit(s, "spell") for s in raw.get("spells", [])]
units += [unit(h, "builder" if h["village"] == "builderBase" else "hero") for h in raw.get("heroes", [])]
units += [unit(e, "equipment", equipped.get(e["name"], "")) for e in raw.get("heroEquipment", [])]
for u in units:  # Builder Base has its own Baby Dragon, so keep the two apart
    u["key"] = u["name"] + (" (BB)" if u["village"] == "builderBase" else "")

ach = [{"name": a["name"], "info": a["info"], "village": a["village"], "stars": a["stars"],
        "value": a["value"], "target": a["target"]} for a in raw.get("achievements", [])]

p = {k: raw.get(k) for k in ["tag", "name", "townHallLevel", "expLevel", "trophies", "bestTrophies", "warStars",
                             "attackWins", "defenseWins", "builderHallLevel", "builderBaseTrophies",
                             "bestBuilderBaseTrophies", "role", "warPreference", "donations",
                             "donationsReceived", "clanCapitalContributions"]}
p["clanName"] = (raw.get("clan") or {}).get("name", "")
p["clanLevel"] = (raw.get("clan") or {}).get("clanLevel")
p["league"] = (raw.get("leagueTier") or {}).get("name", "")
p["builderLeague"] = (raw.get("builderBaseLeague") or {}).get("name", "")
p["fetchedAt"] = now

snap = {"at": now, "warStars": raw.get("warStars"), "trophies": raw.get("trophies"), "expLevel": raw.get("expLevel")}
for c in ["hero", "troop", "spell", "pet", "siege", "equipment"]:
    us = [u for u in units if u["category"] == c]
    snap[c + "Levels"] = sum(u["level"] for u in us)
    snap[c + "Max"] = sum(u["maxLevel"] for u in us)
history = (old + [snap])[-1000:]

os.makedirs(out, exist_ok=True)
for name, rows in [("units", units), ("profile", [p]), ("achievements", ach), ("history", history)]:
    with open(os.path.join(out, name + ".json"), "w") as f:
        json.dump({"rows": rows}, f, indent=1)
print(f"{len(units)} units, {len(history)} snapshots")
