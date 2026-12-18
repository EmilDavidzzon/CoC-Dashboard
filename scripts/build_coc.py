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

def load_rows(name):
    path = os.path.join(out, name + ".json")
    return json.load(open(path))["rows"] if os.path.exists(path) else None


# Skip writing when nothing changed, so a run every 30 minutes doesn't flood the repo with commits.
# A snapshot is still saved at least every 12 hours to keep the forecast's time base.
old_profile = load_rows("profile")
strip = lambda rows: [{k: v for k, v in r.items() if k != "fetchedAt"} for r in rows or []]
unchanged = (load_rows("units") == units and load_rows("achievements") == ach
             and strip(old_profile) == strip([p]))
if unchanged and old:
    last = datetime.datetime.fromisoformat(old[-1]["at"].replace("Z", "+00:00"))
    hours = (datetime.datetime.now(datetime.timezone.utc) - last).total_seconds() / 3600
    if hours < 12:
        print(f"No change since last snapshot ({hours:.1f} h ago); nothing written")
        sys.exit(0)

snap = {"at": now, "warStars": raw.get("warStars"), "trophies": raw.get("trophies"), "expLevel": raw.get("expLevel")}
for c in ["hero", "troop", "spell", "pet", "siege", "equipment"]:
    us = [u for u in units if u["category"] == c]
    snap[c + "Levels"] = sum(u["level"] for u in us)
    snap[c + "Max"] = sum(u["maxLevel"] for u in us)
history = (old + [snap])[-1000:]

# Level-up timeline: every level gained since the previous run becomes one event.
old_units = {u["key"]: u for u in (load_rows("units") or [])}
events = load_rows("events") or []
for u in units:
    before = old_units.get(u["key"])
    if before and u["level"] > before["level"]:
        for lvl in range(before["level"] + 1, u["level"] + 1):
            events.append({"at": now, "key": u["key"], "name": u["name"], "category": u["category"], "level": lvl,
                           "maxLevel": u["maxLevel"]})
    elif before is None and old_units:
        events.append({"at": now, "key": u["key"], "name": u["name"], "category": u["category"], "level": u["level"],
                       "maxLevel": u["maxLevel"], "unlocked": True})
events = events[-3000:]

os.makedirs(out, exist_ok=True)
for name, rows in [("units", units), ("profile", [p]), ("achievements", ach), ("history", history), ("events", events)]:
    with open(os.path.join(out, name + ".json"), "w") as f:
        json.dump({"rows": rows}, f, indent=1)
print(f"{len(units)} units, {len(history)} snapshots")
