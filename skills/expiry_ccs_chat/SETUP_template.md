# R18C expiry-day helper - setup for any AI chat assistant

Built __BUILT__ from the backtest repo (rule __RULE__). Files in this package:
- `INSTRUCTIONS.md` - the assistant's instructions (__CHARS__ characters - fits ChatGPT's 8,000-character limit for Custom GPT instructions).
- `ccs_chat.py` - the helper script (Python standard library only, no internet, never places orders).

The assistant needs a **code / Python tool** to run `ccs_chat.py`. Without one it falls back to the plain-language rules in INSTRUCTIONS.md
(slower, check its working).

## ChatGPT (Custom GPT - best on mobile)
1. chatgpt.com -> Explore GPTs -> Create -> Configure.
2. Name: "R18C expiry helper". **Instructions:** paste the whole of `INSTRUCTIONS.md`.
3. **Knowledge:** upload `ccs_chat.py`.
4. **Capabilities:** turn on **Code Interpreter & Data Analysis** (needed to run the script; uploaded files are in `/mnt/data`).
5. Save as "Only me". Open it in the ChatGPT app on the phone.
(Alternative: a ChatGPT **Project** - paste INSTRUCTIONS.md into the project instructions and add `ccs_chat.py` as a project file.)

## Google Gemini (Gem)
1. gemini.google.com -> Gems -> New Gem. Paste `INSTRUCTIONS.md` into the instructions and add `ccs_chat.py` as a file.
2. Gemini runs Python in some modes only; if it cannot execute the file it will use the fallback rules - check its numbers.

## Claude (claude.ai)
Use `expiry-ccs-chat.zip` instead (a native Claude skill): Settings -> Capabilities -> turn on code execution -> Skills -> upload.

## First message to try
"Run rules." Then: "Make the expiry reminders for the next 26 weeks." On an expiry day: send a screenshot of the NIFTY call chain (about the
money to ~800 points above) with the NIFTY level and say "R18C pick".

Rebuild and re-upload whenever the rule, the lot size or the NSE holiday list changes (each December at the latest).
