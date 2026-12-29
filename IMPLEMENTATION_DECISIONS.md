# Implementation Decisions

Canonical source: Ultimate_Crypto_Probability_Engine_Blueprint_v1_2_2.md (v1.2.2, locked; held by the operator, not in this repo).

Status: Phase 0 defaults extracted from Blueprint section 2.2. Sprint 1 rows promoted to `DEFAULT_PHASE1A` reflect Claude-approved Sprint 1 implementation defaults and remain visible config, not silent hardcoding.

Defaults must be visible config, never silent hardcoding. R4 behavior remains subject to Claude final review before merge/deploy.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Supported timeframes | `15m, 1H, 4H, 1D, 1W, 1M`; primary default `4H`; trend set `{1H, 4H, 1D}` | DEFAULT_PHASE1A + SPRINT3_APPROVED | Sprint 3 adds monthly analysis support. Trend timeframes remain unchanged. |
| Analysis horizons | `H_primary = 6 bars`; `H_extended = 24 bars` | DEFAULT_PHASE1A | Claude-approved Sprint 1 default; labels remain horizon names in responses. |
| Analysis-mode default | `METRICS_ONLY` | DEFAULT_PHASE1A | Claude-approved Sprint 1 default; `NEWS_ADDON` remains opt-in per request. |
| News source set | Provider-agnostic adapters; none mandatory | DEFAULT_PROPOSED | Configure at least one reliable source to enable live `NEWS_ADDON`; otherwise return `UNAVAILABLE`. Specific sources remain `TO_VERIFY`. |
| News freshness budgets | `freshness budget = 1.5x timeframe interval` for Sprint 1 market-data freshness | DEFAULT_PHASE1A | Claude-approved Sprint 1 default; future news-specific category budgets remain `TO_VERIFY`. |
| News snippet policy | Short, sanitized, attributed, linked | DEFAULT_PROPOSED | Never store or display full copyrighted bodies; store title/url hash plus metadata. |
| Persistence backend | Supabase REST for Hugging Face runtime; direct Postgres for local migrations/non-HF runtime | WAVE1_2_HOTFIX | Compact summaries only. If absent, run `STATELESS`; if failing, report `UNAVAILABLE` and keep analysis working. |
| Detail-view delivery | Embed in single mode; fetch-on-click in batch | DEFAULT_PROPOSED | Follow the blueprint detail delivery contract; frontend still recomputes nothing. |
| Access-code storage | PBKDF2-HMAC-SHA256 hash in env/secret with env-configurable iterations and per-deploy salt | DEFAULT_PHASE1A | Claude final-review fix; no plaintext production passcode in frontend or repo. |
| Perp venue | OKX swaps + Binance USD-M candidates | DEFAULT_PROPOSED | Phase 3 only, gated behind `CRYPTO_PERP`; venue/source details remain `TO_VERIFY`. |
| Cross-provider tolerance | `price_disagreement_bps = 50` | DEFAULT_PHASE1A | Claude-approved Sprint 1 default; fail closed on conflicts above tolerance. |

Additional `DEFAULT_PHASE1A` config values from the Sprint 1 plan:

- `min_history_bars = 200`; otherwise `INSUFFICIENT_DATA`.
- Fees: `taker_fee_frac = 0.001`, `maker_fee_frac = 0.001`; net-of-cost is binding.
- Slippage model: depth-aware Sprint 1 baseline.
- Arbiter weights: `w_alpha = 1.0`, `w_omega = 1.0`, `w_sigma = 1.5`; `risk_arbiter_version = risk_arbiter_v1`.
- News evidence: `0.0`.
- Probability: `probability_v1_phase1a`; `p_timeout` clamp `[0.10, 0.80]`; up/down via bounded transform; shrink toward 0.5 when epistemic is below `SUFFICIENT`; normalize to enforce invariant.
- Tail: `HISTORICAL_CVAR` at `99%`; EVT disabled.
- `calibration_status = DEFAULT_PHASE1A`; `reliability_status = INSUFFICIENT_SAMPLE`.
- Probability constants now live in config: signal sensitivity, tilt midpoint/scale, and extended-horizon confidence multiplier.
- Timeout constants now live in config: base timeout, volatility cap, spread multiplier, and spread cap.
- Score constants now live in config: base score, directional-edge multiplier, score bounds, constructive/elevated-risk thresholds, and risk-pressure cap.
- Sprint 1 risk-guard thresholds now live in config: liquidity max spread, liquidity minimum depth, tail CVaR breach, and execution cost hard-gate threshold.
- Sprint 1 limitation: `H_primary` and `H_extended` share the same directional split, with only extended-horizon confidence scaled. Full horizon-specific modeling is Sprint 2.
- Sprint 1 limitation: liquidity/tail/execution hard gating is deterministic guardrail coverage only. Full hard-gating depth for these areas is a Sprint 2 item.
- Sprint 2 first task: wire live public Binance/OKX adapters plus real `data_quality`; keep fixture/demo labeling until live data is actually verified.

## Sprint 3 1M Timeframe Decision

Status: `SAFE_TO_IMPLEMENT` from Claude Sprint 3 plan; R2 because it touches data validation/min-history but not scoring, gate, probability, or news math.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Monthly timeframe support | Add `1M` to supported timeframes | SPRINT3_APPROVED | Single and batch analysis may request monthly analysis. |
| Monthly duration | `TIMEFRAME_SECONDS["1M"] = 30 * 24 * 60 * 60` | SPRINT3_APPROVED | Approximate calendar-month duration for validation/freshness windows. |
| Monthly min history | `MIN_HISTORY_BARS_BY_TIMEFRAME["1M"] = 24` | SPRINT3_APPROVED | Global `min_history_bars = 200` remains unchanged for sub-monthly timeframes. |
| Binance monthly mapping | `1M -> 1M` | SPRINT3_APPROVED | Public spot kline monthly interval. |
| OKX monthly mapping | `1M -> 1Mutc` | SPRINT3_APPROVED | UTC-aligned monthly candles reduce provider boundary mismatch for monthly analysis. |
| OKX daily/weekly mapping | `1D -> 1Dutc`; `1W -> 1Wutc` | WAVE1_1_HOTFIX | UTC-aligned daily/weekly candles reduce Binance/OKX boundary mismatch without changing scoring, gates, probability, or provider auth behavior. |

## Wave 1.1 Stabilization Decisions

Status: Wave 1.1 hotfix only. It does not change Market Data v2, News Authority, calibration, scoring, probability, gates, news math, private provider endpoints, or deployment.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Cross-provider comparison bucket | Latest common closed candle by close time | WAVE1_1_HOTFIX | Avoids comparing non-equivalent open/closed provider candles, especially daily/weekly boundaries. |
| Optional cross-provider conflict handling | Explicit single public-provider live fallback when `UCPE_CROSS_PROVIDER_REQUIRED=false` | WAVE1_1_HOTFIX | No fixture fallback. Provider state records `cross_provider_state`, `fallback_to_single_provider`, `disagreement_bps`, and reason. |
| Required cross-provider conflict handling | Block with `DATA_CONFLICT` when `UCPE_CROSS_PROVIDER_REQUIRED=true` | WAVE1_1_HOTFIX | Existing tolerance remains unchanged. |
| App refresh control | Global `Re-analyze` button with cooldown | WAVE1_1_HOTFIX | Reuses existing analyze paths; frontend recomputes no score/probability/gate/news values. |
| Persistence visibility | Shell badge plus watchlist/detail/system status | WAVE1_1_HOTFIX | Shows `STATELESS`, `OK`, or `UNAVAILABLE`; no DB URL, host, username, password, or Supabase key. |
| Dev Mode disabled UX | Show clear disabled copy and disable re-auth controls | WAVE1_1_HOTFIX | Security semantics unchanged. |

## Wave 4A.1 Frontend Display Decisions

Status: frontend/display-layer hotfix only. It does not change scoring, probability, gates, tail risk, horizon timeout, volatility/trend formulas, config defaults, news influence, or provider behavior.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Overview-card probability display while uncalibrated | Hide precise Up/Down/Timeout percentages | WAVE4A_1_HOTFIX | Cards show qualitative status from existing `decision_brief.action` and direct users to Detail. |
| Detail probability display | Keep full percentages | WAVE4A_1_HOTFIX | Detail remains the place for full numeric inspection and raw/debug JSON. |
| Explanatory copy placement | One global legend | WAVE4A_1_HOTFIX | Removes repeated per-card yellow note to reduce visual noise. |
| Deferred math concerns | Do not change in Wave 4A.1 | DEFERRED | Tanh gain saturation, timeout cap behavior, realized-volatility scaling, tail CVaR universal breach behavior, and score ceiling/collapse artifacts require a later Claude-reviewed quant/calibration wave. |

## Wave 1 Persistence Decisions

Status: Wave 1 implemented as persistence foundation only. It does not change market data, news authority, calibration, scoring, probability, gates, provider behavior, or deployment.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Database adapter | Supabase Postgres via `SUPABASE_DB_URL` | WAVE1_IMPLEMENTED | Uses backend-only `psycopg`; frontend never references Supabase. |
| Optional Supabase URL/key settings | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | WAVE1_DECLARED_UNUSED | Names exist for future backend-only use; unused in Wave 1. |
| No configured DB | `persistence_status=STATELESS` | WAVE1_IMPLEMENTED | Analysis returns normally; watchlist can use in-memory backend and browser fallback. |
| DB operation failure | `persistence_status=UNAVAILABLE` | WAVE1_IMPLEMENTED | Persistence errors are caught and never raised into the analysis hot path. |
| Stored analysis data | Compact run/timeframe/provider summaries only | WAVE1_IMPLEMENTED | Full analysis payloads and full article bodies are not stored. |
| Watchlist limit | `20` symbols per operator | WAVE1_IMPLEMENTED | Symbols are validated through the existing normalizer. |

## Wave 1.2 Supabase Runtime Connectivity Decision

Status: Wave 1.2 hotfix only. It does not change market data, news authority, calibration, scoring, probability, gates, provider behavior, or deployment automation.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Hugging Face runtime persistence | Prefer `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` via backend HTTPS REST | WAVE1_2_HOTFIX | Hugging Face may block outbound Postgres ports `5432`/`6543`; Supabase REST/PostgREST uses HTTPS `443`. |
| Direct Postgres persistence | Keep `SUPABASE_DB_URL` support for migrations/local direct DB or non-HF runtime | WAVE1_2_HOTFIX | `scripts/apply_migrations.py` still uses `SUPABASE_DB_URL` and never prints it. |
| Repository priority | `SUPABASE_REST` > `SUPABASE_POSTGRES` > `IN_MEMORY` | WAVE1_2_HOTFIX | If both REST and DB URL secrets exist, runtime uses REST. |
| Service role key handling | Backend-only secret | WAVE1_2_HOTFIX | Never exposed to frontend, status, debug export, logs, or docs as a value. |
| REST persistence failure | `persistence_status=UNAVAILABLE`, analysis still returns | WAVE1_2_HOTFIX | Same best-effort/circuit-breaker behavior as direct Postgres path. |

## Wave 2A Symbol Universe and Market Data v2 Decisions

Status: Wave 2A implements public REST market-data observability only. It does not change scoring, probability, gates, news math, calibration, private provider calls, WebSocket behavior, deployment automation, or trading capability.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Symbol universe | Public Binance `exchangeInfo` and OKX `public/instruments` for USDT spot pairs | WAVE2A_IMPLEMENTED | Cached by `UCPE_SYMBOL_UNIVERSE_CACHE_TTL_SECONDS`; no private keys; no per-analysis universe fetch while cache is fresh. |
| Symbol availability labels | `BOTH_PROVIDERS`, `BINANCE_ONLY`, `OKX_ONLY`, `UNSUPPORTED`, `TO_VERIFY` | WAVE2A_IMPLEMENTED | Single-provider symbols are allowed only when `UCPE_CROSS_PROVIDER_REQUIRED=false`; otherwise blocked. |
| Public resource expansion | Candles/depth remain required; ticker/trades are optional advisory resources | WAVE2A_IMPLEMENTED | Optional ticker/trade failures are visible in provider resources and do not fabricate values. |
| Derived market metrics | `spread_bps`, `mid_price`, `depth_imbalance`, shallow slippage estimate, recent trade pressure, freshness, cross-provider disagreement | WAVE2A_IMPLEMENTED | Formulaic evidence only; advisory unless explicitly wired in a later reviewed phase. |
| Frontend/detail behavior | Display backend `market_data_v2_detail`; recompute nothing | WAVE2A_IMPLEMENTED | Frontend remains a thin renderer. |
| WebSocket | Not implemented | OUT_OF_SCOPE_WAVE2A | REST-first only for this wave. |

## Wave 3A Advisory News Authority Foundation Decisions

Status: Wave 3A implements advisory/display-only metadata collection. It does not change scoring, probability, gates, disposition, calibration, trading capability, provider-private calls, or deployment automation.

| Decision | Default | Status | Notes |
|---|---|---|---|
| News authority mode | `influence_mode = ADVISORY_DISPLAY_ONLY` | WAVE3A_IMPLEMENTED | News context is displayed and persisted as metadata only. |
| News influence | `news_influence_frac = 0.0` | WAVE3A_IMPLEMENTED | No score/probability/gate/disposition influence in Wave 3A. |
| GDELT | Public DOC 2.0 JSON article-list metadata | WAVE3A_IMPLEMENTED | Tier 0, no key, fixed allow-listed host, no article URL fetch. |
| FRED | Public `series/observations` JSON macro observations | WAVE3A_IMPLEMENTED | Optional backend-only `FRED_API_KEY`; compact observations only. |
| NewsAPI | `/v2/everything` title/description metadata | WAVE3A_IMPLEMENTED | Optional backend-only `NEWSAPI_KEY`; provider text fields are ignored. |
| Dedup/entity/source authority | Deterministic title hash, conservative asset aliases, source-domain tier map | WAVE3A_IMPLEMENTED | Advisory scores use `_score` suffix and are bounded `[0,1]`; no sentiment-only action. |
| Persistence | `migrations/0002_news.sql` news metadata tables | WAVE3A_IMPLEMENTED | Compact metadata only; no full article text, no raw provider payloads, no secrets. |
| Live smoke | `UCPE_NEWS_LIVE_SMOKE_ENABLED=false` by default | WAVE3A_IMPLEMENTED | Optional manual script; never run in unit tests/CI by default. |

## `_frac` Field Audit

Decision: `_frac` suffix is reserved for values that are bounded to `[0,1]` before they are emitted. Signed ratios and unbounded magnitudes must not use `_frac`.

| Field | Classification | Kept/Renamed | Reason | Test coverage |
|---|---|---|---|---|
| `p_up_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Probability mass; invariant-validated. | Probability invariant tests; recursive response `_frac` test. |
| `p_down_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Probability mass; invariant-validated. | Probability invariant tests; recursive response `_frac` test. |
| `p_timeout_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Probability mass; invariant-validated and timeout is non-directional. | Probability invariant tests; recursive response `_frac` test. |
| `p_up_user_norm_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | User-normalized directional probability. | Schema/model validation; recursive response `_frac` test. |
| `p_down_user_norm_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | User-normalized directional probability. | Schema/model validation; recursive response `_frac` test. |
| `confidence_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Displayed model confidence placeholder. | Schema/model validation; recursive response `_frac` test. |
| `news_confidence_adj_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Sprint 2 remains no-op at `0.0`. | Schema/model validation; recursive response `_frac` test. |
| `spread_frac` | COST_OR_SPREAD_FRACTION_BOUNDED_BY_CONSTRUCTION | Kept | Order-book spread is emitted only when within `[0,1]`; otherwise liquidity degrades and value is `null`. | Wide-spread degradation test; recursive response `_frac` test. |
| `taker_fee_frac` | COST_OR_SPREAD_FRACTION_BOUNDED_BY_CONSTRUCTION | Kept | Configured fee fraction. | Recursive response `_frac` test. |
| `maker_fee_frac` | COST_OR_SPREAD_FRACTION_BOUNDED_BY_CONSTRUCTION | Kept | Configured fee fraction. | Recursive response `_frac` test. |
| `slippage_frac` | COST_OR_SPREAD_FRACTION_BOUNDED_BY_CONSTRUCTION | Kept | Derived only from bounded spread; invalid spread degrades before emission. | Wide-spread degradation test; recursive response `_frac` test. |
| `round_trip_cost_frac` | COST_OR_SPREAD_FRACTION_BOUNDED_BY_CONSTRUCTION | Kept | Fee plus bounded slippage remains within `[0,1]`; invalid spread degrades. | Wide-spread degradation test; recursive response `_frac` test. |
| `tail_confidence_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | CVaR confidence level, not loss magnitude. | Quant tests; recursive response `_frac` test. |
| `cvar_loss_frac` / `cvar_loss` | UNBOUNDED_MAGNITUDE | Renamed to `cvar_loss` | Historical log-loss magnitude can exceed `1.0`. | High-volatility fixture test; recursive response `_frac` test. |
| `realized_vol_frac` / `realized_vol` | UNBOUNDED_MAGNITUDE | Renamed to `realized_vol` | Realized volatility magnitude can exceed `1.0`. | High-volatility fixture test; live smoke. |
| `risk_pressure_frac` / `risk_pressure` | UNBOUNDED_MAGNITUDE | Renamed to `risk_pressure` | Weighted risk pressure can exceed `1.0`. | High-volatility fixture test; live smoke. |
| `primary_return` | SIGNED_RATIO_OR_SIGNAL | Kept non-`_frac` | Signed return can be negative. | Down-market fixture test. |
| `extended_return` | SIGNED_RATIO_OR_SIGNAL | Kept non-`_frac` | Signed return can be negative. | Down-market fixture test. |
| `alpha_signal` | SIGNED_RATIO_OR_SIGNAL | Kept non-`_frac` | Signed signal can be negative. | Down-market fixture test. |
| `net_signal` | SIGNED_RATIO_OR_SIGNAL | Kept non-`_frac` | Signed net signal can be negative. | Down-market fixture test. |
| `directional_edge` | SIGNED_RATIO_OR_SIGNAL | Kept non-`_frac` | Up/down edge can be negative. | Down-market fixture test. |
| `news_evidence_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Sprint 2 news evidence is no-op at `0.0`. | News contract tests; recursive response `_frac` test. |
| `news_influence_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Sprint 2 news influence is no-op at `0.0`. | News contract/frontend no-recompute tests; recursive response `_frac` test. |
| `influence_frac` | TRUE_FRACTION_BOUNDED_0_1 | Kept | Placeholder feature influence values are no-op at `0.0`. | Recursive response `_frac` test. |

## Wave 4B0 Long-Timeframe Methodology Decisions

Status: Wave 4B0 is an R4 methodology patch. It does not change frontend display, providers, auth, news, migrations, dependencies, trading capability, calibration claims, reliability claims, or profitability claims.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Direction probability input | Bounded volatility-normalized signal before `tanh` | WAVE4B0_IMPLEMENTED_REVIEW_REQUIRED | Uses `net_signal / max(realized_vol, 0.02)`, cap `+/-2.0`, sensitivity `0.25`; probability invariant remains enforced. |
| Realized volatility | Per-bar log-return population standard deviation | WAVE4B0_IMPLEMENTED_REVIEW_REQUIRED | Removed sample-count multiplier so duplicating the same return distribution does not inflate `realized_vol`. |
| Timeout volatility term | Timeframe-aware vol reference | WAVE4B0_IMPLEMENTED_REVIEW_REQUIRED | References: `15m=0.02`, `1H=0.035`, `4H=0.06`, `1D=0.18`, `1W=0.45`, `1M=0.80`; timeout remains non-directional. |
| Tail CVaR gate | Threshold scales from 4H baseline by `sqrt(timeframe_seconds / 4H_seconds)` | WAVE4B0_IMPLEMENTED_REVIEW_REQUIRED | Uses existing `0.05` 4H baseline; extreme tails still hard-block. |
| Monthly sufficiency | Run minimum remains `24`; reliability threshold is `60` | WAVE4B0_IMPLEMENTED_REVIEW_REQUIRED | `1M` below 60 bars returns `LOW_SAMPLE` with `action=ALLOW`; it is not presented as fully sufficient. |
| Score stack | No direct score formula change | WAVE4B0_IMPLEMENTED_REVIEW_REQUIRED | Score changes only through corrected volatility/probability inputs and existing gates. |

## Wave 4B.1 Prediction Ledger Foundation Decisions

Status: Wave 4B.1 adds immutable prediction ledger writes only. It does not implement outcome resolution, calibration metrics, UI, API response changes, quant/probability/score/gate/news changes, or deployment automation.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Prediction ledger table | `predictions` via `migrations/0003_prediction_ledger.sql` | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | Idempotent `CREATE TABLE IF NOT EXISTS`; migration was not run by Codex. |
| Prediction identity | `prediction_id = "{run_id}:{timeframe}"` | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | One immutable prediction per analysis run/timeframe. |
| Immutability | Ignore duplicate `prediction_id` | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | Postgres `ON CONFLICT DO NOTHING`; REST `resolution=ignore-duplicates`; in-memory preserves first row. |
| Ledger write eligibility | Live data only with valid closed-candle reference time and price | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | Fixture/non-live/missing-anchor rows are skipped safely. |
| Reference anchor | Last closed candle close time and close price from selected snapshot | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | No open-candle, fabricated, or response-derived price anchor. |
| Horizon endpoint | `reference_close_utc + H_primary_bars * TIMEFRAME_SECONDS[timeframe]` | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | No resolver/outcome lookup in this wave. |
| Model/methodology versions | `phase1a-wave4b0`, `heuristic-v1-wave4b0` | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | Explicit constants; no calibration/reliability promotion. |
| API response contract | Unchanged | WAVE4B1_IMPLEMENTED_REVIEW_REQUIRED | Ledger row is internal persistence work only. |

## Wave 4B.2 Outcome Resolver Decisions

Status: Wave 4B.2 adds an offline no-lookahead outcome resolver only. It does not implement calibration metrics, UI, API endpoints, API response changes, quant/probability/score/gate/news changes, or deployment automation.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Outcome table | `prediction_outcomes` via `migrations/0004_prediction_outcomes.sql` | WAVE4B2_IMPLEMENTED_REVIEW_REQUIRED | Idempotent `CREATE TABLE IF NOT EXISTS`; migration was not run by Codex. |
| Outcome identity | `prediction_id` | WAVE4B2_IMPLEMENTED_REVIEW_REQUIRED | One immutable outcome per immutable prediction. |
| Due query | Live, unresolved rows with `horizon_end_utc < now_utc`, `prediction_origin` `USER_REQUESTED`, `data_source` exactly `BINANCE_PUBLIC` or `OKX_PUBLIC`, and `timeframe` in `15m, 1D, 1H, 1W, 4H` | MERGED_PR129 | Filters apply before `ORDER BY horizon_end_utc ASC` and `LIMIT` in Postgres, REST and in-memory, so rows the resolver never resolves (`CROSS_PROVIDER`, `1M`, other origins) cannot fill the limit. Unfiltered calls are unchanged. Since RC1 this pinned query serves the legacy path only; Route C runs its own due scan (RC1 section). |
| Immutability | Ignore duplicate `prediction_id` | WAVE4B2_IMPLEMENTED_REVIEW_REQUIRED | Postgres `ON CONFLICT DO NOTHING`; REST `resolution=ignore-duplicates`; in-memory preserves first row. |
| Resolved count | A prediction counts as resolved only when `save_prediction_outcome` returns `OK` | RC1_LOCAL_UNMERGED | Any other status, or an exception, counts as failed. Immutability is unchanged: Postgres `ON CONFLICT DO NOTHING` still returns `OK` for a duplicate. On Route C the outcome is then read back: a missing row, or a different `outcome_close_utc` instant, `realized_label` or `resolver_version`, is `error_outcome_conflict` (failed, and no status is written). |
| No-lookahead filter | Use only bars with `reference_close_utc < close_time_utc <= horizon_end_utc` | MERGED_PR129 | Terminal and favorable/adverse calculations read nothing after `horizon_end_utc`. A bar that does not span exactly one timeframe, or conflicting duplicate bars, fail the row. |
| Terminal candle | The bar whose close equals `horizon_end_utc` exactly, from the row's resolution venue: `reference_venue` for a valid tc-v1 row, `data_source` for an unstamped row whose source is exactly a venue label | RC1_LOCAL_UNMERGED | A stamped row that fails tc-v1 validation is `skip_invalid_target`; a row with no venue (an unstamped `CROSS_PROVIDER` row) is `skip_ineligible`. Otherwise as merged in #129: if absent, skip and write no outcome. Binance's last row is dropped as still forming, except since `resolver-v2c` when it is this very bar and the forecast ended 24 hours ago. The horizon must be a whole number of bars, at most 96, matching `horizon_bars` when present; `1M` has no exact bar grid and is never resolved. |
| Stale-window guard | None | MERGED_PR129 | Removed: bounded history requests the exact terminal bar, so an overshooting candle is never used. |
| Labeling | `UP` if terminal return is above band, `DOWN` below negative band, else `TIMEOUT` | WAVE4B2_IMPLEMENTED_REVIEW_REQUIRED | Uses frozen `decision_band_frac`; fallback is `2 * taker_fee_frac`. Since `resolver-v2c` the three stored numbers are compared as exact decimals, so a price exactly on the edge is `TIMEOUT` (audit finding F7); `terminal_return_frac` stays the float it was. |
| Resolver version | `resolver-v2c-tc-v1-rq-v1` | LOCAL_UNMERGED | Unpinned constant in `scripts/resolve_outcomes.py`, after `resolver-v2b-tc-v1-rq-v1` (RC1) and `resolver-v2a-exact-eligibility` (#129). v2c changes two rare cases only: a price on the band's edge (F7), and a last bar that Binance has nothing after, taken 24 hours after the forecast's end (F4). Outcomes already stored keep theirs. Otherwise an unstamped venue row's outcome is identical to v2a's but for this label; a test compares both over the existing fixtures. The pinned `config/defaults.py` still holds `resolver-v1-wave4b2`, which the resolver no longer uses. No calibration/reliability promotion. |
| Runtime integration | Standalone script only | WAVE4B2_IMPLEMENTED_REVIEW_REQUIRED | Not imported by `api/**`; not called by `/v1/analyze`. |
| Bounded historical fetch | One bounded request per prediction, to its resolution venue only | RC1_LOCAL_UNMERGED | Binance klines from `reference_close_utc` through the terminal bar; OKX `market/candles` for recent bars, else `market/history-candles`. No fallback to the other venue; a source that is not exactly a venue label makes no request. |
| Operator repository selection | Prefer `SUPABASE_DB_URL` direct Postgres for resolver script | WAVE4B2_TARGETED_FIX_IMPLEMENTED | Fixes local/operator mismatch where the generic app builder preferred Supabase REST while operator SQL probes used direct Postgres. Generic app builder remains REST-first. |
| Postgres due query | `public.predictions` left join `public.prediction_outcomes` | WAVE4B2_TARGETED_FIX_IMPLEMENTED | Matches operator SQL probe; DB failure is surfaced as sanitized resolver failure instead of silent fallback to empty in-memory rows. |
| Postgres due-fetch wrapper | Direct psycopg connection for operator due fetch | WAVE4B2_TARGETED_FIX_IMPLEMENTED | Avoids `psycopg_pool` wrapper dependency for due rows; pooled `_run_db` remains available for existing best-effort write paths. |
| Postgres statement timeout | Internal integer literal for `SET LOCAL statement_timeout` | WAVE4B2_TARGETED_FIX_IMPLEMENTED | Fixes PostgreSQL syntax errors near `$1` caused by binding parameters into `SET LOCAL`. |
| Postgres outcome write path | Direct psycopg connection with `ON CONFLICT DO NOTHING` | WAVE4B2_TARGETED_FIX_IMPLEMENTED | Avoids `psycopg_pool` dependency for operator outcome writes while preserving immutable first-write-wins behavior. |

## Wave 4B.2A Resolver Automation Decisions

| Decision | Default | Status | Notes |
|---|---|---|---|
| Scheduler | GitHub Actions schedule, minute 17 hourly UTC | WAVE4B2A_IMPLEMENTED_REVIEW_REQUIRED | HF Free background scheduling is not relied on. |
| Manual run | `workflow_dispatch` with `limit` default `50` | WAVE4B2A_IMPLEMENTED_REVIEW_REQUIRED | Allows operator-triggered resolver runs without code changes. |
| Secret | GitHub repository secret `SUPABASE_DB_URL` | WAVE4B2A_IMPLEMENTED_REVIEW_REQUIRED | Secret is passed only as environment variable to the resolver step and is not printed. |
| Failure semantics | Nonzero if resolver output has `failed > 0` | WAVE4B2A_IMPLEMENTED_REVIEW_REQUIRED | Script now exits nonzero on prediction failures; workflow also greps summary output. |
| Scope | Resolver script only | WAVE4B2A_IMPLEMENTED_REVIEW_REQUIRED | No migrations, deployment, API, frontend, quant, score, gate, news, calibration, or trading path. |

## RC1 Route C Resolver Decisions (local, unmerged)

Status: implemented locally on `feat/resolver-route-c-rq-v1`; not merged, pushed or deployed. Owner decisions D3 (hybrid: Route C, unpinned code, resolver side), D4 (policy `rq-v1`) and D5 (the status table, migration 0012). Code: `scripts/resolve_outcomes.py` and `src/crypto_probability_engine/resolution/` (`rq_v1.py`, the pure policy; `status_store.py`, the stores and their SQL). No pinned or runtime-guarded file changes.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Route selection | Route C only with the direct-Postgres repository and a passing preflight: `public.prediction_resolution_status` exists and `public.predictions` has the four stamp columns | RC1_LOCAL_UNMERGED | The store opens its own psycopg connection per operation (`connect_timeout=8`, `SET LOCAL statement_timeout = '30s'`, no prepared statements) and never prints the URL. Otherwise the legacy path: the pinned due query and no status. A preflight that raises is `status_store=error` and is not fatal. REST and in-memory repositories are always legacy. |
| Route C due scan | The pinned due query's 24 columns and filters, plus the four stamp columns; the source widened to `CROSS_PROVIDER` rows with `target_version = 'tc-v1'`; due only with no status, or a `RETRYABLE` status whose `next_eligible_utc <= now`; `ORDER BY horizon_end_utc, prediction_id` | RC1_LOCAL_UNMERGED | Unstamped `CROSS_PROVIDER`, `QUARANTINED` and `RESOLVED` rows are never selected. Statuses travel apart from the prediction rows. N2's fresh/stuck selection and time budget apply unchanged. |
| Retry/quarantine policy | `rq-v1`, pure (`resolution/rq_v1.py`) | RC1_LOCAL_UNMERGED | No status for a first-try resolve, `skip_ineligible`, `skip_not_due`, `error_outcome_conflict` or a deferred row. `RETRYABLE` to `RESOLVED` keeps `last_reason`. `skip_invalid_target` and `error_row_unreadable`: quarantined at once. `skip_terminal_bar_missing` and `error_candle_invalid`: after 5 attempts and 7 days past the horizon. `error_provider_rejected`: after 5 attempts and 3 days past the first. `error_provider_unavailable` and `error_other`: never automatically. Save errors: retried next run. Other retries back off min(24 h, 1 h * 2^(n-1)). |
| Outage guard | A venue with at least 5 attempted rows, of which one market reason accounts for at least 80% | RC1_LOCAL_UNMERGED | Every unresolved status write of that venue is suppressed for the run and counted in `status_outage_suppressed`; `RESOLVED` transitions never are. Rows without a venue are not grouped. |
| Status writes | One `executemany` upsert into `public.prediction_resolution_status` after the run, in one transaction | RC1_LOCAL_UNMERGED | Compare-and-set: a row changes only while `RETRYABLE` with `attempt_count` one below the new one; `first_attempt_utc` and `first_reason` never change; `RESOLVED` and `QUARANTINED` rows never change. A failed batch writes nothing, reports `status_error=1` and exits 1; `failed=` stays row-based. |
| Output | The summary line is unchanged; the detail line appends `route`, `status_store` and the `status_*` counts | RC1_LOCAL_UNMERGED | `route` is `c` or `legacy`; `status_store` is `active`, `absent` or `error`. No key contains `failed`. The new reason `error_outcome_conflict` sits before `error_other`. |

## Wave 4B.3 Calibration Metrics Decisions

Status: Wave 4B.3 adds read-only diagnostics over resolved prediction/outcome pairs. It does not implement API/UI exposure, migrations, score/probability/gate/news changes, resolver labeling changes, or any writeback to model status fields.

| Decision | Default | Status | Notes |
|---|---|---|---|
| Data source | SELECT-only join from `predictions` to `prediction_outcomes` | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | Defaults to live prediction rows and live outcome rows with labels `UP`, `DOWN`, or `TIMEOUT`. |
| Metrics | Brier, multiclass log loss, top-label hit rate, reliability buckets, outcome distribution | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | Probabilities are validated as finite `[0,1]` values and normalized only for diagnostics. |
| Tie-break | `UP > DOWN > TIMEOUT` | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | Deterministic top-label hit-rate behavior. |
| Sample gates | `NO_SAMPLES`, `INSUFFICIENT_SAMPLE`, `WARMING_UP`, `PRELIMINARY_MEASURED`, `MEASURED` | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | Gates are per requested timeframe/model/methodology scope and are diagnostic only. |
| Version warnings | `version_mix_warning` with `versions_present` | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | Pooled reports disclose mixed model or methodology versions. |
| Terminal returns | Diagnostic summary only | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | Explicitly labelled not trade EV. |
| Runtime surface | CLI/service first | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | No API route, frontend view, schema-response field, migration, or deployment change. |
| Status writeback | None | WAVE4B3_IMPLEMENTED_REVIEW_REQUIRED | Does not mutate `calibration_status`, `reliability_status`, `profitability_claim`, predictions, or outcomes. |
| Operator repository selection | Prefer direct Postgres via `SUPABASE_DB_URL` | WAVE4B3_TARGETED_FIX_IMPLEMENTED | Avoids REST-first runtime selection for calibration reports when REST secrets also exist. |
| Calibration gap | `avg_predicted_max_prob - empirical_hit_rate` | WAVE4B3_TARGETED_FIX_IMPLEMENTED | Signed gap: positive means overconfident, negative means underconfident. |
