# Changelog

All notable changes to this project are recorded here.

## 2027-01-02 - Three percentages for every coin and every timeframe, and the release UCPE-PROD-BAKHANANG-20270102-A

Owner ruling of 2026-12-31 (nine points). Production serves e9cbeb3e (UCPE-PROD-TONGQUAN-20261230-A) until the owner's one
deploy.

Added:
- Up, down and about still, in every timeframe and for every coin that an exchange lists, also where the analysis itself is
  refused for want of data. Only the still share is estimated: from how often this coin came back to its start before, joined
  with other coins, with constants fitted on spot prices up to 2026-06-30. The rest is halved, because the app does not know
  the direction, and the page says so. It is no accuracy claim: whether the still share fits coming prices is not known yet.
- `chances` (`detail/chances.py`, schema `chances.v1`), for the owner's own analyses only: every figure and width and the
  sentences about them, where the numbers come from (this coin, other coins, or both), and the time when they are over. Built
  after the analysis, never saved, never scored. If it cannot be built the answer is as before, without it.
- A longer price history (up to 800 candles on 15m, 1H and 4H) read beside the analysis. The analysis itself keeps its own
  candles. Nobody waits more than two seconds for it; OKX gets at most three such requests in four seconds. A whole answer is
  kept in memory until that timeframe's next close, so a second press counts over the same history at once. The numbers can
  still move a little with the spread between buyers and sellers.
- On the board a bar in three parts beside each coin, for 24 hours. Once the next 4-hour close is due it turns grey and, where no
  loss figure says so, names its start ("Số cũ từ …"). It leaves with the loss figure. In a detail the figures stay after their
  time, grey, under a title that says they are over.
- Eleven coins on which this way was never tested, BTC, ETH and SOL among them, carry a sentence that says so. So does a dollar
  token below 0.99 dollar, on the board too: its still share may be far too high.

Changed:
- The older formula still feeds the gates, the stored forecasts and the scoring, unchanged. Its figures, "Directional edge" and
  the score left the open part of a detail: they stand in the technical part, the raw data and Lịch sử, under the name of the
  stored method. For BTC, ETH and SOL the counted reference moved there too; what is stored for them is the same.
- A refused analysis that has percentages opens on a press, says first why it was refused, and can be tried again there, except
  where the exchange has too few candles.

Fixed:
- Scoring, live as soon as this is merged because the hourly job reads `main`. A coin that stopped trading is scored: its last
  candle counts as closed 72 hours after the forecast's end when no candle follows it (F4). A price exactly on the edge of
  the band is no clear move: the label compares the stored numbers as exact decimals (F7). New outcomes say resolver-v2c;
  stored ones are never touched.
- OKX's "too many requests" (50011) was read as an unknown coin where it came with HTTP status 200. It is now a trouble of the
  exchange, as with status 429; the automation route answers UPSTREAM_UNAVAILABLE for it instead of UNSUPPORTED_SYMBOL.

Unchanged: score, gates, action rules, H2, NO_TRADE, the 24-hour loss line, the database, `persistence/repository.py` and
`config/settings.py` (pinned).

## 2026-12-30 - One board for all coins, the whole app in Vietnamese, and the release UCPE-PROD-TONGQUAN-20261230-A

Owner rulings of 2026-12-29: build on now, not only maintenance; the drawing and its words (11 points); the age of a result and
the last sentences (6 points). Production serves 2eea158a (UCPE-PROD-FIRSTSCREEN-20261228-A) until the owner's one deploy.

Added:
- One board: up to five coins, each in all six timeframes, for one press. A coin stands in one band: how much the next 24 hours
  may take (4H loss line) with "App chưa kiểm chứng.", and six cells that say where it has fallen too hard before. A cell opens
  the detail in place, without a request. Coins stand in the order entered; nothing is ranked, by order, colour or size.
- NO_TRADE stands in the part that stays in sight, with its reason, counted from the answers, and in the detail of every
  analysis for which the backend sends it (not in an emergency stop or where data are missing: those say so).
- `board_display` (`detail/board_display.py`, schema `board-display.v1`), for the owner's own analyses only: 0 to 5 red
  blocks, the sentence about the worst falls as real falls of the price, a fixed example in đồng, and the times when a figure
  gets old and is over. Built after `analysis_hash`, never saved, never scored. A cell is red only where the gate warns.
- The age of a result: once the next 4-hour close is due the board says in amber that its figures are old; after 24 hours the
  loss figure and the example are gone. The page compares the backend's times with its clock and never asks again by itself.
- The page speaks plain Vietnamese: every label, reason and error. Code and backend JSON keep their English sentences as the
  meaning; one table in `frontend/app.js` (VI-TABLE) shows them in Vietnamese. The tab "Kỹ thuật" stays English.
- "Dán tin RADAR vào đây": a pasted Radar message fills in its coins; its stocks and gold are offered and never chosen.
  `#coins=STRK,HOME` in the address fills the list too. Neither starts an analysis.
- Beside every loss figure: for a coin Radar has just named such days may come more often (counted on old prices).
- A new look, drawn for the phone first: an arcade machine in a neon city, with a pixel font of our own (`scripts/make_font.py`,
  kept as text), a name and a picture for the home screen. Decoration never answers a result and rests with reduced motion.
- After a failed save the store is asked once whether it still works; if it answers, the saves that wait are sent. Nothing is
  sent twice (`persistence/store_question.py`, the owner's word beside S8).

Changed:
- The save queue holds 36 (one press is 30). A full queue, a failed note or a snapshot that cannot be built costs only the
  analysis concerned. A stopping app waits at most 20 s for the saves it has accepted; what is not stored by then is lost.
- History lists the newest 300 of the owner's analyses, however many automatic ones lie between, and a record looks like a live
  detail. Opening the history or the watchlist can no longer stop saving for 60 seconds.
- Answers are compressed (one analysis 59 KB -> 10 KB), except /healthcheck, the sign-in and the F1 automation route.
- New head of a result, "NO_TRADE: app không báo mua hay bán", and new title of the loss line. The old up/down chances stand in
  a closed fold that says they are no better than a coin toss.

Removed: the tabs "Single" and "Batch", the cards, the heat colours, the comparison of one timeframe. `/v1/analyze_batch` stays.

Fixed (found by the hunts of 2026-12-29):
- A small note that could not be stored made the app drop the forecast. The forecast now goes first.
- Coins with a one-letter name (A, C, F, G, S, T, U, W) can be analysed, and their stored forecasts are scored.
- A remembered market answer ends when its open candle closes, so two analyses around a close no longer disagree.
- The first screen says "đã đối chiếu OKX" only when the newest candle was compared; otherwise it says which one was.
- A news headline is tagged with a coin only by its whole ticker, and a news link is stored only for a stored article.
- "Vì sao?" no longer makes a scrolled page jump to the top.

Unchanged: score, gates, action rules, H2, NO_TRADE, the loss line's formula and conditions, the scoring rules, the database,
`persistence/repository.py` and `config/settings.py` (pinned). For the next release, by the owner's ruling: two rare scoring cases
(F4, F7) and the notebook "Lần trước tôi xem mã này".

## 2026-12-28 - A Vietnamese first screen, alarms, a quarterly backup, and the release UCPE-PROD-FIRSTSCREEN-20261228-A

Owner ruling of 2026-12-28: the product is a market monitor with an honest risk gauge; after this bundle, maintenance.
Production serves bdd5a962 (UCPE-PROD-MONTHFIX-20261228-A) until the owner's one deploy of this release.

Added:
- The first screen, on every timeframe and in Batch: is the data good, the 24-hour loss line (4H), and why NO_TRADE, in
  Vietnamese and with Vietnam time. The server words it (`detail/first_screen.py`, response key `first_screen`); the page
  computes nothing. It is made only for the owner's own analyses, after `analysis_hash`, and is never saved.
- "Not validated by UCPE" is a line of its own, in bold, as in the approved picture (`risk_line.display.validation_line`).
- The old up/down chances leave the first screen. Detail shows them as "Con số cũ, chỉ để tham khảo" with what was
  measured: on Binance USDT futures 2021-2024 their direction was no better than a coin toss.
- `daily-check.yml` with `scripts/app_check.py`: at most four times a day the running release is checked on AVAX and PAXG
  with public prices. It asks for no BTC or ETH price, saves nothing, and prints no price and no loss figure.
- `scripts/report_alarm.py` and `scripts/alarm_setup.py`: the daily check and the scoring job report to healthchecks.io,
  which warns the owner of a failure, of silence, and of a writer token about to expire. Without the key nothing is sent.
- `docs/CANH_BAO_UCPE.md`: the owner's page: what each alarm means, the monthly renewal, the keys.
- `scripts/quarterly_backup.py`: one encrypted backup a quarter on the owner's Mac, and an offline restore rehearsal.

Unchanged: score, gates, action rules, H2, NO_TRADE, the loss line's formula and conditions, storage, scoring, the
database. A response without `first_screen` keeps its old layout, and reopened runs look the same.

## 2026-12-28 - The 1M timeframe answers again, and the release UCPE-PROD-MONTHFIX-20261228-A

Production serves e7fb9d8a (UCPE-PROD-VENUEFIX-20261227-A) until the owner's one deploy of this release.

Fixed:
- The app counted every month as 30 days. Since 27e81e2 (merged 2026-09-13, #90) bars must meet exactly, so real monthly
  bars were refused ("Candles must be exactly adjacent.") and 1M gave no result for any coin with 24 months of history.
  The tests used 30-day "months" and could not see it; they now use calendar months.
- New `normalizers/bar_time.py`: a monthly bar closes on the first of the next month, 00:00 UTC, and a monthly horizon
  ends that many calendar months later. The candle mappers, Detail's times and the saved row use it.

Unchanged: every other timeframe, the freshness window (1.5 x 30 days), the 24-month minimum history, gates, action rules, H2,
NO_TRADE, the response schema and the screen's code. 1M rows are still never scored: tc-v1 and the resolver refuse 1M.

## 2026-12-27 - Binance prices are asked for again, and the release UCPE-PROD-VENUEFIX-20261227-A

Production serves 46025e70 (UCPE-PROD-LOSSLINE-20261227-A) until the owner's one deploy of this release.

Fixed:
- Binance's full coin list (`exchangeInfo`) is larger than the app's 10 MiB limit for one answer, so it was never read.
  The app took "the list could not be read" for "Binance does not list this coin", and used OKX alone for every coin that
  OKX also lists. Those coins got no 24-hour loss line, and BTC, ETH and SOL did not get the pooled reference of the
  Lean release.
- `adapters/public_market.py`: the list is asked for with filters (spot, trading, no permission sets).
- `adapters/symbol_universe.py`: an exchange is ruled out only when every list was read. Otherwise the availability is
  `TO_VERIFY`, and every exchange is asked for prices.
- `adapters/http_client.py`: an answer over the limit says "too large", not "timed out".

What changes in saved analyses: for a coin on both exchanges, the prices come from Binance, checked against OKX
(`CROSS_PROVIDER`, reference venue `BINANCE_PUBLIC`), instead of from OKX alone (`OKX_PUBLIC`). Older rows stay as they
are.

On BTC, ETH and SOL (15m, 1H, 4H) the pooled reference is now served, so by the Lean design those analyses add no
heuristic row.

Unchanged: gates, action rules, H2, NO_TRADE, the loss line's formula, the pooled reference itself, the response schema
and the screen's code.

## 2026-12-27 - The 24-hour loss line switched on, and the release UCPE-PROD-LOSSLINE-20261227-A

Production serves b22b6fdf (UCPE-PROD-LEAN-20261226-A) until the owner's one deploy of this release.

Changed:
- `RISK_LINE_ENABLED = True`: a user's 4H analysis of a USDT spot pair carries the 24-hour loss line, or one
  plain sentence saying why there is no number. Every other response, the saved run and the radar evidence stay the same.
- `index.html` gives `app.js` and `styles.css` one new cache token, `lossline-20261227-a`, because `app.js` changed.
- `scripts/release.py identity` names the deploy.

## 2026-12-26 - The 24-hour loss line (on main, switched off, not released)

Owner ruling of 2026-12-25. Nothing in this entry is shown to anyone: `RISK_LINE_ENABLED = False`, and with the switch off
every response equals the Lean release's.

Added:
- `detail/risk_line.py`: for a user's 4H analysis of a USDT spot coin on Binance, the 24-hour loss that an estimated 1 day
  in 20 exceeds. It is the 5% point of the frozen 4H `distributional-v1` table times the scale of the snapshot's own closed
  candles: no new request, fit or constant. It is not validated by UCPE, and says so.
- It gives no number, with a plain reason, for a coin that follows another price (stablecoins, gold, wrapped coins, tokenized
  stocks, or a coin whose highest and lowest closes in the analysis's own candles, about 34 days, differ by less than 2%),
  for another venue, for data that is not live or not reliable enough, and for an unusable scale.
- `risk_line` in the response model and `schemas/response.schema.json`: optional, closed, attached after `analysis_hash`. It
  is never saved: no database row, saved run, event or radar evidence carries it, and a reopened run does not show it.
- `frontend/app.js`: one block in Detail, after the decision checks. It draws the backend's sentences and computes nothing.

Unchanged: score, gates, action, H2, NO_TRADE, probabilities, the prediction ledger and `radar_evidence`.

## 2026-12-26 - The Lean Quant Release: activation, and the release UCPE-PROD-LEAN-20261226-A

It records #374 and this release's own changes. Production serves 49ab0855 until the owner's one deploy of this release.

Changed:
- #374: `LEAN_REFERENCE_ENABLED = True`. The pooled reference of #372 is served for USER_REQUESTED default-method
  analyses of the nine named cells on Binance. Every other analysis, and the radar evidence, stays the heuristic.
- #374: Recent Analysis lists a served reference while the app's session memory holds it. Its receipt says so, and Detail
  makes no saving claim.
- This release: `index.html` gives `app.js` and `styles.css` one new cache token, `lean-20261226-a`, because both files
  have changed since 49ab0855 (#372, #374).
- This release: `scripts/release.py identity` names the deploy.

Added:
- This release: the README section on the market data's source, attribution and licence (owner ruling P6, 2026-12-25).
  It licenses only the numbers calculated from Binance data, under CC BY-NC-SA 4.0, and nothing else here.

## 2026-11-27 - The Lean Quant Release: the dormant pooled reference (on main, not released)

It records #372, and the three dormant NGA tools of #368, #369 and #370. Nothing in this entry is released:
production still serves 49ab0855. The reference is switched off (`LEAN_REFERENCE_ENABLED = False`), so every response
is unchanged apart from the static banner text of the next deploy.

Added:
- #372: `quant_ng/reference_pooled.py`, the methodology `reference-pooled-tk-v1` (owner rulings P1-P10, 2026-11-26).
  - **What it measures:** the share T/K of matured six-bar terminal returns that ended inside the request-time cost
    band, over a pooled 7-day (15m) or 28-day (1H, 4H) memory on the 3-bar lattice. K is exactly 224, 224 or 56 for
    a full gap-free window.
  - **What it leaves out:** no prior, no fitted constant, no new threshold and no interval.
  - **The rest of the triplet:** Up and Down split the rest equally, so the reference carries no direction.
- #372: `quant_ng/pipeline_ng.py` gains `run_pipeline_reference`. It shares the legacy feature, score, gate and hash
  steps, and replaces only the probability and timeout states.
- #372: `api/analysis_service.py` wires the reference behind the switch, and only for USER_REQUESTED default-method
  analyses of nine named cells: BTC/USDT, ETH/USDT and SOL/USDT at 15m, 1H and 4H on Binance.
  - **Fallback:** every refusal falls back to the heuristic, with its reason in `reference_state`.
  - **Data:** 15m and 1H make one bounded Binance klines request; 4H uses the snapshot.
  - **Persistence:** a served reference writes no prediction, feature or derivatives row. Its run row and its detail
    are saved, and the detail carries `reference_state`.
- #372: `reference_state` in the response model and `schemas/response.schema.json`, closed and conditional.
- #372: the brief, synthesis, decision view, saved-run view and `frontend/app.js` carry the reference's own identity
  ("descriptive historical frequency, not a validated forecast"). The banner is true for both methodologies.
- #368: `scripts/quant_ng_capture_log.py`, dormant, MOCK-only checks of the proposed capture-time contract.
- #369: `scripts/quant_ng_share_kernel.py`, the exact synthetic risk map of coefficient-prior sharing (EXP-05 stage 0,
  run once and consumed, nothing adopted).
- #370: `scripts/quant_ng_object_name.py`, the token-safe reversible object-name encoding (C-2 naming option (b)).

Changed:
- #372: the `quant_ng` import guard names the new statements exactly and now refuses dynamic imports.
- #372: the history-capability pin names the single call site, inside the reference branch.
- #372: `CURRENT_DELTA_PATHS` lists the guarded files changed and not yet deployed.

## 2026-11-26 - EXP-04: the stage-1 synthetic null harness (on main, not released)

It records #365, and the documentation correction in #364. Nothing in this entry is released: production still
serves 49ab0855, and the harness is not part of its runtime. The harness is synthetic only. It decides nothing,
adopts no constant and makes no claim.

Added:
- #365: `scripts/quant_ng_null_design.py`, the synthetic-only null and power harness for EXP-04 stage 1, the
  inference design of the universe claim (owner ruling P, 2026-11-25; preregistration d3 and specification d3, kept
  local). Its seeds come from the namespace `UCPE-EXP04-STAGE1-v2` (owner ruling OD-EXP04-1 = A). It has four stages
  (DEV, VAL, KAT, BENCH) and reports Clopper-Pearson intervals, size classes, power cells, decisions and minimum
  detectable effects; every constant stays PROPOSED. It uses no network, no real data, no child process and no
  database: an audit hook refuses network and process creation and any write outside its output folder except the
  validation run's consumed marker, and `plan` and `benchmark` may write nothing. A validation run is single-use: its
  consumed marker refuses a second one. The one validation run has been made, its outputs stay local, and it is
  never rerun.
- #365: `tests/scripts/test_quant_ng_null_design.py`, 141 tests including known-answer tests. An autouse fixture
  refuses any DEV or VAL draw in every test (incident M1). The two child-process tests take their root from a helper
  that discards a temporary-directory name holding a protected token, after the first CI run failed on
  `tmp615a3l43`; an AST test keeps every temporary directory inside that helper.
- #365: one row in `docs/TOOLING_INVENTORY.md` (ACTIVE_OWNER_TOOL, owner-local).

Changed:
- #364: `docs/NG_SCALE_CONTRACTS.md` now describes the NG4 lattice as it is on main: the reviewed switch (#349) for
  one 14-day TEST_ONLY window from 2026-11-23T00:00Z, NOT_CONFIGURED without its writer, WINDOW_CLOSED after the
  window, and migration 0019 applied once (run 44133908695).

## 2026-11-24 - NGA: the dormant registry v2 (on main, not released)

It records #361. Nothing in this entry is released: production still serves 49ab0855. The served path does not
change: the analysis service still builds the empty v1 registry, and the NG pipeline stays switched off.

Added:
- #361: `quant_ng/registry.py` gains the dormant `quant-ng-registry.v2` with NGA v2's vocabulary (owner ruling
  NG6-D1 = A): six research statuses, five claim statuses, F.3's six serving states plus the provisional
  HOLD_HIDDEN_REFERENCE, and five independent permission flags. `validate_registry_v2` first checks the entry,
  claim-record and authorization-reference shapes approved under NG6-D2, then refuses everything beyond the initial
  state: any authorization, any claim, any true permission flag, any serving state other than HOLD_HIDDEN_REFERENCE,
  any research status other than NONE or SHADOW, and any claim status other than NOT_RUN. The populations
  `E1_OPERATIONAL` (the TEST_ONLY pilot's) and `E4_USER_REQUESTED` are refused by name as claim evidence. It reads
  each input mapping once and returns read-only snapshots.

Changed:
- #361: `serving_state` validates a v2 registry with `validate_registry_v2` and every other schema exactly as
  before (`validate_registry`, which refuses v2 as unsupported); for the same entry its result is field-identical.
  `ServingState` now refuses a status other than NONE or SHADOW, and a slot policy other than KEEP_HOLD's.
  `docs/NG_SCALE_CONTRACTS.md` gains a "Registry v2 (dormant)" section that names the open items NG6-R1 to NG6-R5.

## 2026-11-19 - NG4: the EXP-09 route, and migrations 0019/0020 registered (on main, not released)

It records #356, #357 and #358. Nothing in this entry is released: production still serves 49ab0855, and none of
these files is in its runtime.

Added:
- #357: `scripts/ng4_pilot_exp09.py`, the read-only EXP-09 measurement of the NG4 pilot. It reads in one REPEATABLE
  READ, READ ONLY transaction that always ends in ROLLBACK, and reads only counts, statuses, timestamps and
  whole-table sizes of `ucpe_lattice`, through an identifier allowlist. It never reads a probability, price or band
  value, nothing from the statistics catalogs, and no whole row. It refuses NO_READ_PATH, measuring nothing, unless
  the reading role is a superuser or has BYPASSRLS with USAGE and SELECT, and it sets `row_security` off so a
  filtered read fails instead of returning zeros. It applies no threshold: it reports issued and accounted
  fractions, unlogged runs, timing, receipts, occupancy and capacity. Its scratch rehearsal (`run_scratch.sh ...
  exp09`) runs on every pull request that touches the route.

Changed:
- #356: migrations 0019 and 0020 are in the release registry as additive (applied together by run 44133908695), so
  `scripts/release.py rollback-check` now assesses them; a rollback to P7P lists both and keeps working. The check
  also counts `migrations/authored/` files at the target as present. **Rule:** an authored migration must now be
  registered like a top-level one, with `"applied_run": null` until it is applied; until then check 5c blocks every
  release, and the registry test's `unapplied == []` assertion must be edited to name it.
- #358: the EXP-09 route is registered at `.github/workflows/ng4-pilot-exp09.yml` (dispatch-only; it has never
  run). Each read is a separate owner one-shot; the end-of-window read must not start before 2026-12-07T00:10Z,
  or it is refused with END_NOT_SETTLED.

## 2026-11-18 - the source-integrity guard re-pinned to UCPE-PROD-NG4P-20261118-B (on main; no runtime change)

It records #353. Production's bytes did not change: the guard and the release registry now name what production
already serves.

Changed:
- #353: `scripts/release.py repin` produced its deterministic three-file commit from production's bytes. The runtime
  baseline (`ops/hf_runtime_baseline.json`), the release registry's new entry and the guard test now name
  UCPE-PROD-NG4P-20261118-B at 49ab0855, and the guard's expected runtime delta is empty. The guard run dispatched on
  main right after the merge (44354977319) read HEALTHY three times, with the pin, the live Space and the intended
  release all agreeing. No guard run ran between the deploy and the re-pin (none between dispatch 44323378283 on D
  and dispatch 44354977319 on R), so none reported the expected drift.

## 2026-11-18 - NG4: the pilot switched on and released as UCPE-PROD-NG4P-20261118-B

It records #348, #349 and #351, and it carries every entry below back to the P7P release (2026-10-17), each headed
"on main, not released" when it was written: production serves 49ab0855, whose 21-file runtime delta since
27edbcad the owner accepted by its digest.

Changed:
- #348: `scripts/resolver_credential.py` accepts the dashboard's newer `[YOUR-DATABASE-PASSWORD]` placeholder as well as
  `[YOUR-PASSWORD]`, so the credential step no longer refuses the session-pooler string the dashboard shows today. The
  docstring of `scripts/space_db_credential.py` (E2's helper), three runbooks and the tests follow. It also carries
  the CHANGELOG entry for #345.
- #349: the NG4 pilot is switched on, per the owner's rulings of 2026-11-18. `LATTICE_ENABLED` is true and the window
  is fixed: it starts 2026-11-23T00:00:00Z, has its day-7 checkpoint at 2026-11-30T00:00:00Z and ends
  2026-12-07T00:00:00Z. The writer's connection comes only from the Space secret `UCPE_LATTICE_DB_URL`, never from
  the code. The runner fails closed: without that secret it reports NOT_CONFIGURED, and after the end WINDOW_CLOSED.
  A restart loses only in-process state; the instants it misses stay unlogged and are never backfilled.
- #351: `index.html` gives `app.js` and `styles.css` one new cache token, `ng4p-20261118-b`, because `app.js` had
  changed since the live build (#285). The release identity becomes UCPE-PROD-NG4P-20261118-B, since the release tool
  refuses to reuse -A.

Released:
- UCPE-PROD-NG4P-20261118-B was deployed once on 2026-11-18 at 15:51 UTC, under the owner's one-shot authorization.
  It fast-forwarded production from 27edbcad (UCPE-PROD-P7P-20261017-A) to 49ab0855. The preflight passed all nine
  checks first, and the owner accepted the 21-file runtime delta by its digest. Afterwards production was RUNNING at
  49ab0855 with health 200, and served this release's identity and the exact bytes of its index.html, app.js and
  styles.css.

Notes:
- The window opens at 2026-11-23T00:00:00Z. No change to the Space is allowed inside it. After the end, the owner's
  planned disable step removes the login and deletes the Space secret.
- The guard baseline still names the previous release until the re-pin, the next PR, merges.

## 2026-11-18 - NG4: the credential step's login SQL is guarded (owner ruling D; on main, not released)

It records #345. Nothing in this entry is released.

Changed:
- #345: `scripts/lattice_space_credential.py` now writes one guarded block instead of a bare `ALTER ROLE … LOGIN`. It
  refuses (codes UPL01–UPL08) before granting anything unless the pilot's login role is still in its applied state:
  no login, no inheritance or powers, a connection limit of 3 and no expiry, one membership (the writer), its three
  session limits, no other member and nobody else able to switch into it, the apply's privilege checks, and at
  most read-only reach to `extensions.pg_stat_statements` and `extensions.pg_stat_statements_info` outside
  pg_catalog, information_schema, public and ucpe_lattice. The scratch rehearsal plants 15 violations and proves
  each refusal.

Notes:
- Publishing is not activation. The owner then ran the credential step (2026-11-18, owner-attested): the login was
  granted and the Space secret set. The lattice stays OFF until a reviewed switch-on and a deploy.

## 2026-11-17 - NG4: the DDL event triggers named; the one-shot apply workflow registered (on main, not released)

It records #341 and #342. Nothing in this entry is released.

Added:
- #341: the read-only preflight's report also lists the database's DDL event triggers: name, event and enabled state,
  never a definition, at most 20. Names are filtered like the role names, and only known event and state values are
  printed. The script fails closed if the list disagrees with its own count.
- #342: the one-shot apply workflow `.github/workflows/apply-migration-0019.yml` is registered, a 100% rename of the
  reviewed authored file. It is dispatch-only, with two required inputs (the reviewed main SHA and a confirmation
  token), and it runs only in the `production-db-owner` Environment, whose one approver is the owner.

Notes:
- Registering is not applying. Later, under the owner's separate one-shot authorizations: the fourth read (run
  44113873249, READY) named the four provider triggers, the owner accepted their assessment, and the one apply (run
  44133908695) applied 0019, the pilot capacity and 0020 once. Both runs are consumed and are never rerun.
- The lattice stays OFF: no login, credential, Space secret, switch-on or deploy.

## 2026-11-17 - NG4: owner ruling A, a named read-only exception to the BYPASSRLS check (on main, not released)

It records #339. Nothing in this entry is released.

Changed:
- #339: the preflight, the apply route and 0019's own guard accept exactly two provider roles, `supabase_etl_admin`
  and `supabase_read_only_user`, as BYPASSRLS members of `pg_read_all_data` (read only). Any other name, and any
  member of `pg_write_all_data`, is still refused. The check now follows indirect memberships and is schema-qualified.
  The preflight also reports two informational facts: how many of the two named readers hold that read-only
  exception (`bypassrls_allowlisted_readers`), and how many other roles can SET ROLE to one of them or hold ADMIN on
  one (`named_reader_set_role_paths`).
  0019 was re-pinned, not applied.

Notes:
- The third read (run 44039032076) then returned READY. Commit timestamps stay off: HOLD-1 is ruled, and
  COMMIT_UNKNOWN receipts are accepted.

## 2026-11-17 - NG4: the read-only preflight names the roles behind its BYPASSRLS check (on main, not released)

It records #336. Nothing in this entry is released.

Added:
- #336: the preflight's report lists each role behind `no_bypassrls_data_role_member` and which data role it holds
  (catalog identifiers only, at most 20, with names that are not plain identifiers or look like tokens replaced).
  This is one extra catalog query inside the same read-only transaction, and the verdict logic is unchanged.

Notes:
- The pilot's first production read (run 43916685548, 2026-11-16) returned NOT_READY on that one check. A second read
  (run 44012717250, 2026-11-17) named two provider roles holding read-only data access. Both reads are consumed.
- Publishing is not activation: the lattice is OFF, and 0019 and 0020 are not applied.

## 2026-11-16 - NG4: the pilot's separate login (W2) and the registered read-only preflight (on main, not released)

It records #332 and #333. Nothing in this entry is released.

Added:
- #332: migration 0020 (`migrations/authored/0020_lattice_space_login.sql`), AUTHORED and NOT APPLIED: the pilot's
  own least-privilege login `ucpe_lattice_space`, which can only call the lattice writer's three functions and is
  created with no password (NOLOGIN) until the owner's credential step. The one-shot route now applies 0019, the
  pilot capacity and 0020 in one transaction; an owner-only credential helper and a runbook
  (`docs/runbooks/NG4_PILOT_W2.md`) cover the credential, the disable after the pilot and the rollback.
- #332 also repairs both authored workflows' scratch steps, and every pull request now runs those steps verbatim.
- #333: the read-only preflight workflow is registered (`.github/workflows/ng4-pilot-preflight.yml`). It runs only
  when the owner starts it, and only after the owner approves it in the protected `production-db-owner` environment.

Notes:
- #332's first CI run failed both new authored-step jobs: the step runner left a bytecode cache in the checkout,
  which the scripts' safety audit refused. One repair, then all checks passed.
- Publishing is not activation: the lattice is OFF, 0019 and 0020 are not applied, no role or credential exists, and
  the apply workflow stays disabled.

## 2026-11-06 - NG4: the TEST_ONLY pilot's dormant build (on main, not released)

It records #329. Nothing in this entry is released.

Added:
- #329: the owner's pilot values (SOL/USDT on Binance, 15m/1H/4H/1D, 14 days with a day-7 checkpoint, capacity
  1,200 with a warning at 600, and test-only placeholder priors of 0.5 that are never statistical evidence) in
  `quant_ng/lattice.py`, with a pilot mode that gives each lattice slot exactly one entry; a dormant runner,
  `lattice_pilot.py`, started from one call in the app's startup that does nothing while the lattice is OFF; and a
  read-only production preflight and a one-shot apply route for migration 0019, both authored but disabled (their
  workflows sit outside `.github/workflows`, so GitHub cannot run them).
- The pull-request rehearsal of migration 0019 gains a third run that rehearses that route on scratch PostgreSQL 16.

Notes:
- Publishing is not activation: the lattice is OFF, no start is set, no writer is configured, no migration is applied
  and no workflow is enabled.
- Found after the merge: neither authored workflow's scratch step could run as published; the repair is in the next
  change, before either is enabled.

## 2026-11-05 - NG4: the dormant lattice and its separate store (on main, not released)

It records #326. Nothing in this entry is released.

Added:
- #326: `quant_ng/lattice.py` and `persistence/lattice_store.py`, the TEST_ONLY operations lattice,
  behind a switch that is OFF (`LATTICE_ENABLED = False`, a code constant), with no cell, no prior
  and nothing importing it. Built under the owner's NG4-D1 (Route S), NG4-D2 and NG4-D3 of
  2026-11-05.
- Migration 0019 (`migrations/authored/0019_lattice_evidence.sql`), AUTHORED and NOT APPLIED: a
  separate, append-only schema `ucpe_lattice` that no existing reader can see, written only
  through three locked-down functions, with receipts that hold PostgreSQL's true commit time or
  say COMMIT_UNKNOWN. It sits outside every migration glob, and `scripts/apply_migrations.py`
  refuses it by name.
- A pull-request-only workflow, `migration-0019-rehearsal.yml`, that rehearses 0019 on a scratch
  PostgreSQL 16 cluster with commit-time tracking off and on.

Notes:
- Publishing is not activation: nothing is applied, no database is touched, and turning the
  lattice on needs a reviewed code change and its own authorizations.

## 2026-11-05 - NG3: the dormant wiring of the parallel pipeline (on main, not released)

It records #323. Nothing in this entry is released.

Added:
- #323: the analysis service can route a recorded human analysis through NG1's parallel pipeline,
  behind a switch that is OFF (`NG_PIPELINE_ENABLED = False`, a code constant; no setting or
  request can turn it on). Built under the owner's R3a of 2026-11-04. With the switch OFF every
  served byte, hash, gate, timestamp and stored row is unchanged, which 92 frozen cases check.
  The response schema gains one optional, closed `ng_serving` property, which is only ever
  present with the switch ON and then only holds hidden or unavailable states.

Notes:
- Publishing is not activation: turning the switch on needs a reviewed code change and its own
  authorization.
- Migration 0019 is not included; the owner deferred it to the lattice milestone.

## 2026-11-04 - NG1: the dormant registry and parallel pipeline (on main, not released)

It records #320. Nothing in this entry is released.

Added:
- #320: `quant_ng/registry.py` and `quant_ng/pipeline_ng.py`, built to the owner's rulings of
  2026-11-03. The registry encodes OD-NG-4 KEEP_HOLD (the heuristic stays authoritative and the
  reference is hidden, as one explicit slot policy) and OD-NG-2 DEFER (no policy identity; the
  recipe is the cohort); it admits no accepted cell, claim or authorization. The parallel pipeline
  re-composes the legacy pipeline step for step and must equal it, analysis hash included, on 45
  frozen cases; its own serving block sits outside the hashed result.

Notes:
- Nothing in the product imports either module in this release, so the running app is unaffected.
- The dormancy guard gained one narrow, tested exemption: the pipeline's one import of the
  composite gate function.

## 2026-11-01 - A fix for a time-dependent test, and risk-based review routing in CLAUDE.md (on main, not released)

It records #315 and #317. Nothing in this entry is released.

Fixed:
- #315: a test of the dormant fetch tool failed at random. Its helper built mock zip files that
  embedded the current time, and the test rebuilt the expected bytes later, so it failed whenever
  the clock crossed a two-second step in between. It failed two CI runs on 2026-10-31. Every test
  zip helper whose bytes are hashed or rebuilt now uses a fixed time, and one new test checks that
  a zip built twice, seconds apart, is identical. Tests only; no product code changed.

Changed:
- #317: `CLAUDE.md` now carries the owner's risk-based review routing. Each task is first
  classified by tier, irreversibility, exposure and scientific risk. Read-only documents and
  ordinary mechanical changes get deterministic checks and the master's audit; sensitive and
  contract or quant changes get a review of the actual change and its consumers, independent
  where required. Rounds are consolidated, later checks cover only what changed, and a stalled
  review is stopped and re-briefed. No mandatory review, gate, scanner or owner step is removed.

Notes:
- Neither change touches a deployed file, so the running app is unaffected.

## 2026-11-01 - A MOCK/OFFLINE S1 listing-decision engine (on main, not released)

It records #313. Nothing in this entry is released.

Added:
- #313: `scripts/quant_ng_s1.py`, a dormant tool that decides the archive survivorship check (S1)
  from already-parsed mock listing observations, under an explicit plan that rules every S1
  choice. It applies the reviewed order: run-level stops first (including an empty listing), then
  each probe symbol's outcome, then the run's outcome. It accepts only mock hosts, refuses any plan
  marked owner-ruled, refuses duplicate keys, never probes BTCUSDT or ETHUSDT, and never turns a
  missing probe into a pass.

Notes:
- It contains no network code and reads only the two files it is given. Nothing in the product
  imports it, and no deployed file changes, so the running app is unaffected. Every real-run S1
  value is unruled, and no survivorship claim is made from mock tests.

## 2026-10-31 - (b2) MOCK/OFFLINE engineering for the archive chain (on main, not released)

It records #310. Nothing in this entry is released.

Added:
- #310: MOCK-only engineering for the archive fetch chain, under the owner's ruling that (b2) is
  mock and offline work only. The fetch tool accepts only mock archives carrying a mock marker.
  The parser verifies each file while streaming it, re-checks its digest when it parses it, and
  records each file's identity, its latest bar close before the cutoff and any close-time
  anomalies. A new policy validator (`scripts/quant_ng_policy.py`) reads a digest-pinned policy
  file in which every unruled real-data choice is an explicit, tested parameter with no silent
  default; a policy marked owner-ruled is refused unless its digest is in an allowlist that is
  empty. A new assembler (`scripts/quant_ng_assemble.py`) re-derives the parse from the verified
  files and binds the policy and evidence files by digest. The universe builder accepts a mock
  bundle only after re-deriving it, and stamps the result MOCK: never F3-clean, never
  admissible, and refused by the fit tool.

Notes:
- Options that are unruled or cannot yet be built are refused by name, for example the
  revision checks that need recorded capture times, document evidence for exclusions, a
  proxy-names list, per-window completeness thresholds and one close-time option.
- Nothing in the product imports these tools, and no deployed file changes, so the running app
  is unaffected. No real data, network or download path exists, and no scientific validity is
  claimed from mock tests. The synthetic builder's output is unchanged.

## 2026-10-30 - The C10 evaluation-row producer, synthetic only (on main, not released)

It records #307. Nothing in this entry is released.

Added:
- #307: `scripts/quant_ng_evalrows.py`, a dormant tool that schedules evaluation instants and
  labels exactly the resolvable ones for the C10 censoring tool. A row is labelled only when
  regular bars close exactly at its start and at its horizon end within the quarter, using the
  product's strict rule (up only above the band, down only below it, otherwise a timeout) in exact
  fractions. Every scheduled instant needs both arms' forecasts; one missing refuses the run. It
  writes the censoring tool's input, which never carries a price, and a record stamped synthetic.
  Its horizon, cadence and band are test-only settings, and three synthetic choices are named in
  the record: instants start at the quarter's first day, a missing forecast refuses the run, and
  one band applies to the whole run.

Notes:
- Classification, counting and score bounds stay in the C10 censoring tool, which is unchanged.
- Nothing in the product imports it, and no deployed file changes, so the running app is
  unaffected. No real-data path exists, and no scientific validity is claimed from synthetic
  tests.

## 2026-10-29 - C10 (A+) censoring accounting and G-1 (a′) trading at T, synthetic only (on main, not released)

It records #304. Nothing in this entry is released.

Added:
- #304: `scripts/quant_ng_censor.py`, a dormant accounting tool for the future evaluation-row
  stage, reading synthetic input only, with its horizon a test-only parameter. A row resolves only
  if the regular bar closing exactly at its horizon end exists. Every other row is counted with
  one reason, in this order: span end, halt, unknown, then confirmed delisting. Unknown is never
  pooled with delisting. Rows end by the quarter's end, and classification reads no bar closing
  after the earlier of the corpus end and the quarter end. Score bounds use exact fractions and
  one shared label per censored row for both arms. A claim holds only at the adverse end.

Changed:
- #304: the dormant universe builder, `scripts/quant_ng_corpus.py`, now admits a symbol at T only
  if its daily bar for the day before T exists with quote volume above zero. Otherwise the symbol
  is `not_admitted: not_trading_at_t`. The completeness rule and the universe rule file are
  unchanged.

Notes:
- Both follow the owner's 2026-10-29 rulings and are synthetic-only. They make no claim that
  real data is admissible; the provenance, availability and revision contracts are still unruled.
  Neither contains networking code.
- Nothing in the product imports either file, and no deployed file changes, so the running app is
  unaffected.

## 2026-10-29 - The parse layer for OD-NG-5(b) step (b1), MOCK fetch outputs only (on main, not released)

It records #301. Nothing in this entry is released.

Added:
- #301: `scripts/quant_ng_extract.py`, a dormant parser. It turns the archive kline files that
  the (b1) fetch tool verified into parsed daily bars and per-timeframe window counts at a
  UTC-midnight cutoff T. It reads only each row's open time, close time and quote-asset volume,
  never a price. Rows and files dated at or after T are discarded before any data check. Only
  files the manifest classes `ok` are parsed, each read once and re-hashed against the manifest.
  Off-grid bars fill no slot and add no volume; zero-volume regular bars count as present. Only
  a MOCK manifest is accepted, BTCUSDT and ETHUSDT are refused, and a refusal leaves nothing
  behind.

Notes:
- It writes no provenance record, so its output is not evidence the universe builder can use;
  the provenance contract is still unruled. It contains no networking code.
- Nothing in the product imports it, and it changes no deployed file, so the running app is
  unaffected.

## 2026-10-29 - Test pins for the dormant universe builder, and the model routing and worker rule in CLAUDE.md (on main, not released)

It records #297 and #298. Nothing in this entry is released.

Added:
- #297: four tests in `tests/scripts/test_quant_ng_corpus.py` pin refusals that the dormant
  universe builder already makes: a daily bar carrying any field but its open time and quote
  volume, a price included; a candidate carrying an unrecognised key, such as a delisting date; a
  coverage count above its history window, at 15m, 1H and 4H; and, with no freshness entry at all,
  every timeframe reported `unknown`, never fresh. The builder itself is unchanged.

Changed:
- #298: `CLAUDE.md` now carries the owner's model routing (the model and effort are chosen per
  milestone, from Opus Medium, High and XHIGH and Fable XHIGH and Max) and a worker rule. The rule
  allows at most two active safe lanes in total. Ordinary subagents may do bounded work but never
  count as a review the owner requires to be independent, which needs a separate, verified
  session. Codex execution through `./delegate.sh` is unchanged.

Notes:
- Neither change touches a deployed file, so the running app is unaffected.

## 2026-10-28 - The offline fetch executor for OD-NG-5(b) step (b1), mock archive only (on main, not released)

It records #294. Nothing in this entry is released.

Added:
- #294: `scripts/quant_ng_fetch.py`, a dormant executor that reads a plan's file list from a local
  mock archive folder, its only transport. Before reading any archive byte it validates the whole
  plan, refusing a path outside the archive's kline layout (a non-ASCII digit included), BTCUSDT or
  ETHUSDT, a refused base, a protected path fragment, and a plan over its request cap. Each file is
  classed ok, mismatch, checksum_malformed or missing against its official checksum; every byte
  string read is kept read-only under its digest, and a deterministic manifest (status `MOCK`) is
  written. Above the plan's unverified share it refuses, leaving nothing the run created.

Notes:
- It contains no networking code, under the owner's ruling F-RUN = (b1) only: offline, mocked and
  synthetic tooling. It does not fetch, parse klines or build evidence.
- Nothing in the product imports it, and it runs under the fit tool's write guard.
- It changes no deployed file, so the running app is unaffected.

## 2026-10-28 - The fit gate checks the universe snapshot's ruled identity (on main, not released)

It records #291. Nothing in this entry is released.

Changed:
- #291: `scripts/quant_ng_fit.py`, the dormant fit precondition gate, now refuses, before creating
  any output, a universe snapshot that is not a JSON object, or that lacks the ruled builder's id
  (`ucpe.universe.asof.v2`), status (`SYNTHETIC`), rule digest or F-C firewall. The ruled digest is
  pinned in the tool and tested equal to the builder's pin. The artifact records the snapshot's id,
  status and rule digest, and its tool and schema versions are now "2".

Notes:
- These are identity fields only: they do not prove the builder produced the file, and a row's
  symbol is not yet checked against the snapshot's membership.
- #291 is dormant and synthetic-only: nothing in the product imports it, and it has no network or
  fetch.
- It changes no deployed file, so the running app is unaffected.

## 2026-10-25 - The dormant as-of universe snapshot builder, synthetic-only (on main, not released)

It records #288. Nothing in this entry is released.

Changed:
- #288: `scripts/quant_ng_corpus.py`, with tests, builds one read-only as-of universe snapshot from
  pinned synthetic evidence, under the owner's ruling of OD-NG-5(a). The ruled values are in
  `ops/quant_ng/UNIVERSE_RULE_v1.json`, pinned by digest. It refuses any evidence that is not
  marked synthetic, and refuses to run without a completeness threshold marked as a synthetic test
  value, because that threshold is still unruled. BTCUSDT and ETHUSDT are never candidates.

Notes:
- #288 is dormant: nothing in the product imports it, it has no network or fetch, and it has never
  read market data. Real use waits on two further owner decisions, OD-NG-5(b) and OD-NG-7.
- It changes no deployed file, so the running app is unaffected.

## 2026-10-25 - Vietnam time beside UTC in the UI, and the fit tool's precondition gate, dormant (on main, not released)

It records #283 and #285. Nothing in this entry is released.

Changed:
- #285: the web UI shows Vietnam time (Asia/Ho_Chi_Minh) beside the UTC values it derives from. "last
  refreshed at ..." and the Recent list now render Vietnam time explicitly, where they used to take
  both the time zone and the locale from the viewer's own computer, so one screen read differently on
  two machines. Detail, Saved and Batch each show a Vietnam row immediately before each UTC row; every
  UTC row keeps its label and the backend's verbatim value. A value the record does not hold reads
  "Not kept in saved history." on both rows, never an invented time.
- #283: `scripts/quant_ng_fit.py`, with tests, adds the next-generation fit tool's precondition gate:
  it checks a fit plan's inputs, spans and cutoff, and refuses a plan that breaks any of its rules.
  It has no estimator, no universe rule and no real-data mode, and nothing in the product imports it.

Notes:
- #285 is display only: no API field, stored record, hash, candle boundary or evidence changes, and
  nothing is recomputed. Its owner ruling amended the detail view's row order to add the Vietnam rows.
- #285 changes `frontend/app.js`, a deployed file, so the running app differs from main until the
  next release; this entry is not that release.
- #283 is dormant: nothing in the product imports it, it has never been run on market data, and
  it fits nothing, because the estimator is deliberately absent.

## 2026-10-24 - Clearing the clipboard after each writer-token renewal (on main, not released)

It records #280. Nothing in this entry is released.

Changed:
- #280: `docs/runbooks/WRITER_CUTOVER.md` adds one step to the 30-day renewal advice: after
  replacing the `SUPABASE_WRITER_JWT` secret with the new token, clear the clipboard (step 7). The
  renewal card already said so; the runbook's own paragraph did not.

Notes:
- Documentation only: no code, schema, migration, gate, threshold or runtime behaviour change.
- The advice itself is unchanged: replace the token, never delete it, and an expired token makes
  every save fail while analyses are still served.

## 2026-10-23 - Weekly bars for the daily reference variant, dormant, and the writer runbook's current advice (on main, not released)

It records #275 and #277. Nothing in this entry is released.

Changed:
- #275: `quant_ng/reference_v1d.py` and `ops/quant_ng/REFERENCE_SPEC_v1d.json`, with tests and an
  update to `docs/NG_SCALE_CONTRACTS.md`, add weekly bars (1W) to the single-type daily variant, as
  the owner ruled, for development only:
  - weeks open on Monday at 00:00 UTC;
  - the 3-week lattice is anchored at 2026-09-21T00:00Z and extended backward only, and a weekly
    candle, a reference close, or a supplied anchor that closes or ends after that instant is
    refused;
  - the memory is all available history, and the pseudo-count is the existing "3 days of lattice
    rows" rule computed exactly (1/7 of a row);
  - daily bars, `reference.py` and `windows.py` are unchanged.
- #277: `docs/runbooks/WRITER_CUTOVER.md` now says the switch to the least-privilege writer is
  done and the writer's token is its only credential: never delete it; renew it by minting a new
  token, replacing the secret's value and clearing the clipboard; ask before revoking any key.

Notes:
- #275 is a proposal: the next-generation plan is not adopted, and nothing outside `quant_ng`
  imports the module: no served number, gate, stored row or response changes.
- No migration, gate, threshold or runtime behaviour change. The next release's runtime delta will
  include the module's weekly bars.

## 2026-10-23 - The next-generation window, reference and candidate tiers, dormant (on main, not released)

It records #272. Nothing in this entry is released.

Added:
- #272: five modules in `crypto_probability_engine/quant_ng`, with their specs and tests, and an
  update to `docs/NG_SCALE_CONTRACTS.md`:
  - `windows.py`: one validated, fail-closed candle window;
  - `reference.py`, with `ops/quant_ng/REFERENCE_SPEC_v1.json`: the day-type base-rate reference
    (spec v1, the research programme's frozen generation-2 reference), and `reference_v1d.py`,
    with `ops/quant_ng/REFERENCE_SPEC_v1d.json`: a single-type variant for daily bars (1D only),
    for development only;
  - `candidate.py`: the R4-C1 candidate behind an eligible artifact manifest, with a sigma guard
    and a named central range;
  - `availability.py`: monthly targets and the extended horizon reported as unavailable.

Notes:
- These are proposals: the next-generation plan is not adopted, and the sigma guard is a proposed
  reading of its guard.
- Nothing outside `quant_ng` imports the new modules: no served number, gate, stored row or response
  changes. The candle-history caller guard admits `quant_ng/windows.py` as a dormant caller.
- No model constant or prior value is in the repository: a manifest supplies the candidate's
  constants and the caller the priors; spec v1's values are the research programme's frozen
  reference spec, and v1d's are the next-generation plan's daily variant of it.
- A one-time parity run on development data, authorized by the owner, found spec v1's reference
  (`reference.py`) equal to the research code's, bit for bit, in 108 of 108 cells. That is
  implementation parity, not a forecast-quality claim.
- No migration, gate, threshold or runtime behaviour change. The next release's runtime delta will
  include the package's new modules.

## 2026-10-22 - Next-generation groundwork, the release tool's re-pin fix and the gate's lint message (on main, not released)

It records #268, #269 and #270. Nothing in this entry is released.

Added:
- #268: `docs/NG_SCALE_EXP00_DEPENDENCY_AUDIT.md`, a read-only trace of the forecast probabilities
  from the pipeline to their consumers, storage and response, and a new package,
  `crypto_probability_engine/quant_ng`, with `docs/NG_SCALE_CONTRACTS.md`:
  - the governing plan's evidence-population, forecast-clock and replay-custody safeguards as pure
    functions;
  - a strict artifact manifest.

Fixed:
- #269: `scripts/release.py repin` now moves the guard test's asserted asset tokens, and `identity`
  and `repin` wrap each note so that no comment line is longer than 100 columns. Both were repaired
  by hand at the P7P release.
- #270: `verify.sh` names the first ruff finding when lint fails; with ruff's default output format
  it printed an empty detail.

Notes:
- Nothing imports the new package: no served number, gate, stored row or response changes.
- No migration, gate, threshold or runtime behaviour change. The next release's runtime delta will
  include the unwired package's files.
- The next-generation plan these support (NGA) is proposed, not adopted; its decisions are the
  owner's.

## 2026-10-17 - Release UCPE-PROD-P7P-20261017-A

Released to production on 2026-10-17: `UCPE-PROD-P7P-20261017-A`, commit `27edbcad` (#264), over
`UCPE-PROD-E2-20261004-A` (`1caa8b08`). It carries the three entries below. The runtime baseline was
re-pinned to it (#265), and the source-integrity guard reads it healthy.

Notes:
- The wording was frozen on 2026-10-17, and the owner's UX comprehension check passed (54 of 54).
- The owner accepted the movement of `analysis_hash` and `evidence_hash` from E2 to this release, and
  only that: no forecast-quality claim and no directional permission is accepted; both registries are
  empty.
- No migration, gate or threshold change. In `quant/`, only the R4-C1 candidate identity was added,
  and no analysis uses it. The H2 hold is unchanged.
- The A4 audit seals stay as sealed against `UCPE-PROD-E2-20261004-A`: no reseal.

## 2026-10-16 - The calibration card's sample gate and the Evidence row's singular (released in UCPE-PROD-P7P-20261017-A)

It records #261 and F-7 (#262), released in `UCPE-PROD-P7P-20261017-A` on 2026-10-17.

Changed:
- #261: each calibration card's row that shows its timeframe's sample gate reads "Sample gate"; it
  read "Reliability status", the label of the "Current status" card's row for the analysis's fixed
  calibration baseline. Its value is unchanged.
- F-7: the Decision view's Evidence row reads "1 resolved outcome" for one; "0 resolved outcomes"
  and "N resolved outcomes" are unchanged.

Notes:
- Frontend copy only: no payload, `analysis_hash`, governed pin, UOR or contract change.
- The wording was frozen, and the owner's UX check passed, on 2026-10-17, before the release.
- The baseline residual stays open: the summary's fixed "INSUFFICIENT_SAMPLE".

## 2026-10-15 - Wording freeze: F-1, F-4, F-6 and the Model Quality copy (released in UCPE-PROD-P7P-20261017-A)

It records #260, released in `UCPE-PROD-P7P-20261017-A` on 2026-10-17.

Changed:
- F-1: the evidence gate's sentence for a timeframe with no demonstrated skill names the accuracy
  observed on these outcomes, where there is a rate ("The accuracy observed on these outcomes was
  44.0%."), and says the true accuracy is unknown ("The true directional accuracy is unknown: this
  is not a finding that it is at or below 50%."). The verdict and its threshold are unchanged.
- F-4: the fold that shows a list the backend gives names a list of one in the singular: "0 items",
  "1 item", "2 items". An object's fold reads "View", as before.
- F-6: the readiness sentence (`model_readiness_label`, the "Evidence level" row of a screen
  without an accepted claim) is now "Model readiness: Heuristic (uncalibrated) — not validated."
  It said that accuracy was "not yet measured", which a screen showing an observed accuracy
  contradicted.
- S1/S2: two lines of the Model Quality section no longer state a measurement status that the
  same section contradicts. The "Current status" card without a calibration metric reads "This
  summary lists no calibration metric: measured calibration begins once the sample gate is met."
  (it read "Resolved-sample metrics are not surfaced in this view yet."). A calibration card at
  INSUFFICIENT_SAMPLE reads "Early diagnostic — too few resolved samples to establish
  reliability." (it read "Early diagnostic — not measured yet.").

Notes:
- `analysis_hash` moves for every analysis, human and automation, because F-6's sentence is in
  the payload (`frontend_display` and `timeframes`); on a timeframe with no demonstrated skill,
  F-1's sentence moves it as well. The governed pins moved, with their prior values recorded
  beside them (`tests/api/test_cadence_runtime_primitives.py`). F-4 and S1/S2 are frontend copy
  only: they move no payload.
- The UOR synthetic examples were regenerated (`docs/automation/UOR_HANDOFF.md`, revision
  2026-10-15): in each success example only `analysis_hash` and `evidence_hash` changed. The
  schemas, the contract, the error example and the live canary example are unchanged.
- No gate, block code, disposition token, threshold or quant change.
- The UX comprehension card was regenerated for F-1 and F-6. The wording was frozen, and the
  owner's UX check passed, on 2026-10-17, before the release.
- F-7, the Decision view's Evidence row reading "1 resolved outcomes" for one, was fixed by #262
  (the entry above).

## 2026-10-12 - Decision View, Gate Kinds and Save Receipt (released in UCPE-PROD-P7P-20261017-A)

What the release `UCPE-PROD-P7P-20261017-A` (2026-10-17) carries since `UCPE-PROD-E2-20261004-A`, as
merged up to the release-prep change that added this entry.

Changed:
- Added the Decision view (`decision_view.v2`), the one authoritative block of an analysis: its
  state, its sentence, its range and cost, its evidence and its gates. It leads the Single card,
  the Batch card and the Detail panel.
- Added the gate view (`gate_view.v1`), carried in the Decision view: the backend says which kind
  each active hard gate is (a risk gate with a measured finding, a system or data gate, the
  evidence gate), lists each with its sentence, and gives one summary and one framing. The
  frontend displays these and words none of its own.
- Added the saved-run view (`saved_run_view.v1`): a reopened run's block is built by the backend
  from what the run stores when it is read back, and a value the record does not hold says so.
- Added the save receipt (`save_receipt.v1`, `GET /v1/analyze/receipt/{run_id}`): whether one
  analysis was saved, asked after its response and shown in its Storage row.
- Changed the storage wording: the badge reads "Storage, last checked: ...", the Overview row reads
  "Storage when requested", and neither stands for the save receipt of one analysis.
- Added a lock to the in-memory run store, so a run added while the store is listed no longer
  makes a request fail.
- Retired the older decision sections from the default screen (the decision card, the gate
  brief, the scenario plan, the advisor explanation and the permission rows). Their fields remain
  in the response and in Raw JSON.
- Added a caveat where a round-trip cost is fees only because no slippage could be estimated.
- Changed how a gate result is styled: by the gate kinds the backend names (neutral for the
  evidence gate alone, the risk style for a measured risk gate, a distinct style for a system or
  data gate), with a layout for the Decision view's own lines.
- Added the owner's UX comprehension card (`docs/runbooks/UX_COMPREHENSION_CHECK.md`), generated
  from the product's own screens.
- Changed the frontend asset token to `p7p-20261012-a`.
- Renamed the third outcome from "Timeout" to "In band" on the screens (UX-1, 85462e4): it is the
  close at the horizon inside the decision band, not a clock timeout. The analysis payload's
  `probability_explanation` text changed with it. The data keys stay `p_timeout` and `TIMEOUT`.
- Added one provider connection pool for the process, one exchange for identical in-flight
  provider requests, passive per-analysis provider measurement, and an observe-only analysis
  budget that counts analysis requests and refuses none (#232: 7e39fd3, 948edf7 and 5bcd71c;
  follow-up #236).
- Added the R4-C1 candidate identity, `quant/candidate_r4_c1.py`, which no analysis uses (#225,
  429f1df).

Notes:
- Analysis only. No trading, order, transfer or execution capability is added.
- The hard gates are unchanged: every gate action, block code, disposition token and threshold
  is what it was. What changed is how a gate result is described and shown.
- `analysis_hash` moves for every human analysis, because the response carries new fields. The
  automation analysis carries no Decision view, but its `analysis_hash` and `evidence_hash` also
  moved since production: UX-1 changed its explanation text, and its sentences now say which kind
  of hard gate is active (the UOR handoff revisions of 2026-10-05 and 2026-10-10).
- The owner's UX comprehension check passed (54 of 54) and the wording was frozen, both on
  2026-10-17, before the release.
- No forecast-quality claim and no directional permission is accepted; both registries are empty.
- Releases between 2026-06-22 and this entry were not recorded in this file. They are recorded in
  `ops/release/releases.json` and `STATE.md`.

## 2026-06-22 - Wave 4D.2 Derivatives Intelligence Shadow Runtime

Changed:
- Added a default-OFF, strict `derivatives_intelligence` response block with separate core
  prediction and derivatives observation timestamps.
- Added bounded current-state public acquisition for Binance USD-M and OKX SWAP funding and
  open-interest evidence using raw-only LRU caches and fixed process-local lock stripes.
- Added provider availability summaries and comparability diagnostics without averaging or
  magnitude thresholds.
- Hardened non-funding quantity/notional parsing so negative values are invalid rather than
  silently accepted.
- Updated the source-controlled runtime fingerprint for the Wave 4D.2 release.

Notes:
- The block remains `SHADOW_ONLY` with zero decision influence and no persistence.
- The nine-second budget stops new calls; with a three-second request timeout, cold completion
  may approach twelve seconds.
- Future validation must retain both observation timestamps and must not backdate derivatives
  evidence to the core snapshot timestamp.

## 2026-06-15 - Wave 4B.3 Read-Only Calibration Metrics

Changed:
- Added a read-only calibration package with Brier score, multiclass log loss, top-label hit rate, reliability buckets, outcome distribution, directional-subset hit rate, and terminal-return diagnostics.
- Added sample gates for resolved prediction/outcome counts: `NO_SAMPLES`, `INSUFFICIENT_SAMPLE`, `WARMING_UP`, `PRELIMINARY_MEASURED`, and `MEASURED`.
- Added a SELECT-only repository method to join immutable `predictions` with immutable `prediction_outcomes` for calibration diagnostics.
- Added `scripts/calibration_report.py` for CLI-first JSON/text reports.
- Added offline tests for metrics, sample gates, version-mix warnings, repository filters, SELECT-only SQL, and CLI behavior.
- Added targeted review fix so calibration reporting uses direct Postgres first when `SUPABASE_DB_URL` exists, even if Supabase REST secrets also exist.
- Changed reliability-bucket `calibration_gap` to signed `avg_predicted_max_prob - empirical_hit_rate`.

Notes:
- Calibration diagnostics do not mutate predictions or outcomes and do not write back `calibration_status`, `reliability_status`, or `profitability_claim`.
- No API, UI, migration, quant/probability/score/gate/news, resolver-labeling, deploy, merge, or Hugging Face push was performed.

## 2026-06-15 - Wave 4B.2A GitHub Resolver Cron

Changed:
- Added `.github/workflows/resolve-outcomes.yml` to run the standalone outcome resolver hourly at minute 17 UTC and by manual dispatch.
- Added manual `limit` input and optional repository variable `RESOLVER_LIMIT`, defaulting to `50`.
- Required the GitHub repository secret `SUPABASE_DB_URL` and kept the workflow from printing it.
- Changed `scripts/resolve_outcomes.py` to exit non-zero when any prediction resolution fails.
- Added resolver tests for zero-failure and nonzero-failure script exit behavior.

Notes:
- This workflow runs only `scripts/resolve_outcomes.py`; it does not run migrations or deploy anything.
- The app remains analysis-only; no API, frontend, quant/probability/score/gate/news, calibration, or trading capability changes were made.

## 2026-06-15 - Wave 4B.2 Postgres Timeout Bind and Outcome Write Fix

Changed:
- Replaced bound `SET LOCAL statement_timeout = %s` calls with an internal integer literal in the shared Postgres wrapper and resolver due-fetch path.
- Changed `SupabasePersistenceRepository.save_prediction_outcome` to use a pool-free direct psycopg path with `ON CONFLICT (prediction_id) DO NOTHING`.
- Added sanitized phase-labelled error messages for Postgres due-fetch and outcome-write failures.
- Added regression tests proving `SET LOCAL` is executed without bind parameters and outcome writes do not depend on `psycopg_pool`.

Notes:
- Root cause: Supabase/Postgres accepted the verified due SELECT, but rejected bound parameters for `SET LOCAL statement_timeout` before the SELECT could run.
- No migrations, API, frontend, quant/probability/score/gate/news, calibration, deploy, merge, or Hugging Face push was performed.

## 2026-06-15 - Wave 4B.2 Direct Postgres Due-Fetch Wrapper Bugfix

Changed:
- Changed `SupabasePersistenceRepository.fetch_due_unresolved_predictions` to use a direct psycopg connection for operator due-fetch instead of the pooled `_run_db` wrapper.
- Kept the verified unresolved-row SQL and explicit `fetchall()` behavior.
- Kept tuple and mapping row conversion support.
- Added regression tests proving the due fetch does not depend on the pool wrapper and that `_run_db` still returns callback rows for other DB paths.

Notes:
- Root cause: the standalone psycopg query worked, but the repository due fetch still depended on the `psycopg_pool` wrapper; when that wrapper was unavailable/failing, due fetch never reached the verified SQL.
- No migrations, API, frontend, quant/probability/score/gate/news, calibration, deploy, merge, or Hugging Face push was performed.

## 2026-06-15 - Wave 4B.2 Postgres Due-Query Bugfix

Changed:
- Reworked `SupabasePersistenceRepository.fetch_due_unresolved_predictions` to use the verified `public.predictions` to `public.prediction_outcomes` unresolved-row join.
- Added mapping-row handling for Postgres due prediction rows while preserving tuple-row handling.
- Changed Postgres due-query failures from silent empty fallback to sanitized operator-visible failure.
- Added resolver CLI failure output so DB due-query errors return nonzero and do not print fake `due=0` success.
- Added tests for Postgres due-query SQL shape, tuple/mapping row conversion, and sanitized failure behavior.

Notes:
- No migrations, API, frontend, quant/probability/score/gate/news, calibration, deploy, merge, or Hugging Face push was performed.

## 2026-06-15 - Wave 4B.2 Resolver Operator Wiring Bugfix

Changed:
- Added a resolver-specific repository builder so `scripts/resolve_outcomes.py` prefers `SUPABASE_DB_URL` / direct Postgres when both direct DB and Supabase REST settings are present.
- Kept generic app persistence selection unchanged; runtime API can still prefer Supabase REST.
- Added safe resolver summary diagnostics: `repository=...`, `limit=...`, `due=...`, `resolved=...`, `skipped=...`, `failed=...`.
- Added tests for DB-first resolver selection, REST fallback, in-memory fallback, and sanitized output.

Notes:
- Root cause: the operator resolver used the generic app builder, which is REST-first and could query a different/empty path than the operator's direct Postgres due-query.
- No migrations, API, frontend, quant/probability/score/gate/news, calibration, deploy, merge, or Hugging Face push was performed.

## 2026-06-14 - Wave 4B.2 Outcome Resolver

Changed:
- Added idempotent `migrations/0004_prediction_outcomes.sql` for immutable prediction outcome rows.
- Added explicit `RESOLVER_VERSION`.
- Added due-prediction fetch and immutable outcome-save methods to in-memory, Supabase Postgres, and Supabase REST persistence adapters.
- Added standalone `scripts/resolve_outcomes.py` for offline no-lookahead outcome resolution.
- Added a stale-window overshoot guard so missing true horizon candles are skipped rather than mislabeled.
- Added tests for migration safety, due-query filtering, no-lookahead behavior, unfinished-horizon skip, UP/DOWN/TIMEOUT labeling, repository idempotency/immutability, REST/Postgres non-overwrite semantics, failure isolation, and API isolation.

Notes:
- Resolver never runs inside `/v1/analyze` and is not imported by `api/**`.
- Predictions are never updated, deleted, or relabeled.
- Bounded historical candle fetching is deferred; the resolver currently protects old predictions with the stale-window skip guard.
- No calibration metrics, UI, endpoint, response schema, quant/probability/score/gate/news, frontend, provider, auth, dependency, merge, deploy, or Hugging Face push was performed.
- `calibration_status` remains `DEFAULT_PHASE1A`, `reliability_status` remains `INSUFFICIENT_SAMPLE`, `profitability_claim` remains `false`, and `news_influence_frac` remains `0.0`.
- Migration was created but not run by Codex.

## 2026-06-14 - Wave 4B.1 Prediction Ledger Foundation

Changed:
- Added idempotent `migrations/0003_prediction_ledger.sql` for immutable prediction rows.
- Added explicit `MODEL_VERSION` and `METHODOLOGY_VERSION` constants.
- Added `save_prediction(row)` to in-memory, Supabase Postgres, and Supabase REST persistence adapters.
- Wired live analysis to enqueue a compact prediction ledger row through the existing best-effort background persistence path.
- Added tests for migration safety, repository idempotency/immutability, live ledger row content, non-live skip, missing-anchor skip, and persistence failure isolation.

Notes:
- No resolver, calibration metrics, UI, endpoint, response schema, quant/probability/score/gate/news, frontend, provider, auth, dependency, merge, deploy, or Hugging Face push was performed.
- Prediction rows are written only for live data with a valid closed-candle reference time and reference price.
- `calibration_status` remains `DEFAULT_PHASE1A`, `reliability_status` remains `INSUFFICIENT_SAMPLE`, `profitability_claim` remains `false`, and `news_influence_frac` remains `0.0`.
- Migration was created but not run by Codex.

## 2026-06-14 - Wave 4B0 Long-Timeframe Methodology Patch

Changed:
- Replaced sample-count-scaled realized volatility with per-bar log-return volatility.
- Changed three-state directional probability to use bounded volatility-normalized signal input.
- Made timeout volatility contribution timeframe-aware.
- Made tail CVaR breach threshold scale from the 4H baseline by timeframe duration.
- Marked monthly runs below 60 bars as `LOW_SAMPLE` while retaining the 24-bar minimum run threshold.
- Added golden tests for direction desaturation, probability invariant, short-timeframe stability, volatility duplication invariance, timeout, tail gate, and monthly low-sample sufficiency.

Notes:
- This is an R4 methodology patch and needs Claude review before merge/deploy.
- `calibration_status` remains `DEFAULT_PHASE1A`, `reliability_status` remains `INSUFFICIENT_SAMPLE`, and `profitability_claim` remains `false`.
- `news_influence_frac` remains `0.0`; no frontend, provider, auth, news, migration, dependency, deployment, or trading capability changes were made.

## 2026-06-14 - Wave 4A.2 Frontend Deploy Cache Bust

Changed:
- Added version query strings to `styles.css` and `app.js` references in `frontend/index.html`.
- Added harmless frontend build marker `UCPE_FRONTEND_BUILD = "wave4a2-cachebust"`.
- Strengthened frontend static tests to require versioned assets and restored card probability markers.
- Strengthened `scripts/manual_smoke.py` to fetch served `/` HTML, follow the served `app.js` URL including query string, and reject stale hidden-probability bundle text.

Notes:
- Root cause: live Hugging Face/browser/CDN was serving stale frontend assets after the card probability restore.
- Live verification after deploy should use hard refresh/incognito and confirm overview cards show `Up`, `Down`, and `Timeout`.
- No quant, probability, score, gates, features, news, config defaults, schemas, migrations, dependencies, merge, deploy, or Hugging Face push were performed.

## 2026-06-14 - Wave 4A.2 Restore Card Probability Display

Changed:
- Restored overview-card Up/Down/Timeout percentage rows from backend `frontend_display` values.
- Removed the qualitative replacement rows from Wave 4A.1.
- Kept the repeated per-card yellow explanatory note removed.
- Kept one global uncalibrated legend and preserved Detail percentages, Decision Brief, and Download JSON.

Notes:
- Frontend/display-layer correction only.
- No quant, probability, score, gates, features, news, config defaults, schemas, migrations, dependencies, merge, deploy, or Hugging Face push were performed.

## 2026-06-14 - Wave 4A.1 Frontend Honesty Declutter Hotfix

Changed:
- Removed the repeated per-card yellow Up/Down/Timeout explanatory note.
- Replaced precise overview-card Up/Down/Timeout percentages with qualitative uncalibrated card text.
- Kept full Up/Down/Timeout percentages in the structured Detail panel.
- Kept Download JSON and Decision Brief rendering intact.

Notes:
- Frontend/display-layer hotfix only.
- No quant, probability, score, gates, tail risk, volatility/trend, config defaults, or news logic changed.
- Deferred to later reviewed work: tanh gain saturation, timeout cap behavior, realized-volatility scaling, broad tail CVaR breach behavior, and score ceiling/collapse artifacts.
- No migrations, dependencies, deploy, merge, or Hugging Face push were performed.

## 2026-06-14 - Wave 4A Honesty and Decision Clarity

Changed:
- Added horizon-explicit timeframe labels such as `4H setup / ~24H horizon` to backend responses and frontend cards.
- Added persistent uncalibrated-heuristic copy and Up/Down/Timeout explanation in the main analysis UI.
- Added backend-built `decision_brief` with constrained actions: `NO_TRADE`, `WATCHLIST`, and `SPOT_WATCH`.
- Added structured Detail rendering for `decision_brief` and relabeled placeholder confidence as model readiness instead of true confidence.
- Added a frontend `Download JSON` button that exports the current in-memory analysis payload.
- Extended response/detail schemas and regression tests for the new presentation-only honesty fields.

Notes:
- No scoring, probability, gates, execution realism, global risk, or news-influence math changed.
- `news_influence_frac` remains `0.0`; news remains advisory-only.
- No migrations, dependencies, deploy, merge, or Hugging Face push were performed.

## 2026-06-06 - Blueprint v1.2.2 Phase 0 Artifact Extraction

Blueprint version: `v1.2.2`
schema_version: `TBD`
app_version: `TBD`

Phase: Phase 0 docs-only operating artifacts.

Added draft artifacts:
- `IMPLEMENTATION_SPEC.md`
- `IMPLEMENTATION_DECISIONS.md`
- `CLAUDE.md`
- `AGENTS.md`
- `.gitignore`
- `AI/00_PROJECT_RULES.md`
- `AI/01_BLUEPRINT_SUMMARY.md`
- `AI/02_ARCHITECTURE.md`
- `AI/03_CURRENT_STATE.md`
- `AI/04_TASK_BOARD.md`
- `AI/05_HANDOFF.md`
- `AI/06_TEST_COMMANDS.md`
- `AI/07_DECISION_LOG.md`
- `DEBUG_PACK_EXAMPLE.md`
- `DEPLOYMENT_CHECKLIST.md`
- `RELEASE_GATE.md`
- `ROLLBACK_PLAN.md`
- `DISASTER_RECOVERY_RUNBOOK.md`
- `CHANGELOG.md`

Notes:
- No app code was implemented.
- No deployment config, schema, CI, provider adapter, backend API, frontend implementation, dependency file, secret, or README update was created.
- Provider/API/news/macro/source details remain `TO_VERIFY`.
- `IMPLEMENTATION_SPEC.md`, `AI/01_BLUEPRINT_SUMMARY.md`, `AI/00_PROJECT_RULES.md`, and `RELEASE_GATE.md` need Claude final review before becoming canonical.

## 2026-06-06 - Phase 0 Claude Review Fix Pass

Changed:
- Replaced home-directory source references with filename-only source references in committed docs.
- Added `UNSUPPORTED_ASSET_CLASS` to `IMPLEMENTATION_SPEC.md`.
- Added `IMPLEMENTATION_DECISIONS.md` for Blueprint section 2.2 defaults.
- Restored the full Codex role wording in `AGENTS.md`.
- Added timeframe and metric-group summary to `AI/01_BLUEPRINT_SUMMARY.md`.
- Added `.gitignore` with `.DS_Store`.
- Updated `AI/03_CURRENT_STATE.md` and `AI/05_HANDOFF.md` with fix-pass verification.

Notes:
- No app code was implemented.
- `IMPLEMENTATION_SPEC.md` still carries R4 financial-safety content and remains flagged for Claude review.

## 2026-06-06 - Production Build Sprint 1

Blueprint version: `v1.2.2`
schema_version: `1.1-crypto-probability`
app_version: `0.1.0`

Added:
- FastAPI app factory, auth/session endpoints, health/status endpoints, analysis/detail/debug endpoints.
- Stable JSON Schemas and Pydantic response/request models.
- Public-only fixture-backed market-data boundary, symbol normalization, validation, and provider failover/quarantine state.
- Deterministic `DEFAULT_PHASE1A` quant baseline with invariant validation, hard gates, score stack, tail CVaR, and calibration/reliability labels.
- News contract stubs with `METRICS_ONLY` no-fetch behavior, `NEWS_ADDON` unavailable fallback, and no-op influence.
- Static cyberpunk frontend thin renderer.
- In-memory recent-run store, sanitized debug export, best-effort telemetry sink.
- Dockerfile for Hugging Face Docker Space target on port `7860`.
- Checkers for forbidden capability strings, secret-like assignments, full article bodies, and schema validation.
- Optional GitHub Actions CI workflow.

Verification:
- `PYTHONPATH=src python3 -m pytest`: PASS, 53 passed, 3 warnings.
- `ruff check src tests scripts`: PASS.
- Safety/schema/manual-smoke scripts: PASS.
- Local uvicorn/curl smoke: PASS after elevated local bind permission; `/healthcheck`, `/v1/system_status`, `METRICS_ONLY`, and `NEWS_ADDON` verified.

Notes:
- No deploy and no merge performed.
- Live Binance/OKX/news provider source details remain `TO_VERIFY`; runtime analysis uses deterministic fixture data in Sprint 1.
- WP2 auth/security, WP4 quant/financial logic, WP5 news authority, and WP8 Docker/deployment/checkers require Claude final review before merge/deploy.

## 2026-06-06 - Claude Final Review Fix Pass

Changed:
- Replaced the non-blueprint score disposition with `ELEVATED_RISK_AVOID`.
- Added deterministic guardrails so bad liquidity, tail breach, or excessive execution cost force non-constructive output.
- Moved probability, timeout, score, and risk-guard constants into visible `DEFAULT_PHASE1A` config.
- Added `.dockerignore` and expanded `.gitignore` for env/key/secret-like files.
- Added secure-cookie runtime setting with secure default.
- Added PBKDF2-HMAC-SHA256 access-code hashing with configurable iterations and salt.
- Marked Sprint 1 responses and frontend with `FIXTURE_DEMO` / non-live data labeling.
- Documented Sprint 1 limitations for H-primary/H-extended split simplification and incomplete full hard-gating.

Notes:
- No deploy and no merge performed.
- Sprint 2 first task is live public Binance/OKX adapters plus real `data_quality`.
- Claude re-review is required before merge/deploy.

## 2026-06-07 - Sprint 2 Live Public Market Data

Blueprint version: `v1.2.2`
schema_version: `1.1-crypto-probability`
app_version: `0.1.0`

Added:
- `docs/source_verification_matrix.md` with Binance/OKX spot public endpoint rows marked `VERIFIED_PUBLIC`.
- Env-driven live data config: `UCPE_DATA_MODE`, provider priority, timeout, retries, rate limit, candle cache TTL, cross-provider requirement, and live-smoke gate.
- Safe public HTTP client with host allow-list, bounded timeout/retries, local throttle, and typed provider errors.
- Binance and OKX public spot adapters for candles and books using keyless endpoints only.
- Provider selection layer with cross-provider coherence, single-source warning, `DATA_CONFLICT` fail-closed behavior, all-provider `UNAVAILABLE`, explicit fixture mode, and no silent live-to-fixture fallback.
- Analysis-service data-quality wiring and frontend data-source honesty banner.
- `scripts/live_smoke.py`, gated by `UCPE_LIVE_SMOKE_ENABLED=true`.
- Pytest socket guard blocking real network in unit tests.

Verification:
- Full pytest with socket guard: PASS, 76 passed, 3 warnings.
- Ruff: PASS after package fixes.

Notes:
- No deploy and no merge performed.
- No Binance/OKX API keys or private/authenticated exchange calls were added.
- Live smoke was not run because `UCPE_LIVE_SMOKE_ENABLED` was not enabled.
- Claude final review is required for provider integration, data honesty, no-network tests, HF env table, and release gate.

## 2026-06-07 - Sprint 2 Targeted Fix Pass

Blueprint version: `v1.2.2`
schema_version: `1.1-crypto-probability`
app_version: `0.1.0`

Changed:
- Renamed signed fields from `_frac` names to `primary_return`, `extended_return`, `alpha_signal`, `net_signal`, and `directional_edge`.
- Added down-market fixture and regression tests for negative signed fields, schema validation, and probability invariant.
- Added `scripts/make_access_hash.py` for PBKDF2-HMAC-SHA256 access-code hash generation with local `UCPE_ACCESS_CODE_SALT`.
- Added Binance/OKX candle fetch margin before closed-candle validation.
- Updated live smoke to test BTC and ETH in both `METRICS_ONLY` and `NEWS_ADDON`.
- Updated deployment docs, release gate, test commands, memory, current state, handoff, and decision log.

Verification:
- Full pytest: PASS, 80 passed, 3 warnings.
- Ruff: PASS.
- Safety/schema/manual smoke scripts: PASS.
- Live smoke with `UCPE_LIVE_SMOKE_ENABLED=true`: PASS for BTC/ETH in both modes, all `CROSS_PROVIDER`.

Notes:
- No deploy and no merge performed.
- No Binance/OKX API keys, private exchange calls, live news fetching, or trading capability were added.
- Claude re-review is required before merge/deploy.

## 2026-06-07 - Sprint 2 Final `_frac` Defect-Class Fix

Blueprint version: `v1.2.2`
schema_version: `1.1-crypto-probability`
app_version: `0.1.0`

Changed:
- Renamed unbounded magnitude fields from `realized_vol_frac`, `risk_pressure_frac`, and `cvar_loss_frac` to `realized_vol`, `risk_pressure`, and `cvar_loss`.
- Kept `_frac` sentinel validation strict and unchanged.
- Added high-volatility offline fixture coverage proving unbounded magnitudes can exceed `1.0` without schema failure.
- Added recursive full-response test that every emitted `_frac` field is numeric and within `[0,1]`.
- Extended live smoke to support `UCPE_LIVE_SMOKE_SYMBOLS`.
- Documented the systematic `_frac` field audit in `IMPLEMENTATION_DECISIONS.md`.

Notes:
- No deploy and no merge performed.
- No Binance/OKX API keys, private exchange calls, live news fetching, or trading capability were added.

## 2026-06-07 - Sprint 3 UI and 1M Timeframe Polish

Blueprint version: `v1.2.2`
schema_version: `1.1-crypto-probability`
app_version: `0.1.0`

Changed:
- Added `1M` monthly timeframe support with Binance `1M` and OKX `1Mutc` public candle mappings.
- Added timeframe-aware minimum history: `1M` requires `24` candles while sub-monthly timeframes keep the `200`-bar default.
- Updated live public adapter fetch limits to request the timeframe-specific minimum plus a small closed-candle margin.
- Replaced Single Analysis timeframe dropdown with six progressive timeframe cards: `15m`, `1H`, `4H`, `1D`, `1W`, and `1M`.
- Added red-to-grey signal heat styling and preserved the required `Signal heat — not risk` label.
- Replaced raw JSON as the primary detail experience with structured Overview, Probability, Risk/Gates, Market Data Quality, Provider State, Quant Signals, News Add-on, and collapsed Debug/Raw JSON sections.
- Added frontend static checks plus backend validation/API/quant tests for `1M`.

Notes:
- No deploy and no merge performed.
- No auth/security, Docker, provider HTTP client internals, scoring/gate/probability/news math, private exchange calls, live news fetching, or trading capability were added.

## 2026-06-07 - Deployed Frontend Polish Hotfix

Changed:
- Replaced continuous red/grey card heat styling with six discrete backend-score heat bands.
- Fixed Batch Analysis cards so Detail opens the same structured Detail Analysis renderer used by Single Analysis.
- Added a site-wide footer signature: `Copyright © 2026 by Kha`.
- Added frontend static tests for heat bands, batch detail wiring, collapsed raw JSON, no-recompute boundary, and signature visibility.

Notes:
- Frontend-only hotfix.
- No backend quant/scoring/gates/news/auth/deploy/provider logic was changed.
- No deploy or Hugging Face push was performed.

## 2026-06-07 - Wave 1 Supabase Persistence and Watchlist Foundation

Changed:
- Added optional Supabase Postgres persistence foundation with idempotent `migrations/0001_init.sql`.
- Added `scripts/apply_migrations.py` for local, URL-safe migration application.
- Added backend persistence repository layer with stateless in-memory fallback and Supabase adapter.
- Added best-effort compact persistence for analysis runs, timeframe results, and provider observations.
- Added `persistence_status` to debug-safe response data.
- Added session-gated watchlist backend endpoints and a frontend Watchlist tab with browser storage fallback.
- Added `psycopg[binary]>=3,<4` to backend requirements.
- Added tests for stateless analysis, persistence outage degradation, watchlist CRUD, migration safety, and frontend watchlist hooks.

Notes:
- No backend quant/scoring/gates/news math was changed.
- No provider adapter behavior, Binance/OKX keys, private exchange calls, live news fetching, or trading capability was added.
- No deploy or Hugging Face push was performed.

## 2026-06-07 - Wave 1 Targeted Persistence Fixes

Changed:
- Moved analysis persistence writes out of the HTTP response path.
- Added FastAPI background scheduling that submits compact persistence work to a bounded worker pool.
- Added Supabase repository circuit breaker with cooldown and fast skip while unavailable.
- Replaced connect-per-operation behavior with a small `psycopg_pool.ConnectionPool`.
- Added defensive persistence wrapper behavior for unexpected repository exceptions.
- Added tests for non-blocking analyze response, raising repository failure path, circuit breaker transitions, and degraded watchlist behavior.
- Updated requirements to `psycopg[binary,pool]>=3,<4`.

Notes:
- No quant/scoring/probability/gates/news math changed.
- No Binance/OKX provider logic, private exchange calls, live news fetching, or trading capability was added.
- No deploy, merge, or Hugging Face push was performed.

## 2026-06-07 - Wave 1.1 Stabilization Hotfix

Changed:
- Mapped OKX daily and weekly public candles to UTC intervals: `1Dutc` and `1Wutc`.
- Changed cross-provider coherence to compare the latest common closed candle bucket instead of each provider's latest row.
- Preserved the existing cross-provider tolerance while allowing explicit single public-provider live fallback when `UCPE_CROSS_PROVIDER_REQUIRED=false`.
- Added provider-state details for cross-provider state, disagreement basis, fallback flag, and fallback reason.
- Added a visible app-shell `Re-analyze` control with cooldown and last-refreshed timestamp.
- Added app-shell persistence status visibility and surfaced persistence status in Detail/System status.
- Clarified Dev Mode disabled/configuration UX without changing security semantics.
- Added regression tests for 1D/1W alignment, open-candle exclusion, optional/required cross-provider conflict behavior, refresh/static UI hooks, persistence status, and Dev Mode disabled copy.

Notes:
- Cross-provider tolerance was not loosened.
- Live mode still never falls back to fixture data.
- No quant/scoring/probability/gates/news math, private provider endpoints, secrets, deployment logic, or trading capability changed.
- No deploy, merge, or Hugging Face push was performed.

## 2026-06-08 - Wave 1.2 Supabase REST Runtime Hotfix

Changed:
- Added backend-only `SupabaseRestRepository` using Supabase PostgREST over HTTPS for Hugging Face runtime persistence.
- Runtime repository priority is now `SUPABASE_REST` when `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` exist, then `SUPABASE_POSTGRES` via `SUPABASE_DB_URL`, then `IN_MEMORY`.
- Kept direct Postgres support for local migrations/direct DB or non-Hugging-Face runtimes.
- Added REST persistence support for compact run, timeframe, provider-observation, recent-run, get-run, and watchlist methods.
- Added mocked `httpx` tests for REST writes, watchlist CRUD, circuit breaker failure, runtime selection priority, status diagnostics, and analysis continuing under REST outage.
- Updated deployment docs to clarify that Hugging Face should use REST secrets and that Postgres ports `5432`/`6543` may be blocked.

Notes:
- No quant/scoring/probability/gates/news math changed.
- No market-data provider behavior, private exchange calls, live news fetching, or trading capability was added.
- No Supabase values are exposed to frontend/status/debug; only secret names are documented.
- No deploy, merge, or Hugging Face push was performed.

## 2026-06-08 - Wave 2A Symbol Universe and Market Data v2

Changed:
- Added public symbol-universe resolution from Binance `exchangeInfo` and OKX `public/instruments` for spot USDT pairs.
- Relaxed static symbol normalization so valid `BASE/USDT`, `BASE-USDT`, and `BASEUSDT` aliases can be resolved by provider universe instead of a hardcoded base list.
- Expanded Binance public REST collection to include ticker and recent trades alongside existing klines/depth.
- Expanded OKX public REST collection to include ticker and recent trades alongside existing candles/books.
- Added compact provider resource observability: candles/depth/ticker/trades availability, latency, freshness, and warnings.
- Added advisory derived market metrics from real public data only: spread bps, mid price, depth imbalance, shallow slippage estimate, recent trade pressure, freshness, and cross-provider disagreement.
- Added `Market Data v2 / Provider Observability` to structured Detail Analysis.
- Added tests for symbol aliases/universe availability, provider-only fallback/blocking, unsupported symbols, universe cache, resource parsers, derived metrics, detail payload, and frontend render hooks.

Notes:
- Derived market metrics are formulaic metadata only and do not affect scoring, probability, gates, or news influence.
- No WebSocket, News Authority Engine, calibration, private/signed exchange endpoints, Binance/OKX API keys, deployment, or trading capability was added.
- No deploy, merge, or Hugging Face push was performed.

## 2026-06-08 - Wave 3A Advisory News Authority Foundation

Changed:
- Added metadata-only advisory news adapters for GDELT DOC 2.0, FRED macro observations, and optional NewsAPI.
- Added fixed host allow-list coverage for `api.gdeltproject.org`, `api.stlouisfed.org`, and `newsapi.org`.
- Added deterministic news item normalization, title/url hashing, conservative entity relevance, source authority scoring, freshness scoring, and simple clustering.
- Added `news_evidence`, provider status, macro observations, and `influence_mode=ADVISORY_DISPLAY_ONLY` to `NEWS_ADDON` responses.
- Kept `news_influence_frac=0.0`; advisory news does not change score, probability, gates, or disposition.
- Added `migrations/0002_news.sql` for compact news metadata persistence: `news_items`, `news_clusters`, and `news_evidence_links`.
- Extended persistence adapters with best-effort news metadata writes through existing non-blocking persistence path.
- Added `News Authority / Macro & Micro Context` to structured Detail Analysis.
- Added optional gated `scripts/news_live_smoke.py`; it skips unless `UCPE_NEWS_LIVE_SMOKE_ENABLED=true`.
- Added offline tests for provider normalization, provider failure, no-fetch `METRICS_ONLY`, advisory-only invariants, entity relevance, clustering, persistence rows, frontend rendering, and no secret/frontend exposure.

Notes:
- No full article text is stored, rendered, exported, scraped, or fetched from article URLs.
- GDELT requires no key. `FRED_API_KEY` and `NEWSAPI_KEY` are optional backend-only Hugging Face Secrets.
- No calibration, WebSocket, News Authority scoring influence, private exchange endpoints, exchange API keys, deployment, merge, or Hugging Face push was performed.

## 2026-06-08 - Wave 3A News Provider Hotfix

Changed:
- Added provider-level GDELT throttling with `UCPE_GDELT_MIN_INTERVAL_SECONDS=6` default.
- Added in-process advisory-news metadata cache with `UCPE_NEWS_CACHE_TTL_SECONDS=180` default.
- Added GDELT 429 diagnostics with `last_failure_http_status=429`, `last_failure_error_code=RATE_LIMITED`, retry/cooldown metadata, and cached-headline fallback when available.
- Added NewsAPI 401/429/400 diagnostics for invalid key, rate limit, and bad parameter cases without exposing keys or headers.
- Added sanitized provider-status fields for configured, healthy, status, item counts, macro observation counts, failure code/type/operation/time, retry, cache status, and latency.
- Updated gated news live smoke output to print sanitized provider statuses only.
- Added regression tests for GDELT cache/throttle/rate limit, NewsAPI invalid-key/rate-limit/unconfigured behavior, and FRED-OK mixed-provider degraded analysis.

Notes:
- `news_influence_frac` remains `0.0` and `influence_mode` remains `ADVISORY_DISPLAY_ONLY`.
- No scoring/probability/gates/disposition logic, full article body fetch/storage, scraping, trading capability, deploy, merge, or Hugging Face push was added.
