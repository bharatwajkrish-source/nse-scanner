"""Keep each finished trading day's option charts for the Report (SMP / SMPS / SMPS-KS for any past day).

Called by the Live charts job after it saves optlive.json. When a market's day is complete (NSE after 3:35 pm, MCX after
11:20 pm, or any earlier day kept on screen), its option candles (3- and 5-minute), levels and strike lists are merged into
optdays/<day>.json on the "history" branch. Prints nothing and exits 1 when there is nothing new to save.
Writes /tmp/optday.json, /tmp/optindex.json, /tmp/optday.date and /tmp/optday.prune for the job's git step.
"""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
CLOSE = {"NIFTY": "15:35", "SENSEX": "15:35", "GOLD": "23:20", "SILVER": "23:20"}
KEEP_DAYS = 35


def git_json(path):
    try:
        out = subprocess.run(["git", "show", "origin/history:" + path], capture_output=True, timeout=30)
        return json.loads(out.stdout) if out.returncode == 0 and out.stdout else None
    except Exception:
        return None


def main(opt_path):
    now = datetime.now(IST)
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    try:
        d = json.load(open(opt_path))
    except Exception:
        return 1
    meta = d.get("meta") or {}
    ready = {}
    for key, m in meta.items():
        day = m.get("day")
        if key not in CLOSE or not day:
            continue
        if day < today or (day == today and hm >= CLOSE[key]):
            ready.setdefault(day, []).append(key)
    if not ready:
        return 1
    subprocess.run(["git", "fetch", "-q", "origin", "history"], capture_output=True, timeout=60)
    index = git_json("optdays/index.json") or {"days": {}}
    for day in sorted(ready):
        have = set((index["days"].get(day) or {}).get("keys") or [])
        new = [k for k in ready[day] if k not in have]
        if not new:
            continue
        old = git_json("optdays/%s.json" % day) or {"day": day, "meta": {}, "c": {}, "c5": {}, "lv": {}, "sw": {}}
        for key in new:
            old["meta"][key] = meta[key]
            for part in ("c", "c5", "lv"):
                src = d.get(part) or {}
                for k0 in list(old[part].keys()):
                    if k0.startswith(key + "|"):
                        del old[part][k0]
                old[part].update({k0: v for k0, v in src.items() if k0.startswith(key + "|") and v})
            if (d.get("sw") or {}).get(key):
                old["sw"][key] = d["sw"][key]
        old["saved"] = now.isoformat(timespec="seconds")
        keys = sorted(set(have) | set(new))
        index["days"][day] = {"keys": keys, "expiry": {k: (old["meta"].get(k) or {}).get("expiry") for k in keys}}
        cut = (now - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
        prune = [x for x in index["days"] if x < cut]
        for x in prune:
            del index["days"][x]
        json.dump(old, open("/tmp/optday.json", "w"), separators=(",", ":"))
        json.dump(index, open("/tmp/optindex.json", "w"), separators=(",", ":"))
        open("/tmp/optday.date", "w").write(day)
        open("/tmp/optday.prune", "w").write("\n".join(prune))
        print("saving option day", day, "for", ", ".join(new))
        return 0          # one day per round; the next round saves the next one
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/optlive.json"))
