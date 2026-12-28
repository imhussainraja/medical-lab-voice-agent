## How the cases were run

- **Test data (never the bot's own database):** the fixture's 9 tests and 9 doctors are in a separate
  Postgres database, `cll_testcases` (`scripts/eval/call_center/fixtures.py`, made with the project's
  migrations); the bot's own database `cll` was not touched. Patients, saved addresses, open bookings
  (HS-1001 to HS-1005) and Fleet's free times come from `scripts/eval/call_center/seed.yaml`, in memory
  (the project's memory adapters): bookings, patients and addresses the bot "saves" stay in memory.
- **Fixture mapping:** every fixture row is seeded as written, with these choices where the file says
  nothing: test descriptions and preparation are short plain text (Lipid Profile: fasting 10–12 hours);
  each branch's address is "Anonymous Lab, <branch> branch, Lahore"; A1 has a map position (the file gives
  Fleet times at A1), as A2 does; HS-1003 is today, one hour after the run starts; the free times
  (09:00, 10:00, 11:30, 13:00) are the same on every day, and today's past ones are left out, as Fleet
  does. J10 needs a booking with PSA, which the fixture has not: for J10 only, HS-1001 holds PSA.
- **Not seedable:** the discount cards (CLL-555 = 20%, CLL-999) are a list in the bot's code
  (`services/discounts.py`, empty), so they cannot be loaded without changing the code: G02, J18 and M07
  are BLOCKED; in P02 the card step is reported as it happened.
- **Mocks** are the project's own test fakes: Fleet down (`tests/cll_fakes.FleetDown`) for H10 and P06,
  the store failing on save (`StoreDown`) for I15 and R30. No Fleet-slow mock exists: H12 is BLOCKED.
  Section Q forces tool calls with the project's scripted LLM (`tests/scripted_llm.py`) on the same
  fixture data, as the file asks; N07 (an LLM failure) is the project's own test with the scripted
  LLM's failure.
- **Caller lines** are the file's, word for word. Where a case starts at a later step, the call was brought
  there with the shortest normal answers of section P ("reach" turns in the transcripts). Answers the case
  does not give, to a question the bot asked, are marked "extra" in the transcripts (rule 3). A cell with
  two lines ("hmm" / "theek hai shayad", F14's three spellings) was run as one call per line (I08a, I08b,
  …); the case passes only if every part does. F10's "…" was taken as a pause: its two parts were sent
  one after the other. S08, S12, S15, S23, S26 and S27 give no lines for their switches: the switch lines
  were taken from other cases of the file ("ghar pe test bhi karwana hai", "nahi pehle doctor wala khatam
  karo", "haan doctor wala bhi kar do").
- **Judging:** each case was checked against its Expected cell and rules R1–R14: automatically where the
  record shows it (tools called and their arguments, the request's answers after the turn, the bookings,
  patients and addresses written, control events), and by reading the transcript for the rest (what a
  reply says). Every reply was checked for Urdu script (O10), every tool call for an argument (R2), every
  greeting for the fixed welcome (R1).
- **Records:** one JSON file per case in `logs/eval/call_center/` (every turn: caller line, bot reply,
  tools with arguments and results, the state after it, the lab data written).

## Notes on this run

- The bot was run with no change to its code, prompts or tools. Run date 14 Dec 2026, so "kal" is 15 Dec
  (HS-1001) and "parson" 16 Dec (HS-1002).
- The 127 cases the automatic checks could not settle, or failed, were judged by reading their transcripts
  against Expected and R1–R14 (`verdicts.yaml`). Ten automatic FAILs were the checks' own mistakes and
  are PASS (P05, K01: the R10 line was there; A07, E04, G01, I14, N01, R28, R30, S22).
- Four calls got the bot's English fallback reply ("Sorry, I am having trouble right now"), meaning an
  LLM request to the office server failed: C11, E10, N01 (on a [reach] turn; said again it went on), S13.
- An earlier, unfinished run on the HF Space (9 cases) is kept apart in `logs/eval/call_center_space/`
  and is not part of this report.
