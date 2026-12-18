"""Write data/coach.json: a short daily coaching note from Claude, based on the dashboard data.

Usage: python3 scripts/coach.py data [--force] [--dry-run]
Needs ANTHROPIC_API_KEY. Runs only when useful, so most 30-minute checks cost nothing:
  - no note yet, or
  - a level-up happened since the last note, or
  - the note is over 20 hours old and it's morning in Rome (07:00-11:00).
"""
import datetime
import json
import math
import os
import sys
import urllib.request
from zoneinfo import ZoneInfo

MODEL = os.environ.get("COACH_MODEL", "claude-sonnet-5-5")
out = sys.argv[1] if len(sys.argv) > 1 else "data"
force, dry = "--force" in sys.argv, "--dry-run" in sys.argv
now = datetime.datetime.now(datetime.timezone.utc)


def rows(name, default=None):
    p = os.path.join(out, name + ".json")
    if not os.path.exists(p):
        return default
    j = json.load(open(p))
    return j.get("rows", j) if isinstance(j, dict) else j


coach_path = os.path.join(out, "coach.json")
old = json.load(open(coach_path)) if os.path.exists(coach_path) else None
events = rows("events", []) or []
if not force and old:
    last = datetime.datetime.fromisoformat(old["at"].replace("Z", "+00:00"))
    new_levels = any(e["at"] > old["at"] for e in events)
    rome = now.astimezone(ZoneInfo("Europe/Rome"))
    morning = 7 <= rome.hour < 11 and (now - last).total_seconds() > 20 * 3600
    if not new_levels and not morning:
        print("Coach: nothing new, skipping")
        sys.exit(0)

if not os.environ.get("ANTHROPIC_API_KEY") and not dry:
    print("Coach: no ANTHROPIC_API_KEY, skipping")
    sys.exit(0)

units, profile, gd = rows("units", []), rows("profile", [{}])[0], rows("gamedata", {})
history = rows("history", []) or []
th = profile.get("townHallLevel", 0)


def match(u):
    lst = (gd.get("units") or {}).get(u["name"]) or []
    for e in lst:
        if e["levels"] and e["levels"][-1][0] == u["maxLevel"]:
            return e
    return lst[0] if lst else None


def cap_at(e, t, api_max):
    if not e:
        return api_max
    c = max([l[0] for l in e["levels"] if l[3] and l[3] <= t] or [0])
    return min(api_max, c or api_max)


WHERE = {"hero": "Hero Hall", "equipment": "Blacksmith", "pet": "Pet House", "troop": "Lab", "spell": "Lab", "siege": "Lab"}
lines = []
for u in units:
    if u["category"] not in WHERE:
        continue
    e = match(u)
    cap, prev = cap_at(e, th, u["maxLevel"]), cap_at(e, th - 1, u["maxLevel"]) if e else 0
    if u["level"] >= cap or (u["category"] == "equipment" and not u["equippedOn"]):
        continue
    nx = next((l for l in (e or {}).get("levels", []) if l[0] == u["level"] + 1), None)
    if nx and isinstance(nx[1], list):
        cost = f"{nx[1][0]} shiny/{nx[1][1]} glowy/{nx[1][2]} starry ore, instant"
    elif nx:
        cost = f"{nx[1]} {e['resource']}, {round(nx[2] / 86400, 1)} days"
    else:
        cost = "cost unknown"
    tags = []
    if prev and u["level"] < prev:
        tags.append("below TH18 max")
    if u["equippedOn"]:
        tags.append("worn by " + u["equippedOn"])
    lines.append(f"{WHERE[u['category']]} | {u['name']} | {u['level']}/{cap} | next: {cost}" + (" | " + ", ".join(tags) if tags else ""))

recent = [e for e in events if e["at"] >= (now - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")]
tracked_since = history[0]["at"][:10] if history else now.strftime("%Y-%m-%d")
tracked_days = (now - datetime.datetime.fromisoformat((history[0]["at"] if history else now.strftime("%Y-%m-%dT%H:%M:%SZ")).replace("Z", "+00:00"))).days
recent_txt = "\n".join(f"{e['at'][:16]} {e['name']} -> level {e['level']}" for e in recent[-25:]) or (
    "none yet" + (f" (tracking only started {tracked_since}, so this says nothing about earlier activity; don't comment on it)" if tracked_days < 7 else " in the last 7 days"))
pace = ""
if len(history) > 1:
    a, b = history[0], history[-1]
    days = (datetime.datetime.fromisoformat(b["at"].replace("Z", "+00:00")) - datetime.datetime.fromisoformat(a["at"].replace("Z", "+00:00"))).total_seconds() / 86400
    if days >= 0.5:
        pace = ", ".join(f"{c} +{b[c + 'Levels'] - a[c + 'Levels']} levels" for c in ["hero", "troop", "spell", "pet", "equipment"]) + f" over {days:.1f} days"

prompt = f"""You coach a Clash of Clans player. Account: {profile.get('name')}, Town Hall {th}, clan {profile.get('clanName')},
{profile.get('trophies')} trophies, {profile.get('warStars')} war stars. Today is {now.astimezone(ZoneInfo('Europe/Rome')).strftime('%A %d %B')}.

Unfinished upgrades (where | item | level/cap at this Town Hall | next level cost | notes):
{chr(10).join(lines)}

Level-ups in the last 7 days:
{recent_txt}

Pace since tracking started: {pace or 'not enough history yet'}

The player doesn't tell us what is upgrading right now, so suggest what to start next in each building rather than claiming what is idle.
Best practice at high Town Halls: keep every hero upgrading, prioritise anything below the previous Town Hall max (rushed), push the
equipment that is actually worn, then the main war army. Prefer upgrades that give a lot for little time.

Reply with JSON only, no code fences:
{{"headline": "<one sentence, max 20 words, the single most important thing today>",
  "note": "<2-3 short sentences of plain advice that react to recent progress if there is any>",
  "focus": [{{"where": "Hero Hall|Lab|Pet House|Blacksmith", "item": "<name and target level>", "why": "<max 12 words>"}}, ... 3 to 4 items]}}
Write like a friendly, direct clanmate. No hype, no exclamation marks, no emojis, no em dashes."""

if dry:
    print(prompt)
    sys.exit(0)

req = urllib.request.Request(
    "https://api.anthropic.com/v1/messages",
    data=json.dumps({"model": MODEL, "max_tokens": 4000, "messages": [{"role": "user", "content": prompt}]}).encode(),
    headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=90) as r:
        resp = json.load(r)
except urllib.error.HTTPError as e:
    print("Coach: API error", e.code, e.read().decode()[:500])
    sys.exit(0)
text = "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text").strip()
print("Coach: stop_reason", resp.get("stop_reason"), "blocks", [b.get("type") for b in resp.get("content", [])], "usage", resp.get("usage"))
if not text:
    print("Coach: empty reply, keeping the previous note")
    sys.exit(0)
if text.startswith("```"):
    text = text.strip("`").split("\n", 1)[-1].rsplit("```", 1)[0]
try:
    note = json.loads(text)
except json.JSONDecodeError:
    note = {"headline": "", "note": text[:600], "focus": []}
note.update({"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "model": resp.get("model", MODEL)})
with open(coach_path, "w") as f:
    json.dump(note, f, indent=1)
print("Coach: wrote", coach_path, "-", note.get("headline", "")[:80])
