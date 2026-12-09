#!/usr/bin/env python3
"""Read-only expiry-day alert for R18C. Scheduled by launchd every weekday at 10:00 (scripts/launchd/); does nothing unless today is a
NIFTY weekly expiry (the chat helper's calendar, so a holiday that moves the expiry to Monday is handled). On an expiry day it fetches NSE's
public call chain (scripts/nse_chain.py), runs the R18C pick and shows a macOS notification with the SELL / BUY legs and the stop.
Full output goes to logs/expiry_alert.log. Never places orders. NSE's chain lags a few minutes - confirm prices in the broker at 10:15.

  python scripts/expiry_alert.py [--force]     # --force: run even if today is not an expiry day (uses the next expiry)"""
import argparse
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHAT = ROOT / "skills/expiry_ccs_chat/dist/expiry-ccs-chat/scripts/ccs_chat.py"
LOG = ROOT / "logs/expiry_alert.log"


def log(msg):
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a") as f:
        f.write(msg.rstrip() + "\n")


def notify(title, text):
    esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
    subprocess.run(["osascript", "-e", f'display notification "{esc(text)}" with title "{esc(title)}" sound name "Glass"'], check=False)


def run(args):
    p = subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, capture_output=True, text=True, timeout=180)
    return p.returncode, p.stdout + p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now()
    if not CHAT.exists():
        notify("R18C alert", "Chat helper not built - run skills/expiry_ccs_chat/build_chat_skill.py")
        sys.exit("missing " + str(CHAT))
    _, out = run([CHAT, "expiries", "--n", "1"])
    m = re.search(r"\w{3} (\d{2}-\w{3}-\d{4})", out.split("\n", 1)[-1])
    nxt = dt.datetime.strptime(m.group(1), "%d-%b-%Y").date() if m else None
    if nxt != now.date() and not a.force:
        return  # not an expiry day - stay silent
    log(f"\n==== {now:%Y-%m-%d %H:%M:%S} expiry {nxt} ====")
    csv_path = ROOT / f"output/chain_{nxt}.csv"
    rc, out = 1, ""
    for _ in range(3):
        rc, out = run(["scripts/nse_chain.py", "--expiry", nxt.isoformat(), "--out", csv_path])
        if rc == 0:
            break
    log(out)
    spot = re.search(r"NIFTY ([\d.]+)", out)
    if rc or not spot:
        notify("R18C alert - NSE chain failed", "Could not read NSE's option chain - use the broker chain / chat skill.")
        return
    stale = "WARNING" in out
    rc, pick = run([CHAT, "pick", "--chain", csv_path, "--spot", spot.group(1), "--expiry", nxt.isoformat(), "--time", f"{now:%H:%M}"])
    log(pick)
    if rc:
        notify("R18C alert - pick failed", pick.strip().splitlines()[-1][:180] if pick.strip() else "see logs/expiry_alert.log")
        return
    grab = lambda pat: (re.search(pat, pick) or [None, "?"])[1]  # noqa: E731
    sell = grab(r"SELL (\d+ CE\s+~ Rs [\d.]+)")
    buy = grab(r"BUY  (\d+ CE\s+~ Rs [\d.]+)")
    stop = grab(r"trigger Rs ([\d.]+)")
    credit = grab(r"credit ~ ([\d.]+ pts = Rs [\d,]+)")
    text = f"SELL {sell} | BUY {buy} | credit {credit} | stop {stop} (1.5x - recompute with your fill)"
    text = re.sub(r"\s+", " ", text)
    notify(f"R18C {nxt:%d-%b} NIFTY {float(spot.group(1)):,.0f}" + (" - STALE prices" if stale else ""), text)
    log("ALERT: " + text)


if __name__ == "__main__":
    main()
