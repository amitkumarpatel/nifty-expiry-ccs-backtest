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
    if v.get("max_width"):
        rule["max_width"] = int(v["max_width"])
    today = dt.date.today().isoformat()
    return dict(
        built=today, rule_name=c.SELECTED_VARIANT, rule=rule, entry_time=c.ENTRY_TIMES[0], strike_step=c.STRIKE_STEP,
        lot_sizes=[[a, q] for a, q in c.LOT_SIZES if a >= "2025-01-01"], lot_overrides={k: q for k, q in c.LOT_SIZE_OVERRIDES.items() if k >= "2025-01-01"},
        expiry_weekdays=[[a, w] for a, w in c.EXPIRY_WEEKDAYS], holidays=sorted(h for h in c.NSE_HOLIDAYS if h >= "2025-01-01"),
        muhurat_days=sorted(h for h in c.MUHURAT_DAYS if h >= "2025-01-01"), costs=c.COSTS,
        stt_sell_pct=next(p for last, p in c.STT_SELL_HISTORY if today <= last), capital_per_lot=int(c.CHAT_CAPITAL_PER_LOT),
        dd_review_rs=int(c.CHAT_DD_REVIEW_RS), stop_limit_buffer_pct=c.CHAT_STOP_LIMIT_BUFFER_PCT, wide_quote_pct=c.CHAT_WIDE_QUOTE_PCT,
        alert_time=c.CHAT_ALERT_TIME,
        backtest=("2022 - Nov 2026 (lot 65, 0.25 pt slippage, costs): 256 expiries, Rs 52,060 net, about Rs 880 a month = 1.04% of Rs 85k, "
                  "max drawdown -Rs 3,895, worst trade -Rs 1,094, 55% wins (142 expired worthless, 110 stops, most in the first hour); every year positive. "
                  "History, not a forecast."))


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
    (dist / "SKILL.md").write_text((HERE / "SKILL_header.md").read_text() + body.replace("__RUN__", RUN_CLAUDE))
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
