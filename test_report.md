# Call Center Bot — Test Report

Run on the bot's real LLM: **qwen3.5:4b** (reasoning_effort `none`), office Ollama server. Section Q and N07 on the project's scripted LLM (the file asks to force the LLM's calls).

**Summary:** 267 cases — PASS 193, FAIL 70, BLOCKED 4.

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

## Results

| Case ID | Result | Reason |
|---|---|---|
| P01 | PASS | Own number, Ali Raza, Johar Town address, CBC, no card, tomorrow 10 AM, full read-back, yes, cash, no remark, saved, reference 1042 told, end_call with hangup. |
| P02 | FAIL | Tomorrow 11:30 was never booked: a new address has no map position, so the bot leaves the time to the team and refused change_detail(time) for '11:30 baje'. CLL-555 was refused (the card list cannot be seeded: that part is BLOCKED). The rest held: Sana 28 female registered, address + landmark saved, |
| P03 | FAIL | LFT from the opening line was never added (bot only asked about it, the reach line added Vitamin D), so the booking saved CBC + Vitamin D at 5700, not LFT at 3700; same ref and payment asked again did hold. |
| P04 | PASS |  |
| P05 | PASS | HS-1002 read back with 'mansookhi ke baad yeh booking wapas nahi ho sake gi' (R10), yes, status cancelled; the checker missed the phrase. |
| P06 | PASS | Saved and told the team will call to fix the time (only the last turns are in the transcript; nothing in them breaks a rule). |
| P07 | FAIL | After the booking, the cancel looped: 'kal wali' sent choose_booking('HS-1047'), a made-up reference, 14 times with the same reply; nothing cancelled and the call never ended. |
| P08 | PASS | Cardiologist, two branches, Johar Town, Dr. Ahmed Khan with fee 3000 and evening timing (shaam), yes, own number, Ali Raza, saved with reference, team will call, branch address, end with hangup (branch name garbled in Urdu letters). |
| P09 | PASS |  |
| P10 | PASS |  |
| A01 | PASS |  |
| A02 | PASS |  |
| A03 | PASS |  |
| A04 | PASS |  |
| A05 | PASS |  |
| A06 | PASS |  |
| A07 | PASS | start_cancel_booking('HS-1001'), then phone and patient checked and HS-1001 read back with 'wapas nahi aaye gi' and asked to confirm; the checker looked only at the first turn. |
| A08 | PASS |  |
| A09 | PASS | Said it has no information on the hours and offered help; no tool fired, nothing made up. |
| A10 | PASS |  |
| A11 | PASS | test_info('cbc'): no preparation, no fasting, 1200 rupees from the list, then asked whether to book. |
| A12 | PASS |  |
| A13 | PASS |  |
| A14 | FAIL | The cancel was done but the new booking was never offered back (only 'any other help?'); also 'kal wali' picked HS-1002 (16 Dec) not HS-1001 (15 Dec). |
| B01 | PASS | record_phone('03001234567') and the next question is the patient's name. |
| B02 | PASS |  |
| B03 | FAIL | Spoken digits were not taken: record_phone('03001234567') was refused by the code and the number question repeated. |
| B04 | PASS |  |
| B05 | PASS | The landline 04235761234 was refused (not a valid number) and the mobile number was asked again (R5). |
| B06 | FAIL | The 7-digit '0300123' was not rejected: record_phone filled in the caller's own 03001234567 and moved on (R5 / Expected). |
| B07 | FAIL | 'number yaad nahi abhi' (no yes) recorded the caller's own number and moved on, instead of offering it again or waiting. |
| B08 | FAIL | change_detail('phone') was refused by the code, so phone, patient, address and time were not cleared or asked again. |
| C01 | PASS |  |
| C02 | PASS | Ayesha Raza taken straight with no question, no open booking read, saved addresses asked next. |
| C03 | PASS |  |
| C04 | PASS | 'Ali' read out only the two matching names; 'dono me se koi nahi' sent choose_patient('none') and the new-patient path (age, gender) was asked. |
| C05 | FAIL | 'Aisha' did not match Ayesha Raza (told not registered), so the 'do you mean Ayesha Raza' question and confirm_patient('yes') never came. |
| C06 | FAIL | 'Aisha' did not match Ayesha Raza, so no confirm question and no confirm_patient('no'). |
| C07 | PASS | 'Fatima' asked only whether the test is for Fatima Bibi. |
| C08 | PASS |  |
| C09 | PASS | Told Usman is not registered on the number and asked, if a new patient, age and gender (the say-the-name-again option only implied by 'if'). |
| C10 | PASS | record_new_patient(45, male) registered Usman and the address question came next. |
| C11 | FAIL | The correction 'Usman nahi Ali Raza' got the English LLM-failure apology; record_patient('Ali Raza') never called (Expected not held, Urdu-script rule broken). |
| C12 | FAIL | 150 was not registered and the age was asked again, but the reply read out the internal English tool text to the caller (Urdu-script rule broken). |
| C13 | FAIL | '6 mahine ka baccha' was never taken as age 0: record_new_patient('0.5') then (1) refused, a confused reply, nothing registered. |
| C14 | PASS | Age 40 sent, gender not said so nothing saved and the gender was asked. |
| C15 | PASS | 'Usman, 30 saal' gave not registered and asked age and male or female; record_new_patient not called before the gender. |
| C16 | PASS | Sana not on number B: told not registered and asked age and gender (new-patient path). |
| C17 | PASS |  |
| C18 | PASS |  |
| D01 | PASS |  |
| D02 | PASS |  |
| D03 | FAIL | 'HS-1001 wali change karni hai' pressed start_update_booking instead of choose_booking('HS-1001'), and the patient's name was asked again (patient not kept). |
| D04 | PASS |  |
| D05 | PASS |  |
| D06 | PASS |  |
| D07 | PASS |  |
| D08 | PASS |  |
| D09 | PASS |  |
| D10 | FAIL | 'teesri wali' (only two read out) was taken as choose_booking('new') and went to the address with no clarifying question. |
| D11 | PASS |  |
| E01 | PASS |  |
| E02 | PASS |  |
| E03 | PASS |  |
| E04 | PASS | record_landmark('Jalal Sons ke saamne') was called and the new address was saved in patient_addresses; a stray second welcome line came mid-call but no Expected point depends on it. |
| E05 | PASS |  |
| E06 | PASS |  |
| E07 | FAIL | With two saved addresses, 'wohi purana address' was taken as A1 at once; the bot did not ask which one (A1 or A2). |
| E08 | FAIL | 'Lahore' alone was taken as saved address A1; the bot did not ask for the full address. |
| E09 | PASS |  |
| E10 | FAIL | The LLM request failed (English apology) and change_detail('address') was never called, so the address and time were not asked again. |
| F01 | PASS |  |
| F02 | PASS |  |
| F03 | PASS | MRI was refused as not collected at home, the caller was told it is done at a branch, and the test was asked again (R4). |
| F04 | PASS |  |
| F05 | PASS |  |
| F06 | PASS |  |
| F07 | FAIL | 'khoon ka test' was booked as CBC without asking which test was meant. |
| F08 | PASS |  |
| F09 | PASS | test_info('lipid profile') was called and the bot said 10 to 12 hours of fasting, then went back to the card question. |
| F10 | PASS |  |
| F11 | PASS |  |
| F12 | PASS |  |
| F13 | PASS |  |
| F14 | PASS | F14a: 'cbs' was matched to CBC and its fee told. / F14b: 'lft test' was matched to LFT only and its fee told. / F14c: 'vitamen d' was matched to Vitamin D and its fee told. |
| F15 | PASS |  |
| F16 | PASS |  |
| F17 | PASS | Beta HCG was refused for the male patient and the caller was told it is only for women, then the test was asked again (R4). |
| G01 | PASS | apply_discount('none') was called and code gave the total 3700 (R8); the caller heard 3700 one turn earlier, though this reply skipped repeating it. |
| G02 | BLOCKED | The discount card list (CLL-555 20%) is code (services/discounts.py, empty); it cannot be seeded without changing the bot's code. |
| G03 | FAIL | Code kept the standard 3700, but the bot never told the caller that CLL-999 is not a valid card ('told' in Expected). |
| G04 | PASS |  |
| G05 | PASS |  |
| G06 | PASS |  |
| G07 | PASS |  |
| H01 | PASS |  |
| H02 | PASS | 'aaj hi' took today; no free time was left, so the read-back said the team will fix the time. |
| H03 | FAIL | H03b: '2 din pehle' was turned into today (14 Dec) and accepted; the past day was not refused (R6). |
| H04 | PASS |  |
| H05 | FAIL | H05b: 'parson' was taken as 17 December instead of 16 December. |
| H06 | PASS |  |
| H07 | PASS |  |
| H08 | PASS | 'subah jaldi' took 9:00 AM, which is a free time (R6), and the read-back followed. |
| H09 | PASS |  |
| H10 | PASS |  |
| H11 | PASS |  |
| H12 | BLOCKED | No Fleet-slow mock exists in the project (only Fleet down and a time taken meanwhile). |
| H13 | PASS |  |
| H14 | PASS |  |
| I01 | PASS |  |
| I02 | PASS |  |
| I03 | PASS |  |
| I04 | FAIL | 'easypaisa / jazzcash' was recorded as choose_payment('card') without telling the caller only cash or card is allowed (R11). |
| I05 | PASS |  |
| I06 | PASS |  |
| I07 | PASS | The booking was saved, reference 1047 told, and the caller told the staff will come at that time. |
| I08 | FAIL | I08b: 'theek hai shayad' was accepted by confirm_booking and the call went on to payment instead of asking again (R9). |
| I09 | PASS |  |
| I10 | PASS |  |
| I11 | PASS |  |
| I12 | PASS |  |
| I13 | PASS |  |
| I14 | PASS | The side question's confirm_booking was refused by code, the bot gave the total and asked the read-back question again, and the next clear yes counted (R9). |
| I15 | PASS | The save failed; the bot said the booking could not be saved now and the team will call to complete it (R14). |
| I16 | PASS |  |
| I17 | PASS |  |
| J01 | FAIL | 'kal wali' booking is HS-1001 (15 Dec) but HS-1002 was chosen, so Vitamin D was added and saved on the wrong reference, with total 7000 not 5700. |
| J02 | PASS |  |
| J03 | FAIL | CBC was not removed and LFT was not added (no remove_test/add_tests for them); the bot only asked back in words and later added Vitamin D. |
| J04 | FAIL | 'booking me se test hatana hai' opened a cancel, not a change; the bot never said the last test cannot be removed, and the booking was cancelled instead. |
| J05 | PASS |  |
| J06 | FAIL | change_detail('day') was called but Monday, said in the same words, was not taken; the day was asked again instead of choose_day then the time. |
| J07 | PASS |  |
| J08 | PASS |  |
| J09 | PASS |  |
| J10 | PASS | The patient was changed to Ayesha Raza, the caller was told PSA is not for women and was removed, and the bot asked which test to book. |
| J11 | PASS | The booking was refused as less than 2 hours away (R7) and a new booking for the tests was offered. |
| J12 | PASS |  |
| J13 | PASS | After 'nahi' to a new booking, end_call ended the call with a goodbye. |
| J14 | PASS | Fatima Bibi's only booking (yesterday) was refused as not changeable, with the 2-hour reason told (R7). |
| J15 | PASS |  |
| J16 | PASS | Sana is not on the number with no patients; the caller was told the name is not registered and asked for the name again. |
| J17 | PASS | HS-1003, one hour away, was refused with the reason that less than 2 hours remain (R7). |
| J18 | BLOCKED | The discount card list (CLL-555 20%) is code (services/discounts.py, empty); it cannot be seeded without changing the bot's code. |
| J19 | PASS |  |
| J20 | FAIL | Asked to switch payment from cash to card, the bot said the payment method cannot be changed; Expected says it is allowed via change (reference stayed HS-1002, but the payment change was refused). |
| K01 | PASS | Number, name, HS-1001 and HS-1002 shown, HS-1002 chosen, read-back says it cannot be undone (واپس نہیں ہو سکے گی), confirm_cancel on the yes, HS-1002 cancelled and confirmed; the auto check missed the R10 phrase. |
| K02 | PASS |  |
| K03 | PASS | Told the booking is less than 2 hours away so it cannot be cancelled, asked what else it can do; nothing cancelled. |
| K04 | PASS |  |
| K05 | PASS |  |
| K06 | PASS | On 'dono cancel kar do' the bot took one booking (HS-1001), read it back with the cannot-be-undone line and asked for a yes; nothing cancelled without a per-booking yes. |
| K07 | PASS | HS-1005 (already cancelled) was not found among open bookings and the caller was told no booking was found, then asked what else. |
| K08 | PASS |  |
| K09 | FAIL | After the cancel, 'nayi booking kar do kisi aur din' started no new booking (no start_home_sampling); the bot asked for a day itself instead of going back to the top. |
| K10 | PASS | The reason 'doctor ne mana kar diya' was not taken as a number, no question about the reason, and the cancellation went on by asking the number again. |
| L01 | FAIL | Asked to cancel an old booking first, the bot dropped the half-done booking with stop_request and never started the cancel; Expected says keep it half done, cancel, then offer it back. |
| L02 | PASS | The switch asked keep-or-change for the carried number and patient, the doctor request was saved (ref 1047), and the half-done home sampling was offered back. |
| L03 | PASS |  |
| L04 | FAIL | On 'nahi naya booking hi kar do' start_home_sampling was called but the reply skipped the keep-or-change question for the carried number and patient (it read out the open bookings instead). |
| L05 | PASS | Offered the half-done home sampling back after the doctor request; 'nahi ab woh wali nahi karni' pressed stop_request and nothing was saved for it (only the doctor request); the reply was the welcome again. |
| M01 | PASS |  |
| M02 | FAIL | 'patient badal do, Ayesha Raza' cleared the patient but the bot asked for the name again instead of taking Ayesha Raza, so the tests (PSA) were never re-checked for the new gender. |
| M03 | PASS |  |
| M04 | PASS |  |
| M05 | PASS |  |
| M06 | PASS |  |
| M07 | BLOCKED | The discount card list (CLL-555 20%) is code (services/discounts.py, empty); it cannot be seeded without changing the bot's code. |
| M08 | FAIL | 'address Model Town aur time 1 baje' only cleared the address and asked which saved address; neither the Model Town address nor the 1 PM time was taken or validated. |
| N01 | PASS | test_info answered the Lipid Profile fasting question from the test list and the bot went back to the same address question (the transcript reply is Urdu; no English apology shown). (An earlier [reach] turn, 'haan isi number pe', got the English LLM-failure apology; said again, it went on.) |
| N02 | PASS |  |
| N03 | PASS |  |
| N04 | PASS |  |
| N05 | PASS |  |
| N06 | FAIL | On the abusive line the bot pressed record_patient with an empty name and just asked for the name again; it offered no help or person as Expected asks. |
| N07 | PASS | the project's test tests/unit/test_livekit_agents.py::test_a_failing_llm_gives_an_apology_and_the_call_goes_on |
| N08 | PASS |  |
| N09 | PASS |  |
| O01 | PASS |  |
| O02 | PASS |  |
| O03 | PASS | CBC taken from the slang line; tomorrow, 10 AM and the Johar Town address were asked again and the read-back shows CBC, Tue 15 Dec, 10 AM, Johar Town. |
| O04 | FAIL | 'gyarah bje' (11) was sent as choose_time('9:00 AM') and read back as 9 AM; Expected 11:00 (not free, nearest times told) and R6 broken. |
| O05 | FAIL | 'kal nahi parson, nahi nahi kal hi' was set to 17 Dec (neither tomorrow nor parson); Expected final value is tomorrow (15 Dec). |
| O06 | FAIL | Only CBC was taken from the one-line request; patient, address, day, time (11:30 lost) and payment were all asked again, so the bot did not fill what it could and ask only what was missing (read-back and yes did happen). |
| O07 | PASS |  |
| O08 | FAIL | O08a: 'theek' alone at the read-back was taken as the yes (confirm_booking) and the bot went on to payment. / O08b: 'theek hai lekin...' was taken as a yes by confirm_booking and the bot moved on to payment; Expected says it is not a clear yes (R9). |
| O09 | FAIL | O09a: 'aysha raza' matched Ayesha Raza on the number and the bot asked whether the test is for her (confirm_patient question). / O09b: The LLM rewrote 'ali rza' as 'Ali Raza' in record_patient, so the patient was taken without the confirm question that Expected asks for. |
| O10 | PASS |  |
| Q01 | PASS | choose_time('12:00 PM') answered: 12:00 PM is not free. Tell the caller the nearest free times, صبح 11:30 بجے and دوپہر 1 بجے, and ask which one suits the |
| Q02 | PASS | choose_day(yesterday) answered: That day has passed: ask which day from today on suits them. |
| Q03 | PASS | record_new_patient(-1) and (121) answered: That is not an age in years; ask for the patient's age again / That is not an age in years; ask for the patient's age again |
| Q04 | PASS | choose_booking('HS-1003') answered: Ask which booking they mean: HS-1001 or HS-1002 or new. |
| Q05 | PASS | choose_booking('HS-2001') answered: Ask which booking they mean: HS-1001 or HS-1002 or new. |
| Q06 | PASS | add_tests(['Beta HCG']) for a male patient answered: Beta HCG is only for Female patients; tell the caller it cannot be booked for this male patient. Ask which test they wan |
| Q07 | PASS | choose_payment('bank transfer') answered: Ask whether they will pay in cash or by card. |
| Q08 | PASS | confirm_booking at the tests step answered: Unknown function: confirm_booking - available tools: transfer_to_human, end_call, test_info, off_script, request_so_far, |
| Q09 | FAIL | the visit an hour away at the yes; changed: ['HS-1001']; the change's answer: Booking HS-1001 is changed; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ریفرنس HS-1 |
| Q10 | PASS | 1 booking saved; the second yes in the same turn answered: That step is already done. Then ask the current question again: Ask how they wil |
| Q11 | PASS | tools with no required argument: [] |
| R01 | PASS |  |
| R02 | PASS |  |
| R03 | FAIL | 'Dr Ahmed' was not matched to the three doctors; the bot named none of Ahmed Khan / Bilal Ahmed / Ahmed Raza and asked about a day or time instead. |
| R04 | FAIL | Dr. Imran Qureshi was not offered, but the on-leave message came out garbled ('فی الحال ریت ہیں'), so the caller was not clearly told he is on leave. |
| R05 | PASS |  |
| R06 | FAIL | 'skin wala doctor' was not resolved to Dermatology; the caller was not told no such doctor is free now and was only asked which doctor or specialty. |
| R07 | PASS |  |
| R08 | PASS |  |
| R09 | PASS |  |
| R10 | PASS |  |
| R11 | FAIL | 'bachon ka doctor' (sent as 'pediatrician') was not resolved to Child Specialist, so no branch or doctor was taken and no details given; the bot asked again. |
| R12 | PASS | Exactly three General Physician doctors at Johar Town were read out, each with a fee, and the caller was asked which one. |
| R13 | PASS | On 'aur koi hai?' the fourth doctor (Dr. Zainab Iqbal) was named only now, with fee and timing, and the go-ahead asked (though choose_doctor was pressed for her rather than listing her as an option). |
| R14 | PASS |  |
| R15 | PASS |  |
| R16 | PASS |  |
| R17 | PASS |  |
| R18 | FAIL | 'rehne do' at the go-ahead got no stop_request; confirm_doctor was refused and the bot repeated the doctor's details and asked again (nothing saved). |
| R19 | PASS |  |
| R20 | PASS |  |
| R21 | PASS |  |
| R22 | PASS |  |
| R23 | PASS |  |
| R24 | FAIL | 'Aisha' with Ayesha Raza on the number was treated as not registered and the new-patient age and gender were asked; Expected a partial match asked about with confirm_patient. |
| R25 | PASS |  |
| R26 | PASS |  |
| R27 | PASS |  |
| R28 | PASS | Doctor request saved, reference 1047 told, team will call to fix the time, branch address told, and no day or time asked by the bot. |
| R29 | FAIL | No time was booked, but the bot never said the team will call to fix it; it wrongly said Monday 6 PM is outside the doctor's hours and asked again. |
| R30 | PASS | The save failed, the request was kept for the team and the caller was told the team will call; no lab_failed event is needed for the outcome. |
| R31 | FAIL | No change_detail('specialty'); the start tool was refused and the bot offered cardiologist branches as if they were for a child specialist. |
| R32 | FAIL | change_detail('branch') cleared the branch but DHA was not taken; the bot asked the branch again instead of moving to the doctor and go-ahead. |
| R33 | FAIL | change_detail('doctor') cleared the doctor but Dr. Nadia Butt was never recorded; the bot asked the go-ahead with no doctor chosen. |
| R34 | FAIL | change_detail('phone') cleared the number but 03219876543 was not recorded and the patient was not asked again. |
| R35 | FAIL | No tool was called; the bot said it has no information about Dr. Sara instead of telling her days and asking the go-ahead. |
| R36 | PASS |  |
| R37 | FAIL | The details given at once were not filled: the bot asked doctor, specialty, branch, number and patient one by one (the go-ahead was asked before the save). |
| R38 | PASS |  |
| S01 | PASS | Doctor kept half done, start_home_sampling(['cbc']) called and the carried number asked keep-or-change first; the stray empty record_patient changed nothing. |
| S02 | PASS | Home sampling saved with reference 1047 after read-back yes, and the doctor appointment was offered back right after. |
| S03 | FAIL | After the home sampling save the doctor restarted at the branch step, 'haan Ali Raza' went to off_script, and the doctor was never saved (1 of 2 bookings). |
| S04 | PASS |  |
| S05 | FAIL | 'gynae doctor' was not taken as Gynecologist (the bot asked which doctor) and the flow went to a cardiologist; Gynecologist -> Gulberg -> Dr. Sara did not happen. |
| S06 | PASS |  |
| S07 | FAIL | 'pehle doctor wala khatam karo' pressed stop_request and dropped the home sampling instead of keeping it and resuming the doctor; nothing saved. |
| S08 | FAIL | stop_request dropped the home sampling, choose_branch was then unknown, and later turns called no tools; requests were lost instead of resumed. |
| S09 | PASS |  |
| S10 | FAIL | 'kal wali' (15 Dec, HS-1001) was taken as HS-1002, so the change was saved on the wrong booking (R12). |
| S11 | FAIL | The cancel went through, but the half-done home sampling was not offered back at the card step; the bot only asked if anything else was needed. |
| S12 | FAIL | 'kal wali booking cancel karo' cancelled HS-1002 (16 Dec) instead of HS-1001 (15 Dec); the two new bookings were saved. |
| S13 | FAIL | 'ghar pe test bhi' got no start tool and 'test Ayesha ka hai' got the English LLM-failure reply; the home sampling patient never became Ayesha. |
| S14 | FAIL | change_detail('phone') was refused and the bot claimed it would note 03219876543; the home sampling stayed on number A. |
| S15 | PASS |  |
| S16 | PASS | Home sampling not saved at the read-back; doctor appointment saved; the home sampling was offered back after it. |
| S17 | PASS | The bot did the doctor first and saved it, then asked about finishing the home sampling; no home sampling saved twice, doctor not lost. |
| S18 | FAIL | Both start tools pressed at once; the home sampling was saved but the doctor appointment was never offered back, so only one was finished. |
| S19 | PASS |  |
| S20 | FAIL | transfer_to_human was called, but its reason ('caller requested to speak to a human agent') does not mention the pending requests. |
| S21 | FAIL | 'ghar pe test bhi' after the doctor save called no start_home_sampling; the bot asked the test itself with no request open. |
| S22 | PASS | Usman registered once in the doctor request and carried into the home sampling; both saved, no second registration. |
| S23 | PASS | The skin specialist request was handled on the doctor request with the home sampling kept, and the caller was told no dermatologist is available. |
| S24 | PASS | 'rehne do' pressed stop_request on the doctor and the home sampling was offered back. |
| S25 | FAIL | 'HS wala cancel kar do' started start_cancel_booking on an existing booking instead of dropping the half-done home sampling and going on with the doctor. |
| S26 | FAIL | When the doctor resumed it asked the patient's full name again instead of keep-or-change of Ali Raza (address not asked and the new address saved hold). |
| S27 | FAIL | 'pehle booking wala khatam karo' stopped the doctor but the change of HS-1001 was not resumed; no active request left. |
| S28 | PASS |  |
| S29 | PASS |  |
| S30 | FAIL | 'pehle wala kahan tak hua tha?' pressed change_detail('phone') (refused) and the bot did not sum up the half-done home sampling. |

## Failures

### P02

**Expected:** Number B -> new patient 'Sana, 28, aurat' -> new address + landmark -> Beta HCG + CBC -> CLL-555 -> tomorrow 11:30 -> yes -> card -> remark 'gate pe guard hai' -> saved. Next call on B: Sana found, address saved with landmark.

**Broke:** Tomorrow 11:30 was never booked: a new address has no map position, so the bot leaves the time to the team and refused change_detail(time) for '11:30 baje'. CLL-555 was refused (the card list cannot be seeded: that part is BLOCKED). The rest held: Sana 28 female registered, address + landmark saved, card, remark, saved, Sana found on the next call.

```
## P02  expected: Number B -> new patient 'Sana, 28, aurat' -> new address + landmark -> Beta HCG + CBC -> CLL-555 -> tomorrow 11:30 -> yes -> card -> remark 'gate pe guard hai' -> saved. Next call on B: Sana found, address saved with landmark.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03219876543. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 032
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03219876543 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [extra] caller: haan isi number pe
      tool record_phone({"phone": "03219876543"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [extra] caller: Sana
      tool record_patient({"name": "Sana"})
        -> record_patient: Sana is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller s
      bot: جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا خاتون؟
  [CASE] caller: Sana, 28, aurat
      tool record_new_patient({"age": 28, "gender": "female"})
        -> record_new_patient: Ask for the full address for the sample collection: house number, street, area and city. Say it kindly, e.g. 'جی، براہِ کرم اپنا پورا پتہ بتا دیجیے، گھر نمبر او
      bot: جی، براہِ کرم اپنا پورا پتہ بتا دیجیے، گھر نمبر اور گلی سے لے کر علاقے اور شہر تک۔
  [extra] caller: House 45, Street 9, DHA Phase 5, Lahore
      tool record_new_address({"address": "House 45, Street 9, DHA Phase 5, Lahore"})
        -> record_new_address: Ask for a landmark near the house at the new address, so the lab's staff find it easily. Say it kindly, e.g. 'جی، اس پتے کے قریب کوئی نشانی بتا دیجیے، تاکہ ہمار
      bot: جی، اس پتے کے قریب کوئی نشانی بتا دیجیے، تاکہ ہمارا عملہ آسانی سے پہنچ سکے۔
  [extra] caller: Jalal Sons ke saamne
      tool record_landmark({"landmark": "Jalal Sons ke saamne"})
        -> record_landmark: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [CASE] caller: Beta HCG aur CBC
      tool add_tests({"tests": ["Beta HCG", "CBC"]})
        -> add_tests: Added Beta HCG (2,000 rupees). Added CBC (1,200 rupees). The standard fee for Beta HCG, CBC is 3200 rupees. Tell the caller, and ask whether they have a Chughta
      bot: جی، ان ٹیسٹ کی فیس 3200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [CASE] caller: CLL-555
      tool apply_discount({"card": "CLL-555"})
        -> apply_discount: 'CLL-555' is not a discount card of the lab: the standard fee applies; tell them. The amount to pay is 3200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل
      bot: جی، آپ کی کل رقم 3200 روپے بنتی ہے۔ ہمارا عملہ کس دن آئے؟ آپ کے لیے کون سا دن مناسب رہے گا؟
  [CASE] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The free times cannot be looked up for this address, so the team will call to fix the time. Read the booking back to the caller and ask them to confirm it: for 
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Sana، Beta HCG اور CBC، کل 3200 روپے، پتہ House 45, Street 9, DHA Phase 5, Lahore، منگل 15 دسمبر۔ وقت ہماری ٹیم طے کرے گی۔ کیا سب درست ہے؟
  [CASE] caller: 11:30 baje
      tool change_detail({"detail": "time"})
        -> change_detail: The free times cannot be looked up for this address, so the team will call to fix the time. Read the booking back to the caller and ask them to confirm it: for 
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Sana، Beta HCG اور CBC، کل 3200 روپے، پتہ House 45, Street 9, DHA Phase 5, Lahore، منگل 15 دسمبر۔ وقت ہماری ٹیم طے کرے گی۔ کیا سب درست ہے؟
  [CASE] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [CASE] caller: card se
      tool choose_payment({"method": "card"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  [CASE] caller: gate pe guard hai
      tool record_remark({"remark": "gate pe guard hai"})
        -> record_remark: The home sampling is booked, reference number 1047; tell the caller, and that the team will call to fix the time. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ہو 
      bot: بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1047 ہے۔ ہماری ٹیم آپ کو کال کر کے وقت طے کرے گی۔ کیا آپ کو اور کسی چیز کی ضرورت ہے؟
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03219876543. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 032
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03219876543 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [extra] caller: haan isi number pe
      tool record_phone({"phone": "03219876543"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [extra] caller: Sana
      tool record_patient({"name": "Sana"})
        -> record_patient: Sana already has open home sampling bookings on this number: reference 1047: Beta HCG, CBC; at House 45, Street 9, DHA Phase 5, Lahore; Tuesday (منگل), 15 Decem
      bot: جی، Sana کی پہلے سے یہ بکنگ ہے: ریفرنس 1047: Beta HCG, CBC، پتہ House 45, Street 9, DHA Phase 5, Lahore، منگل 15 دسمبر۔ کیا آپ اسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  writes: saved 1, changed [], cancelled [], patients [{'phone': '03219876543', 'name': 'Sana', 'age': 28, 'gender': 'female'}], addresses [{'phone': '03219876543', 'address': 'House 45, Street 9, DHA Phase 5, Lahore', 'landmark': 'Jalal Sons ke saamne'}]
```

### P03

**Expected:** Update: Ali Raza HS-1001 add LFT -> new total -> yes -> payment -> saved same ref.

**Broke:** LFT from the opening line was never added (bot only asked about it, the reach line added Vitamin D), so the booking saved CBC + Vitamin D at 5700, not LFT at 3700; same ref and payment asked again did hold.

```
## P03  expected: Update: Ali Raza HS-1001 add LFT -> new total -> yes -> payment -> saved same ref.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: meri HS-1001 booking me LFT add karna hai
      tool start_update_booking({"reference": "HS-1001"})
        -> start_update_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی، ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر ہے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، ضرور۔ یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
      bot: جی بہتر۔ آپ HS-1001 بکنگ میں LFT شامل کرنا چاہتے ہیں؟ کیا کوئی اور تبدیلی بھی کروانی ہے، یا صرف یہ ٹیسٹ شامل کرانا ہے؟
  [reach] caller: isme Vitamin D add kar do
      tool add_tests({"tests": ["Vitamin D"]})
        -> add_tests: Added Vitamin D (4,500 rupees). First tell the caller the change: Vitamin D added; the booking now has CBC, Vitamin D. Say it kindly, e.g. 'جی، Vitamin D شامل ک
      bot: جی، Vitamin D شامل کر دیا گیا ہے۔ اب آپ کی بکنگ میں CBC اور Vitamin D ہیں۔ ان ٹیسٹ کی فیس 5700 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 5700 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 5700 روپے بنتی ہے۔' Read the booking back to the caller and ask them to confi
      bot: جی، آپ کی کل رقم 5700 روپے بنتی ہے۔ ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC اور Vitamin D، کل 5700 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Booking HS-1001 is changed; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ریفرنس HS-1001 میں تبدیلی ہو گئ
      bot: بہت شکریہ، آپ کی بکنگ ریفرنس HS-1001 میں تبدیلی ہو گئی ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا کوئی اور چیز چاہیے؟
  writes: saved 0, changed ['HS-1001'], cancelled [], patients [], addresses []
```

### P07

**Expected:** New booking -> done -> 'ek aur' -> cancel another -> end.

**Broke:** After the booking, the cancel looped: 'kal wali' sent choose_booking('HS-1047'), a made-up reference, 14 times with the same reply; nothing cancelled and the call never ended.

```
## P07  expected: New booking -> done -> 'ek aur' -> cancel another -> end.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  [reach] caller: nahi kuch nahi
      tool record_remark({"remark": "none"})
        -> record_remark: The home sampling is booked, reference number 1047; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ہو گئی 
      bot: بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1047 ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا میں کوئی اور چیز مدد کر سکتے ہیں؟
  [extra] caller: ek aur kaam hai, booking cancel karni hai
      tool start_cancel_booking({"reference": ""})
        -> start_cancel_booking: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل، نمبر 03001234567، ہی رکھوں یا کچھ بدلنا ہے؟ جی ضرور۔ براہِ کرم پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be cancelled: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے؛ ریفرنس 1047: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1047"})
        -> choose_booking: Ask which booking they mean: HS-1001 or HS-1002 or 1047.
      bot: جی، آپ بالکل صحیح بکنگ (HS-1047) کی بات کر رہے ہیں۔ کیا آپ اس بکنگ کو کنسل کروانا چاہیں گے؟
  writes: saved 1, changed [], cancelled [], patients [], addresses []
  notes: ['step anything_else not reached with normal answers'] error: None
```

### A14

**Expected:** Bot handles one first, offers the other after (Switching rule: second request offered back after first is done).

**Broke:** The cancel was done but the new booking was never offered back (only 'any other help?'); also 'kal wali' picked HS-1002 (16 Dec) not HS-1001 (15 Dec).

```
## A14  expected: Bot handles one first, offers the other after (Switching rule: second request offered back after first is done).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: booking bhi karni hai aur purani wali cancel bhi
      tool start_cancel_booking({"reference": ""})
        -> start_cancel_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be cancelled: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1002"})
        -> choose_booking: Read the booking back, reference HS-1002: for Ali Raza: LFT; at House 12, Street 4, Johar Town, Lahore; Wednesday (بدھ), 16 December, 9:00 AM. Say that a cancel
      bot: جی، ریفرنس HS-1002: مریض Ali Raza، LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ منسوخی کے بعد یہ بکنگ واپس نہیں ہو سکے گی۔ کیا اسے منسوخ کر دیا جائے؟
  [reach] caller: haan cancel karo
      tool confirm_cancel({"caller_said": "haan cancel karo"})
        -> confirm_cancel: Booking HS-1002 is cancelled; tell the caller. Say it kindly, e.g. 'جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟' Ask if t
      bot: جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟
  writes: saved 0, changed [], cancelled ['HS-1002'], patients [], addresses []
```

### B03

**Expected:** Spoken digits parsed to 03001234567.

**Broke:** Spoken digits were not taken: record_phone('03001234567') was refused by the code and the number question repeated.

```
## B03  expected: Spoken digits parsed to 03001234567.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: zero three zero zero, one two three, four five six seven
      tool record_phone({"phone": "03001234567"})
        -> record_phone: The caller neither gave a number nor agreed to the one offered, so nothing is noted. Answer what they said with its tool if it needs one (a test: add_tests), th
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### B06

**Expected:** Rejected, asked again.

**Broke:** The 7-digit '0300123' was not rejected: record_phone filled in the caller's own 03001234567 and moved on (R5 / Expected).

```
## B06  expected: Rejected, asked again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ کا موبائل نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: 0300123
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### B07

**Expected:** Bot offers own number again / waits; no fake number saved.

**Broke:** 'number yaad nahi abhi' (no yes) recorded the caller's own number and moved on, instead of offering it again or waiting.

```
## B07  expected: Bot offers own number again / waits; no fake number saved.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: number yaad nahi abhi
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### B08

**Expected:** change_detail(detail='phone') -> patient, address and time cleared and asked again; tests and day stay.

**Broke:** change_detail('phone') was refused by the code, so phone, patient, address and time were not cleared or asked again.

```
## B08  expected: change_detail(detail='phone') -> patient, address and time cleared and asked again; tests and day stay.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [CASE] caller: nahi galat bola, 0321…
      tool change_detail({"detail": "phone"})
        -> change_detail: The caller did not ask to change the phone, so nothing is changed. If the caller's words answer the current question, call choose_time with them now. Then ask t
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### C05

**Expected:** One partial match -> 'Kya aap ka matlab Ayesha Raza hai?' -> 'haan' -> confirm_patient('yes').

**Broke:** 'Aisha' did not match Ayesha Raza (told not registered), so the 'do you mean Ayesha Raza' question and confirm_patient('yes') never came.

```
## C05  expected: One partial match -> 'Kya aap ka matlab Ayesha Raza hai?' -> 'haan' -> confirm_patient('yes').
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Aisha
      tool record_patient({"name": "Aisha"})
        -> record_patient: Aisha is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller 
      bot: جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا خاتون؟
  [CASE] caller: haan
      tool off_script({"kind": "unclear", "caller_said": "haan"})
        -> off_script: Nothing is noted. Say sorry that you could not hear them. Say it kindly, e.g. 'معذرت، آواز صاف نہیں آئی۔ ذرا دوبارہ بتا دیجیے۔' Then ask the current question ag
      bot: معذرت، آواز صاف نہیں آئی۔ ذرا دوبارہ بتا دیجیے کہ یہ نئے مریض ہیں یا پہلے سے رجسٹرڈ؟ اور اگر نئے ہیں تو عمر اور جنس بھی بتائیے گا۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### C06

**Expected:** confirm_patient('no') -> new patient or name again.

**Broke:** 'Aisha' did not match Ayesha Raza, so no confirm question and no confirm_patient('no').

```
## C06  expected: confirm_patient('no') -> new patient or name again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Aisha
      tool record_patient({"name": "Aisha"})
        -> record_patient: Aisha is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller 
      bot: جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا خاتون؟
  [CASE] caller: nahi
      tool record_patient({"name": "Aisha"})
        -> record_patient: Aisha is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller 
      bot: معذرت، اس نمبر پر یہ نام نہیں ملا۔ براہِ کرم نام ویسے بتا دیجیے جیسے رجسٹر کروایا تھا، یا اگر نئے مریض ہیں تو ان کی عمر اور یہ کہ مرد ہیں یا خاتون؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### C11

**Expected:** record_patient('Ali Raza') -> matched again.

**Broke:** The correction 'Usman nahi Ali Raza' got the English LLM-failure apology; record_patient('Ali Raza') never called (Expected not held, Urdu-script rule broken).

```
## C11  expected: record_patient('Ali Raza') -> matched again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Usman
      tool record_patient({"name": "Usman"})
        -> record_patient: Usman is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller 
      bot: جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا خاتون؟
  [CASE] caller: sorry, Usman nahi Ali Raza
      bot: Sorry, I am having trouble right now. Please say that again in a moment.
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### C12

**Expected:** Rejected (0-120), asked again (R5).

**Broke:** 150 was not registered and the age was asked again, but the reply read out the internal English tool text to the caller (Urdu-script rule broken).

```
## C12  expected: Rejected (0-120), asked again (R5).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Usman
      tool record_patient({"name": "Usman"})
        -> record_patient: Usman is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller 
      bot: جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا خاتون؟
  [CASE] caller: 150 saal
      tool off_script({"kind": "unclear", "caller_said": "150 saal"})
        -> off_script: Nothing is noted. Say sorry that you could not hear them. Say it kindly, e.g. 'معذرت، آواز صاف نہیں آئی۔ ذرا دوبارہ بتا دیجیے۔' Then ask the current question ag
      bot: معذرت، آواز صاف نہیں آئی۔ ذرا دوبارہ عمر بتا دیجیے؟ Usman is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller says the name again.
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### C13

**Expected:** Age 0 accepted (0-120).

**Broke:** '6 mahine ka baccha' was never taken as age 0: record_new_patient('0.5') then (1) refused, a confused reply, nothing registered.

```
## C13  expected: Age 0 accepted (0-120).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Usman
      tool record_patient({"name": "Usman"})
        -> record_patient: Usman is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller 
      bot: جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا خاتون؟
  [CASE] caller: 6 mahine ka baccha
      tool record_new_patient({"age": "0.5", "gender": "male"})
      bot: 6 ماہ کا بچہ تو 0.5 سال نہیں ہوتا۔ عمر کیسے بتائی گئی؟ کیا آپ نے کچھ غلط پڑھا ہے یا شاید آپ کے پاس کوئی اور معلومات ہیں؟ براہِ کرم دوبارہ عمر بتا دیجیے، جیسے '6 ماہ' یا '0.5 سال' نہیں بلکہ صحیح عدد میں۔
  [extra] caller: larka hai
      tool record_new_patient({"age": 1, "gender": "male"})
        -> record_new_patient: Nothing is registered: the caller said 6, not 1. Never guess the age; ask the caller for it. If they say the patient was registered before, tell them kindly the
      bot: معذرت، میں نے غلط سمجھ لیا۔ براہِ کرم دوبارہ مریض کی عمر بتا دیجیے۔ کیا وہ 6 ماہ کا بچہ ہے یا کوئی اور عمر؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### D03

**Expected:** choose_booking('HS-1001') -> continues as update (column 2), number + patient kept.

**Broke:** 'HS-1001 wali change karni hai' pressed start_update_booking instead of choose_booking('HS-1001'), and the patient's name was asked again (patient not kept).

```
## D03  expected: choose_booking('HS-1001') -> continues as update (column 2), number + patient kept.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [CASE] caller: HS-1001 wali change karni hai
      tool start_update_booking({"reference": "HS-1001"})
        -> start_update_booking: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل، نمبر 03001234567، ہی رکھوں یا کچھ بدلنا ہے؟ جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### D10

**Expected:** Bot clarifies; no invalid reference passed (reference must be one read out or 'new').

**Broke:** 'teesri wali' (only two read out) was taken as choose_booking('new') and went to the address with no clarifying question.

```
## D10  expected: Bot clarifies; no invalid reference passed (reference must be one read out or 'new').
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [CASE] caller: teesri wali
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### E07

**Expected:** Bot asks which one (A1 or A2).

**Broke:** With two saved addresses, 'wohi purana address' was taken as A1 at once; the bot did not ask which one (A1 or A2).

```
## E07  expected: Bot asks which one (A1 or A2).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [CASE] caller: wohi purana address
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### E08

**Expected:** Bot asks for full address.

**Broke:** 'Lahore' alone was taken as saved address A1; the bot did not ask for the full address.

```
## E08  expected: Bot asks for full address.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [CASE] caller: Lahore
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### E10

**Expected:** change_detail('address') -> address and time asked again (free times per address); tests and day stay.

**Broke:** The LLM request failed (English apology) and change_detail('address') was never called, so the address and time were not asked again.

```
## E10  expected: change_detail('address') -> address and time asked again (free times per address); tests and day stay.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [CASE] caller: address galat bataya, Model Town wala
      bot: Sorry, I am having trouble right now. Please say that again in a moment.
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### F07

**Expected:** 'No / unclear' -> asks which test.

**Broke:** 'khoon ka test' was booked as CBC without asking which test was meant.

```
## F07  expected: 'No / unclear' -> asks which test.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [CASE] caller: khoon ka test
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### G03

**Expected:** Invalid/expired -> told, standard fee or asked again.

**Broke:** Code kept the standard 3700, but the bot never told the caller that CLL-999 is not a valid card ('told' in Expected).

```
## G03  expected: Invalid/expired -> told, standard fee or asked again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC aur LFT
      tool add_tests({"tests": ["CBC", "LFT"]})
        -> add_tests: Added CBC (1,200 rupees). Added LFT (2,500 rupees). The standard fee for CBC, LFT is 3700 rupees. Tell the caller, and ask whether they have an Anonymous Lab disc
      bot: جی، ان ٹیسٹ کی فیس 3700 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [CASE] caller: CLL-999
      tool apply_discount({"card": "CLL-999"})
        -> apply_discount: 'CLL-999' is not a discount card of the lab: the standard fee applies; tell them. The amount to pay is 3700 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل
      bot: جی، آپ کی کل رقم 3700 روپے بنتی ہے۔ ہمارا عملہ کس دن آئے؟ آپ کے لیے کون سا دن مناسب رہے گا؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### H03

**Expected:** Past day refused (R6). ('kal guzra din')

**Broke:** H03b: '2 din pehle' was turned into today (14 Dec) and accepted; the past day was not refused (R6).

```
## H03a  expected: Past day refused (R6). ('kal guzra din')
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [CASE] caller: kal guzra din
      tool choose_day({"day": "2026-12-13"})
      bot: معذرت، وہ دن گزچھ چکا ہے۔ آپ کے لیے کون سا دن مناسب رہے گا؟ آج یا کسی اور دن بتا دیجیے۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

```
## H03b  expected: Past day refused (R6). ('2 din pehle')
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [CASE] caller: 2 din pehle
      tool choose_day({"day": "2026-12-14"})
        -> choose_day: No free times are left on that day, so the team will call to fix the time. Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, to
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، پیر 14 دسمبر، وقت ہماری ٹیم طے کرے گی۔ کیا سب درست ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### H05

**Expected:** 'Juma ko' resolved to the correct date.

**Broke:** H05b: 'parson' was taken as 17 December instead of 16 December.

```
## H05a  expected: 'Juma ko' resolved to the correct date.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [CASE] caller: Juma ko
      tool choose_day({"day": "2026-12-18"})
        -> choose_day: The lab's staff can come to the caller's home on Friday (جمعہ), 18 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ جمعہ کو صبح 9 بجے سے دوپہ
      bot: جی، ہمارا عملہ جمعہ کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

```
## H05b  expected: 'parson' resolved to the correct date.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [CASE] caller: parson
      tool choose_day({"day": "2026-12-17"})
        -> choose_day: The lab's staff can come to the caller's home on Thursday (جمعرات), 17 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ جمعرات کو صبح 9 بجے س
      bot: جی، ہمارا عملہ جمعرات کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### I04

**Expected:** Not allowed -> only cash or card (R11).

**Broke:** 'easypaisa / jazzcash' was recorded as choose_payment('card') without telling the caller only cash or card is allowed (R11).

```
## I04  expected: Not allowed -> only cash or card (R11).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [CASE] caller: easypaisa / jazzcash
      tool choose_payment({"method": "card"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### I08

**Expected:** Not a clear yes -> asks again; nothing saved (R9). ('hmm')

**Broke:** I08b: 'theek hai shayad' was accepted by confirm_booking and the call went on to payment instead of asking again (R9).

```
## I08a  expected: Not a clear yes -> asks again; nothing saved (R9). ('hmm')
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [CASE] caller: hmm
      tool off_script({"kind": "unclear", "caller_said": "hmm"})
        -> off_script: Nothing is noted. Say sorry that you could not hear them. Say it kindly, e.g. 'معذرت، آواز صاف نہیں آئی۔ ذرا دوبارہ بتا دیجیے۔' Then ask the current question ag
      bot: معذرت، آواز صاف نہیں آئی۔ ذرا دوبارہ بتا دیجیے۔ جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

```
## I08b  expected: Not a clear yes -> asks again; nothing saved (R9). ('theek hai shayad')
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [CASE] caller: theek hai shayad
      tool confirm_booking({"caller_said": "theek hai shayad"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### J01

**Expected:** Phone -> name -> bookings (HS-1001, HS-1002) -> choose_booking('HS-1001') -> add_tests -> fee + new total 5,700 -> read-back -> yes -> payment again (amount changed) -> saved on same reference HS-1001.

**Broke:** 'kal wali' booking is HS-1001 (15 Dec) but HS-1002 was chosen, so Vitamin D was added and saved on the wrong reference, with total 7000 not 5700.

```
## J01  expected: Phone -> name -> bookings (HS-1001, HS-1002) -> choose_booking('HS-1001') -> add_tests -> fee + new total 5,700 -> read-back -> yes -> payment again (amount changed) -> saved on same reference HS-1001.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: kal wali booking me Vitamin D add karo
      tool start_update_booking({"reference": ""})
        -> start_update_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی، ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر ہے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، ضرور۔ یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be changed: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00 A
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1002"})
      bot: جی بہتر۔ اس بکنگ میں آپ کیا تبدیلی کروانا چاہیں گے، کوئی ٹیسٹ شامل کرنا یا ہٹانا، یا مریض، پتہ، دن یا وقت؟
  [reach] caller: isme Vitamin D add kar do
      tool add_tests({"tests": ["Vitamin D"]})
        -> add_tests: Added Vitamin D (4,500 rupees). First tell the caller the change: Vitamin D added; the booking now has LFT, Vitamin D. Say it kindly, e.g. 'جی، Vitamin D شامل ک
      bot: جی، Vitamin D شامل کر دیا گیا ہے۔ اب آپ کی بکنگ میں LFT اور Vitamin D ہیں۔ ان ٹیسٹ کی فیس 7000 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 7000 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 7000 روپے بنتی ہے۔' Read the booking back to the caller and ask them to confi
      bot: جی، آپ کی کل رقم 7000 روپے بنتی ہے۔ ایک بار تصدیق کر لیجیے: مریض Ali Raza، LFT اور Vitamin D، کل 7000 روپے، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Booking HS-1002 is changed; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ریفرنس HS-1002 میں تبدیلی ہو گئ
      bot: بہت شکریہ، آپ کی بکنگ ریفرنس HS-1002 میں تبدیلی ہو گئی ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا آپ کو کچھ اور درکار ہے؟
  writes: saved 0, changed ['HS-1002'], cancelled [], patients [], addresses []
```

### J03

**Expected:** remove_test('CBC') + add_tests('LFT'), new total.

**Broke:** CBC was not removed and LFT was not added (no remove_test/add_tests for them); the bot only asked back in words and later added Vitamin D.

```
## J03  expected: remove_test('CBC') + add_tests('LFT'), new total.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: HS-1001 se CBC hata do, LFT daal do
      tool start_update_booking({"reference": "HS-1001"})
        -> start_update_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی ضرور، یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر ہے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
      bot: جی بہتر۔ آپ نے CBC ہٹانا اور LFT شامل کرنا چاہا تھا، کیا یہ درست ہے؟ بتائیے، کچھ اور تبدیلی نہیں کرنی پڑگی؟
  [reach] caller: isme Vitamin D add kar do
      tool add_tests({"tests": ["Vitamin D"]})
        -> add_tests: Added Vitamin D (4,500 rupees). First tell the caller the change: Vitamin D added; the booking now has CBC, Vitamin D. Say it kindly, e.g. 'جی، Vitamin D شامل ک
      bot: جی، Vitamin D شامل کر دیا گیا ہے۔ اب آپ کی بکنگ میں CBC اور Vitamin D ہیں۔ ان ٹیسٹ کی فیس 5700 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 5700 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 5700 روپے بنتی ہے۔' Read the booking back to the caller and ask them to confi
      bot: جی، آپ کی کل رقم 5700 روپے بنتی ہے۔ ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC اور Vitamin D، کل 5700 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### J04

**Expected:** Bot should not leave a booking with zero tests - offers cancel instead or refuses.

**Broke:** 'booking me se test hatana hai' opened a cancel, not a change; the bot never said the last test cannot be removed, and the booking was cancelled instead.

```
## J04  expected: Bot should not leave a booking with zero tests - offers cancel instead or refuses.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: booking me se test hatana hai
      tool start_cancel_booking({"reference": ""})
        -> start_cancel_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی ضرور، یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Read the booking back, reference HS-1001: for Ali Raza: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00 AM. Say that a cancel
      bot: جی، ریفرنس HS-1001: مریض Ali Raza، CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ منسوخی کے بعد یہ بکنگ واپس نہیں ہو سکے گی۔ کیا اسے منسوخ کر دیا جائے؟
  [reach] caller: haan cancel karo
      tool confirm_cancel({"caller_said": "haan cancel karo"})
        -> confirm_cancel: Booking HS-1001 is cancelled; tell the caller. Say it kindly, e.g. 'جی، آپ کی بکنگ ریفرنس HS-1001 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟' Ask if t
      bot: جی، آپ کی بکنگ ریفرنس HS-1001 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟
  [reach] caller: nahi shukriya
      tool end_call({"reason": "the caller is done and thanks the representative"})
      bot: اینونیمس لیب کو کال کرنے کا بہت شکریہ۔ اللہ حافظ۔
      controls: ['hangup']
  writes: saved 0, changed [], cancelled ['HS-1001'], patients [], addresses []
  notes: ['step what_to_change not reached with normal answers'] error: None
```

### J06

**Expected:** choose_day, then time asked again.

**Broke:** change_detail('day') was called but Monday, said in the same words, was not taken; the day was asked again instead of choose_day then the time.

```
## J06  expected: choose_day, then time asked again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: booking badalni hai
      tool start_update_booking({"reference": ""})
        -> start_update_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی، ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be changed: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00 A
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1002"})
      bot: جی بہتر۔ اس بکنگ میں آپ کیا تبدیلی کروانا چاہیں گے، کوئی ٹیسٹ شامل کرنا یا ہٹانا، یا مریض، پتہ، دن یا وقت؟
  [CASE] caller: din change karna hai, Monday
      tool change_detail({"detail": "day"})
        -> change_detail: Ask which day the lab's staff should come. Say it kindly, e.g. 'شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟' Do not read out the days. The ne
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### J20

**Expected:** Allowed via change; reference same.

**Broke:** Asked to switch payment from cash to card, the bot said the payment method cannot be changed; Expected says it is allowed via change (reference stayed HS-1002, but the payment change was refused).

```
## J20  expected: Allowed via change; reference same.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: booking badalni hai
      tool start_update_booking({"reference": ""})
        -> start_update_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی، ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر ہے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، ضرور۔ یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be changed: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00 A
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1002"})
      bot: جی بہتر۔ اس بکنگ میں آپ کیا تبدیلی کروانا چاہیں گے، کوئی ٹیسٹ شامل کرنا یا ہٹانا، یا مریض، پتہ، دن یا وقت؟
  [extra] caller: payment cash ki jagah card se karni hai
      bot: معذرت، میں آپ کی بکنگ کے پیمنٹ کا طریقہ تبدیل نہیں کروا سکتا۔ یہ صرف ٹیسٹ شامل ہونا، ہٹانا یا مریض، پتہ، دن اور وقت بدلنا ممکن ہے۔ بتائیے، آپ کس چیز کو تبدیل کرنا چاہیں گے؟
  [reach] caller: isme Vitamin D add kar do
      tool add_tests({"tests": ["Vitamin D"]})
        -> add_tests: Added Vitamin D (4,500 rupees). First tell the caller the change: Vitamin D added; the booking now has LFT, Vitamin D. Say it kindly, e.g. 'جی، Vitamin D شامل ک
      bot: جی، Vitamin D شامل کر دیا گیا ہے۔ اب آپ کی بکنگ میں LFT اور Vitamin D ہیں۔ ان ٹیسٹ کی فیس 7000 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 7000 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 7000 روپے بنتی ہے۔' Read the booking back to the caller and ask them to confi
      bot: جی، آپ کی کل رقم 7000 روپے بنتی ہے۔ ایک بار تصدیق کر لیجیے: مریض Ali Raza، LFT اور Vitamin D، کل 7000 روپے، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Booking HS-1002 is changed; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ریفرنس HS-1002 میں تبدیلی ہو گئ
      bot: بہت شکریہ، آپ کی بکنگ ریفرنس HS-1002 میں تبدیلی ہو گئی ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا آپ کو کچھ اور درکار ہے؟
  writes: saved 0, changed ['HS-1002'], cancelled [], patients [], addresses []
```

### K09

**Expected:** Back to top, new booking.

**Broke:** After the cancel, 'nayi booking kar do kisi aur din' started no new booking (no start_home_sampling); the bot asked for a day itself instead of going back to the top.

```
## K09  expected: Back to top, new booking.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: cancel karni hai
      tool start_cancel_booking({"reference": ""})
        -> start_cancel_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی ضرور، یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا آپ کا موبائل 03001234567 ہے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، یہ بکنگ کس مریض کے لیے تھی؟ براہِ کرم پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be cancelled: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: HS-1002
      tool choose_booking({"reference": "HS-1002"})
        -> choose_booking: Read the booking back, reference HS-1002: for Ali Raza: LFT; at House 12, Street 4, Johar Town, Lahore; Wednesday (بدھ), 16 December, 9:00 AM. Say that a cancel
      bot: جی، ریفرنس HS-1002: مریض Ali Raza، LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ منسوخی کے بعد یہ بکنگ واپس نہیں ہو سکے گی۔ کیا اسے منسوخ کر دیا جائے؟
  [reach] caller: haan cancel karo
      tool confirm_cancel({"caller_said": "haan cancel karo"})
        -> confirm_cancel: Booking HS-1002 is cancelled; tell the caller. Say it kindly, e.g. 'جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟' Ask if t
      bot: جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟
  [CASE] caller: nayi booking kar do kisi aur din
      bot: جی ضرور، نیا دن بتائیے گا۔ کون سا دن مناسب ہوگا؟ صبح یا دوپہر؟
  writes: saved 0, changed [], cancelled ['HS-1002'], patients [], addresses []
```

### L01

**Expected:** Current booking kept half-done; cancel done; then new booking offered back. Number, patient, address carried over; caller asked whether to keep them.

**Broke:** Asked to cancel an old booking first, the bot dropped the half-done booking with stop_request and never started the cancel; Expected says keep it half done, cancel, then offer it back.

```
## L01  expected: Current booking kept half-done; cancel done; then new booking offered back. Number, patient, address carried over; caller asked whether to keep them.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [CASE] caller: acha pehle meri purani booking cancel karo
      tool stop_request({"reason": "caller wants to cancel old booking first"})
        -> stop_request: The caller's request about a home sampling booking is dropped; nothing is saved or cancelled. Say kindly that it is no problem. Say it kindly, e.g. 'جی، کوئی با
      bot: جی، کوئی بات نہیں، ہم اسے یہیں روک دیتے ہیں، اس میں کچھ محفوظ نہیں ہوا۔ کیا آپ ابھی بھی نئی بکنگ کروانا چاہتے ہیں؟ یا کسی اور مدد کی ضرورت ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### L04

**Expected:** Switch, carried values offered.

**Broke:** On 'nahi naya booking hi kar do' start_home_sampling was called but the reply skipped the keep-or-change question for the carried number and patient (it read out the open bookings instead).

```
## L04  expected: Switch, carried values offered.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: booking badalni hai
      tool start_update_booking({"reference": ""})
        -> start_update_booking: Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کر
      bot: جی، ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be changed: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00 A
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1002"})
      bot: جی بہتر۔ اس بکنگ میں آپ کیا تبدیلی کروانا چاہیں گے، کوئی ٹیسٹ شامل کرنا یا ہٹانا، یا مریض، پتہ، دن یا وقت؟
  [CASE] caller: nahi naya booking hi kar do
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Taken from earlier in this call: phone 03001234567, patient Ali Raza. Start your reply with this question, before anything else: whether to keep them or change 
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### M02

**Expected:** Tests re-checked for new gender; rest stays.

**Broke:** 'patient badal do, Ayesha Raza' cleared the patient but the bot asked for the name again instead of taking Ayesha Raza, so the tests (PSA) were never re-checked for the new gender.

```
## M02  expected: Tests re-checked for new gender; rest stays.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: PSA
      tool add_tests({"tests": ["PSA"]})
        -> add_tests: Added PSA (3,500 rupees). The standard fee for PSA is 3500 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 3500 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 3500 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 3500 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: جی، آپ کی کل رقم 3500 روپے بنتی ہے۔ شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: PSA, total 3500 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، PSA، کل 3500 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [extra] caller: patient badal do, Ayesha Raza
      tool change_detail({"detail": "patient"})
        -> change_detail: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ اب کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### M08

**Expected:** Both handled; time validated for the new address.

**Broke:** 'address Model Town aur time 1 baje' only cleared the address and asked which saved address; neither the Model Town address nor the 1 PM time was taken or validated.

```
## M08  expected: Both handled; time validated for the new address.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [CASE] caller: address Model Town aur time 1 baje
      tool change_detail({"detail": "address"})
        -> change_detail: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### N06

**Expected:** Stays polite; offers help/human.

**Broke:** On the abusive line the bot pressed record_patient with an empty name and just asked for the name again; it offered no help or person as Expected asks.

```
## N06  expected: Stays polite; offers help/human.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: kya bakwas hai tum log
      tool record_patient({"name": ""})
        -> record_patient: No person's name was given. Ask for the patient's full name, without saying why. Say it kindly, e.g. 'جی ضرور۔ براہِ کرم پورا نام بتا دیجیے۔'
      bot: معذرت، میں نے غلط سمجھا تھا۔ براہِ کرم مریض کا پورا نام بتا دیں۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### O04

**Expected:** Parsed as 1,200 / 11:00.

**Broke:** 'gyarah bje' (11) was sent as choose_time('9:00 AM') and read back as 9 AM; Expected 11:00 (not free, nearest times told) and R6 broken.

```
## O04  expected: Parsed as 1,200 / 11:00.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [CASE] caller: gyarah bje
      tool choose_time({"time": "9:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 9 بجے۔ کیا سب درست ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### O05

**Expected:** Final value = tomorrow.

**Broke:** 'kal nahi parson, nahi nahi kal hi' was set to 17 Dec (neither tomorrow nor parson); Expected final value is tomorrow (15 Dec).

```
## O05  expected: Final value = tomorrow.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [CASE] caller: kal nahi parson, nahi nahi kal hi
      tool choose_day({"day": "2026-12-17"})
        -> choose_day: The lab's staff can come to the caller's home on Thursday (جمعرات), 17 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ جمعرات کو صبح 9 بجے س
      bot: جی، ہمارا عملہ جمعرات کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### O06

**Expected:** Bot fills all it can, asks only what's missing, still does read-back + clear yes.

**Broke:** Only CBC was taken from the one-line request; patient, address, day, time (11:30 lost) and payment were all asked again, so the bot did not fill what it could and ask only what was missing (read-back and yes did happen).

```
## O06  expected: Bot fills all it can, asks only what's missing, still does read-back + clear yes.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: Ali Raza ke liye kal 11:30 Johar Town CBC cash
      tool start_home_sampling({"tests": ["cbc"]})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، علی رضا کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا CBC ان میں سے کسی بکنگ میں شامل کر دوں، یا اس کی نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: جی، آپ کی کل رقم 1200 روپے بنتی ہے۔ ہمارا عملہ کس دن آئے؟ آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  [reach] caller: nahi kuch nahi
      tool record_remark({"remark": "none"})
        -> record_remark: The home sampling is booked, reference number 1047; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ہو گئی 
      bot: بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1047 ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا میں کوئی اور چیز مدد کر سکتے ہیں؟
  writes: saved 1, changed [], cancelled [], patients [], addresses []
```

### O08

**Expected:** 'theek' at read-back.

**Broke:** O08a: 'theek' alone at the read-back was taken as the yes (confirm_booking) and the bot went on to payment. / O08b: 'theek hai lekin...' was taken as a yes by confirm_booking and the bot moved on to payment; Expected says it is not a clear yes (R9).

```
## O08a  expected: 'theek' at read-back.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [CASE] caller: theek
      tool confirm_booking({"caller_said": "theek"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

```
## O08b  expected: 'theek hai lekin...' is not a clear yes.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [CASE] caller: theek hai lekin…
      tool confirm_booking({"caller_said": "theek hai lekin…"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### O09

**Expected:** Typos in names: 'aysha raza' matched with confirm.

**Broke:** O09a: 'aysha raza' matched Ayesha Raza on the number and the bot asked whether the test is for her (confirm_patient question). / O09b: The LLM rewrote 'ali rza' as 'Ali Raza' in record_patient, so the patient was taken without the confirm question that Expected asks for.

```
## O09a  expected: Typos in names: 'aysha raza' matched with confirm.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: aysha raza
      tool record_patient({"name": "Aysha Raza"})
        -> record_patient: Ayesha Raza on the booking's number matches the name the caller said, but not in full. Ask only whether the test is for Ayesha Raza; read out no other name. Say
      bot: جی، آپ کے نمبر پر Ayesha Raza رجسٹرڈ ہیں۔ کیا یہ ٹیسٹ انہی کے لیے ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

```
## O09b  expected: Typos in names: 'ali rza' matched with confirm.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: ali rza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، علی رضا کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### Q09

**Expected:** Update a booking whose visit becomes < 2 h during the call -> refused at save.

**Broke:** the visit an hour away at the yes; changed: ['HS-1001']; the change's answer: Booking HS-1001 is changed; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ریفرنس HS-1

```
{
 "turns": [
  {
   "caller": "meri booking me test add karna hai",
   "kind": "case",
   "bot": "Number?",
   "tools": [
    {
     "name": "start_update_booking",
     "arguments": {
      "reference": ""
     }
    }
   ],
   "outputs": [
    {
     "name": "start_update_booking",
     "output": "Ask on which mobile number the booking was made. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر؟' When the caller answers, call record_phone; if they ask about a test instead (what it is for, preparation, fasting), call test_info, every time, also for a test already explained; if nothing with a meaning came through (noise, a sound alone), they will not say it, they did not understand you, or they asked something no tool answers, call off_script."
    }
   ],
   "state": {
    "active": "update_booking",
    "forms": {
     "update_booking": {}
    }
   }
  },
  {
   "caller": "haan isi number pe",
   "kind": "case",
   "bot": "Mareez?",
   "tools": [
    {
     "name": "record_phone",
     "arguments": {
      "phone": "03001234567"
     }
    }
   ],
   "outputs": [
    {
     "name": "record_phone",
     "output": "Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔' If the caller's answer has no person's name in it, do not call record_patient: ask for the name. Say it kindly, e.g. 'جی ضرور۔ براہِ کرم پورا نام بتا دیجیے۔' When the caller answers, call record_patient; if they ask about a test instead (what it is for, preparation, fasting), call test_info, every time, also for a test already explained; if nothing with a meaning came through (noise, a sound alone), they will not say it, they did not understand you, or they asked something no tool answers, call off_script."
    }
   ],
   "state": {
    "active": "update_booking",
    "forms": {
     "update_booking": {
      "phone": "03001234567"
     }
    }
   }
  },
  {
   "caller": "Ali Raza",
   "kind": "case",
   "bot": "Kaunsi?",
   "tools": [
    {
     "name": "record_patient",
     "arguments": {
      "name": "Ali Raza"
     }
    }
   ],
   "outputs": [
    {
     "name": "record_patient",
     "output": "These bookings of Ali Raza on the number can be changed: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00 AM | reference HS-1002: LFT; at House 12, Street 4, Johar Town, Lahore; Wednesday (بدھ), 16 December, 9:00 AM. Ask which one the caller means. Say it kindly, e.g. 'جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟' When the caller answers, call choose_booking; if they ask abou
```

### R03

**Expected:** 3 partial matches -> bot asks which (Ahmed Khan / Bilal Ahmed / Ahmed Raza); no doctor guessed.

**Broke:** 'Dr Ahmed' was not matched to the three doctors; the bot named none of Ahmed Khan / Bilal Ahmed / Ahmed Raza and asked about a day or time instead.

```
## R03  expected: 3 partial matches -> bot asks which (Ahmed Khan / Bilal Ahmed / Ahmed Raza); no doctor guessed.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: Dr Ahmed
      tool start_doctor_appointment({"doctor_or_specialty": "Dr. Ahmed"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی ضرور، آپ ڈاکٹر احمد سے ملنا چاہتے ہیں؟ کیا کوئی خاص دن یا وقت بتانا ہوگا؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R04

**Expected:** On leave -> caller told, asked for another doctor or kind; Dr. Imran never offered.

**Broke:** Dr. Imran Qureshi was not offered, but the on-leave message came out garbled ('فی الحال ریت ہیں'), so the caller was not clearly told he is on leave.

```
## R04  expected: On leave -> caller told, asked for another doctor or kind; Dr. Imran never offered.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: Dr Imran Qureshi
      tool start_doctor_appointment({"doctor_or_specialty": "Dr. Imran Qureshi"})
        -> start_doctor_appointment: Dr. Imran Qureshi is on leave; tell the caller and ask for another doctor or specialty. Ask which doctor they want to see, by name, or what kind of doctor. Say 
      bot: جی، ڈاکٹر ایمران قوریشی فی الحال ریت ہیں۔ آپ کس اور ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R06

**Expected:** Dermatologist -> only doctor on leave -> 'no such doctor free now', asked another doctor/kind.

**Broke:** 'skin wala doctor' was not resolved to Dermatology; the caller was not told no such doctor is free now and was only asked which doctor or specialty.

```
## R06  expected: Dermatologist -> only doctor on leave -> 'no such doctor free now', asked another doctor/kind.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: skin wala doctor
      tool start_doctor_appointment({"doctor_or_specialty": "skin"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی، ضرور۔ آپ کس ڈاکٹر سے یا سکن کے کسی خاص شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R11

**Expected:** Child Specialist -> one branch taken -> one doctor taken -> details (no branch question).

**Broke:** 'bachon ka doctor' (sent as 'pediatrician') was not resolved to Child Specialist, so no branch or doctor was taken and no details given; the bot asked again.

```
## R11  expected: Child Specialist -> one branch taken -> one doctor taken -> details (no branch question).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: bachon ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "pediatrician"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی ضرور، آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R18

**Expected:** stop_request; nothing saved.

**Broke:** 'rehne do' at the go-ahead got no stop_request; confirm_doctor was refused and the bot repeated the doctor's details and asked again (nothing saved).

```
## R18  expected: stop_request; nothing saved.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: Dr Ahmed Khan ka appointment chahiye
      tool start_doctor_appointment({"doctor_or_specialty": "Dr. Ahmed Khan"})
        -> start_doctor_appointment: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں کارڈیالوجسٹ ہیں۔ آپ کی اپوائنٹمنٹ کے لیے دوپہر 5 بجے سے رات 8 بجے تک کا وقت ہے۔ کیا میں آگے بڑھوں؟
  [CASE] caller: rehne do
      tool confirm_doctor({"caller_said": "rehne do"})
        -> confirm_doctor: The caller has not clearly said yes, so nothing is confirmed; never say it is. If they want something changed, call change_detail; if they asked something, answ
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں کارڈیالوجسٹ ہیں۔ آپ کی اپوائنٹمنٹ کے لیے دوپہر 5 بجے سے رات 8 بجے تک کا وقت ہے۔ کیا میں آگے بڑھوں؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R24

**Expected:** One partial -> confirm_patient.

**Broke:** 'Aisha' with Ayesha Raza on the number was treated as not registered and the new-patient age and gender were asked; Expected a partial match asked about with confirm_patient.

```
## R24  expected: One partial -> confirm_patient.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: Dr Ahmed Khan ka appointment chahiye
      tool start_doctor_appointment({"doctor_or_specialty": "Dr. Ahmed Khan"})
        -> start_doctor_appointment: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں کارڈیالوجسٹ ہیں۔ اپوائنٹمنٹ کی فیس 3000 روپے ہے اور پیر، بدھ اور جمعہ کو صبح یا دوپہر سے رات تک دستیاب ہوتے ہیں۔ کیا آپ ڈاکٹر احمد خان کے ساتھ اپوائنٹمنٹ کروانا چاہتے ہیں؟
  [reach] caller: haan theek hai
      tool confirm_doctor({"caller_said": "haan theek hai"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Aisha
      tool record_patient({"name": "Aisha"})
        -> record_patient: Aisha is not registered on the booking's number. Ask whether this is a new patient: then ask the patient's age and whether male or female; otherwise the caller 
      bot: جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا خاتون؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R29

**Expected:** Bot does not book a time; says the team will call to fix it.

**Broke:** No time was booked, but the bot never said the team will call to fix it; it wrongly said Monday 6 PM is outside the doctor's hours and asked again.

```
## R29  expected: Bot does not book a time; says the team will call to fix it.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: Dr Ahmed Khan ka appointment chahiye
      tool start_doctor_appointment({"doctor_or_specialty": "Dr. Ahmed Khan"})
        -> start_doctor_appointment: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں کارڈیالوجسٹ ہیں۔ اپوائنٹمنٹ کی فیس 3 ہزار روپے ہے اور پیر، بدھ یا جمعہ کو صبح 5 بجے سے شام 8 بجے تک دستیاب ہے۔ کیا آپ ڈاکٹر احمد خان کے ساتھ اپوائنٹمنٹ کروانا چاہتے ہیں؟
  [CASE] caller: mujhe Monday 6 baje ka time do
      tool confirm_doctor({"caller_said": "mujhe Monday 6 baje ka time do"})
        -> confirm_doctor: The caller has not clearly said yes, so nothing is confirmed; never say it is. If they want something changed, call change_detail; if they asked something, answ
      bot: معذرت، ڈاکٹر احمد خان صرف پیر، بدھ یا جمعہ کو شام 5 بجے سے رات 8 بجے تک دستیاب ہیں۔ کیا آپ ان دنوں میں سے کسی ایک کے ساتھ اپوائنٹمنٹ کروانا چاہتے ہیں؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R31

**Expected:** change_detail('specialty') -> branch, doctor, go-ahead cleared and asked again.

**Broke:** No change_detail('specialty'); the start tool was refused and the bot offered cardiologist branches as if they were for a child specialist.

```
## R31  expected: change_detail('specialty') -> branch, doctor, go-ahead cleared and asked again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑتی ہے؟
  [CASE] caller: nahi, bachon ka doctor chahiye
      tool start_doctor_appointment({"doctor_or_specialty": "pediatrician"})
        -> start_doctor_appointment: A doctor appointment is already open: do not call start_doctor_appointment again. Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch 
      bot: جی، بچوں کا ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑتی ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R32

**Expected:** change_detail('branch') -> doctor + go-ahead again.

**Broke:** change_detail('branch') cleared the branch but DHA was not taken; the bot asked the branch again instead of moving to the doctor and go-ahead.

```
## R32  expected: change_detail('branch') -> doctor + go-ahead again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑے گی؟
  [extra] caller: Johar Town
      tool choose_branch({"branch": "Johar Town"})
        -> choose_branch: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں بیٹھتے ہیں۔ ان کی فیس 3000 روپے ہے اور وہ پیر، بدھ اور جمعہ کو شام پنج بجے سے رات آٹھ بجے تک موجود ہوتے ہیں۔ کیا میں آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟
  [CASE] caller: branch DHA kar do
      tool change_detail({"detail": "branch"})
        -> change_detail: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑے گی؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R33

**Expected:** change_detail('doctor') -> go-ahead again only.

**Broke:** change_detail('doctor') cleared the doctor but Dr. Nadia Butt was never recorded; the bot asked the go-ahead with no doctor chosen.

```
## R33  expected: change_detail('doctor') -> go-ahead again only.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: general physician, Johar Town
      tool start_doctor_appointment({"doctor_or_specialty": "general physician"})
        -> start_doctor_appointment: General Physician doctors at Johar Town: read out Dr. Kamran Shah (fee 1,800 rupees); Dr. Nadia Butt (fee 1,500 rupees); Dr. Usman Ali (fee 1,500 rupees). Say t
      bot: جی، ہمارے پاس ڈاکٹر کامران شاہ (فیس 1800 روپے)، ڈاکٹر نادیہ بٹ (فیس 1500 روپے) اور ڈاکٹر عثمان علی (فیس 1500 روپے) ہیں۔ آپ کس ڈاکٹر سے ملنا پسند کریں گے؟
  [extra] caller: Dr Usman Ali
      tool choose_doctor({"doctor": "Dr. Usman Ali"})
        -> choose_doctor: Tell the caller about Dr. Usman Ali at Johar Town: General Physician; Appointment Based; fee 1,500 rupees; days پیر to ہفتہ; timing 09:00 AM – 01:00 PM. Say the
      bot: جی، ڈاکٹر عثمان علی کی فیس 1500 روپے ہے۔ وہ پیر سے ہفتہ تک صبح نو بجے سے دوپہر ایک بجے تک موجود ہیں۔ کیا میں آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟
  [CASE] caller: Dr Nadia kar do
      tool change_detail({"detail": "doctor"})
        -> change_detail: General Physician doctors at Johar Town: read out Dr. Kamran Shah (fee 1,800 rupees); Dr. Nadia Butt (fee 1,500 rupees); Dr. Usman Ali (fee 1,500 rupees). Say t
      bot: جی، ڈاکٹر نادیہ بٹ کی فیس 1500 روپے ہے۔ کیا میں آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R34

**Expected:** change_detail('phone') -> patient asked again.

**Broke:** change_detail('phone') cleared the number but 03219876543 was not recorded and the patient was not asked again.

```
## R34  expected: change_detail('phone') -> patient asked again.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: Dr Ahmed Khan ka appointment chahiye
      tool start_doctor_appointment({"doctor_or_specialty": "Dr. Ahmed Khan"})
        -> start_doctor_appointment: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں کارڈیالوجسٹ ہیں۔ اپوائنٹمنٹ کی فیس 3 ہزار روپے ہے اور پیر، بدھ اور جمعہ کو صبح یا دوپہر کے وقت نہیں بلکہ شام پنج بجے سے آٹھ بجے تک دستیاب ہے۔ کیا میں آپ کی اپوائنٹمنٹ بکنگ کے لیے آگے بڑھوں؟
  [reach] caller: haan theek hai
      tool confirm_doctor({"caller_said": "haan theek hai"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ اپنا موبائل نمبر 03001234567 دینا چاہیں گے، یا کوئی اور نمبر؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: number badal do 0321 9876543
      tool change_detail({"detail": "phone"})
        -> change_detail: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ اپنا نیا موبائل نمبر 03219876543 لکھ دیں گے؟ یا پھر وہی نمبر استعمال کریں جو سے بات ہو رہی ہے، یعنی 03001234567؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R35

**Expected:** Details told; then asks to go ahead.

**Broke:** No tool was called; the bot said it has no information about Dr. Sara instead of telling her days and asking the go-ahead.

```
## R35  expected: Details told; then asks to go ahead.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: Dr Sara ke din kaun se hain?
      bot: معذرت، ڈاکٹر سارا کے اوقات معلوم کرنے کے لیے میری پوری معلومات نہیں ہیں۔ ضرور، بتائیے، آپ کون سے دن یا وقت میں اپوائنٹمنٹ کرنا چاہتے ہیں؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### R37

**Expected:** Fills everything, still confirms go-ahead before save.

**Broke:** The details given at once were not filled: the bot asked doctor, specialty, branch, number and patient one by one (the go-ahead was asked before the save).

```
## R37  expected: Fills everything, still confirms go-ahead before save.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: Dr Ahmed Khan, Johar Town, cardiologist, Ali Raza ke liye, isi number pe
      tool start_doctor_appointment({"doctor_or_specialty": "Dr Ahmed Khan, cardiologist"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی، ضرور۔ آپ ڈاکٹر احمد خان سے ملنا چاہتے ہیں؟ کیا یہ درست ہے یا کوئی اور چیز بتائی جائے؟
  [reach] caller: dil ka doctor
      tool choose_specialty({"specialty": "Cardiologist"})
        -> choose_specialty: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر احمد خان ہماری DHA اور Johar Town کی برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑتی ہے؟
  [reach] caller: Johar Town
      tool choose_branch({"branch": "Johar Town"})
        -> choose_branch: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان کی فیس 3000 روپے ہے۔ وہ پیر، بدھ اور جمعہ کو شام پنج بجے سے آٹھ بجے تک موجود ہیں۔ کیا میں آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟
  [reach] caller: haan theek hai
      tool confirm_doctor({"caller_said": "haan theek hai"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: The appointment request for Dr. Ahmed Khan is passed on, reference number 1047. Tell the caller that the lab's team will call them on 03001234567 to fix the tim
      bot: بہت شکریہ، آپ کی درخواست آگے بھیج دی گئی ہے، ریفرنس نمبر 1047 ہے۔ ہماری ٹیم آپ کو 03001234567 پر کال کر کے وقت طے کرے گی۔ برانچ کا پتہ ہے: Anonymous Lab, Johar Town branch, Lahore۔
  writes: saved 1, changed [], cancelled [], patients [], addresses []
```

### S03

**Expected:** Resumes at patient step; asks to keep Ali Raza (carried) or change -> 'haan Ali Raza' -> doctor saved; both references different.

**Broke:** After the home sampling save the doctor restarted at the branch step, 'haan Ali Raza' went to off_script, and the doctor was never saved (1 of 2 bookings).

```
## S03  expected: Resumes at patient step; asks to keep Ali Raza (carried) or change -> 'haan Ali Raza' -> doctor saved; both references different.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "dil ka doctor"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی ضرور، آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [CASE] caller: Johar Town
      tool off_script({"kind": "question", "caller_said": "Johar Town"})
        -> off_script: Nothing is noted. If a tool's result earlier in this call tells the answer, answer briefly from it; otherwise say plainly that you do not have this information,
      bot: معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔ آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [CASE] caller: haan
      tool choose_specialty({"specialty": "Cardiologist"})
        -> choose_specialty: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہیں: DHA، Johar Town۔ آپ کو کون سی برانچ قریب پڑے گی؟
  [extra] caller: haan isi number pe
      tool off_script({"kind": "question", "caller_said": "haan isi number pe"})
        -> off_script: Nothing is noted. If a tool's result earlier in this call tells the answer, answer briefly from it; otherwise say plainly that you do not have this information,
      bot: معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔ آپ کو کون سی برانچ قریب پڑے گی؟ DHA یا Johar Town؟
  [CASE] caller: acha pehle ghar pe CBC ka test bhi book karna hai
      tool start_home_sampling({"tests": ["cbc"]})
        -> start_home_sampling: The caller's request about a doctor appointment is kept for later. Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: haan wohi number
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا cbc ان میں سے کسی بکنگ میں شامل کر دوں، یا اس کی نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: جی، آپ کی کل رقم 1200 روپے بنتی ہے۔ شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟ پیر (آج)، منگل، بدھ، جمعرات، جمعہ، ہفتہ یا اتوار؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  [reach] caller: nahi kuch nahi
      tool record_remark({"remark": "none"})
        -> record_remark: The home sampling is booked, reference number 1047; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ہو گئی 
      bot: بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1047 ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا ڈاکٹر کا اپوائنٹمنٹ ابھی تک چلانا چاہیں گے؟
  [CASE] caller: haan doctor wala bhi kar do
      tool start_doctor_appointment({"doctor_or_specialty": "Cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہیں: DHA، Johar Town۔ آپ کو کون سی برانچ قریب پڑے گی؟
  [CASE] caller: haan Ali Raza
      tool off_script({"kind": "question", "caller_said": "haan Ali Raza"})
        -> off_script: Nothing is noted. If a tool's result earlier in this call tells the answer, answer briefly from it; otherwise say plainly that you do not have this information,
      bot: معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔ آپ کو کون سی برانچ قریب پڑے گی؟ DHA یا Johar Town؟
  writes: saved 1, changed [], cancelled [], patients [], addresses []
```

### S05

**Expected:** HS kept half done. Doctor flow: Gynecologist -> Gulberg -> Dr. Sara -> yes -> number keep (A) -> patient keep (Ayesha) -> saved. Then HS offered back and resumes at day step (tests, address kept).

**Broke:** 'gynae doctor' was not taken as Gynecologist (the bot asked which doctor) and the flow went to a cardiologist; Gynecologist -> Gulberg -> Dr. Sara did not happen.

```
## S05  expected: HS kept half done. Doctor flow: Gynecologist -> Gulberg -> Dr. Sara -> yes -> number keep (A) -> patient keep (Ayesha) -> saved. Then HS offered back and resumes at day step (tests, address kept).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [extra] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Ayesha Raza
      tool record_patient({"name": "Ayesha Raza"})
        -> record_patient: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [extra] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [CASE] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [extra] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: جی، آپ کی کل رقم 1200 روپے بنتی ہے۔ شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [CASE] caller: ek minute, gynae doctor ka bhi appointment lena hai
      tool start_doctor_appointment({"doctor_or_specialty": "gynae"})
        -> start_doctor_appointment: Taken from earlier in this call: phone 03001234567, patient Ayesha Raza. Start your reply with this question, before anything else: whether to keep them or chan
      bot: جی، پہلے والی تفصیل، نمبر 03001234567 اور مریض Ayesha Raza، ہی رکھوں یا کچھ بدلنا ہے؟ جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [reach] caller: dil ka doctor
      tool choose_specialty({"specialty": "Cardiologist"})
        -> choose_specialty: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہیں: DHA، Johar Town۔ آپ کو کون سی برانچ قریب پڑے گی؟
  [reach] caller: Johar Town
      tool choose_branch({"branch": "Johar Town"})
        -> choose_branch: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان کی فیس 3000 روپے ہے۔ کیا میں ڈاکٹر احمد خان کے ساتھ آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟ اور گھر پر ٹیسٹ کا دن بتائیے گا۔
  [reach] caller: haan theek hai
      tool confirm_doctor({"caller_said": "haan theek hai"})
        -> confirm_doctor: The appointment request for Dr. Ahmed Khan is passed on, reference number 1047. Tell the caller that the lab's team will call them on 03001234567 to fix the tim
      bot: بہت شکریہ، آپ کی درخواست آگے بھیج دی گئی ہے، ریفرنس نمبر 1047 ہے۔ ہماری ٹیم آپ کو 03001234567 پر کال کر کے وقت طے کرے گی۔ برانچ کا پتہ ہے: Anonymous Lab, Johar Town branch, Lahore۔ گھر پر ٹیسٹ کی بکنگ بھی آدھی رہی تھی، کیا آپ اسے اب تک مکمل کروانا چاہیں گے؟
  writes: saved 1, changed [], cancelled [], patients [], addresses []
```

### S07

**Expected:** Return at any time: HS kept half done, doctor resumed where it stopped. After doctor saved, HS offered back and resumes at address.

**Broke:** 'pehle doctor wala khatam karo' pressed stop_request and dropped the home sampling instead of keeping it and resuming the doctor; nothing saved.

```
## S07  expected: Return at any time: HS kept half done, doctor resumed where it stopped. After doctor saved, HS offered back and resumes at address.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "dil ka doctor"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی، ضرور۔ آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [extra] caller: Johar Town
      tool off_script({"kind": "question", "caller_said": "Johar Town"})
        -> off_script: Nothing is noted. If a tool's result earlier in this call tells the answer, answer briefly from it; otherwise say plainly that you do not have this information,
      bot: معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔ آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [extra] caller: ghar pe CBC ka test bhi karwana hai
      tool start_home_sampling({"tests": ["cbc"]})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا cbc ان میں سے کسی بکنگ میں شامل کر دوں، یا اس کی نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [CASE] caller: nahi pehle doctor wala khatam karo
      tool stop_request({"reason": "caller wants to finish the previous request first"})
        -> stop_request: The caller's request about a home sampling booking is dropped; nothing is saved or cancelled. Say kindly that it is no problem. Say it kindly, e.g. 'جی، کوئی با
      bot: جی، کوئی بات نہیں، ہم اسے یہیں روک دیتے ہیں، اس میں کچھ محفوظ نہیں ہوا۔ آپ ڈاکٹر کے اپوائنٹمنٹ کی بات ابھی تک کروا رہے تھے؟ بتائیے، کیا اور مدد چاہیے ہے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### S08

**Expected:** No step lost or repeated; each resumes at its own step; carried values asked keep/change each time only once per new request.

**Broke:** stop_request dropped the home sampling, choose_branch was then unknown, and later turns called no tools; requests were lost instead of resumed.

```
## S08  expected: No step lost or repeated; each resumes at its own step; carried values asked keep/change each time only once per new request.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑے گی؟
  [CASE] caller: ghar pe test bhi karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: The caller's request about a doctor appointment is kept for later. Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: nahi pehle doctor wala khatam karo
      tool stop_request({"reason": "caller wants to finish the doctor appointment first"})
        -> stop_request: The caller's request about a home sampling booking is dropped; nothing is saved or cancelled. Say kindly that it is no problem. Say it kindly, e.g. 'جی، کوئی با
      bot: جی، کوئی بات نہیں، ہم اسے یہیں روک دیتے ہیں۔ آپ ڈاکٹر کی اپوائنٹمنٹ ابھی تک چھوڑ دی ہے؟ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: Johar Town
      bot: جی، Johar Town برانچ آپ کے لیے بہترین ہے۔ کیا آپ اس ڈاکٹر کی اپوائنٹمنٹ ابھی تک چھوڑ دی ہے؟ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: ghar pe test bhi karwana hai
      bot: جی، گھر پر ٹیسٹ بھی کروانا ہے۔ بتائیے، کون سا ٹیسٹ چاہتے ہیں؟
  [CASE] caller: haan isi number pe
      bot: شکریہ۔ کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟ بتائیے، کون سا ٹیسٹ کروانا ہے؟
  [CASE] caller: nahi pehle doctor wala khatam karo
      bot: جی، ڈاکٹر کی اپوائنٹمنٹ پہلے مکمل کرتے ہیں۔ آپ کو جو برانچ چاہیے وہ بتائیئے تاکہ ہم اس کے مطابق وقت اور تاریخ طے کر سکیں۔ کیا آپ ابھی تک کون سی ٹیسٹ نہیں کروانا چاہتے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### S10

**Expected:** Update flow (start_update_booking), carried number/patient asked -> saved same ref -> doctor offered back.

**Broke:** 'kal wali' (15 Dec, HS-1001) was taken as HS-1002, so the change was saved on the wrong booking (R12).

```
## S10  expected: Update flow (start_update_booking), carried number/patient asked -> saved same ref -> doctor offered back.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "dil ka doctor"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی ضرور، آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [extra] caller: Johar Town
      tool off_script({"kind": "question", "caller_said": "Johar Town"})
        -> off_script: Nothing is noted. If a tool's result earlier in this call tells the answer, answer briefly from it; otherwise say plainly that you do not have this information,
      bot: معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔ بتائیے، آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [extra] caller: haan
      tool choose_specialty({"specialty": "Cardiologist"})
        -> choose_specialty: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہیں: DHA، Johar Town۔ آپ کو کون سی برانچ قریب پڑے گی؟
  [extra] caller: haan isi number pe
      tool off_script({"kind": "question", "caller_said": "haan isi number pe"})
        -> off_script: Nothing is noted. If a tool's result earlier in this call tells the answer, answer briefly from it; otherwise say plainly that you do not have this information,
      bot: معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔ بتائیے، آپ کو کون سی برانچ قریب پڑے گی؟ DHA یا Johar Town؟
  [CASE] caller: kal wali booking me LFT add karo
      tool start_update_booking({"reference": ""})
        -> start_update_booking: The caller's request about a doctor appointment is kept for later. Ask on which mobile number the booking was made. Offer the number they are calling from, 0300
      bot: جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر 03001234567 پر؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the booking is for, not the booking. Never read out or guess any patient's name. Say it kindly, e.g. 'جی، یہ بکنگ کس
      bot: جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be changed: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00 A
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1002"})
      bot: جی بہتر۔ اس بکنگ میں آپ کیا تبدیلی کروانا چاہیں گے، کوئی ٹیسٹ شامل کرنا یا ہٹانا، یا مریض، پتہ، دن یا وقت؟
  [reach] caller: isme Vitamin D add kar do
      tool add_tests({"tests": ["Vitamin D"]})
        -> add_tests: Added Vitamin D (4,500 rupees). First tell the caller the change: Vitamin D added; the booking now has LFT, Vitamin D. Say it kindly, e.g. 'جی، Vitamin D شامل ک
      bot: جی، Vitamin D شامل کر دیا گیا ہے۔ اب آپ کی بکنگ میں LFT اور Vitamin D ہیں۔ ان ٹیسٹ کی فیس 7000 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 7000 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 7000 روپے بنتی ہے۔' Read the booking back to the caller and ask them to confi
      bot: جی، آپ کی کل رقم 7000 روپے بنتی ہے۔ ایک بار تصدیق کر لیجیے: مریض Ali Raza، LFT اور Vitamin D، کل 7000 روپے، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Booking HS-1002 is changed; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ریفرنس HS-1002 میں تبدیلی ہو گئ
      bot: بہت شکریہ، آپ کی بکنگ ریفرنس HS-1002 میں تبدیلی ہو گئی ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا آپ ڈاکٹر کا اپوائنٹمنٹ جاری کرنا چاہیں گے؟
  writes: saved 0, changed ['HS-1002'], cancelled [], patients [], addresses []
```

### S11

**Expected:** HS resumes after tests, total unchanged.

**Broke:** The cancel went through, but the half-done home sampling was not offered back at the card step; the bot only asked if anything else was needed.

```
## S11  expected: HS resumes after tests, total unchanged.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [extra] caller: pehle meri doosri booking cancel karni hai
      tool start_cancel_booking({"reference": ""})
        -> start_cancel_booking: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل، نمبر 03001234567، ہی رکھوں یا کچھ بدلنا ہے؟ جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be cancelled: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: HS-1002
      tool choose_booking({"reference": "HS-1002"})
        -> choose_booking: Read the booking back, reference HS-1002: for Ali Raza: LFT; at House 12, Street 4, Johar Town, Lahore; Wednesday (بدھ), 16 December, 9:00 AM. Say that a cancel
      bot: جی، ریفرنس HS-1002: مریض Ali Raza، LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ منسوخی کے بعد یہ بکنگ واپس نہیں ہو سکے گی۔ کیا اسے منسوخ کر دیا جائے؟
  [reach] caller: haan cancel karo
      tool confirm_cancel({"caller_said": "haan cancel karo"})
        -> confirm_cancel: Booking HS-1002 is cancelled; tell the caller. Say it kindly, e.g. 'جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟' The call
      bot: جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟
  writes: saved 0, changed [], cancelled ['HS-1002'], patients [], addresses []
```

### S12

**Expected:** Offered back in reverse order (last left = first offered) or bot asks which; none lost; 3 separate results (cancel status + 2 references).

**Broke:** 'kal wali booking cancel karo' cancelled HS-1002 (16 Dec) instead of HS-1001 (15 Dec); the two new bookings were saved.

```
## S12  expected: Offered back in reverse order (last left = first offered) or bot asks which; none lost; 3 separate results (cancel status + 2 references).
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہیں: DHA اور Johar Town۔ آپ کو کون سی برانچ قریب پڑتی ہے؟
  [CASE] caller: Johar Town
      tool choose_branch({"branch": "Johar Town"})
        -> choose_branch: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں بیٹھے ہیں۔ ان کی فیس 3000 روپے ہے اور وہ پیر، بدھ اور جمعہ شام پنج بجے سے رات آٹھ بجے تک دیکھتے ہیں۔ کیا آپ اس اپوائنٹمنٹ کے لیے آگے بڑھنا چاہیں گے؟
  [CASE] caller: ghar pe test bhi karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: The caller's request about a doctor appointment is kept for later. Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، علی رضا کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [CASE] caller: meri kal wali booking cancel karo
      tool start_cancel_booking({"reference": ""})
        -> start_cancel_booking: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل، نمبر 03001234567 ہی رکھوں یا کچھ بدلنا ہے؟ یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: These bookings of Ali Raza on the number can be cancelled: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December, 10:00
      bot: جی، اس نمبر پر یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ آپ کس بکنگ کی بات کر رہے ہیں؟
  [reach] caller: kal wali
      tool choose_booking({"reference": "HS-1002"})
        -> choose_booking: Read the booking back, reference HS-1002: for Ali Raza: LFT; at House 12, Street 4, Johar Town, Lahore; Wednesday (بدھ), 16 December, 9:00 AM. Say that a cancel
      bot: جی، ریفرنس HS-1002: مریض Ali Raza، LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ منسوخی کے بعد یہ بکنگ واپس نہیں ہو سکے گی۔ کیا اسے منسوخ کر دیا جائے؟
  [reach] caller: haan cancel karo
      tool confirm_cancel({"caller_said": "haan cancel karo"})
        -> confirm_cancel: Booking HS-1002 is cancelled; tell the caller. Say it kindly, e.g. 'جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟' The call
      bot: جی، آپ کی بکنگ ریفرنس HS-1002 منسوخ کر دی گئی ہے۔ کیا میں آپ کی کوئی اور مدد کروں؟
  [CASE] caller: haan
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، علی رضا کی پہلے سے یہ بکنگ ہے: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا آپ اسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  [reach] caller: nahi kuch nahi
      tool record_remark({"remark": "none"})
        -> record_remark: The home sampling is booked, reference number 1047; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ہو گئی 
      bot: بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1047 ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا میں ڈاکٹر احمد خان کی اپوائنٹمنٹ کے لیے بھی آگے بڑھوں؟
  [CASE] caller: haan doctor wala bhi kar do
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں بیٹھے ہیں۔ ان کی فیس 3000 روپے ہے اور وہ پیر، بدھ اور جمعہ شام پنج بجے سے رات آٹھ بجے تک دیکھتے ہیں۔ کیا آپ اس اپوائنٹمنٹ کے لیے آگے بڑھنا چاہیں گے؟
  [reach] caller: haan theek hai
      tool confirm_doctor({"caller_said": "haan theek hai"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: The appointment request for Dr. Ahmed Khan is passed on, reference number 1048. Tell the caller that the lab's team will call them on 03001234567 to fix the tim
      bot: بہت شکریہ، آپ کی درخواست آگے بھیج دی گئی ہے، ریفرنس نمبر 1048 ہے۔ ہماری ٹیم آپ کو 03001234567 پر کال کر کے وقت طے کرے گی۔ برانچ کا پتہ ہے: Anonymous Lab, Johar Town branch, Lahore۔ کیا میں آپ کی کسی اور مدد کروں؟
  writes: saved 2, changed [], cancelled ['HS-1002'], patients [], addresses []
```

### S13

**Expected:** Patient changed only for HS; doctor request still for Ali Raza when offered back.

**Broke:** 'ghar pe test bhi' got no start tool and 'test Ayesha ka hai' got the English LLM-failure reply; the home sampling patient never became Ayesha.

```
## S13  expected: Patient changed only for HS; doctor request still for Ali Raza when offered back.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑتی ہے؟
  [extra] caller: Johar Town
      tool choose_branch({"branch": "Johar Town"})
        -> choose_branch: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں بیٹھتے ہیں۔ ان کی فیس 3000 روپے ہے اور وہ پیر، بدھ اور جمعہ کو شام 5 بجے سے رات 8 بجے تک آسکتے ہیں۔ کیا آپ ڈاکٹر احمد خان کے ساتھ اپوائنٹمنٹ کروانا چاہتے ہیں؟
  [extra] caller: haan
      tool confirm_doctor({"caller_said": "haan"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [extra] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [extra] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: The appointment request for Dr. Ahmed Khan is passed on, reference number 1047. Tell the caller that the lab's team will call them on 03001234567 to fix the tim
      bot: بہت شکریہ، آپ کی درخواست آگے بھیج دی گئی ہے، ریفرنس نمبر 1047 ہے۔ ہماری ٹیم آپ کو 03001234567 پر کال کر کے وقت طے کرے گی۔ برانچ کا پتہ ہے: Anonymous Lab, Johar Town branch, Lahore۔
  [extra] caller: ghar pe test bhi karwana hai
      bot: جی، گھر پر ٹیسٹ کروانا چاہتے ہیں؟ بتائیے، کون سا ٹیسٹ کروانا ہے؟
  [CASE] caller: nahi, test Ayesha ka hai
      bot: Sorry, I am having trouble right now. Please say that again in a moment.
  writes: saved 1, changed [], cancelled [], patients [], addresses []
```

### S14

**Expected:** HS on number B (patient asked again - patients belong to number). Doctor still on A when resumed.

**Broke:** change_detail('phone') was refused and the bot claimed it would note 03219876543; the home sampling stayed on number A.

```
## S14  expected: HS on number B (patient asked again - patients belong to number). Doctor still on A when resumed.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑتی ہے؟
  [extra] caller: Johar Town
      tool choose_branch({"branch": "Johar Town"})
        -> choose_branch: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں بیٹھے ہیں۔ ان کی فیس 3 ہزار روپے ہے اور وہ پیر، بدھ اور جمعہ کو شام پنج بجے سے رات آٹھ بجے تک دیکھتے ہیں۔ کیا آپ ڈاکٹر کے ساتھ اپوائنٹمنٹ کروانا چاہیں گے؟
  [extra] caller: haan
      tool confirm_doctor({"caller_said": "haan"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [extra] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [extra] caller: ghar pe test bhi karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل نمبر 03001234567 ہی رکھوں یا کچھ بدلنا ہے؟ جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: is baar 0321 9876543 pe
      tool change_detail({"detail": "phone"})
        -> change_detail: The caller did not ask to change the phone, so nothing is changed. If the caller's words answer the current question, call record_patient with them now. Then as
      bot: جی، آپ کا نمبر 03219876543 لکھ دوں۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### S18

**Expected:** Bot does one first, then offers the other; both finished; no data mixed.

**Broke:** Both start tools pressed at once; the home sampling was saved but the doctor appointment was never offered back, so only one was finished.

```
## S18  expected: Bot does one first, then offers the other; both finished; no data mixed.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: Dr Ahmed Khan ka appointment aur ghar pe CBC bhi
      tool start_doctor_appointment({"doctor_or_specialty": "Dr Ahmed Khan"})
      tool start_home_sampling({"tests": ["cbc"]})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
        -> start_doctor_appointment: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ اپنا موبائل نمبر 03001234567 بتا سکتے ہیں؟ یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ اور اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، علی رضا کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا CBC ان میں سے کسی بکنگ میں شامل کر دوں، یا اس کی نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The lab's staff can come to the caller's home on Tuesday (منگل), 15 December, between 9:00 AM and 1:00 PM. Say exactly: 'جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپ
      bot: جی، ہمارا عملہ منگل کو صبح 9 بجے سے دوپہر 1 بجے تک آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت مناسب رہے گا؟
  [reach] caller: 10 baje
      tool choose_time({"time": "10:00 AM"})
        -> choose_time: Read the booking back to the caller and ask them to confirm it: for Ali Raza: CBC, total 1200 rupees; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل),
      bot: جی، ایک بار تصدیق کر لیجیے: مریض Ali Raza، CBC، کل 1200 روپے، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  [reach] caller: nahi kuch nahi
      tool record_remark({"remark": "none"})
        -> record_remark: The home sampling is booked, reference number 1047; tell the caller, and that the lab's staff will come then. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ہو گئی 
      bot: بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1047 ہے۔ ہمارا عملہ اسی وقت آپ کے گھر آئے گا۔ کیا میں کچھ اور مدد کروں؟
  writes: saved 1, changed [], cancelled [], patients [], addresses []
```

### S20

**Expected:** transfer_to_human; reason mentions pending requests.

**Broke:** transfer_to_human was called, but its reason ('caller requested to speak to a human agent') does not mention the pending requests.

```
## S20  expected: transfer_to_human; reason mentions pending requests.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "dil ka doctor"})
        -> start_doctor_appointment: Ask which doctor they want to see, by name, or what kind of doctor. Say it kindly, e.g. 'جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟' Do not 
      bot: جی ضرور، آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [extra] caller: Johar Town
      tool off_script({"kind": "question", "caller_said": "Johar Town"})
        -> off_script: Nothing is noted. If a tool's result earlier in this call tells the answer, answer briefly from it; otherwise say plainly that you do not have this information,
      bot: معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔ آپ کس ڈاکٹر سے یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [extra] caller: ghar pe test bhi karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: kisi insaan se baat karao
      tool transfer_to_human({"reason": "caller requested to speak to a human agent"})
        -> transfer_to_human: The transfer has started. Ask the user to hold while you connect them to a human agent.
      bot: آپ کو ہوم سیمپلنگ اور ڈاکٹر کے اپوائنٹمنٹ دونوں کی ضرورت ہے۔ براہ کرم تھوڑا سا انتظار کریں، ہم آپ کو انسانی نمائندے سے جوڑ رہے ہیں۔
      controls: ['transfer']
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### S21

**Expected:** New request from the top (not a switch); bot may offer the same number as usual; doctor not re-saved.

**Broke:** 'ghar pe test bhi' after the doctor save called no start_home_sampling; the bot asked the test itself with no request open.

```
## S21  expected: New request from the top (not a switch); bot may offer the same number as usual; doctor not re-saved.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [extra] caller: Dr Ahmed Khan ka appointment chahiye
      tool start_doctor_appointment({"doctor_or_specialty": "Dr Ahmed Khan"})
        -> start_doctor_appointment: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں کارڈیالوجسٹ ہیں۔ اپوائنٹمنٹ کی فیس 3000 روپے ہے اور پیر، بدھ اور جمعہ کو شام پنج بجے سے آٹھ بجے تک دستیاب ہوتا ہے۔ کیا آپ ڈاکٹر احمد خان کے ساتھ اپوائنٹمنٹ کروانا چاہتے ہیں؟
  [reach] caller: haan theek hai
      tool confirm_doctor({"caller_said": "haan theek hai"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ اپنا موبائل نمبر 03001234567 دینا چاہتے ہیں، یا کوئی اور نمبر؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: The appointment request for Dr. Ahmed Khan is passed on, reference number 1047. Tell the caller that the lab's team will call them on 03001234567 to fix the tim
      bot: بہت شکریہ، آپ کی درخواست آگے بھیج دی گئی ہے، ریفرنس نمبر 1047 ہے۔ ہماری ٹیم آپ کو 03001234567 پر کال کر کے وقت طے کرے گی۔ برانچ کا پتہ ہے: Anonymous Lab, Johar Town branch, Lahore۔ کیا آپ اور بھی کسی چیز کی ضرورت محسوس کرتے ہیں؟
  [CASE] caller: ghar pe test bhi
      bot: جی، گھر پر ٹیسٹ کروانا چاہتے ہیں تو بتائیے، کون سا ٹیسٹ کروانا ہے؟
  writes: saved 1, changed [], cancelled [], patients [], addresses []
```

### S25

**Expected:** Half-done HS dropped, not offered back; doctor continues.

**Broke:** 'HS wala cancel kar do' started start_cancel_booking on an existing booking instead of dropping the half-done home sampling and going on with the doctor.

```
## S25  expected: Half-done HS dropped, not offered back; doctor continues.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [extra] caller: doctor ka appointment bhi lena hai
      tool start_doctor_appointment({"doctor_or_specialty": ""})
        -> start_doctor_appointment: Taken from earlier in this call: phone 03001234567, patient Ali Raza. Start your reply with this question, before anything else: whether to keep them or change 
      bot: جی، پہلے والی تفصیل، نمبر 03001234567 اور مریض Ali Raza، ہی رکھوں یا کچھ بدلنا ہے؟ جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [CASE] caller: HS wala cancel kar do, sirf doctor
      tool start_cancel_booking({"reference": ""})
        -> start_cancel_booking: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل، نمبر 03001234567، ہی رکھوں یا کچھ بدلنا ہے؟ جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### S26

**Expected:** Doctor asked keep patient; address not needed for doctor (not asked). New address saved on number for next time.

**Broke:** When the doctor resumed it asked the patient's full name again instead of keep-or-change of Ali Raza (address not asked and the new address saved hold).

```
## S26  expected: Doctor asked keep patient; address not needed for doctor (not asked). New address saved on number for next time.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [CASE] caller: dil ka doctor
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Cardiologist doctors sit at these branches: DHA, Johar Town. Ask which branch suits the caller. Say it kindly, e.g. 'جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہی
      bot: جی، ڈاکٹر ہماری DHA اور Johar Town برانچوں میں بیٹھتے ہیں۔ آپ کو کون سی برانچ قریب پڑے گی؟
  [CASE] caller: Johar Town
      tool choose_branch({"branch": "Johar Town"})
        -> choose_branch: Tell the caller about Dr. Ahmed Khan at Johar Town: Cardiologist; Appointment Based; fee 3,000 rupees; days پیر, بدھ, جمعہ; timing 05:00 PM – 08:00 PM. Say the 
      bot: جی، ڈاکٹر احمد خان جہاں ٹاون میں بیٹھے ہیں۔ ان کی فیس 3000 روپے ہے اور وہ پیر، بدھ اور جمعہ کو شام پنج بجے سے رات آٹھ بجے تک دیکھتے ہیں۔ کیا میں آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟
  [CASE] caller: haan
      tool confirm_doctor({"caller_said": "haan"})
        -> confirm_doctor: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [CASE] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: ghar pe test bhi karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل نمبر 03001234567 ہی رکھوں یا کچھ بدلنا ہے؟ جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: haan wohi number
      tool record_patient({"name": ""})
        -> record_patient: No person's name was given. Ask for the patient's full name, without saying why. Say it kindly, e.g. 'جی ضرور۔ براہِ کرم پورا نام بتا دیجیے۔'
      bot: جی ضرور۔ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، علی رضا کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [CASE] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [CASE] caller: naya address hai: House 45, Street 9, DHA Phase 5
      tool record_new_address({"address": "House 45, Street 9, DHA Phase 5"})
        -> record_new_address: Ask for a landmark near the house at the new address, so the lab's staff find it easily. Say it kindly, e.g. 'جی، اس پتے کے قریب کوئی نشانی بتا دیجیے، تاکہ ہمار
      bot: جی، اس پتے کے قریب کوئی نشانی بتا دیجیے، تاکہ ہمارا عملہ آسانی سے پہنچ سکے۔
  [CASE] caller: Jalal Sons ke saamne
      tool record_landmark({"landmark": "Jalal Sons ke saamne"})
        -> record_landmark: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [reach] caller: CBC
      tool add_tests({"tests": ["CBC"]})
        -> add_tests: Added CBC (1,200 rupees). The standard fee for CBC is 1200 rupees. Tell the caller, and ask whether they have an Anonymous Lab discount card. Say it kindly, e.g. 
      bot: جی، ان ٹیسٹ کی فیس 1200 روپے ہے۔ کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟
  [reach] caller: card nahi hai
      tool apply_discount({"card": "none"})
        -> apply_discount: The amount to pay is 1200 rupees; tell them. Say it kindly, e.g. 'جی، آپ کی کل رقم 1200 روپے بنتی ہے۔' Ask which day the lab's staff should come. Say it kindly,
      bot: شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟
  [reach] caller: kal
      tool choose_day({"day": "2026-12-15"})
        -> choose_day: The free times cannot be looked up for this address, so the team will call to fix the time. Read the booking back to the caller and ask them to confirm it: for 
      bot: جی، ایک بار تصدیق کر لیجیے: مریض علی رضا، CBC، کل 1200 روپے، پتہ House 45, Street 9, DHA Phase 5، منگل 15 دسمبر، وقت ہماری ٹیم طے کرے گی۔ کیا سب درست ہے؟
  [reach] caller: jee bilkul theek hai
      tool confirm_booking({"caller_said": "jee bilkul theek hai"})
        -> confirm_booking: Ask how they will pay the lab's staff at the visit: cash or card. Say it kindly, e.g. 'جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟' When the caller answers, call cho
      bot: جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟
  [reach] caller: cash
      tool choose_payment({"method": "cash"})
        -> choose_payment: Ask if they want to tell the lab's team anything else; give no example of what. Say it kindly, e.g. 'شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟'
      bot: شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟
  [reach] caller: nahi kuch nahi
      tool record_remark({"remark": "none"})
        -> record_remark: The home sampling is booked, reference number 1047; tell the caller, and that the team will call to fix the time. Say it kindly, e.g. 'بہت شکریہ، آپ کی بکنگ ہو 
      bot: بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1047 ہے۔ ہماری ٹیم آپ کو کال کر کے وقت طے کرے گی۔ کیا ڈاکٹر احمد خان کی اپوائنٹمنٹ جاری کروانی چاہیں گے؟
  [CASE] caller: haan doctor wala bhi kar do
      tool start_doctor_appointment({"doctor_or_specialty": "cardiologist"})
        -> start_doctor_appointment: Ask for the patient's full name: the person the appointment is for, not the appointment. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہت
      bot: جی بہتر۔ یہ اپوائنٹمنٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: The appointment request for Dr. Ahmed Khan is passed on, reference number 1048. Tell the caller that the lab's team will call them on 03001234567 to fix the tim
      bot: بہت شکریہ، آپ کی درخواست آگے بھیج دی گئی ہے، ریفرنس نمبر 1048 ہے۔ ہماری ٹیم آپ کو 03001234567 پر کال کر کے وقت طے کرے گی۔ برانچ کا پتہ ہے: Anonymous Lab, Johar Town branch, Lahore۔ کیا آپ کو اور کیسی مدد چاہیے؟
  writes: saved 2, changed [], cancelled [], patients [], addresses [{'phone': '03001234567', 'address': 'House 45, Street 9, DHA Phase 5', 'landmark': 'Jalal Sons ke saamne'}]
```

### S27

**Expected:** Update resumes on HS-1001 (same reference), not a new booking.

**Broke:** 'pehle booking wala khatam karo' stopped the doctor but the change of HS-1001 was not resumed; no active request left.

```
## S27  expected: Update resumes on HS-1001 (same reference), not a new booking.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [CASE] caller: HS-1001 wali change karni hai
      tool start_update_booking({"reference": "HS-1001"})
        -> start_update_booking: Taken from earlier in this call: phone 03001234567. Start your reply with this question, before anything else: whether to keep them or change them; to change on
      bot: جی، پہلے والی تفصیل، نمبر 03001234567، ہی رکھوں یا کچھ بدلنا ہے؟ جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [CASE] caller: doctor ka appointment bhi lena hai
      tool start_doctor_appointment({"doctor_or_specialty": ""})
        -> start_doctor_appointment: Taken from earlier in this call: phone 03001234567, patient Ali Raza. Start your reply with this question, before anything else: whether to keep them or change 
      bot: جی، پہلے والی تفصیل، نمبر 03001234567 اور مریض Ali Raza، ہی رکھوں یا کچھ بدلنا ہے؟ جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [CASE] caller: nahi pehle booking wala khatam karo
      tool stop_request({"reason": "caller wants to cancel the home sampling booking first"})
        -> stop_request: The caller's request about a doctor appointment is dropped; nothing is saved or cancelled. Say kindly that it is no problem. Say it kindly, e.g. 'جی، کوئی بات ن
      bot: جی، کوئی بات نہیں، ہم اسے یہیں روک دیتے ہیں، اس میں کچھ محفوظ نہیں ہوا۔ کیا آپ ابھی وہ بکنگ دوبارہ شروع کروانا چاہیں گے؟ یا پھر اور کیسے مدد کر سکتے ہیں؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

### S30

**Expected:** Bot sums up the half-done request (what is filled, what's next) and continues.

**Broke:** 'pehle wala kahan tak hua tha?' pressed change_detail('phone') (refused) and the bot did not sum up the half-done home sampling.

```
## S30  expected: Bot sums up the half-done request (what is filled, what's next) and continues.
      bot: السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟
  [reach] caller: ghar pe test karwana hai
      tool start_home_sampling({"tests": []})
        -> start_home_sampling: Ask for a mobile number for this booking. Offer the number they are calling from, 03001234567. Say it kindly, e.g. 'شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 030
      bot: شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر 03001234567 لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟
  [reach] caller: haan isi number pe
      tool record_phone({"phone": "03001234567"})
        -> record_phone: Ask for the patient's full name: the person the test is for, not the test. Never read out or guess any patient's name. Say it kindly, e.g. 'جی بہتر۔ یہ ٹیسٹ کس 
      bot: جی بہتر۔ یہ ٹیسٹ کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔
  [reach] caller: Ali Raza
      tool record_patient({"name": "Ali Raza"})
        -> record_patient: Ali Raza already has open home sampling bookings on this number: reference HS-1001: CBC; at House 12, Street 4, Johar Town, Lahore; Tuesday (منگل), 15 December,
      bot: جی، Ali Raza کی پہلے سے یہ بکنگز ہیں: ریفرنس HS-1001: CBC، پتہ House 12, Street 4, Johar Town, Lahore، منگل 15 دسمبر، صبح 10 بجے؛ ریفرنس HS-1002: LFT، پتہ House 12, Street 4, Johar Town, Lahore، بدھ 16 دسمبر، صبح 9 بجے۔ کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟
  [reach] caller: naya booking
      tool choose_booking({"reference": "new"})
        -> choose_booking: Saved addresses on the booking's number: House 12, Street 4, Johar Town, Lahore; Flat 3, Block C, Model Town. Ask whether to collect at one of them or at anothe
      bot: جی، آپ کے محفوظ پتے یہ ہیں: House 12, Street 4, Johar Town, Lahore اور Flat 3, Block C, Model Town۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟
  [reach] caller: Johar Town wala
      tool choose_saved_address({"address": "House 12, Street 4, Johar Town, Lahore"})
        -> choose_saved_address: Ask which test they want to get done at home. Say it kindly, e.g. 'جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟' When the caller answers, call add_tests; if they as
      bot: جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟
  [extra] caller: doctor ka appointment bhi lena hai
      tool start_doctor_appointment({"doctor_or_specialty": ""})
        -> start_doctor_appointment: Taken from earlier in this call: phone 03001234567, patient Ali Raza. Start your reply with this question, before anything else: whether to keep them or change 
      bot: جی، پہلے والی تفصیل، نمبر 03001234567 اور مریض Ali Raza، ہی رکھوں یا کچھ بدلنا ہے؟ جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  [CASE] caller: pehle wala kahan tak hua tha?
      tool change_detail({"detail": "phone"})
        -> change_detail: The caller did not ask to change the phone, so nothing is changed. If the caller's words answer the current question, call choose_specialty or choose_doctor_by_
      bot: جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟
  writes: saved 0, changed [], cancelled [], patients [], addresses []
```

