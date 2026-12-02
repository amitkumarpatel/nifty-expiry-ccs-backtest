#!/usr/bin/env python3
"""StockMock result workbook -> data/reference/stockmock_trades.csv (one row per expiry day), plus checks:
lot size vs config.LOT_SIZES, stop-loss level as a multiple of the net credit, summary by year. Offline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import openpyxl  # noqa: E402
import pandas as pd  # noqa: E402

from ccs import config as C  # noqa: E402
from ccs.calendar import lot_size  # noqa: E402


def main():
    wb = openpyxl.load_workbook(C.REFERENCE_XLSX, read_only=True, data_only=True)
    rows = list(wb["Result (By Date)"].iter_rows(values_only=True))[2:]
    out = []
    for r in rows:
        if not r or not r[1]:
            continue
        out.append(dict(
            expiry=str(r[1])[:10], weekday=r[2], exit_time=r[11], pnl_rs=r[13], lot=r[14], max_profit_rs=r[16], max_loss_rs=r[17],
            exit_type="STOP" if str(r[18]).startswith("Stop") else ("TARGET" if "Target" in str(r[18]) else "TIME"),
            vix_entry=r[20], vix_exit=r[21], gap_pts=r[23], gap_pct=r[24], prev_day_hl=r[25],
            spot_entry=r[28], spot_exit=r[29], fut_entry=r[32], fut_exit=r[33],
            sell_strike=int(str(r[39]).replace("CE", "")), sell_entry=r[36], sell_exit=r[37], sell_pnl_rs=r[35],
            buy_strike=int(str(r[45]).replace("CE", "")), buy_entry=r[42], buy_exit=r[43], buy_pnl_rs=r[41]))
    df = pd.DataFrame(out)
    df["credit_pts"] = (df.sell_entry - df.buy_entry).round(2)
    df["width_pts"] = df.buy_strike - df.sell_strike
    df["sell_otm_pts"] = (df.sell_strike - df.spot_entry).round(1)
    df["pnl_pts"] = ((df.sell_entry - df.sell_exit) - (df.buy_entry - df.buy_exit)).round(2)
    df["loss_x_credit"] = (-df.pnl_pts / df.credit_pts).round(3)
    df["lot_config"] = [lot_size(pd.Timestamp(x).date()) for x in df.expiry]
    df.to_csv(C.REFERENCE_CSV, index=False)
    print(f"{len(df)} expiry days {df.expiry.min()} .. {df.expiry.max()} -> {C.REFERENCE_CSV}")
    print(f"net Rs {df.pnl_rs.sum():,.0f}; wins {(df.pnl_rs > 0).sum()} / losses {(df.pnl_rs <= 0).sum()}; exits {df.exit_type.value_counts().to_dict()}")
    st = df[df.exit_type == "STOP"]
    print(f"stop trades: loss as x net credit min {st.loss_x_credit.min():.2f} median {st.loss_x_credit.median():.2f} max {st.loss_x_credit.max():.2f}")
    print(f"credit pts median {df.credit_pts.median():.2f}; sold call {df.sell_otm_pts.median():.0f} pts OTM (median); width median {df.width_pts.median():.0f}")
    print("by year:", df.groupby(df.expiry.str[:4]).pnl_rs.agg(["count", "sum"]).to_dict("index"))
    bad = df[df.lot != df.lot_config]
    print(f"lot size differs from config.LOT_SIZES on {len(bad)} days" + (":\n" + bad[["expiry", "lot", "lot_config"]].to_string(index=False) if len(bad) else ""))


if __name__ == "__main__":
    main()
