#!/usr/bin/env python3
"""Build the chat helper for the selected rule from the repo config, in two packages:
  skills/expiry_ccs_chat/expiry-ccs-chat.zip      native Claude skill (SKILL.md + scripts/ccs_chat.py)
  skills/expiry_ccs_chat/expiry-ccs-portable.zip  any assistant with a Python tool - ChatGPT Custom GPT / Project, Gemini Gem ...
                                                  (INSTRUCTIONS.md + ccs_chat.py + SETUP.md)
Run from the repo root:  .venv/bin/python skills/expiry_ccs_chat/build_chat_skill.py
Rebuild and re-upload whenever the rule, lot size or the NSE holiday list changes (each December at the latest)."""
import datetime as dt
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from ccs import config as c  # noqa: E402

CHATGPT_LIMIT = 8000          # characters allowed in a ChatGPT Custom GPT's instructions
RUN_CLAUDE = ("Script: `scripts/ccs_chat.py` (Python standard library only); run `python3 scripts/ccs_chat.py <command>` from the skill "
              "folder (write pasted CSV / journal text to a file first).")
RUN_PORTABLE = ("Script: the uploaded file `ccs_chat.py` (Python standard library only, in ChatGPT usually `/mnt/data/ccs_chat.py`). Run it "
                "with your Python / code tool: `import runpy, sys; sys.argv = ['ccs_chat.py', '<command>', ...]; runpy.run_path('<path>/ccs_chat.py', "
                "run_name='__main__')` inside `try: ... except SystemExit as e: print(e)` - an error message from the script arrives as SystemExit (or `python3 ccs_chat.py <command>` where a shell exists). Write pasted CSV / journal text to a file first. "
                "Give the user any file it writes (the .ics) as a download.")


def values():
    v = dict(c.VARIANTS[c.SELECTED_VARIANT])
    rule = {k: v[k] for k in ("sell_premium", "buy_premium", "stop_mult") if k in v}
    rule["stop_mult"] = getattr(c, "CHAT_LIVE_STOP_MULT", rule["stop_mult"])  # live stop of the forward test (2x from 15-Dec-2026)
    if v.get("max_width"):
        rule["max_width"] = int(v["max_width"])
    today = dt.date.today().isoformat()
    assert c.CHAT_SHADOW_HEDGE_CAP in (None, 150), "the backtest line quotes the 150-pt shadow - update it for the new cap"
    return dict(
        built=today, rule_name=c.SELECTED_VARIANT, rule=rule, entry_time=c.ENTRY_TIMES[0], strike_step=c.STRIKE_STEP,
        lot_sizes=[[a, q] for a, q in c.LOT_SIZES if a >= "2025-01-01"], lot_overrides={k: q for k, q in c.LOT_SIZE_OVERRIDES.items() if k >= "2025-01-01"},
        expiry_weekdays=[[a, w] for a, w in c.EXPIRY_WEEKDAYS], holidays=sorted(h for h in c.NSE_HOLIDAYS if h >= "2025-01-01"),
        muhurat_days=sorted(h for h in c.MUHURAT_DAYS if h >= "2025-01-01"), costs=c.COSTS,
        stt_sell_pct=next(p for last, p in c.STT_SELL_HISTORY if today <= last), capital_per_lot=int(c.CHAT_CAPITAL_PER_LOT),
        dd_review_rs=int(c.CHAT_DD_REVIEW_RS), stop_limit_buffer_pct=c.CHAT_STOP_LIMIT_BUFFER_PCT, wide_quote_pct=c.CHAT_WIDE_QUOTE_PCT,
        alert_time=c.CHAT_ALERT_TIME, shadow_stop_mult=c.CHAT_SHADOW_STOP_MULT, shadow_hedge_cap=c.CHAT_SHADOW_HEDGE_CAP,
        forward_start=c.CHAT_FORWARD_START,
        backtest=("2022 - Nov 2026 (lot 65, 0.25 pt slippage, costs): 256 expiries, Rs 52,060 net, about Rs 880 a month = 1.04% of Rs 85k, "
                  "max drawdown -Rs 3,895, worst trade -Rs 1,094, 55% wins (142 expired worthless, 110 stops, most in the first hour); every year positive. "
                  "That is the 1.5x stop; with the 2x stop (live from 15-Dec-2026) 2022 - Nov 2026 about Rs 68,000 / drawdown -Rs 7,500 (R18 study). "
                  "Tuesday expiries Sep-2025 - Nov 2026 (65): 2x Rs 14,426 / drawdown -Rs 4,253; 1.5x Rs 10,892 / -Rs 3,730. "
                  f"Hedge <= {c.CHAT_SHADOW_HEDGE_CAP} pts: Rs 44,046 / -Rs 3,902 (0.88% a month), Tuesdays Rs 9,388 / -Rs 3,445; loss if a stop fails "
                  "up to Rs 9.4k instead of Rs 19k. History, not a forecast."))


def sheet_section(script):
    """Claude-only instructions for the Google Sheets journal (CHAT_JOURNAL_SHEET_URL); '' when no sheet is set."""
    url = getattr(c, "CHAT_JOURNAL_SHEET_URL", None)
    if not url:
        return ""
    import re
    cols = re.search(r"JOURNAL_COLS = (\[.*?\])\n\n", script, re.S).group(1)
    cols = eval(re.sub(r"#.*", "", cols))  # noqa: S307 - our own template
    n = len(cols)
    lastcol = ""
    k = n
    while k:
        k, r = divmod(k - 1, 26)
        lastcol = chr(65 + r) + lastcol
    sid = url.split("/d/")[1].split("/")[0]
    return ((HERE / "sheet_section.md").read_text().replace("__SHEET_URL__", url).replace("__SHEET_ID__", sid)
            .replace("__FIRST__", cols[0]).replace("__LAST__", cols[-1]).replace("__N__", str(n)).replace("__LASTCOL__", lastcol))


def zipdir(src, zp, top):
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file():
                z.write(f, Path(top) / f.relative_to(src))


def main():
    v = values()
    script = (HERE / "ccs_chat_template.py").read_text().replace("__CONFIG_JSON__", json.dumps(v, indent=1))
    tmp = HERE / "dist" / "_script.py"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(script)
    rules = subprocess.run([sys.executable, str(tmp), "rules"], capture_output=True, text=True, check=True).stdout.splitlines()[1:]
    tmp.unlink()
    body = (HERE / "instructions_body.md").read_text().replace("__BUILT__", v["built"])
    body = body.replace("__RULES__", "\n".join("- " + r.strip() for r in rules if r.strip()))
    # 1 native Claude skill
    dist = HERE / "dist" / "expiry-ccs-chat"
    if dist.exists():
        shutil.rmtree(dist)
    (dist / "scripts").mkdir(parents=True)
    (dist / "scripts" / "ccs_chat.py").write_text(script)
    (dist / "SKILL.md").write_text((HERE / "SKILL_header.md").read_text() + body.replace("__RUN__", RUN_CLAUDE) + sheet_section(script))
    zipdir(dist, HERE / "expiry-ccs-chat.zip", "expiry-ccs-chat")
    # 2 portable package for other assistants
    port = HERE / "dist" / "expiry-ccs-portable"
    if port.exists():
        shutil.rmtree(port)
    port.mkdir(parents=True)
    instr = f"# {v['rule_name']} expiry-day helper (NIFTY call credit spread)\n\n" + body.replace("__RUN__", RUN_PORTABLE)
    (port / "INSTRUCTIONS.md").write_text(instr)
    (port / "ccs_chat.py").write_text(script)
    setup = (HERE / "SETUP_template.md").read_text().replace("__BUILT__", v["built"]).replace("__RULE__", v["rule_name"]).replace("__CHARS__", f"{len(instr):,}")
    (port / "SETUP.md").write_text(setup)
    zipdir(port, HERE / "expiry-ccs-portable.zip", "expiry-ccs-portable")
    print(f"built {HERE / 'expiry-ccs-chat.zip'} (Claude skill) and {HERE / 'expiry-ccs-portable.zip'} (ChatGPT / Gemini / others) - "
          f"{c.SELECTED_VARIANT}, values from ccs/config.py, {v['built']}; INSTRUCTIONS.md {len(instr):,} characters")
    if len(instr) > CHATGPT_LIMIT:
        print(f"WARNING: INSTRUCTIONS.md is longer than ChatGPT's {CHATGPT_LIMIT:,}-character limit - shorten instructions_body.md")


if __name__ == "__main__":
    main()
