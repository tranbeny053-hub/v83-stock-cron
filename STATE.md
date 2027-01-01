# STATE

Updated: 2027-01-01 (the three chances are in production; this record is the release's last publish)
**This file is short on purpose (since the January 2027 bundle). It holds what is true now, what
may never be run again, the rulings in force and how to resume. Everything older is in git, word for
word: `git show 634a3a48:STATE.md` (2026-09-17 to 2026-12-28, 13,032 lines) and
`git show 2c6df51:STATE.md` (before that). Search there before calling anything "not ruled".**

## Now
- **Production:** D ab910fc5 / UCPE-PROD-BAKHANANG-20270102-A (re-pinned R a3de4bdf),
  deployed 2027-01-01T02:39:14Z; SETTLE=PASS. Rollback target e9cbeb3e: the owner's decision only.
- **What UCPE is (P1 as amended 2026-12-28):** a market monitor plus an honest risk gauge. It never
  gives a buy or sell call and never places an order. Maintenance: at most one release a quarter,
  except a defect, security, evidence preservation or a change at a data source; any other release
  needs the owner's exception by name, as the board had. The first quarter of 2027 is used by the
  three chances. **Use test on 2027-06-30.**
- **The three chances (up, about still, down):** RELEASED 2027-01-01 under the owner's T3 and T4 pasted
  2026-12-31 at 20:22 Vietnam time (0776a6ad…; PACKAGE_PERCENT.md, f74101b0…) after nine points at 14:33
  (e8f55ddc…). Files: .work/percent_20261230/; the result: DEPLOY_RESULT_PERCENT.md there. The owner knew
  that the council advised against any change of the app from 30 December to 2 January and allowed it.
  - Shipped: three figures for every USDT spot coin and all six timeframes, and a bar in three parts for 24
    hours on the board. Up and down are always equal and the page says why; only the still share is
    estimated, from old prices (response block `chances`). A coin without enough prices borrows from others
    and is named as borrowed; a dollar token below 0.99 carries a warning; old bars turn grey and leave.
  - The older formula still feeds gates, stored forecasts and scoring; its figures stand in the technical
    part, the raw data and History. `chances` is not stored, not scored here and changes no gate or action.
  - Up to 800 candles are read beside the analysis for these figures alone. OKX's 50011 now reads as a
    trouble of the exchange, no longer as an unknown coin (also on the automation route).
  - **F4 and F7 are live since the merge, 2027-01-01T02:29:22Z** (the hourly job reads main): a coin that stopped
    trading is scored, its last candle counts as closed 72 hours after the forecast's end when nothing
    follows; a price exactly on the band's edge is no clear move. New outcomes say resolver-v2c; stored
    outcomes are never touched.
  - #394 (61bcf0c0, tree 86992958) → D ab910fc5; one fast-forward from e9cbeb3e, consumed; live at
    2027-01-01T02:39:51Z. #395 (e490469c) → R a3de4bdf. The guard on D (53076079181) and on R
    (53079555393): PASS.
  - Before the push: Binance's terms were the same file, version 1.0; the one live check of this code on
    this Mac (AVAX, PAXG, T, USDC; six timeframes; 168 requests; nothing saved): PASS. After the re-pin: one
    Daily App Check by hand (53079558462): RESULT=OK, token 23 days, size 25%.
  - Review by the separate Claude session (local_6aa4983c, claude-opus-5-6, max): PCT-R1 to PCT-R2e, every
    finding repaired or left with a named reason; it accepts exactly 61bcf0c0. VERIFY=PASS 11550 at that
    head with the locked libraries, scanners 3/3. A blind hunt by a Claude subagent: 8 small points, 5
    repaired, 3 left (below).
  - Process: the numbers, the longer history and the block by Codex (gpt-6.2-sol, four delegations); the page
    by a Claude Opus 5.6 subagent; corrections by the master, each read by the reviewer. $0.
  - Untouched: database, secrets, Space settings, gates, H2, NO_TRADE, the loss line's formula.
  - Not known: whether the still share fits coming prices (the page says so). NOT_OBSERVED: the board
    and the three figures with a real analysis on the real app; a real phone; Safari; how many seconds the
    Space gives the app to stop.
- **The board release:** RELEASED 2026-12-31 as e9cbeb3e (#391, re-pinned #392 → 8f9088c9; eb1cbad8…). One table
  for up to five coins in six timeframes, all in Vietnamese. Its full record: `git show 86d2bea7:STATE.md`;
  the result: .work/overview_20261229/DEPLOY_RESULT_BOARD.md. Since its first try, which went red on GitHub,
  the gate runs with the locked libraries (.work/env_locked311: Python 3.11.15 and requirements.txt).
- **The January bundle:** RELEASED 2026-12-28 as 2eea158a (#388, #389; its result file is in
  .work/january_bundle_20261228/). Its sitting began early: healthchecks.io set up by the owner, the three
  drills and one normal check run on 2026-12-28 (drills/DRILL_RESULT_20261228.md; four red and three green
  emails seen in the owner's screenshot); the first encrypted backup and its offline rehearsal passed on
  2026-12-29 (21 tables; BACKUP_RESULT_20261229.md). Telegram was added by the owner on 2026-12-29: NOT
  PROVEN that a message arrives there.
- **Seen in production:** a 1M result OBSERVED by the owner on 2026-12-28 at 16:27 Vietnam time (ZEC, all
  six timeframes saved, all NO_TRADE); the 24-hour loss line NOT_OBSERVED; the Lean reference NOT_OBSERVED.
  Record them when the owner reports an ordinary analysis. Never ask the owner to run one, and never run
  one to check.
- **Alarms:** docs/CANH_BAO_UCPE.md is the owner's page (Vietnamese): five healthchecks.io alarms. Of
  the four daily slots of the Daily App Check GitHub has so far run two, late (near 08:00Z and 20:30Z), and
  dropped 01:23Z and 13:23Z: not a fault of the app.
- **Dates:** writer token expires 2027-01-24T16:45Z (30 days, E3-B); outside check of the loss line: one
  look, not before 2027-04-25T00:00Z; the comparison on new days: not before 2027-05-30 and after that
  look; the next backup at the end of March; Binance's terms are read again before each release.

## Never run again
Every deploy is one-shot; none is ever rerun (bdd5a962, e7fb9d8a, 46025e70, b22b6fdf, 49ab0855 and all
before them, the January bundle's 2eea158a, the board's e9cbeb3e and the three chances' ab910fc5). A
rollback or a new deploy needs a new T4.
- The three alarm drills of 2026-12-28 and the live checks of the board (.work/overview_20261229/release/)
  and of the three chances (.work/percent_20261230/release/).
- Outside the app, each run once and consumed: PCT-1 (2026-12-29), RADAR-1 and LINE-OLD (2026-12-30).
- The NG4 apply 44133908695 and preflights 43916685548, 44012717250, 44039032076, 44113873249.
- EXP-01, EXP-02R, EXP-03, the EXP-04 validation (cc81488d), the EXP-05 stage-0 map (b59f0479), the
  Phase-4 D4 run, the v1d 1D evaluation, every NG-1 stage and fetch, the R2 sealed look, the R4
  Stage-B look, the H2 and W26 smokes, the F1 canary. Never edit or delete their files.
- The one offline S1 build (.work/v1d_1w_20261023/s1_output), the refused 0018 attempt 37170407623 and
  the D6 inventory read 37149774863.
- Never dispatch .github/workflows/apply-migration-0019.yml again; never run
  scripts/lattice_space_credential.py (the NG4 credential helper); the EXP-09 route runs once, only by
  the owner. Never edit the loss line's locked rule,
  .work/risk_line_20261225/LIVE_CHECK_RULE_d1.md (5c9fab0b…).
- F3 stays KEEP UNSPENT. The v1 holdout one-look is consumed (NOT_PASS); reading its probabilities is
  a look.
- Migration applies and guard runs, quoted by docs/TOOLING_INVENTORY.md:
  - **0016: run 37110330500**, APPLIED and committed,
  - **0017: run 37110375659**, APPLIED and committed.
  - **D6: COMPLETE.** 0018 is APPLIED (run 37172530166,
  - **T4-1, the 0015 apply, is CONSUMED.**
  - 0008 was applied once, 2026-09-16 (run 35164080476).
  - APPLY-MIGRATION-0011-ONCE is CONSUMED and PASSED: run 36583531813 on main b11a8e53, committed.
  - APPLY-MIGRATION-0012-ONCE is CONSUMED and PASSED: run 36586262979 on main b11a8e53, committed.
  - Migration 0013 is APPLIED (T4, CONSUMED, PASS; run 36820986264).
  - The 0009 route: 34851608514 (refused before any DB contact) and 34861816985 (applied). Never dispatch it again.
  - The owner-authorized 0010 T4 is CONSUMED and VERIFIED: run 35190794876 (BATCH_0010).
  - The §5A ONE LOOK, consume run 34919367341 (1d8f933, population f83c31f7…).
  - run 36952902214 (workflow_dispatch on main at 46a1de68, attempt 1). It is consumed: never rerun.
Older items, up to 2026-10-03: `git show 634a3a48:STATE.md`, the lines after `NEVER_RERUN=`. For
anything later, search that file for `CONSUMED`.

## Rulings in force
The owner's words are in .work/p7/redesign/handoff/ (local) and in the long STATE.
- **January bundle, 2026-12-28** (owner_ruling_january_bundle_20261228.txt, d3c2712e…; the agreed text
  OWNER_RULING_TEXT.md, debac360…): P1 amended (above); P3, P4 and P5 amended only for the new first
  screen; an automatic check at most four times a day with AVAX and PAXG on 4H that saves nothing and
  prints no price or loss figure; alarms through one free healthchecks.io account; a backup each
  quarter. Prices stay Binance's; a licensed Vietnamese exchange is a later, separate decision.
- **P1 to P10, 2026-11-26** and the loss line with P6, 2026-12-25 (afd759e6…): personal, non-commercial
  use on Binance's API Market Data Terms version 1.0; one loss line on 4H, "Not validated by UCPE",
  not saved and never scored here; no price range, no direction, no amount to buy. The advanced NGA
  research is NOT PURSUED for this product release, reopenable (P9); C1 is deferred (P8).
- **2026-12-28, by name:** BTC and ETH rows on 15m, 1H and 4H that are not served the reference are priced
  and scored on Binance inside F3's range. No study may use them.
- **H2:** the hold and NO_TRADE stay. No forecast-quality claim, interval claim or directional
  permission is reachable. OD-NG-4 serves only the nine Lean cells (BTC, ETH, SOL on 15m, 1H, 4H).
- **Screen wording:** missing data is never worded as a market risk (G2); a gate summary is never shown
  apart from its framing; "not confirmed" is never worded "not saved" (D4); times in Vietnam time.
- **Radar (UOR):** a separate app and thread. Messages to it only as the owner authorizes each one.
- **Supabase:** UCPE and Radar share one organization; size and traffic are always read as the total of
  both (500 MB, 5 GB a month on the free plan).
- **When Codex is out of allowance (2026-12-28):** one Claude subagent writes in its place at once, with
  the same task file, the same allowed paths and the same checks. Whoever writes never reviews. Each
  substitution is recorded; Codex gets the work again when it reopens; nothing paid is used. It authorizes
  no merge, deploy or database access (owner_message_zec_and_codex_rule_20261228.txt, 9499fc79…).
- **Also in force; find the full text in the long STATE by these words:** "OWNER STANDING RULING"
  (2026-10-15), "never re-propose them" (product decisions of 2026-08-28), "Run provenance fails closed",
  "H2-safe release" (a rollback never goes to 00705c55), "The collector has been stopped". Before any
  forecast claim or permission: the four ACCEPTANCE_BLOCKERS in detail/decision_view.py.
- **Rulings of 2026-12-29 to 2026-12-31** (word for word in .work/):
  - **The three chances** (e8f55ddc…, 2026-12-31 14:33 Vietnam time, nine points): the new way on the page
    for all coins and six timeframes; up = down; borrowed figures named; one release in the first quarter
    of 2027 with F4 and F7. Unchanged: NO_TRADE, H2, P3, F3, the gates, the loss line and its look of
    April. **Every new fit of the formula asks the owner again.** The release: 0776a6ad….
  - build on now, locally, by Opus 5.6 (03952030…); the board in 11 points (59656b09…), among them: Fable and
    Astra only for the expert council; after a failed save the store is asked once; F4 and F7 in the release
    after the board; its words in 6 points (f6626afd…); the release (0ef6cc47…,
    then eb1cbad8…).
  - **The comparison on new days** (5cc579b2…, 2026-12-30 23:58 Vietnam time): P1, P6 to P9, OD-NG-6 and new
    prices are opened for this comparison only; BTC, ETH and their three twins stay out. REGISTERED
    2026-12-30T17:21:52Z: registration.json 8b6e3cfe… (UCPE-Percentages/after/forward/), first day
    2026-12-31, 400 coins and six apart (SOL, BNB, XRP, ADA, DOGE, BNSOL). Nothing of it is fetched or read
    before 2027-05-30 and before the loss line's look is recorded.
  - **The loss line on the coins of Radar's real messages, LINE-RADAR** (3c78acac…, 2026-12-31 07:12 Vietnam
    time): P1, P6, P7, P9 and new prices (P2, P8 for the second formula) are opened for this count only.
    REGISTERED 2026-12-31T00:14:09Z: registration.json 5c162558… (Loss-Line-Radar-Check/), first day
    2027-01-01, at least 120 mornings, at most 180 days. One reading, after the loss line's look of April
    and only when the owner is asked again. If the coming days are like the old ones, it finds "too low" in
    about 6 of 10 cases: not finding it is no proof that the line is right. What follows each result is fixed
    in the owner's point 3; nothing in the app changes by itself.
  - PCT-1, RADAR-1 and LINE-OLD were opened by the owner in the orchestrator's session, one run each, outside
    both apps. They open nothing in an app.

## How the data must be read
- From 2027-01-01T02:29:22Z on outcomes are scored with F4 and F7 (resolver-v2c): any accuracy analysis splits
  there. The three figures on the page since 2027-01-01T02:39:14Z are not the stored forecast: a stored row still
  holds the older formula's.
- From the board's deploy on, one press saves up to thirty analyses whole; before it a large press could
  lose some. Any count of use splits there.
- **PCT-1** (old prices, freeze 6f1aca63…): where the page says equal halves, up and down happened 44/52 on
  1D, 39/59 on 1W, 32/67 on 1M (in 100). **LINE-OLD** (old prices, freeze 4cb42f1d…): on coins that lead an
  order like Radar's, the loss line was exceeded on 7.8% ± 0.5 of 5,529 coin-days from 04:00 UTC and 6.7%
  from 00:00; on all other coins about 5%. Old prices prove nothing for coming days. **RADAR-1** (freeze
  6e536a15…): changes nothing in either app.
- The 4H reserves of F1 and F2 of R4 are no longer unread (size check of 2026-12-25, PCT-1's rehearsals):
  never call them fresh.
- From 2026-12-28T04:02:30Z coins on both venues are priced from Binance, checked against OKX: any
  accuracy analysis splits there.
- BTC, ETH and SOL on 15m, 1H and 4H add no prediction row while the reference is served.
- 1M rows are never scored; before 2026-12-28T06:42:31Z their horizon end was counted in 30-day months.
- run_4627906d07664bce8a7ba8d987308e7c was a look, not a use: any evidence count names it.
- c7cb70f8 and fb765188 on main stay UNACCEPTED history (2026-09-29): never call them authorized.

## Standing rules
- Tiers, budget and review routing: CLAUDE.md. Releases only through scripts/release.py and
  docs/runbooks/RELEASE.md. Merges only with the exact head, then the merge is verified.
- Never run ./verify.sh in the main checkout: its secret scan would read .work. Use a clean worktree.
- Never delete .work logs or evidence: several are digested in sealed manifests.
- Names holding 5a, f3, look_run, holdout, sealed or f2_ are left out of a file list before any search.
- The three scanners and tests/test_no_silent_skips.py are never weakened or narrowed.
- A change to any pinned evaluator file (the pin test names them) needs the owner's explicit
  authorization, recorded here with what changed and why. tests/oos/evaluation/test_g1_g7_red.py is
  never edited.
- No database access, migration, dispatch, deploy, secret or Space change without its own authorization.
- Never ask for, print or store a secret or a database URL. The repository and its logs are public.

## Open, and waiting for the owner
- **By 2027-01-21 at the latest** (the token expires on the 24th): the writer token's renewal; closing the
  NG4 pilot (.work/ng4_window_20261123/OWNER_CARD_PILOT_CLOSE_20261225.md: the one EXP-09 read with main's
  head of that day, and the disable, which restarts the Space; each needs its own line from the owner);
  the two Supabase totals. Optional: revoke uor-radar-2026-10 (docs/automation/CREDENTIAL_ROTATION.md).
- **For 25 April, one line each:** the locked program's reading stands for a coin delisted in its last 24
  hours with a missing candle; if the two programs differ, no result is used before the reason is known.
- A second copy of the registered files outside this Mac; the notebook "Lần trước tôi xem mã này" (advice:
  leave it out). Whether to tell Radar about the releases since 2026-12-26: the owner decides.
- Left from the long STATE, none authorized: N-1 HOLD, N-2 DEFER, the GPT succession's gates (search
  "The GPT succession"), old worktrees and merged branches; optional: a "too large" class in two
  diagnostic scripts, calendar months in the MOCK fixtures, durable reference history.
- For the next page change: the keyboard focus is lost when a figure ages; the sheet "Vì sao?" in a very low
  window; the hunt's points 4, 6 and 8 (.work/percent_20261230/HUNT_PCT.md: a coin without a trade for over
  24 hours can have two times on the board; an old line gone after 24 hours; one sentence under "Công thức
  cũ"); "ngày 31/12" without a year until the next redraw.
- For the next change to scripts/quarterly_backup.py (JB-1b, 7 and 8): ignore SIGHUP and SIGTERM once one
  has arrived (a second one can stop the clean-up in some terminals), and set `passed` last in the
  rehearsal. The fix is in .work/january_bundle_20261228/REVIEW_JB1B_RECORD.md.

## Recovery block — read this first on resume
```
LOOP_STATE=THE THREE CHANCES ARE IN PRODUCTION (D ab910fc5 / UCPE-PROD-BAKHANANG-20270102-A;
  R a3de4bdf). Nothing runs; every next step waits for the owner.
CURRENT_MILESTONE=THE THREE CHANCES: RELEASED 2027-01-01T02:39:14Z. Next: the token's renewal, 11 to 21 January.
CURRENT_BRANCH=chore/state-bakhanang-20270101 (this record, on main a3de4bdf). The batch's other branches:
  feat/percent (#394) and chore/repin-bakhanang-20270101 (#395).
LAST_GREEN_SHA=a3de4bdf (main, #395): push CI 53079536337 and Reproducible build 53079536426, both success;
  MERGE_VERIFY=PASS (parents ab910fc5 and e490469c, tree 28880203).
LAST_VERIFY=PASS 2027-01-01 (this record), scanners 3/3: 11550 at its exact head; the release head 11550
  (61bcf0c0); the re-pin head 11550 (e490469c).
CODEX_PENDING=NONE
GPT_REQUEST_ID=NONE
GPT_THREAD_URL=NONE
GPT_REQUEST_STATE=NONE
OWNER_BOUNDARY=See Open. Nothing there is authorized: any reading of a registered count, a new fit of the
  formula, the token, the pilot's closing and any revoke each need the owner's own words.
NEXT_ACTION=Claude: after this record merges, verify it and fast-forward local main; then wait. Ask the owner
  one thing at a time; next the token. When the owner reports an ordinary analysis, record what showed: the
  board, the three figures, the loss line (4H), the reference (BTC, ETH, SOL).
```
Replace this block; do not stack the old one under it. Git keeps the old one.

## History index
One line per record since 2026-10-01. Read one with `git show <sha>:STATE.md`.
- eef17b2 2026-12-31: the board release is in production (#391 → e9cbeb3e, re-pinned #392 → 8f9088c9)
- 8a038c0 2026-12-28: the January bundle is in production (#388 → 2eea158a, re-pinned #389 → c906459
- cbe197b 2026-12-28: the monthly (1M) fix is in production (#385 → bdd5a962, re-pinned #386 → ac2a
- af67d9b 2026-12-28: the Binance-listing fix is in production (#382 → e7fb9d8a, re-pinned #383 → 4
- a6b1568 2026-12-27: the 24-hour loss line is in production (#379 → 46025e70, re-pinned #380 → c4d
- 00c9b22 2026-12-26: the Lean Quant Release is in production (#376 → b22b6fdf, re-pinned #377 → 53
- 0d530bd 2026-11-27: the Lean reference activated in code on main (#374 → M107); production unchan
- 71cae9c 2026-11-27: the Lean Quant Release's dormant build on main (#372 → M105), switch off
- 9ee6952 2026-11-26: EXP-05 stage 0 computed and consumed; the kernel (#369), the capture-log vali
- d9f6ddd 2026-11-26: the EXP-04 stage-1 synthetic harness on main (#365, its CI repair), the CHANG
- 513ccb5 2026-11-25: the NG6 batch on main (CHANGELOG #360, the dormant registry v2 #361), the UOR
- e8b6394 2026-11-19: the EXP-09 batch — the route on main and enabled (#357, #358; never run), the
- d7693c7 2026-11-19: the NG4P deploy record — production is UCPE-PROD-NG4P-20261118-B (49ab0855), 
- 35bd7da 2026-11-18: the pilot switched ON on main (#349), the placeholder fix and CHANGELOG #345 
- a2c8548 2026-11-18: ruling D's guarded login (#345) and the CHANGELOG for #339/#341/#342 (#346), 
- d35a68f 2026-11-18: the NG4 pilot's fourth read, the accepted trigger assessment and the one-shot
- 2393796 2026-11-17: the third preflight read consumed (READY), the preflight names the DDL event 
- 6a603b8 2026-11-17: the second preflight read consumed (two provider readers named), owner ruling
- 8649af0 2026-11-17: the first preflight read consumed (NOT_READY on the BYPASSRLS data-role check
- 963cea8 2026-11-16: W2 and the registered read-only preflight on main (lattice OFF; 0020 not appl
- 09d3d0d 2026-11-07: the NG4 pilot's dormant build on main (lattice OFF; preflight and apply autho
- ac16b1b 2026-11-06: NG4's dormant lattice on main (switch OFF, 0019 authored not applied), the CH
- 984fae5 2026-11-05: NG3's dormant wiring on main (switch OFF), the CHANGELOG for #320, 0019 defer
- c325246 2026-11-04: NG1's dormant registry and pipeline_ng on main, the CHANGELOG for #315/#317, 
- ae6db7a 2026-11-01: the CI-flake fix, the CHANGELOG for #313 and the review routing on main; the 
- 3de066a 2026-11-01: the S1 MOCK decision engine on main, the CHANGELOG for #310, and the CI flake
- b37afd0 2026-10-31: (b2) MOCK/OFFLINE engineering on main, the CHANGELOG for #307
- 35896a6 2026-10-30: the evaluation-row producer on main, the CHANGELOG for #304, and (b2) D1 = O-
- dc3c2e6 2026-10-29: C10 (A+) and G-1 (a′) on main, and the CHANGELOG for #301
- 0283eb3 2026-10-29: the (b1) parse layer and the CHANGELOG for #297 and #298 on main
- 78a1782 2026-10-29: F-CONFIRM ruled; the CHANGELOG for #294, the builder's pins and the governanc
- 2109948 2026-10-28: (b1) on main, the CHANGELOG for #291 and the owner's routing
- da52f8f 2026-10-28: the fit gate's snapshot identity, F-RUN = (b1) and the model routing
- d79345f 2026-10-25: the OD-NG-5(a) ruling and the dormant universe builder
- a3cdb2c 2026-10-24: Vietnam time in the UI, and the OD-NG-5(a) rule at revision 2
- 33a6de3 2026-10-24: the writer-token renewal, B-NG2 part 1 and the CHANGELOG for #280
- 34fe44e 2026-10-24: the 1D development evaluation of v1d, #279 and #280, and the ENTRY-33 hold
- 83db202 2026-10-23: the owner's T3 of the 1W batch — #275 to #277 merged, 3 merged branches delet
- 8093b0f 2026-10-23: the owner's T3 of 2026-10-23 — #272 and #273 merged, 14 merged branches delet
- 912bdc5 2026-10-22: NGA Addendum 5 sealed; #268 to #270 published; #266, #267, the UOR relay and 
- e310eaf 2026-10-17: UCPE-PROD-P7P-20261017-A is released; production D 27edbcad, re-pinned at R 2
- c7ea3a6 2026-10-17: #260, #261 and #262 are published, not released; SQ5 pending again after verd
- c2357e3 2026-10-15: a decision on N-1 or N-2 comes before the UX check; #257's own history entry,
- 7941a51 2026-10-15: record the owner's standing ruling on execution, verbatim; apply three notes 
- 785ad1d 2026-10-14: correct the GPT succession's gates and record the owner's conditional retirem
- d20522e 2026-10-14: the release-prep work is published (#258), not released; wording provisional,
- 94017f2 2026-10-12: the class-B redesign is published (#256), not released; five minors open, wor
- c984fb9 2026-10-11: the run-store lock is published (#254); the class-B redesign's one final boun
- 6466f47 2026-10-11: the second follow-up changes are published (#252); one batched decision on th
- 4be0240 2026-10-11: the follow-up changes are published (#250); class B stays on HOLD; the UX che
- 02a95ca 2026-10-11: the independent changes are published (#248 → main 6859ffdf) — a save receipt
- 3c25ce7 2026-10-10: Lane P and the §23 UX card are published (#246 → main 5f1bbca2) under the own
- 9ca8ec1 2026-10-08: DP-D is hardened — the four held gaps are closed fail-closed (#244) and the d
- 8f8495b 2026-10-08: DP-D is closed — the restore proof on the owner's export is PASS with exactly
- 3446f7d 2026-10-07: DP-D's escape-string repair is published (#239 → 3446265e); the proof on the 
- 8a72e2c 2026-10-07: #237 is merged (fa582248); RULING-RESIDUALS=A is executed as DEFERRED — the t
- 56fd0db 2026-10-07: Lane R's follow-up is published (#236 → 4a99fdd8); the owner's accepted-state
- 2d92ed0 2026-10-05: DP-D's restore-proof tooling is published (#234 → 7c65e047); the owner's two 
- 725f9da 2026-10-05: the Phase-7/8 T3 batch is executed — Lane R published (#232 → 5f165aab); Lane
- e0bf7df 2026-10-05: the Phase-7/8 lanes are done locally; one batched owner boundary (Lane R T3; 
- b9cf40a 2026-10-05: the Card-04 companion is published (#230 → 267a6eaf); the owner's Phase-7/8 r
- 2ac100e 2026-10-05: the Card-04 companion's final head 93ab50de (the owner's ruling and the autho
- 4d6c1df 2026-10-05: the Card-04 companion is prepared and verified locally; the A4 handoff correc
- f544ff8 2026-10-04: the publication batch is complete (#226, #227, #228); the UOR A4 artifact; Ph
- a44ccf6 2026-10-04: post-Phase-4 lanes A and B done locally; one batched T3 owner action
- cd4563c 2026-10-04: chore(phase4): PHASE 4 VERDICT INFEASIBLE; the one D4 execution (OP-1 + OP-2)
- 429f1df 2026-10-04: feat(phase4): the R4-C1 candidate identity (unwired, no constants) and the Ph
- 6649243 2026-10-04: chore(phase3): PHASE 3 CLOSED (exit MET); E2 consolidated; owner rulings P4-1
- a0be78d 2026-10-04: chore(e2): the cutover is ACCEPTED: the Space reads as ucpe_space_db (DESIGNE
- ff82ce2 2026-10-04: chore(e2): E2 RELEASED; the existing SUPABASE_DB_URL role identified (the mig
- 327cca1 2026-10-04: feat(e2): the evidence reader's identity report, the cutover secret and the S
- a4ee5e5 2026-10-04: chore(phase3): D6 COMPLETE; the Phase 3 exit re-audit (NOT MET IN FULL: E2 DE
- 68fe620 2026-10-04: chore(d6): 0018 APPLIED by run 37172530166; registry applied_run; PERS-0 writ
- b64609f 2026-10-04: fix(d6): the 0018 route accepts the design's logins (G1); its rehearsal model
- 8681179 2026-10-04: D6 frozen (migration 0018, its route and gates); the owner's T4 apply is next
- b7ba630 2026-10-04: E3 LIVE_PROVEN (natural); #212 merged; the D6 production inventory is CLEAN
- 72bd174 2026-10-04: C4 SET (verified by name); D6 inventory route is DRAFT #212; E3 pending
- 4f6d918 2026-10-04: UCPE-PROD-R1A-20261003-A RELEASED; G1 LIVE_PROVEN; #206 closes
- 32b05cf 2026-10-03: D6 package merged (#207, D1-D4 PASS x2; application blocked until B); WB3 des
- 072be8f 2026-10-03: feat(c4-pin): the pinned section 5A evaluation workflow joins production-db-o
- 8d788b3 2026-10-03: G1 SET (CONFIGURED, NOT_YET_LIVE_PROVEN); C4 prepared; the D6 design note
- 939fac3 2026-10-03: G1 resolver cutover PREPARED (#204, R1 PASS on both PostgREST versions)
- 94f605e 2026-10-03: E3 SWITCHED; the least-privilege writer is CONFIGURED, NOT_YET_LIVE_PROVEN
- b1d3a24 2026-10-03: feat(e3): the owner's writer signing-key helper (exactly Supabase's import JW
- 3130f47 2026-10-03: UCPE-PROD-WA-20261003-A RELEASED (production a2de125f; R 4130a6cd, guard PASS
- ecd2a17 2026-10-03: the §2.6 package (#196) and E3's executable proof (#197) merged; the release 
- c2bb590 2026-10-03: chore(registry,state): migrations 0016 and 0017 APPLIED (runs 37110330500, 37
- 01add82 2026-10-03: migrations 0016 and 0017 merged with their one-shot T4 packages; applies at t
- 598d9d8 2026-10-03: W-A rehearsed and merged (#190 → 53e83537); WB1 is now evidence-backed
- 0bf33ae 2026-10-03: RCPT RELEASED (production 17c9c053 / UCPE-PROD-RCPT-20261003-A); re-pin #188 
- 6d7add3 2026-10-03: the privilege rehearsal merged (P1-P8 PASS ×2); W-B merged; wider-bundle desi
- 787c280 2026-10-03: Correction 01 to the privilege design (the F1 route is ON; C2 keeps the F1 le
- d9d3657 2026-10-03: Phase 3 resumed; three-state receipts merged (#182 → 43d5b543); privilege aud
- c8029de 2026-10-03: B9 RELEASED (production f046140b / UCPE-PROD-B9-20261002-A); re-pin #180 → R 
- 5b7dfdd 2026-10-02: chore(registry,state): migration 0015 APPLIED (run 37033014490, adjudicated 3
- fd21402 2026-10-02: M1 CONFIG_PROVEN, the production writer is REST; the B9 routing decision RD-1
- d63b452 2026-10-02: the owner's D1-D4 guidance; M1 pending (no receipt yet); S8 verified; the D4 
- f18878a 2026-10-02: PERS-0 measured (C1b and C3 FAIL: B9 is needed); the owner decision pack D1-D
- f31428f 2026-10-02: OBS-2 RELEASED (prod bc90e69b); REL-1 merged; UX-1 held; PERS-0 next
- a386a34 2026-10-02: SEC-1 RELEASED (the owner's one Run action); re-pin #167 → 504ddd5d; UX-1 hel
- 72411a3 2026-10-02: SEC-1 merged; its release frozen and at the owner's Run action; FEAS-1 sealed
- 25068d8 2026-10-02: 0014 APPLIED and OBS-1 RELEASED; both T4s adjudicated; the envelope is comple
- 560d291 2026-10-02: 0014 route and OBS-1 release package bound; both T4s at the owner (classifier
- 1fe0768 2026-10-02: docs(state): OBS-1 + DBI-1 MERGED (no deploy); 0014 rehearsal PASS on the exa
- 1ab8b9d 2026-10-01: docs(state): B3 + LOW-1 MERGED (no deploy); B3 REPRODUCIBLE=PASS on the exact
- 7802c2b 2026-10-01: docs(state): B2 + B4 MERGED (no deploy); F1 CLOSED and delegated to the UOR t
