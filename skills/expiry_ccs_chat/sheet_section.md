
## Journal in Google Sheets (Claude only)
The user's journal is the Google Sheet __SHEET_URL__ (spreadsheet id `__SHEET_ID__`), tab `Journal`: row 1 holds the journal columns in
the script's order (`__FIRST__ ... __LAST__`, __N__ columns, A to __LASTCOL__), one row per trade. Tabs `Summary` and `Guide` are formulas and help -
never write to them, never change row 1, never delete rows.
- **Write every journal line to the sheet** with the Google Sheets connector, without being asked: after `pick`, after the fills (`log` / `stop
  --fill`), after `close` and after `shadow`. Split the line on commas into __N__ values (pad with ""); numbers as numbers, empty fields as "".
- **Which row:** read `Journal!A:__LASTCOL__` first. A row with the same date and the same sold strike is this trade: overwrite it with
  `update_values` on `Journal!A<row>:__LASTCOL__<row>`. Otherwise `append_values` to `Journal!A1`. A second trade on the same day breaks the rule
  (one trade, no re-entry): ask, and log it as its own row with "DEVIATION: re-entry" in notes.
- **Check it:** read the row back and tell the user "sheet updated, row N" with date, strikes, fills and net_rs. Still show the journal line.
- **Screenshots** (Groww orders / positions / P&L): read the fills, exit prices and times, show what you read in one short list, and let
  the user correct it before running `log` / `close` / `shadow` and writing the row.
- **`account`:** read the closed rows (net_rs filled) from the sheet, write them as CSV lines with the header to a file, and run `account --rows <file>`.
- If the Google Sheets connector is not available in this chat, say so in one line ("turn on the Google Sheets connector for this chat")
  and give the journal line to paste (Data > Split text to columns, comma).
