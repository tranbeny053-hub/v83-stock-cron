# STATE

Updated: 2026-12-28 (the January bundle is in production; this record is its last publish)
**This file is short on purpose (since the January 2027 bundle). It holds what is true now, what
may never be run again, the rulings in force and how to resume. Everything older is in git, word for
word: `git show 634a3a48:STATE.md` (2026-09-17 to 2026-12-28, 13,032 lines) and
`git show 2c6df51:STATE.md` (before that). Search there before calling anything "not ruled".**

## Now
- **Production:** D 2eea158a / UCPE-PROD-FIRSTSCREEN-20261228-A (re-pinned R c906459a),
  deployed 2026-12-28T11:23:54Z; SETTLE=PASS. Rollback target bdd5a962: the owner's decision only.
- **What UCPE is (P1 as amended 2026-12-28):** a market monitor plus an honest risk gauge. It never
  gives a buy or sell call and never places an order. Building ends with the January bundle; then
  maintenance only: at most one release a quarter, except a defect, security, evidence preservation
  or a change at a data source. **Use test on 2027-06-30.**
- **The January bundle:** RELEASED 2026-12-28 under the owner's T3 and T4 of that day
  (owner_t3_t4_january_bundle_20261228.txt, b2a771b5…; PACKAGE_JANUARY_BUNDLE.md, 7083d224…; the result in
  .work/january_bundle_20261228/DEPLOY_RESULT_JANUARY_BUNDLE.md).
  - Shipped: the first screen in Vietnamese; the Daily App Check with its schedule live (at most four runs a
    day); the scoring job's report step; the alarm setup, the quarterly backup and its offline rehearsal.
  - #388 (a4e5a2e2, tree 906b2649) → D 2eea158a; one fast-forward from bdd5a962, consumed; live at
    11:24:30Z. #389 (38507bbd) → R c906459a. The guard on D (52282980390) and on R (52287071067): PASS.
  - Before the merge: Binance's terms were the same file, version 1.0; the one live check on this Mac was
    RESULT=OK. After the re-pin: one Daily App Check by hand on GitHub (52287286329) was RESULT=OK on the
    new release. It sent nothing: there is no alarm key yet (ALARM=NOT_CONFIGURED).
  - NOT_OBSERVED yet: the new screen with a real analysis; the scoring job's first scheduled run with its
    report step. **Not done: healthchecks.io and the three drills.**
  - Review by the separate Claude session (local_6aa4983c, claude-opus-5-6, max): JB-1 on the whole diff,
    then JB-1b on the corrections; both ACCEPT WITH AMENDMENTS. All are done except JB-1b's 7 and 8,
    which wait for the next change to that file (see Open).
  - Process: 5 Codex delegations (tasks 1113 twice, 1114 twice, 1115), no Claude substitute, no GPT
    consultation, $0. The master wrote the corrections after JB-1.
  - Untouched: database, secrets, Space settings, gates, H2, NO_TRADE, the loss line's formula, scoring.
- **Seen in production:** a 1M result OBSERVED by the owner on 2026-12-28 at 16:27
  Vietnam time (ZEC, all six timeframes saved, all NO_TRADE; 1M: bar closed 2026-12-01, horizon end
  2027-06-01); the 24-hour loss line NOT_OBSERVED; the Lean reference NOT_OBSERVED. Record them when the owner reports an ordinary analysis. Never ask
  the owner to run one, and never run one to check.
- **Alarms:** docs/CANH_BAO_UCPE.md is the owner's page (Vietnamese): five healthchecks.io alarms.
- **Dates:** writer token expires 2027-01-24T16:45Z, computed and not read (30 days, E3-B); outside
  check of the loss line: one look, not before 2027-04-25T00:00Z; Binance's terms are read again before each release.

## Never run again
Every deploy is one-shot; none is ever rerun (bdd5a962, e7fb9d8a, 46025e70, b22b6fdf, 49ab0855 and all
before them, and this bundle's 2eea158a). A rollback or a new deploy needs a new T4.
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

## How the data must be read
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
- **One sitting from 2027-01-11, by 2027-01-21 at the latest:** the writer token's renewal; closing the
  NG4 pilot (.work/ng4_window_20261123/OWNER_CARD_PILOT_CLOSE_20261225.md: the one EXP-09 read with
  main's head of that day, and the disable, which restarts the Space; each needs its own line from the
  owner); the healthchecks.io account and the three drills; the two Supabase totals; the first backup
  and its offline rehearsal.
- Optional, in that sitting: revoke uor-radar-2026-10 (docs/automation/CREDENTIAL_ROTATION.md, one row).
  It is ACTIVE since 2026-10-01; the Radar session's names-only look of 2026-12-23 found no use of it.
- Whether to tell Radar about this release and the ones since 2026-12-26: the owner decides.
- Left from the long STATE, none authorized: N-1 HOLD, N-2 DEFER, the GPT succession's gates (search
  "The GPT succession"), old worktrees and merged branches; optional: a "too large" class in two
  diagnostic scripts, calendar months in the MOCK fixtures, durable reference history.
- For the next change to scripts/quarterly_backup.py (JB-1b, 7 and 8): ignore SIGHUP and SIGTERM once one
  has arrived (a second one can stop the clean-up in some terminals), and set `passed` last in the
  rehearsal. The fix is in .work/january_bundle_20261228/REVIEW_JB1B_RECORD.md.

## Recovery block — read this first on resume
```
LOOP_STATE=THE JANUARY BUNDLE IS IN PRODUCTION (D 2eea158a / UCPE-PROD-FIRSTSCREEN-20261228-A;
  R c906459a). The alarms are not set up yet: that needs the owner's sitting.
CURRENT_MILESTONE=THE JANUARY BUNDLE: RELEASED 2026-12-28T11:23:54Z. Maintenance only from here.
CURRENT_BRANCH=chore/state-firstscreen-20261228 (this record, on main c906459a). The batch's other branches:
  release/january-bundle (#388) and chore/repin-firstscreen-20261228 (#389).
LAST_GREEN_SHA=c906459a (main, #389): push CI 52287050003 and Reproducible build 52287049994, both success;
  MERGE_VERIFY=PASS (parents 2eea158a and 38507bbd, tree 3e3f74be).
LAST_VERIFY=PASS 2026-12-28 (this record), scanners 3/3: 10230 at its exact head; the release head 10230
  (a4e5a2e2); the re-pin head 10230 (38507bbd).
CODEX_PENDING=NONE
GPT_REQUEST_ID=NONE
GPT_THREAD_URL=NONE
GPT_REQUEST_STATE=NONE
OWNER_BOUNDARY=THE SITTING FROM 2027-01-11, BY 2027-01-21 (see Open). The drills and one normal Daily App
  Check are already authorized (point 4 of the T3 and T4 of 2026-12-28), once each, after the owner has
  set up healthchecks.io. The EXP-09 read, the pilot's disable and any revoke each need their own line.
NEXT_ACTION=Claude: after this record merges, verify it and fast-forward local main; then wait. At the
  owner's first message from 2027-01-11, offer the sitting. When the owner reports an ordinary analysis,
  record what showed: the new screen, the loss line (4H), the reference (BTC, ETH, SOL).
```
Replace this block; do not stack the old one under it. Git keeps the old one.

## History index
One line per record since 2026-10-01. Read one with `git show <sha>:STATE.md`.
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
