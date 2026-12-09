# ROADMAP

> **Doc discipline (mirrored in CLAUDE.md):**
> - **SYSTEM_ARCHITECTURE.md** is strictly **PRESENT tense** — what the code does now; the code wins; it
>   never carries future intent.
> - **ROADMAP.md** is strictly **FUTURE tense** — every item carries a one-line acceptance criterion and a
>   status (QUEUED / IN-FLIGHT / SHIPPED / REJECTED); it never claims something already exists.
> - **Graduation rule:** when an item ships and its tests pass, the SAME commit flips it to SHIPPED here
>   and writes its reality into SYSTEM_ARCHITECTURE.md. No item is ever silently deleted — it closes as
>   SHIPPED or REJECTED with a one-line reason.
>
> Item numbers are stable IDs; the **Phase (A→D)** conveys priority. Two follow-up prompts (vision
> integration, owner-decisions integration) will amend this file — their placeholders are marked.
>
> **Design constraint (owner, 2026-07-05):** the Foundry and Truth Harness are signal-agnostic and must
> remain so — on a NO verdict from item 7, new signal sources plug into the same machinery. The strategy
> is replaceable; the truth machinery is not.

## Standing decisions

- **Alerting: every-event alerts stay ON** (owner's explicit preference, 2026-07-05) — a standing
  decision, not a task: entries, exits, autopsies, digests, and failures all push to the owner's phone.

## Foundation (shipped)

1. **Single-engine consolidation (V9 retirement)** — SHIPPED 2026-07-04. Accept: one engine (V10) on one
   branch (main), V9 and its workflows removed, the two-engines-one-account collision closed. Reality in
   SYSTEM_ARCHITECTURE.md.

## Phase A — complete the operating system (near-term)

2. **Server-side exit backstop** — IN-FLIGHT (built on the Tier B branch 2026-07-06; ships config-OFF,
   canary flips it on). Design pre-decided (owner decision): the resting broker-side order is ALWAYS a
   **stop**; only its level is dynamic (−50% at entry → break-even past the shield threshold → trailing
   levels), updated each cycle; the +30% scale-out stays cron-managed. **T0–T5 empirical results
   (2026-07-06, Alpaca paper):** T0 plain stop on options ACCEPTED; T1 stop_limit ACCEPTED; T2 GTC
   ACCEPTED (the backstop survives overnight); T3 PATCH-replace REJECTED on queued orders → the mechanic
   is cancel+resubmit; T4 closed-market submissions queue cleanly; **T5 decision: plain STOP** —
   affordable-band p90 spread 17.9% (< the 30% pre-stated threshold; executed-band median 0.99%), and a
   bad fill beats no fill per NORTH_STAR. Config: `backstop_enabled` / `backstop_canary_occ` /
   `backstop_type`. PDT: same-day stop fills are accepted by design and every one is logged as a
   `day_trade` marker. MOT extended (Dimension 6, 39 checks incl. order-reconciliation). Accept: every
   open position carries a working broker-side floor at all times, and cron exits cancel resting
   siblings before closing.
   Also in this drop (2026-07-06 live-day audit, built): `flush_positions` now marks a record FLUSHED
   only when its broker close actually succeeded (the PFE orphan class is closed), and a give-up/PARK
   state stops per-cycle retry spam on zero-bid corpses (one alert, digest-visible, auto-resolves at
   expiry). One-per-underlying (dec 21) exempts orphaned/PARKED stragglers.
   **2026-07-08 (canary lifecycle + session-review fixes, live on main 97cad722 / 39aae9eb):** the BAC
   canary validated arm + ratchet + cancel-before-close but closed before its stop ever fired, so
   stop-fill-and-reconcile is still un-exercised live → a fresh canary `QSR260821C00077500` (liquid,
   2026-08-21) now carries the machinery. Six review findings fixed: `_order_fill` gated on terminal
   status and a terminal PARTIAL is audit-only (`bs['partials']`, no phantom `~bs` leg_exit) — this
   kills the strand that would have blocked re-entry forever AND the stop-out double-count; the daily
   digest is shadow-aware (no longer claims entries were halted in shadow); the executed harvest row
   logs the REAL Alpaca spread (`execution_cost.bid_ask_spread_pct`), not the synthetic premium/limit
   gap (a ~0.99% constant); the VPS watchdog market gate is DST-correct (`poller._market_open_now`).
   Fleet-wide still gated on the full canary lifecycle.
2b. **Cycle-start broker-vs-record reconciliation** — SHIPPED (2026-07-07, `reconcile_orphans`).
   `proactive_sandbox_logs.json` is NOT union-merged (JSON can't be), so a rare double-push collision
   can drop a TRADE RECORD, leaving a live broker position with no OPEN tracking record — unmanaged by
   the exit engine AND invisible to one-per-underlying (which reads OPEN RECORDS, not raw positions).
   `reconcile_orphans` runs at cycle start (step 0, before the exit pass): it diffs `get_open_positions`
   against every record's leg OCCs and ADOPTS any unmatched position into a fresh reconstructed OPEN
   record (entry_ref = avg_entry_price), so the exit engine manages it and one-per-underlying blocks
   the underlying. PARKED / FLUSHED stragglers (known records) are left exempt. MOT Dimension 6 proves
   the before/after: a sub-cap orphan does not block until adopted. **Gates the backstop fleet-wide
   rollout** (with the canary lifecycle).
2c. **Notebook-vs-broker over-count sweep (stale OPEN + unconfirmed closes)** — QUEUED. The DUAL of 2b:
   2b adopts broker positions missing a record; 2c closes the OTHER drift — records the notebook holds
   OPEN/CLOSED that the broker does NOT reconcile with (diagnostic 2026-07-08: 36 OPEN records vs 26 live
   broker positions, delta ~10). Two classes. (a) STALE OPEN: an entry limit that never filled (the
   stale-order-cleanup cancels the order but leaves the record OPEN), and — pre-`one_position_per_underlying`
   — DUPLICATE records for a single filled position (confirmed case: two `SLV260807C00058000` records
   entered 40 min apart on 2026-07-06; the `-50%` stop fired and closed the real position via one record
   (`CLOSE_STOP_LOSS`, `closed_ok=true`), the sibling's own close then failed (`close_fails=1`) and it is
   stuck OPEN, both records sharing the one position's `mae_pct=-51.2` because the exit pass matches by OCC).
   (b) UNCONFIRMED CLOSE: records booked CLOSED with `closed_ok=false` (2026-07-08: 7 legs incl PFE −100%,
   TSLA, AMAT, IGV, JETS, HOOD) where the close order never confirmed, so the broker may still hold the
   position while the notebook shows CLOSED. Accept: a read-only broker-diff roll-call (cycle start or end)
   that, for every OPEN or `closed_ok=false` record with NO matching live position, marks it terminally
   reconciled (e.g. `RECONCILED_GONE`) so it stops blocking `one_position_per_underlying` and stops inflating
   the scoreboard; and for a `closed_ok=false` whose position DOES still exist, hands it back to the exit
   engine (or lets 2b re-adopt). Idempotent, passivity-safe, MOT-covered, changes NO entry selection —
   pure bookkeeping hygiene. Does not gate anything; run it before relying on the live scoreboard.
4. **Inbox retention pruning** — REJECTED 2026-09-26 (the harvest froze on 2026-09-25 and the inbox no longer travels;
   nothing to prune, no live harvest to protect). As written: Poller deletes working-tree inbox files older than 14 days only
   after verifying every candidate_id is in the DB and a newer DB backup exists. (Verified not yet built:
   the `keep=14` prune in `harvest_db.backup()` prunes DB *backups*, not the inbox jsonl.) Accept: lean
   checkout, zero data loss.
4b. **NOT-NULL primary keys on the LIVE harvest.db** — REJECTED 2026-09-26 (the live harvest.db is a frozen record; no
   writer exists to protect). As written: The fresh-DB DDL gained
   `NOT NULL` on `candidates`/`labels` PKs (Tier B); the live VPS DB keeps the old DDL until a
   copy-rename rebuild (`integrity_check` before and after, outside market hours). Purely defensive:
   all writers assign uuid4 ids. Accept: live DDL matches `harvest_db._SCHEMA`, zero row loss.

## Phase B — enrich the dataset while it accumulates

3. **Slippage ledger** — QUEUED. Log intended price vs actual fill for every V10 execution into a
   queryable per-trade table; this replaces the EV engine's half-spread placeholder (the brain's
   `ev.cost_model` points at "ROADMAP item 3"; today `entry_slippage_pct` is always null). Accept:
   measured slippage feeding Gate-2 thresholds.
12. **Free orthogonal sensors** — REJECTED 2026-09-26 (the harvest payload they fed froze on 2026-09-25; the two shipped
    sensors stay in the code as log-only history). As written: Each wired into the harvest payload as fail-open, log-only,
    **never gating** (£0, versioned via `feature_set_version`). **Never EODHD.** Priority order (owner
    decision):
    - (1) **Earnings calendar** — the days-since-earnings SENSOR is **SHIPPED** (`post_earnings_drift`,
      log-only, commit `1abde178`); its LOAD-BEARING use, the **entries blackout**, is **QUEUED** and
      ships with the week-one Tier B drop (`earnings_blackout_days` is a dormant param, never enforced).
    - (2) **Regime pack** — VIX **level** is **SHIPPED** (`macro_context`, yfinance `^VIX`, commit
      `d2b02125`); VIX **term structure** (VIX vs VIX3M) is **QUEUED**.
    - (3) **SEC EDGAR full-text S-3 / ATM shelf flag** ("dilution capacity active") — QUEUED.
    - (4) **FINRA daily short-sale volume** — QUEUED.
    - then unranked: **IBKR public borrow-fee/availability** — QUEUED; **SEC fails-to-deliver** — QUEUED;
      **Nasdaq halts** — QUEUED.
    Accept per sensor: null-safe, never backfilled, passivity suite green after each addition.

## Phase C — the brain (V12 isolated analytical layer, `src/brain/`; gate: ~10–15k labeled rows)

The brain reads ONLY the nightly gzipped snapshots from the private harvest-snapshots repo; it never
touches the live harvest.db or the trading path. Two-way import isolation is asserted by
`test_brain.py::test_isolation`.

5. **Data Foundry (Stage 0)** — SHIPPED 2026-07-04. Loader (fetch → decompress → PRAGMA integrity_check
   → row counts) + `build_dataset()` (join candidates↔labels; exclude censored/open; executed & skipped
   kept together, distinguished by `executed` + `sample_tier`; per-row realized_return / time-to-
   resolution / MFE / MAE; payload expanded via an auto-generated feature dictionary; full provenance;
   quality gates - null-rate spike, zero-random-tier days, duplicate ids [hard-fail]) → versioned
   parquet + dataset card, deterministic, incrementally cached.
   Shipped hardening:
   - **GATE 1** - overlap weights via per-underlying average uniqueness (de Prado ch. 4). Concurrency is
     counted across intersecting windows on the same UNDERLYING (contract-level isolation forbidden);
     short-nested contracts weight down hard. Unit-tested (3d-inside-30d → 0.50 / 0.95; non-overlap → 1.0).
   - **GATE 4a** - incremental weight cache: a weight is FINAL once newest_signal_ts > window_end + one
     trading week; only unstable underlying groups recompute. Cache==full-recompute asserted.
6. **Truth Harness (Stage 1)** — SHIPPED 2026-07-04. Model-agnostic evaluation; first customer is the V10
   rules engine. PurgedKFold + embargo (leakage test: naive KFold inflated, purged near-chance - a build
   failure if it can't discriminate). CPCV documented (N=10, k=2 → C(10,2)=45 splits, k·C(N,k)/N=9 paths);
   PBO (CSCV) + Deflated Sharpe (trials as explicit input) - render N/A until CPCV row minimums are met.
   Weekly edge report on the rules engine with hard sample-size minimums → UNDERPOWERED below them.
   Automation: `brain_weekly.yml` (Sun 22:00 UTC + dispatch) → report to `reports/v12_weekly/` + one-line
   Telegram summary.
   Shipped hardening:
   - **GATE 2** - EV engine v2 (empirical, not binary): conditional return distributions by outcome class
     (up-touch / down-touch / vertical-±) capturing gap-throughs; EV(p) from empirical class means;
     thresholds with BOOTSTRAP CIs; expected shortfall of the loss tail (for Kelly). The closed-form
     binary breakeven (62.5% pre-cost) is kept ONLY as a sanity floor - empirical below it is a red flag.
   - **GATE 3** - adaptive calibration: Platt/sigmoid AND isotonic, fitted on OOF only, per model version;
     auto-select sigmoid < 1,000 OOF n else isotonic; Brier for both every run. (Idle until Stage 2.)
   - **GATE 4b** - compute guard: wall-clock / memory budget; degrade CPCV N 10→8→6 with a loud note
     rather than dying. Insurance, not a current constraint at this system's scale.
   - **Weekly-report expected bands (QUEUED enhancement)** - render win rate, expectancy, equity curve,
     and monthly P&L EACH against its statistically expected band (from the fitted return distribution +
     current sample size), labeled NORMAL VARIANCE or DEGRADATION. Accept: no headline number ever
     appears without its band. (Not yet built - the shipped harness renders Wilson intervals + EV/SPRT.)
7. **Sequential edge test (SPRT)** — SHIPPED 2026-07-04. Wald SPRT on executed trades, evaluated weekly.
   **Pinned parameters (do not change quietly):**
   - H0: win rate = the empirical **cost-inclusive breakeven** (GATE 2) **+ a stated margin m = 0.02**.
     (NOT "breakeven + cost" - the breakeven already nets cost, so re-adding it double-counts.)
   - H1: win rate = **H0 + 0.05** (a stated 5-percentage-point minimum edge).
   - alpha = **0.05**, beta = **0.20**.
   - The SPRT **clock starts the trading day AFTER the week-one Tier B drop merges** (after Monday's
     Checkpoint 2). Executed trades before that date are warm-up, excluded from the SPRT; all harvested
     candidates remain in the learning corpus regardless.
   - **Stratified view is reporting only:** the pinned SPRT object is the POOLED executed stream; the
     report's hit rate by source premium (>=50k vs 25-50k) is insight, never a driver of the decision.
   - Reported weekly as CONTINUE / REJECT (no edge) / ACCEPT (edge).
8. **Meta-labeling model — Student (Stage 2)** — REJECTED 2026-09-26 (decision 47: its feed ended with Unusual Whales
   on 2026-09-22, its walk-forward AUC was ~0.51, it made zero live picks under the cap, and a weekly index credit
   spread offers it no candidate; the engine code stays, pinned by MOT 6.11/6.17). History (pipeline SHIPPED 2026-07-22:
   `src/brain/student.py` + `src/brain/run_student.py`; weekly `student` job in `brain_weekly.yml` →
   `reports/student/`). The V10 rules engine stays primary; a gradient-boosted binary filter answers
   only "is this signal real?" on the harvested features. Built as specified: correlation clustering
   kills redundancy; MDA under purged CV ranks features (per-prediction reasons are median-substitution
   attribution, honestly labeled — not SHAP, no free SHAP lib); trained on full history with time-decay
   (half-life 21d, pinned) × uniqueness weights + regime features. Selection policy: calibrated
   win-probability ≥ the empirical cost-inclusive hurdle. The four acceptance gates are mechanical in
   `student.acceptance` (OOS Wilson lower bound > hurdle; PBO ≤ 0.20 from the Student's own CPCV config
   grid — the "pending" path-performance PBO now computes; Deflated Sharpe > 0.5 with trials counted;
   beats the engine on the same purged splits). **Gate: 8,000 feature-bearing graded rows** (the
   effective-training-set refinement of the original ~10–15k labeled gate, per the 2026-07-16 readiness
   assessment) — below it every run renders PROVISIONAL and withholds the official verdict. Remaining
   to close this item: the first at-gate OFFICIAL run (expected ~2026-07-24) and its verdict.
8b. **Discovery rig (pre-Student search)** — SHIPPED 2026-07-21; closed 2026-09-26 with item 8 (its graded snapshots
   froze on 2026-09-25 and it runs from no schedule) (`src/brain/discovery.py`,
   `src/brain/convergence.py`, `src/brain/run_discovery.py`; weekly via `brain_weekly.yml` discovery
   job → `reports/discovery/`). A systematic, re-runnable search over the graded snapshot: per-feature
   verdict table (fill rate first, uniqueness-weighted band stats, EV at executable prices), a
   gradient-boosted meta-labeler + shallow readable-rule mining evaluated ONLY under purged/embargoed
   splits, a walk-forward dated replay with a trade-by-trade ledger, and the ten-angle Convergence
   Protocol (seeds / time slices / bands / learner / weighting / costs / labels / population / target
   / regime) judged by intersection — SURVIVORS >= 8/10, FLICKERS 4-7, MIRAGES <= 3, accreting across
   weeks in `convergence_state.json`. Every configuration, rule, and threshold is counted; the global
   trials count feeds PBO and the Deflated Sharpe; no winner is reported without its trials count.
   **Promotion rule (owner decision, on the record): a SURVIVOR whose out-of-sample lower confidence
   bound clears the cost-inclusive hurdle with PBO <= 0.20 across consecutive weekly runs becomes a
   SHADOW candidate for the Student pipeline (item 8) — never a live deployment from this rig.**
   scikit-learn added to `requirements-brain.txt` (brain-only dependency; isolation unchanged).
   Accept: weekly dated reports append; leakage caught by `test_brain.py` discovery tests; zero
   live-path changes.
9. **Ensemble abstention — Council (Stage 3)** — REJECTED 2026-09-26 (built on the Student's probabilities; item 8 is
   REJECTED). As written: ~5 seed/window variants; disagreement above a set
   band = no trade regardless of mean probability. Accept: abstention rate and its P&L effect measured on
   paper.
10. **Champion/challenger MLOps — Governor (Stage 4)** — REJECTED 2026-09-26 (built on the Student; item 8 is REJECTED).
    As written: Weekly retrain of challengers; promotion
    only on predefined out-of-fold plus shadow criteria; kill-switches on feature drift (PSI), calibration
    drift, and drawdown that fall back to the frozen rules engine. Hyperparameters frozen, re-tuned at most
    quarterly under purged CV. Accept: fully automated weekly cycle with human-visible promotion reports.
    - **P(halt) calculator (gate):** before any live capital, compute and present the probability of a 30%
      drawdown from high-water under the fitted distribution at the proposed sizing; the owner signs off on
      the number in writing. Accept: the number and sign-off recorded in `reports/`.
    - **Ceiling Review (gate):** raising the brain's authority beyond gate-plus-sizing (toward originating
      trades) may only be RAISED after a predefined shadow record exists (minimum weeks and prediction
      count stated in advance), and only the owner may decide it. Until then the ceiling is gate + sizing.
      Accept: the predefined thresholds written here before Stage 4 ships.
11. **Probability-mapped sizing (Stage 4+)** — REJECTED 2026-09-26 (built on the Student's calibrated probabilities;
    item 8 is REJECTED). As written: Fractional Kelly on the EMPIRICAL return
    distribution (Gate 2's expected shortfall, not binary assumptions), capped at the per-trade
    allocation, portfolio-level correlation awareness so simultaneous same-thesis candidates size as one
    bet. Accept: sizing driven by calibrated probabilities only after item 7 returns a go; deployed
    shadow → gate → sizing.
16. **Teaching block (Stage 1)** — QUEUED. Every weekly report ends with one concept explained through
    that week's actual rows (uniqueness weighting when overlaps first appear, calibration when the
    reliability curve first draws, PBO when CPCV first runs, and so on). Accept: present in every report;
    the concept rotates with what the data did.

## Phase D — later

13. **Engine off GitHub Actions onto the VPS** — QUEUED. GHA cron is best-effort; the VPS is not. (The
    engine runs on GHA today; the poller already runs on the VPS.) Accept: zero missed cycles over a test
    month.
14. **Live-capital gate** — REJECTED 2026-11-26 (superseded by NORTH_STAR v1.10: the path to a fee and the three stages of money replace it for this program). Predefined, written criteria — edge verdict, slippage bounds, backstop
    reliability, drawdown limits — that must ALL pass before any real money. Accept: the criteria exist in
    this file long before they are tested. Staged amounts: **£1,000–5,000 initial** to prove survival,
    scaling beyond only on live evidence. Best-case calendar (informational): data critical mass
    ~mid-August 2026; Student trained + two-week shadow ~early September; gate-mode on paper through
    September; live-capital review ~early October. **BEST CASE — the gates decide the real dates.**
    Referenced by NORTH_STAR.md as "item 14". **Decide margin vs CASH account at this gate**: a cash
    account is exempt from PDT and may dissolve the 24h-hold constraint at the £1–5k stage (the 24h
    take-profit hold exists as deliberate PDT avoidance — see the decision table and the code comment at
    `min_hold_hours`).
15. **Barrier-configuration optimization** — QUEUED. Using the stored bid paths, executed only under item
    7's PBO discipline. Accept: any barrier change justified with overfitting-adjusted evidence.

## Item table

| # | Item | Phase | Status | Gate / acceptance (one line) |
|---|---|---|---|---|
| 1 | Single-engine consolidation (V9 retirement) | Foundation | SHIPPED | One engine on main; collision closed |
| 2 | Server-side exit backstop | A | IN-FLIGHT | Every open position carries a working broker-side floor; T0–T5 done, ships config-OFF, canary flips on |
| 3 | Slippage ledger | B | QUEUED | Measured slippage feeds Gate-2 thresholds |
| 4 | Inbox retention pruning | A | REJECTED 2026-09-26 | Harvest frozen 2026-09-25; the inbox no longer travels |
| 5 | Data Foundry (Stage 0) + GATE 1 / 4a | C | SHIPPED | Versioned parquet + card; overlap weights + cache tested |
| 6 | Truth Harness (Stage 1) + GATE 2 / 3 / 4b | C | SHIPPED | Purged-CV leakage caught; EV/calibration/guard shipped; weekly-report bands QUEUED |
| 7 | Sequential edge test (SPRT) | C | SHIPPED | Weekly CONTINUE/REJECT/ACCEPT; params pinned (H0=breakeven+0.02) |
| 8 | Meta-labeling — Student (Stage 2) | C | REJECTED 2026-09-26 | Decision 47: feed gone, walk-forward AUC ~0.51, zero live picks |
| 9 | Ensemble abstention — Council (Stage 3) | C | REJECTED 2026-09-26 | Built on item 8, which is REJECTED |
| 10 | Champion/challenger MLOps — Governor (Stage 4) | C | REJECTED 2026-09-26 | Built on item 8, which is REJECTED |
| 11 | Probability-mapped Kelly sizing (Stage 4+) | C | REJECTED 2026-09-26 | Built on item 8, which is REJECTED |
| 12 | Free orthogonal sensors | B | REJECTED 2026-09-26 | Harvest payload frozen 2026-09-25; shipped sensors stay log-only |
| 13 | Engine off GitHub Actions onto the VPS | D | QUEUED | Zero missed cycles over a test month |
| 14 | Live-capital gate | D | REJECTED 2026-11-26 | Superseded by NORTH_STAR v1.10: the path to a fee and the three stages of money replace it for this program |
| 15 | Barrier-configuration optimization | D | QUEUED | Barrier changes justified under item-7 PBO discipline |
| 16 | Teaching block (Stage 1) | C | QUEUED | Every weekly report explains one concept via that week's rows |
| 17 | Pending-intent record + record-level push guard (panel item 9, 2026-09-09) | A | SHIPPED 2026-09-12 | No filled position without a record naming its strategy: PENDING before routing, broker roll-call by order name, resolver never aborts, union guard before every push; MOT 6.14 |
| 18 | Strategy search for a second edge (owner order 2026-09-18: "throw the kitchen sink at it") | D | REJECTED 2026-09-19 | A configuration had to clear a pre-registered bar AND an independent attack AND a held-out six months: six families, 13,841 configs, twelve passes, zero survivors, holdout unspent - reports/research/kitchen_sink_2026-09-19.md |


## Standing owner decisions (2026-07-05)

One line per decision. The charter-level essence of these is mirrored in NORTH_STAR.md; if the two ever
disagree, NORTH_STAR wins on values and this table wins on configuration. (32 decisions; the freeze scope
and SPRT clock are decisions 14/27.)

| # | Area | Decision | Where it lives |
|---|---|---|---|
| 1 | Purpose | Income engine to fund freedom; truth first, profit as consequence | NORTH_STAR Mission + vision |
| 2 | Strategy | Iterate on a NO verdict - the harness stays and hunts new signals | ROADMAP header constraint + item 7 |
| 3 | Strategy | V10-only; one strategy perfected, not a platform | NORTH_STAR non-goals |
| 4 | Money | £1-5k initial live capital to prove survival | NORTH_STAR risk + item 14 |
| 5 | Risk | 30% drawdown auto-halt, with the P(halt) proviso | NORTH_STAR risk + item 10 |
| 6 | Sizing | Aggressive fractional Kelly (half-Kelly+) only via the Governor | NORTH_STAR risk + item 11 |
| 7 | Owner | 5+ hours/week, active co-development | NORTH_STAR owner's part |
| 8 | Brain | Authority ceiling rises only by track record (Ceiling Review gate) | item 10 |
| 9 | Ops | Every-event alerts stay ON | ROADMAP standing decisions |
| 33 | Strategy | 2026-09-10: roster focused to SEVEN (control, FOLLOW_CALLS, BULL_DIP, DIP_CONF_MILD, DIP_CONVEXITY, CREDIT_SPREAD_W, WINNER_PROFILE); per-strategy daily fill cap 8; verdicts in weeks, not months | fade_book_spec probe.priority + sandbox roster |
| 34 | Money | 2026-09-10: a defined-risk spread may take a proof seat at the largest width whose worst case fits the $1,000 cap (NORTH_STAR v1.8); discovery keeps its 2% width and its accrued weeks | NORTH_STAR v1.8 + proof_account.sizing |
| 46 | Money | 2026-09-20: XSP credit spread seated on the Proof account without the court (4/8 HOLD), and the $1,000 per-trade cap lifted for that book so it trades the discovery 2%/4% width — worst case about $1,490, roughly 30% of the $5,000 account | NORTH_STAR v1.9 + proof_account.seats |
| 47 | Scope | 2026-09-21: credit spread only. Every directional strategy (the 14 flow probes, the student, the share probes, the put-debit spread) is switched off and closed as REJECTED - five months, four independent tests, no edge. Unusual Whales ended; the credit spread needs none of it | NORTH_STAR v1.9 + uw_scanner.enabled=false |
| 35 | Ops | 2026-09-10: NO deadline on the discovery experiment or the data subscription; the owner decides on evidence, not on a date | NORTH_STAR operating principles |
| 36 | Strategy | 2026-09-10/11: the STUDENT on the roster. Superseded basis: the shadow-ledger +10/day was k-fold flattered and the first two formula searches were leak-driven (first-print entry; entry-day regime close). LANDED 2026-09-11 in SHADOW mode: one ranked STUDENT seat, six pickers (A-F) trained on honest as-of features (15), dated dependency-free models, walk-forward thresholds, passive score log; walk-forward AUC ~0.51 (C pulled at 0.487). Flip to live only on the owner's five panel decisions (court unit, how many live, Monday path, auto-pull rule, one-seat design) | probe.student + sandbox STUDENT seat |
| 45 | Strategy | 2026-09-17 23:40 to 2026-09-19: ONE STRATEGY UNDER EVIDENCE, AND THE SEARCH IS CLOSED (owner 09-17: "going forward we are going to do 1 strategy and focus and collect data on that as we havent had a single strategy to ever find an edge"; owner 09-18: "throw the kitchen sink at it and don't come back until you create a strategy that is profitable and reliable"). The search is item 18, REJECTED: nothing in six families survives a pre-registered bar plus an adversarial rebuild, and at $5,000 / five slots one ordinary bad week of any near-miss is 50-99% of the account. CREDIT_SPREAD_W is the only structure with a live positive record and the only one evidence is being gathered FOR. Also REJECTED on measurement this week, not to be re-proposed without new data AND a new mechanism: the directional seats rebuilt as debit spreads (the +4.88 pts/day was a stop test skipped on days the short leg had no quote; on the court engine the spread loses monotonically in the size of its credit); a $1,600 directional slot (best cell t 2.69 against a 2.90 permutation bar, second half negative); a 50% take-profit on the credit spread (paired t 1.25, and -$4.56/wk on the weeks the BEAR gate actually trades). MEASUREMENT RULES now standing: a change to a live rule is reported as the PAIRED difference against that rule, never two level statistics side by side; leave-one-period-out on the face of every finding; a study of a live book applies that book's own gates before scoring; every premium-selling result carries the Clopper-Pearson tail bound at realised AND maximum loss; any study on the option archive refills weeks dropped for a missing strike at the most candidate-favourable bound. NOT decided by this row: the six directional seats still run as paper probes - pulling them is a separate owner decision. | reports/research/kitchen_sink_2026-09-19.md; BREAKDOWNS 2026-09-17 to 09-19; scripts/xsp_quote_log.py |
| 44 | Ops | 2026-09-15 22:55 (owner, on the Tuesday department review): FIX THE STUCK CLOSES AND SCOPE THE CONTRACT CAP. Three positions (ON expiring 09-18, QQQ, SPY) could not be closed because a stop the record called retired was still resting and reserved the contract; the exit path now reads the BROKER for resting sells before any close and a reserved contract is alerted once instead of looping silently. The subordinated max_contracts_per_ticker now counts only a named probe's OWN contracts - it had refused STUDENT_A's first live pick and WINNER_PROFILE on XLE the day after the held-name rule was loosened for the same reason. The three stale stops were cancelled by hand the same night. | BREAKDOWNS 2026-09-15 (both entries); MOT 6.26 |
| 43 | Ops | 2026-09-15 02:05: THE FADE STAND-DOWN HOIST (owner: "hoist its shape check before the sweep"). The regime-router term of fade_book.direction is candidate-independent (BULL and MILD stand the fade book down), so it is checked before the sensor sweep (fade_book.stood_down); the decision is unchanged, the reason text and harvest skip code are the same, BEAR and unknown regimes fall through to the full check. Saves ~5.5 sweeps per cycle on non-bear days. Retiring the fade book's entries was offered and NOT chosen; it keeps its evidence chain. | MOT 6.25; drill 9; entry-path.md |
| 42 | Ops | 2026-09-15 01:45: DEAD WEIGHT IN THE FILTER CHAIN (owner: "1 and 2" - retire the fade reservation and inert keys; study the scan pre-filter). SHIPPED: the generic probe pool is the top 12 scan names; the fade book no longer reserves the two biggest-flow names per cycle (MOT 6.24). NOT removed, with reasons: entry.max_spy_dist_pct (99, disabled by value) is a tuner-wired LIVE key (sunday_boundary steps/LIVE_WIRED); probe.early_strength feeds the early_strength watcher (live); probe.momentum is read by momentum_probe (disabled, code retained). STUDY (reports/research/scan_prefilter_2026-09-15.md): admitting names by the full $0.30-9.90 band adds a median 2 names/day that lose -10.8/day (t -2.7); the cheap band is the pool's worst slice (-14.5/day, t -10.9) and it is the control's universe. Verdict: do not widen; recorded, no change. FOUND, decision pending: the fade book's shape check runs AFTER the full sensor sweep, so it sweeps 5.5 unheld names per cycle (170 over 31 cycles on 09-14) for a book with no entry since 2026-08-20 and a tuner starved on throughput; options are to retire its live entries, or hoist the shape check before the sweep (behaviour-preserving). | probe-roster.md; MOT 6.24 |
| 41 | Strategy | 2026-09-15 00:50: THE PROBE FUNNEL (owner: "loosen the parameters so it actually trades"). Diagnosis in reports/research/probe_funnel_2026-09-15.md: the probes are starved by the $1,000 price band, not by their conditions - every cell is flat or negative on its own return below $9.90 and positive above $16; loosening regime or dip conditions adds fills that lose. RULING: the $1,000 slot STAYS (a $1,600/$2,500 amendment was offered with the numbers and declined for now); ship only what the archive supports - spread cap 2% -> 3%, DIP_CONVEXITY on SPY-below-50d (live cell, wide exit: own +8.75/day t 3.72 on 103 days), probes no longer blocked by other strategies' older positions on a name (same strategy, same-day and pending orders still block; occ_collision keeps one record per contract). The court does not demote for silence. | NORTH_STAR cap; probe-roster.md; MOT 6.23; drill 8 |
| 40 | Ops | 2026-09-13 23:50: THE RETURNS MAP (owner: "do this but for performance on returns"). Every performance number lives in one ledger recomputed from the book (the court's construction) and the v3 corpus; the performance map quotes only ledger tokens; a lint in the gate (MOT 6.19) fails on a stale or mismatched number; nightly alarms page once per condition (big trade, live-vs-archive divergence, jackpot concentration, capture under 0.6). Built from the 2026-09-11 workshop's pattern (feature map + verification + hard rules) after the engine feature map (MOT 6.18), the one-command verification, the page bundle and the reviewer briefing shipped the same night. | docs/performance_map; scripts/returns_ledger.py; scripts/performance_map_lint.py; scripts/returns_alarms.py; reports/performance/ledger.md |
| 39 | Strategy | 2026-09-13 22:35: STUDENT_A LIVE on the cheap-pick slice (owner's word; executed-slice export +31.0%/trade, weekly t 1.64 over 35 weeks, not pulled). 22:45: the EXIT SEARCH runs on A's LIVE picks once it has 20 closed fills - scripts/student_live_exit.py, Saturday 09:00 UTC, 210-config grid replayed on the fills' hourly paths, leave-one-out best vs BASE, report only; an exit change would go to the tuner's anchor set, never straight live. | reports/research/student_live_exit_<date>.md |
| 38 | Strategy | 2026-09-12: THE STUDENT CHEAP-PICK PATH. The spread variant of picker A is REJECTED (stale-print-guarded study: where a second leg could be priced the spread turned +6.5%/trade into -16.6%; deep-in-the-money picks cannot become $1,000 spreads). The "$1,600 student seat" amendment is WITHDRAWN (none of A's expensive holdout picks cost under $16). Owner ruling: the seat scores the ARCHIVE universe at contract level (both sides, premium 50k-1M, ask-side, spread <= 2%, ask >= 0.30 with no ceiling, DTE >= 1, top 30 by premium) and executes only picks whose live ask is under the $1,000 cap, at engine sizing (lots = $1,000 / cost); an unaffordable pick spends one of the picker's three weekly units, once per contract-day, as the study did. A LIVE on that slice: search +24.7%/trade t 1.19, holdout +52.1% t 1.46, ~1.5 trades a week - suggestive, not court-grade; the court on trading days decides. B/D/E/F shadow, C pulled. Cap unchanged. The pull rule judges the EXECUTED slice. Superseded: the seat's $4-9 call pool and A's AFFORD threshold cohort (BREAKDOWNS 2026-09-12 fourth entry). | reports/research/student_spread_2026-09-12.md; reports/student_cheap_pick_design_2026-09-12.md; MOT 6.17; drill scenario 7 |
| 37 | Strategy | 2026-09-12: STUDENT_FAMILY is judged in the Friday court on trading DAYS - 8 shared days vs the control, the same bar as the daily probes (weeks had been a cadence call, not a ruling). Nothing is on the clock until a picker is live under the $1,000 cap. | scripts/sunday_boundary.py + MOT 6.11 |
| 10 | Money | 3-month best-case calendar; gates decide the real dates | item 14 |
| 11 | Owner | Judge the four numbers against expected bands, never feel | NORTH_STAR owner's part + item 6 |
| 12 | Brain | Deep teaching - one concept per weekly report | item 16 |
| 13 | Risk | Unbounded positions for now (revisit at the live gate) | scheduled decisions |
| 14 | Engine | Volume push: cool-off 24h->4h + scanner_min_premium 50k->25k | v10_tunable_parameters.json (Tier A, SHIPPED) |
| 15 | Entry | Earnings blackout: no new entry within 3 days of earnings | item 12 (Tier B) |
| 16 | Exits | Keep the current exit design (state machine) | Phase C exits |
| 16b | Exits | WHY the 24h take-profit hold: deliberate PDT avoidance for the sub-$25k live future, NOT a quirk - changing it requires a NORTH_STAR amendment; backstop same-day stop fills are the accepted, logged exception; margin-vs-CASH decided at item 14 | v10_params min_hold_hours comment + item 14 |
| 17 | Exits | Theta-cliff study decides time exits | scheduled studies |
| 18 | Exits | Hold over weekends | scheduled studies (weekend cost) |
| 19 | Risk | Daily brake (3 stop-outs / loss >= 2x alloc): SHADOW during paper accumulation (evaluates + logs, does NOT suppress entries; would-have-blocked trades tagged `brake_shadow` and measured), ACTIVE only at the live-capital gate proven by that shadow data; eventual form may be a learned Governor rule | `brake_mode` param (shadow now) + item 14 (active) + NORTH_STAR risk |
| 20 | Exits | Ratchet backstop: always a stop, dynamic level | item 2 (Tier B) |
| 21 | Engine | One position per underlying (hard block) | Tier B |
| 22 | Data | Adaptive harvest cap with poller reservation | Tier B |
| 23 | Data | Random blind-spot sample to 10/day | Tier B |
| 24 | Data | Sensor order: earnings -> regime -> EDGAR dilution -> FINRA | item 12 |
| 25 | Brain | Gating temperament decided at the first calibration curve | scheduled decisions |
| 26 | Brain | Eager-within-gates promotion | item 10 |
| 27 | Ops | The freeze: Tier A tonight, Tier B one drop after Monday, 6 weeks solid | items 7 + 27 scope |
| 28 | Ops | 30-minute watchdog, cross-watching (VPS + healthchecks.io) | Tier B |
| 29 | Spend | Spend case-by-case; the math comes to the owner every time | NORTH_STAR principle 7 |
| 30 | Money | Paper-vs-live decided at the live gate (rec: parallel, paper as slippage control) | scheduled decisions |
| 31 | Money | Reinvest everything until further notice | NORTH_STAR + item 14 |
| 32 | Money | Alpaca into live; evidence is final | item 14 |
| 33 | Engine | Dead knobs `min_rvol` + `min_flow_dominance_pct` REMOVED 2026-07-08 (read by nothing; never gated anything). Do NOT restore. `max_bid_ask_spread_pct` kept but is advisory-only, not a gate. `should_enter_proactive()` (a no-op that always returned True) deleted the same day. | v10_params / v10_tunable_parameters (hygiene, behavior-identical) |
| 48 | Mission | 2026-11-26: a fully automated system for forex, index CFDs and gold, built to a funded-account rulebook; funded first, own money later; the options program is closed (credit spread wound down 2026-10-25, engine archived by tag, nothing deleted) | NORTH_STAR v1.10 Mission + vision |
| 49 | Risk | 2026-11-26: THE FUNDED STANDARD is the supreme risk constraint - FTMO 2-Step Swing: 5% daily loss on equity from the Prague-midnight balance, 10% static maximum loss, targets 10% then 5%, 4 minimum trading days, consistency rule judged at 30% until the page is confirmed; supersedes decision 5 (the 30% halt) | NORTH_STAR v1.10 risk constraints + research/prop_rules.py |
| 50 | Risk | 2026-11-26: the rulebook is the firm's public pages, re-read on the day of any purchase (the tighter of old and new governs until the simulator is re-run); automated orders only where the firm allows them, otherwise Telegram order cards placed by hand; the smallest challenge is bought first | NORTH_STAR v1.10 risk constraints |
| 51 | Money | 2026-11-26: three stages of money - practice, paid challenge, funded; stages 2 and 3 are real money; every fee, reset and stage move needs the owner's yes each time; paid attempts one at a time; supersedes paper-only | NORTH_STAR v1.10 risk constraints |
| 52 | Money | 2026-11-26: the path to a fee - desk pass; beats its random-timing twin and a same-risk benchmark with a pass rate clearly above chance; at least one to two months of practice and a minimum trade count written in the protocol before paper starts; simulator-set size read by the owner; the owner's yes; supersedes the proof stint and item 14 | NORTH_STAR v1.10 risk constraints |
| 53 | Sizing | 2026-11-26: risk per trade is a percentage of equity set by the prop-rule simulator from the strategy's own losing streaks, fixed before any paid challenge; no fractional Kelly; the $1,000 slot, the $5,000 denominator, Governor, Council and Treasurer retired; supersedes decision 6 | NORTH_STAR v1.10 risk constraints + LIVE_GATE.md constants |
| 54 | Money | 2026-11-26: the owner's own-money limit - GBP 2,500 lifetime (fees, resets and own money lost count; simulated losses do not; a refunded fee is credited back when the refund arrives), then 25% from peak above GBP 10,000, own money only; supersedes decision 4 | NORTH_STAR v1.10 risk constraints |
| 55 | Money | 2026-11-26: the GBP 100k ladder becomes a payout goal set once a strategy passes paper; first paid challenge targeted about May 2027; no rule passed by then means no fee and a written review; supersedes decisions 10 and 35 | NORTH_STAR v1.10 risk constraints |
| 56 | Exits | 2026-11-26: the no-same-day-exit rule holds for US options and stocks only; forex, index CFDs and gold may exit the same day; the forex system lives in a new folder of this repository, on main | NORTH_STAR v1.10 risk constraints |
| 57 | Ops | 2026-11-26: a trade-capable key is held by the server or GitHub for the practice account only; monitoring uses a read-only key where the broker offers one; revisited by the owner before any paid account | NORTH_STAR v1.10 risk constraints |
| 58 | Strategy | 2026-11-26: no martingale or grid averaging-down, cross-account or cross-firm hedging, copy trading, latency tricks or third-party expert advisors; no new trade from 15 minutes before to 15 minutes after a major scheduled release | NORTH_STAR v1.10 non-goals |
| 59 | Scope | 2026-11-26: the nine major USD forex pairs (EUR/USD and USD/JPY first) plus a parallel index-CFD and gold track judged by the same standard; single stocks and options out; a book trades only what the firm lists with published costs | NORTH_STAR v1.10 Mission (scope) |
| 60 | Brain | 2026-11-26: no language model in the trade path except the paper veto; a model is never the source of a number; the student may only skip or shrink a trade | NORTH_STAR v1.10 operating principles |
| 61 | Brain | 2026-11-26: THE PAPER VETO - an AI may only APPROVE or VETO a validated rule's signal on the practice account, read-only, on the owner's Claude subscription token with no API key, model and prompt frozen while scored; in shadow on the S26 book until a rule passes, not counted; approved signals only while scored; a failed veto fails open as "no verdict"; never on real money | NORTH_STAR v1.10 operating principles |
| 62 | Brain | 2026-11-26: the veto's scoreboard - raw and vetoed ledgers per mechanical signal at executable prices with all costs; verdict after at least 60 live signals of a validated rule; kept only if the vetoed signals lost money in total and the vetoes beat random vetoes of the same number at 95% | NORTH_STAR v1.10 operating principles |
| 63 | Risk | 2026-11-26: the fixed safety rules on every account - broker stop on every trade, 2.5% day stop from Prague midnight, 6% close-and-pause, 2.5% open-risk cap, one-bet clusters (same-direction USD, equity-index longs); a new trade only if today's loss plus all open risk stays within 4%; gold in no cluster until the idx_gold study measures it and the owner decides | NORTH_STAR v1.10 risk constraints + scripts/fx_risk_engine.py |
| 64 | Risk | 2026-11-26: the brake is live from the first practice day; risk fails closed (if the account, the Prague boundary or the broker cannot be read, nothing new opens and the owner is alerted); supersedes decision 19 | NORTH_STAR v1.10 risk constraints + operating principles |
| 65 | Ops | 2026-11-26: the multi-asset test gate - no change reaches main unless the gate of the code that trades now is green; each asset class gets its cost and rule checks before its first practice order; the options-era suites leave the gate and stay runnable | NORTH_STAR v1.10 operating principles + scripts/verify_engine.sh |
| 66 | Data | 2026-11-26: executable prices both ways - a buy pays the ask and a sell receives the bid, shorts included; a gap-through books at the first price after the gap; every commission and swap is charged at the dearer reading | NORTH_STAR v1.10 operating principles |
| 67 | Ops | 2026-11-26: Claude drafts the exact amendment text and commits it alone after the owner approves that text in chat; the amendment log is kept in date order from v1.10 | NORTH_STAR v1.10 amendment rule |
| 68 | Risk | 2026-12-05: index CFDs are exempt from the no-same-day-sells rule, like forex: a US100/US500 position may open and close the same day (the rule still binds US options and stocks) | owner choice 2026-12-05 ("Exempt, like forex"), for the Nasdaq opening-breakout study |
| 69 | Ops | 2026-12-05: the options era is archived, not deleted - its code, data and reports leave `main` behind a recovery tag, Claude's memory index and the Trading Brain show the current program first, and the lessons are kept | owner choice 2026-12-05 ("Yes, archive it all") |
| 70 | Research | 2026-12-07: the research ledger is not reset and nothing in it is quarantined; every result is still judged against the all-time count of tries, and is reported with the count of tries on its own data source beside it | owner choice 2026-12-07 ("Keep it, add per-track count"), declining a chatbot's proposal to open a second ledger with the count reset |
| 71 | Research | 2026-12-08: gold rules locked by hash before their 2019-2026 outcomes are read get two verdicts, both printed with the raw numbers (net R, win rate, profitable years, net Sharpe, t). Global: t against the all-time luck bar, as decision 70. Practical: t at least max(2.5, sqrt(2 ln H)) after costs and financing, above the same-side random-entry null, and profitable in at least 5 of the 8 years, where H is the gold-holdout counter (swing_research/GOLD_HOLDOUT_2019_2026.md). A rule that clears the practical bar is proposed for a forward paper record on the practice account; it is never evidence of an edge and opens no step of the path to a fee | owner 2026-12-08 20:58 UK ("Separate the pass gate for untouched 2019-2026 Gold exams ... Anything that clears the practical promotion bar graduates to live forward paper-trading rather than being killed outright by the global count"); his range "2.5 to 3.0" fixed at 2.5, rising with H |
| 72 | Research | 2026-12-08: gold research is paused. No new gold hypothesis, scan, pitch or exam is opened until Savvas restarts it; the 2019-2026 gold holdout stays at H = 8 with 0 promoted, and decision 71 stays in force for any restart | owner choice 2026-12-08 ("Pause gold research") after the clock, dollar-adjusted and US-data exams were all NOT PROMOTED |
| 73 | Research | 2026-12-09: US equity and ETF rules locked by hash before their outcomes are read are judged on the years 2010-2026 under decision 71's two verdicts, with a separate equity counter H_E that starts fresh (the 152 earlier ETF tries on those years are not carried) and a years test of profitable in at least 60% of years (11 of 17). A practical pass proposes a forward paper record only; trading it needs a NORTH_STAR scope amendment and a venue | owner choices 2026-12-09 ("2010-2026", "Start fresh", lock A and C, drop B) |
| 74 | Research | 2026-12-09: the research program is parked. No new hypothesis, scan, pitch, screen or exam is opened in any market until Savvas restarts it; the S26 paper book and the paper lab keep running on the practice account as they are. The ledger stands at 70,141 configurations with nothing promoted | owner choice 2026-12-09 ("Park the program") after the US ETF exams, over spec-ing or building a self-learning research machine |

## Scheduled studies (week 6, from stored bid paths + counterfactual labels)

| Study | Question | Data source | Decision it settles |
|---|---|---|---|
| Theta-cliff | Do the final ~2 days of hold add or destroy value? | stored bid_path of held positions | whether to add a time-based exit (dec 17) |
| Weekend cost | Friday-hold -> Monday-gap return distribution? | labels of positions held over a weekend | whether to keep holding weekends (dec 18) |
| Brake cost | What would the brake-blocked trades have returned vs the allowed ones? | the `brake_shadow`-tagged executed trades (shadow mode logs them live) vs the rest, in the weekly report | whether/how to arm the brake ACTIVE at the live gate (dec 19) |
| Pyramiding value | Do same-ticker re-fires carry edge worth a 2nd position? | counterfactual labels of one-per-underlying skips | whether to relax one-per-underlying (dec 21) |

## Strategy question list (measure-first; no gate on suspicion)

- **Q: Do trades on over-priced options (high IV rank at entry) lose more?**
  Method: compare piles + the weekly report's IV-rank split (cheap<33 / normal 33-67 / expensive>=67).
  Gate: preliminary weekly now; decision-grade at ~150 completed executed / ~5k graded.
  Tripwire: only a severe, well-sampled band underperformance is harness evidence for ONE entry-gate
  change, done once, with the SPRT/params clock noted. Preliminary (2026-07-07, UNDERPOWERED): NOT
  supported - expensive-IV candidates hit the up-barrier slightly *more* often; returns don't worsen with IV.
- **Q: Do wide-spread contracts underperform after real costs?**
  Method: same, plus the fill-vs-intention (slippage) ledger, item 3.
  Gate + tripwire: same as above. Preliminary (2026-07-07, UNDERPOWERED): supported in the counterfactual
  (wide-spread candidates win 21% vs 34% tight, non-overlapping CIs, worse mean return) - BUT every executed
  trade so far is tight-spread (<2%), so the engine may already dodge the bleed via fill mechanics; the
  executed bleed is unconfirmed until the slippage ledger and more executed rows exist.

- **Q: Would a FIXED-HOLD option horizon (3 and 5 trading days, no barriers) label the same candidates
  differently — and does any measured feature separate winners from losers better under that label?**
  Method: PROSPECTIVE ONLY — feasibility (2026-07-25) showed stored paths cover just 1.6% at 3td / 0%
  at 5td because polling stops at label resolution (median ~1 day). Requires the poller to keep polling
  past resolution to signal+5td: a governed change (API budget from the existing adaptive cap; queued
  for a Sunday boundary, owner go). Columns land as additive nullable measurement fields
  (fixed_hold_3d_ret, fixed_hold_5d_ret), never decision inputs.
  Evidence gate: >= 10k rows carrying prospective fixed-hold values.
  Pre-registered tripwire (written 2026-07-25, before any value exists): a feature separation under
  this label counts as evidence ONLY at OOS lift >= 1.5 with n_eff >= 15, campaign PBO <= 0.20, and
  survival >= 8/10 convergence angles in 2 consecutive weekly rig runs — and may then propose at most
  ONE governed label-definition trial for the Student. Never a live-path change from this question.
- **Q: Does the flow predict the UNDERLYING STOCK 1/3/5 trading days out, even where the option loses
  to costs?** (The pivot rule's designated escape route, measured early.)
  Method: free daily closes (yfinance locally; Alpaca on the VPS as fallback), return signed by flow
  direction (call = long, put = short), computed on the snapshot as additive nullable measurement
  columns (stock_1d/3d/5d_signed_ret); analyzed ONLY through the rig - uniqueness weights mandatory,
  purged evaluation, every configuration counted, PBO reported with every number.
  Evidence gate: >= 80% coverage of graded candidates; >= 5k weighted rows per horizon.
  Pre-registered tripwire (written 2026-07-25, before any value is computed): stock-horizon
  predictability counts ONLY if, in 2 consecutive weekly rig runs, the uniqueness-weighted mean signed
  return's 95% lower bound is > 0 AND the direction hit rate's lower bound is > 52% on the evidence
  gate's sample, with campaign PBO <= 0.20. Meeting it unlocks the PIVOT-RULE measurement discussion
  (owner decision); it never changes the engine, the Student's labels, or any decision path.

- **Q: Does FLOW PERSISTENCE — repeat flow on the same name, which the engine's current read ignores
  entirely — add tradeable value over the existing 82 features?**
  Method: nine CAUSAL persistence features (prior-signal counts at 1d/3d, hours since the last signal
  on that ticker, same-direction repeat count, direction agreement, and expanding-window within-day
  rank/share — all computed from prior rows only). Tested head-to-head THROUGH THE HARNESS: the same
  Student, same seed, same PurgedKFold splits, trained with and without them; compared on out-of-fold
  selection hit rate, net return after executable costs, and the Wilson lower bound against the
  empirical hurdle; PBO and deflated Sharpe on the variant; every configuration counted as a trial.
  Provenance note: an earlier non-causal version of these features (whole-day aggregates that counted
  signals arriving after the decision point) produced a 0.465 separation on 2026-07-25 — that figure
  is void and is not evidence for anything.
  Evidence gate: the existing 8,000 feature-bearing row gate; no separate minimum.
  Pre-registered tripwire (written 2026-07-26, before the head-to-head was computed): persistence
  counts as a real improvement ONLY if, on identical purged splits, adding it (a) raises the OOF
  selection's uniqueness-weighted net return, AND (b) raises the selection hit rate's 95% Wilson lower
  bound, AND (c) does not worsen PBO beyond 0.20 — and (d) the same three hold on a second consecutive
  weekly run. Meeting all four promotes it to a Student feature-set change, which is itself a governed
  change at a Sunday boundary. Anything less is logged as measured-and-rejected; a higher raw
  separation on its own is explicitly NOT sufficient.
  **ANSWERED 2026-07-26: REJECTED.** Run 1 passed (a)-(c) on the 07-24 snapshot (net −0.079 → +0.193,
  Wilson lo 0.323 → 0.436, PBO 0.232 → 0.130). A vintage sweep over five nested snapshots then found
  the advantage present in ONE of five — the newest — absent or reversed in the rest, with the
  selection count running 0/4/1/3/54 across the sequence: one extra trading day multiplied the trade
  count eighteen-fold. Fragility of that kind is a threshold on the edge of a noisy distribution, not
  an effect. The result also never cleared the acceptance gates it would ultimately face (Wilson lo
  0.436 vs the 0.594 hurdle). Closed as measured-and-rejected; persistence does not enter the
  Student's feature set. Full record: reports/research/persistence_harness_2026-07-26.md.

- **Q: Does the CONSENSUS-FADE entry (the winners'-autopsy inversion) carry tradeable value —
  buying the flow-alert side precisely when trend and market DISAGREE with it (the 0/3–1/3
  alignment states), i.e. the dip-bounce shape?**
  Registered 2026-08-01 from the winners' autopsy (winners_autopsy_2026-08-01.md), which found
  the conviction stack monotonically inverted on 379 joined executed legs (3/3 aligned 7.0%
  wins; 0/3 aligned 25.6%; base 15.3%). That table was seen BEFORE this registration, so the
  in-sample pile is spent as evidence — this question is answerable ONLY on data accumulated
  after 2026-08-01, or via the discovery rig's convergence angles on strictly later slices.
  Method: alignment computed exactly as the autopsy did (alert side vs flow_persistence
  direction, SMA20 trend, SPY day) as a measurement column; evaluated through the rig with
  uniqueness weights, day-clustered n_eff, every configuration counted.
  Evidence gate: >= 40 executed or top-tier fills in the 0/3–1/3 states on post-registration
  data, spanning >= 15 distinct days.
  Pre-registered tripwire (written 2026-08-01, before any post-registration value exists):
  consensus-fade counts as real ONLY if, in 2 consecutive weekly rig runs on post-registration
  data, the 0/3–1/3 cohort's uniqueness-weighted net return 95% lower bound is > 0 AND its hit
  rate's lower bound clears the empirical cost-inclusive hurdle, with campaign PBO <= 0.20.
  Meeting it proposes at most ONE governed entry-logic trial at a Sunday boundary. Anything
  less closes it as measured-and-rejected. A higher win rate that still loses money after
  costs explicitly does NOT count.

## The pivot rule (pre-registered 2026-07-25; draft pending owner ratification)

The machinery outlives any single signal (NORTH_STAR). The current flow signal is declared MINED OUT
— and the owner pivot conversation opens — only when ALL three hold together, on matured data
(>= 8,000 feature-bearing rows):
  1. the Student is REJECTED for 6 consecutive weekly runs;
  2. no discovery survivor has reached the Governor's SHADOW_PROVEN rung; and
  3. the stock-horizon escape route has failed its tripwire for 2 consecutive runs.
Meeting all three does not pivot anything automatically — it opens a decision (different structures,
or a different signal source) made calmly on evidence, with the harness kept intact. Falling short on
any one keeps the current course. Written before the outcome so a run of bad weeks cannot rush it and
a lucky week cannot mask it. Ratification is the owner's; until then this is the standing draft the
weekly reports measure against. Canonical constants live in LIVE_GATE.md.

## Anti-overengineering (spec freeze, addendum Section 4)

The school blueprint is CLOSED as of 2026-07-23. No new decision organ is built without a MEASURED
failure or gap as its birth certificate (a dated line in an audit or report). Parameters are born
wide and tightened only by the harness at Sunday boundaries — hand-tuning is prohibited. Every future
proposal passes a simplicity test: does a number already in the reports justify it? If not, it waits.

## Scheduled decisions

- **REJECTED 2026-10-17 - XSP quote-width verdict (void: the log cannot see XSP's real width).** The fixed rule (median
  entry-window excess friction per spread, weeks as the unit) read under $5 on the 35 usable snapshots, but every quote in the log
  is Alpaca's free indicative feed, which Alpaca describes as derived from OPRA and randomized a little: the 765 put of 2026-10-12
  logged one cent wide where real XSP closing quotes at that price have a median width of $0.08 (data/cs_legs.db, BREAKDOWNS
  2026-10-17). No transfer and no haircut is claimed; XSP's true excess cost stays unknown, between the log's ~$1 and the closing
  archive's ~$12 a week. By the owner's word (2026-10-17) the logger and its two cron lines stay, and nothing is concluded from
  them. Measuring the real width needs exchange quotes (Alpaca's OPRA feed), a spend decision that is not proposed.
- **Pooled weekend-effect test - owner's word, and only after the archive re-pull completes (about 2026-09-28).** The one mechanism
  the 2026-09-18 search found: index put spreads held Friday close to Monday close are breached one half to one sixth as often as
  Thursday to Friday at the same credit (18 of 18 cells, 2024-26). It will be pre-registered as six pooled cells with a ~2.5 bar and
  run ONCE on the untouched holdout (2026-03-16 .. 2026-09-15), on the complete chain, at XSP economics. Accept: clears the bar on
  the holdout AND a full-loss weekend at five slots stays inside the GBP 2,500 lifetime cap; otherwise it closes as REJECTED with the
  search. Re-running the six family scripts on the complete chain waits on the same re-pull (prior ~10% that any candidate passes).

- **REJECTED 2026-09-26 (Unusual Whales ended 2026-09-22; the harvest froze 2026-09-25) - Dark-pool sensor hardening — Sunday 2026-08-02 boundary (governed; birth certificate:
  source_hunt_2026-07-27.md machinery finding #1).** Finding refined 2026-07-28: there is NO
  explicit payload ration — every full payload calls `darkpool_node`, and the 35% coverage is the
  UW darkpool endpoint failing/rate-limiting inside `_safe` (~65% of calls). Spec: add 429-aware
  retry-with-backoff (2 retries) inside `darkpool_node` + lengthen the UW client's darkpool cache
  TTL; expected coverage 35% → ~80%+; cost ≤ 2 extra API calls per failing sensor call, inside
  existing UW limits, £0. Harvest-side change → passivity battery mandatory. NOT deployed until the
  owner's go at the boundary.
- **REJECTED 2026-09-26 (the weekly brain report, the shadow lab and the inbox are all frozen) - Weekly-report expected-bands view (queued item 6) + shadow feature-attribution + inbox
  retention — staged, need design/decision.** Bands: how NORMAL-VARIANCE vs DEGRADATION bands are
  drawn around the four owner numbers deserves a considered design, not a 1am one — proposal at the
  boundary. Attribution: SHAP-free "extreme-decile" per-TAKE attribution proposed (£0); confirm
  approach. Inbox retention (item 4): pruning committed jsonl >14 days touches the transport — needs
  an explicit owner ok.
- **Premium lane activation — Sunday 2026-08-02 boundary.** The one-line ask: approve the
  MEASUREMENT_PREMIUM lane (defined-risk short put verticals, mleg-atomic, 1/day, 2 concurrent, $800
  total risk cap, firewalled from all gate evidence) to start Monday 2026-08-03 — yes or no. Spec:
  reports/strategy/PREMIUM_LANE_SPEC_2026-07-28.md (pressure-tested draft; kill conditions
  pre-registered; a low-VIX pass stays provisional until the lane has held through VIX > 25). If
  approved: activation is a counted trial and the flag flips in one commit. Nothing activates
  without the owner's explicit yes.
- **Multi-account strategy tournament — Sunday 2026-08-02 boundary (owner directive 2026-08-01:
  "all of them").** Six methods — V10 control (frozen), premium lane, pure XSP put-write,
  school-gated V10, Lessons Engine, momentum shares — each with pre-registered success/kill bars,
  all six logged as lifetime trials at activation, winner-by-leaderboard explicitly banned (each
  method passes or fails its OWN bar at its OWN sample floor). Alpaca's per-login paper-account
  cap CONFIRMED at 3 (2026-08-01; the two new accounts exist), so the books consolidate by risk
  type: control alone / short-premium account (lane + put-write) / flow-lab account (school-gate
  + lessons-engine + momentum), with pre-registered same-OCC collision rules and
  namespace-scoped quarantine-not-adopt reconcile. Spec:
  reports/strategy/ACCOUNT_TOURNAMENT_SPEC_2026-08-01.md. Remaining owner step: two key pairs
  via the hidden-input pattern. Accept: routing layer ships
  config-OFF per account with MOT off-state proof; activations one per day, each a counted trial.
  The premium-lane decision above folds into this as account 2 if the tournament is approved.

- **Gating temperament** - decided at the first real calibration reliability curve (how aggressively the
  brain gates). Owner call.
- **Position cap + paper-parallel** - decided at the live-capital gate (item 14): the per-underlying and
  portfolio caps, and whether live runs in parallel with paper as a slippage control group (recommendation
  on record: yes, parallel).
- **Ceiling review** - per item 10's Ceiling Review gate; only the owner raises the brain's authority.

- **SHIPPED 2026-09-22 - forward data capture (daily bars).** `scripts/daily_bars_archive.py` + a 22:15 UTC weekday
  cron store split-adjusted daily bars for 30 ETFs into `data/daily_bars.db`. Accept: the store grows every weekday
  and the sentinel's "daily bars archive" row stays fresh. Owner reason (2026-09-22): after the Unusual Whales exit
  the estate archived nothing at all, and the two strategies the research has cleared - the RSI(2) ETF dip-buy and
  the 200-day switch - both run on daily bars.
- **SHIPPED 2026-09-24 - tidy-up after the vendor exit (six fixes, one batch).** The evening digest reads the keys
  the records carry (`closed_at`, `at`) and covers both books; the VPS watchdog reads the engine's completion stamp
  instead of the harvest inbox; the proof equity sample is the session's last mark and its sentinel row expects
  19:30; a session Yahoo skips in ^XSP is filled from ^GSPC/10 and an expiry with no close is deferred, never
  mis-priced; the daily bar archive stores the ^XSP and ^GSPC closes; the engine and health-check workflows inject
  no Unusual Whales token. Accept: MOT 6.38-6.43 green; the 2026-09-25 digest names the day's exits; no watchdog
  page on a completed session; the equity row's `ts_utc` is after 19:30. Deferred with reasons: the cs_legs off-box
  refresh is a VPS-side edit to `~/backup_snapshot.sh` (block proposed in the batch notes); the court docket (row
  below) and the harvest poller's idle cohort are separate decisions.
- **SHIPPED 2026-09-26 - the court stood down (its docket was empty of living challengers).** The three
  `scripts/sunday_boundary.py` crons (Fri 22:35, Wed 10:00, nightly 22:00) are removed with their sentinel rows
  (nightly boundary, friday court, challengers parses); the file stays in the tree and runs from nothing; the
  morning analyst and the evening digest no longer narrate it; the dated note is in SYSTEM_ARCHITECTURE.md. As
  queued: all eleven challengers it judged are directional and can never receive another day of evidence; the
  credit spread is judged by the proof stint, not the court.
- **SHIPPED 2026-09-26 - the proof stint judge.** `scripts/proof_stint.py` derives the 8-rising-week state from the
  proof book's own files (Monday hourly 14-21 UTC and daily 22:18) and repoints the scoreboard, digest and analyst
  to it; the charter's eleven ambiguities are read one way each in the design
  (~/research_data/learning_2026-09-24/proof_stint_design.md) and stand until the owner amends any (A11 ruled
  2026-09-25: the -30% bound and the 2%/4% width both stay); the contract's item 6 location (week_history in the
  spec) is superseded with the reason recorded in the BREAKDOWNS entry. Accept: the Monday 2026-09-28 settle
  produces a PROOF WEEK 1 CLOSED telegram with the survival sentence and the tail bound on it, the Friday 2026-10-02
  scoreboard prints the streak from the judge and no longer from the spec, MOT 6.44 green, the sentinel row fresh,
  and `proof_account.rising_weeks` gone from the spec.
- **SHIPPED 2026-09-26 - the dead learning jobs retired in one batch.** The harvest poller, the nightly snapshot
  (after its final push of 2026-09-25), the integrity gate and the archiver watch come off the crontab with their
  sentinel rows and the landing watch's greps (the poller's quarter-hour mirror of origin/main survives as
  `scripts/mirror_sync_vps.sh` in the same slot); the persist step no longer carries the harvest inbox; the kill
  switch's pull carries --autostash and its channel has two sentinel rows (push-sync and a daily exercised pull);
  the poller's healthchecks.io ping rides the mirror on the same cadence, so the external dead-man keeps its check;
  the VPS watchdog stays (reason in SYSTEM_ARCHITECTURE.md). Accept: no sentinel page on Monday 2026-09-28 morning
  for a retired job, a /status or /halt round-trip publishes on the first try, MOT 6.28/6.45/6.46 green. Still
  owed, separately: `data/harvest_backups/` (866 MB) and the stale `~/harvest-snapshots/cs_legs.db.gz` can go, and
  `scripts/engine_watch.sh`'s session window is a summer clock that needs the calendar before the watchdog can
  follow the poller out.
- **SHIPPED 2026-09-28 - the short leg waits for the long's fill (the proof book's week-2 refusal).** On 2026-09-28
  the proof book's short leg was refused 403 in the same second as its long wing filled, leaving a $25 wings-only
  week (BREAKDOWNS 2026-09-28). `fivek_probes.py` places the short only on a confirmed long fill, cancels an
  unfilled long, prints a rejection's body and the account's options buying power on a 403, retries the short
  once, and names the book on the wings-only record and its lines; `scripts/proof_stint.py` flags a wings-only
  record the moment it is OPEN and scores the settled week as traded NON_RISING (owner ruling A12, 2026-09-28).
  Accept: MOT 6.47 and drill scenario 5 green; the next PROOF Monday's log shows the sell after the long's fill
  poll, or names the refusal's body and the account line.
- **SHIPPED 2026-10-05 - the New York clock, the holiday-Friday expiry and three sentinel rows (owner: "fix the three
  queued items now").** (1) `scripts/engine_watch.sh` reads the XNYS session on the New York clock through
  `scripts/session_window.py`, closing the summer-clock window owed in the 2026-09-26 entry above; the sweep of every
  hard-coded UTC time fixed the failover's gate, the engine's EOD digest hour, the proof judge's Monday cut and the
  sentinel's half days with it (BREAKDOWNS 2026-10-05, second entry). (2) The credit spread's expiry is the week's last
  XNYS session, so the weeks of Fri 2026-12-25 and Fri 2027-01-01 trade their Thursday contracts instead of recording
  nothing (BREAKDOWNS 2026-10-05, first entry). (3) The freshness sentinel carries rows for returns_alarms,
  returns_ledger and cs_live_fills, each on the log its every run appends. Accept: MOT 6.48 green; on Mon 2026-11-02
  engine_watch.log's first `ok` line is at 14:45 UTC and its last at 21:00 UTC, with no page before the open; the
  2026-12-21 entry line names exp 2026-12-24 in both books and its settle lands Mon 2026-12-28; each new sentinel row
  reads fresh on the morning after its job's next run.
- **SHIPPED 2026-10-27 - the research desk (owner: "set the system up for success").** Nine Claude agent roles
  (.claude/agents/desk-*.md), two team scripts (.claude/workflows/research-desk-design.js and
  research-desk-measure.js) and .claude/desk/ (house rules, the protocol template, desk_tools.py, whose provenance
  check fails any number in a verdict that no code-written file holds). An idea goes clerk, four blind reviewers,
  locked protocol, ledger row, builder, blind replicator and auditor, judge, owner. The desk never trades. Accept:
  before its first real job it passed two known-answer cases scored on a sheet locked before any agent ran: a GLD
  study with two planted defects (verdict REFUSED, both defects located to the line, the blind rebuild matched the
  true answer) and a breadth idea with four planted design flaws (each caught by its own reviewer).
- **QUEUED - the ship review board.** Four reviewer agents and a confirmer check every engine change against the
  feature map and the six adversarial checks, on top of the gate, never instead of it. Accept: given the pre-fix
  change behind a BREAKDOWNS.md incident whose lesson is not in the memory index, it names the fault to the line.
- **QUEUED - the operations crew.** Three reader agents and a writer replace scripts/morning_analyst.py's single
  Gemini call; they read committed outputs only, the brief is written to a file and the VPS sends it, so no key
  leaves the server. Accept: on a staged stale-data morning the brief names the stale source; the analyst's block
  that still reads the retired proof stint is deleted in the same commit.
- **QUEUED - the scout.** Weekly; reads the owner's links and a fixed source list for evidence against the ledger
  and memory; everything it reads is data; it has no tools that act and nothing reaches the desk without the
  owner's tick. Accept: on ten already-graded archive posts its grades match on at least eight.
- **SHIPPED 2026-12-05 - the options era is out of `main` (owner: "isnt this unneccasary junk and clouds your perspective" -> "Yes, archive it all").** Acceptance met: only the forex/index paper system, the ship gate, the research desk and the ledger remain tracked (69 files, down from 808); SYSTEM_ARCHITECTURE.md describes only what runs; the two CLAUDE.md rules that named removed machinery (harvest passivity, the options-legacy gate) are retired; everything removed is recoverable from the tag `archive/options-era-final-2026-12-05`; `scripts/verify_engine.sh` is ALL GREEN.
- **SHIPPED 2026-12-08 - the arithmetic check of a volatility-sized index dip-buy (idx_volsize_check_2026-12; owner: "Arithmetic check first", then "Finish it in the background"), result CLOSED.** Acceptance met: the check was locked with its own ledger row, run once and audited. The RSI(2) dip-buy on US500 and US100 sized at 1.5% of the balance per 20-day ATR made about 4.2% a year; its worst Prague day lost 17.35% (2020-02-28) and 60 days lost 5% or more; 81 of 200 start dates reached +10% within 24 months (79 with the VIX filter, which skipped 17 of 659 signals). Both gates fail, so the 27 Nov closure stands. Audit STANDS.
- **SHIPPED 2026-12-08 - the gold London-session day-trading screen (xau_ldn_bos_screen_2026-12; owner pasted a chatbot's day-trading plan and chose gold, London 07:00-10:00 UK, and "Both"), result SCREEN FAIL.** Acceptance met: locked with its own ledger row, run once on 2010-2018 and audited. A sweep of the previous-day or Asian high or low followed by a 5-minute break of structure made +0.005 R per trade before costs with a fixed 2R target and +0.043 R with half off at 1R and a breakeven stop; after costs of 0.12 R a trade both lost (-0.116 R and -0.075 R on 479 and 480 trades). Audit STANDS. The owner's 30 livestream trades are checked when he sends them.
- **SHIPPED 2026-12-08 - the gold New York-session screen from the livestream batch (xau_ny_bos_screen_v2_2026-12; owner: "do pat as we;;", "NY screen, Pat's rules as own arms", then "Drop it, run seven"), result SCREEN FAIL.** Acceptance met: locked with its own ledger row, run once on 2010-2018 and audited. Row 55's sweep and 5-minute break in 08:00-11:00 New York, the same with four streamer filters (Keegan's 50% side, Claudia's open side, Callisto's fair value gap, the dollar index's direction) and Pat's two setups all lost after costs and none beat random entries: the base made +0.027 R before costs and -0.057 R after on 814 trades, the best filter -0.040 R after, and Pat's retest -0.173 R before costs. The first eight-arm version stopped at the count guard before any outcome (Pat's 83% of the day's range had no trades). Audit STANDS. The 25 livestreams (swing_research/stream_blueprints_2026-12) gave 8 gold trades with an entry price, side and time, so a 30-trade replay cannot be met from them.
- **SHIPPED 2026-12-09 - two US ETF exams on 2010-2026 under the two-verdict gate with a fresh equity counter (eq_exams_2026-12, rules A and C; owner: "Lock and run A and C right away"; pitch B, earnings drift, dropped before lock), result NOT PROMOTED for both.** Acceptance met: locked by hash with a ledger row each and H_E = 2 before any outcome, run once with measured spreads, fees and borrow, and audited by an independent rebuild. Sector momentum (long the 3 strongest, short the 3 weakest of the 9 sector SPDRs) lost 1.24% a year, t -0.62. The six-ETF trend made 3.62% a year with t 3.03 and 13 of 17 profitable years, but random hold months in the same ETFs at the same sizing did as well, so its gain is the volatility-weighted mix, not the trend timing. Audit STANDS. Nothing goes to paper. Report: swing_research/eq_exams_2026-12/report/report.html.
- **SHIPPED 2026-12-08 - three gold exams on the untouched 2019-2026 years under the two-verdict gate (xau_clock_exam_2026-12, xau_dxres_exam_2026-12, xau_usdata_exam_2026-12; owner: "Make these adjustments to the three pitches and the evaluation gate first, then lock and run all three on 2019-2026"), result NOT PROMOTED for all five judged rules.** Acceptance met: each locked with its own ledger row and its configurations added to the gold-holdout counter (H = 8) before any outcome, run once with real costs and financing, and audited. The clock rule lost after costs on both legs together (-0.014 R) and on each leg (long -0.002 R, below random long entries; short -0.025 R); the dollar-adjusted move at an extreme lost -0.149 R; following gold's first 15 minutes after US CPI, payrolls and Fed decisions lost -0.303 R in all 8 years. All three audits STAND. Nothing goes to paper.
- **SHIPPED 2026-12-08 - the inverse of Pat's retest on gold, tested once on 2019-2026 (xau_p2inv_exam_2026-12; owner: "Test the inverse of Pat Setup 2 first", then "2019-2026, one try"), result FAIL.** Acceptance met: locked with its own ledger row, run once on years no intraday gold rule had opened, and audited. Selling where Pat's buy-the-retest order would fill made -0.002 R before costs and -0.100 R after on 267 trades, below random entries (-0.035 R); the 2010-2018 loss was not a pattern that could be flipped. Audit STANDS.
- **SHIPPED 2026-12-08 - a look-only scan of where gold's 1-hour, 4-hour and daily returns lean away from random timing (xau_edge_scan_2026-12; owner: "Find the edge before writing a rule", then "Count it, look 2010-14, check 2015-18"), result NO LEADS.** Acceptance met: 100 cells fixed and booked before any return was read, the look half hashed before the check half, audited. No cell held in both halves after costs (about 0.24 expected by chance). Audit STANDS. The owner is shown three gold hypotheses next; none is tested without his approval.
- **REJECTED 2026-12-08 - the livestream channels' remaining 5-minute rule specs (stream_blueprints_2026-12: Callisto's fair value gap and order block entries, Claudia's S1 and S2, Egor's E1, Keegan's R1 on gold, and Chris's R2 London initial-balance fade on US30 and NAS100; owner: "Close the remaining streamer 5-minute rules").** Reason: closed without a run, no ledger row - they share the entry family that rows 55, 57 and 58 tested on gold in both the London and New York windows, where every version lost after costs of about 0.08-0.12 R a trade and none beat random entries even at zero cost; the owner also moved research off the 5-minute chart (swing_research/stream_blueprints_2026-12/SYNTHESIS.md).
- **REJECTED 2026-12-07 - a 1-minute forex study (fx_m1_2026-12; owner: "cant we do 1 minute charts?" -> "Yes, design it next").** Reason: closed on arithmetic before any design, nothing run, no ledger row - the cost check, fixed before the 1-minute data was opened, found no workable cell (break-even hit rate at most 52%) on EUR_USD, GBP_USD or USD_JPY at FTMO costs: the lowest break-even hit rate is 68.2% for a 5-minute hold and 52.7% for a 4-hour hold, and with slippage set to zero it is still 58.4% at 5 minutes (swing_research/fx_m1_2026-12/CLOSED.md).
- **SHIPPED 2026-12-07 - the wider learning-filter study (learn_wf2_2026-12; owner: "Yes, wider re-run"), result NOT POSITIVE.** Acceptance met: the amendment protocol was locked with its own ledger row, run once, audited and judged. Verdict: NOT POSITIVE at step 2, NOT EVIDENCED - the model's 4,704 picks lost 0.0890 R per trade after costs (t -4.550); it beat taking every setup (-0.1673 R) but not the cost-only rule (-0.0514 R); 1 of 12 years positive; the auditor's own-code rebuild matched every trade (swing_research/learn_wf2_2026-12/VERDICT.md). The learning filter over these four rule families is closed; the auditor's 12 extra looks are booked as ledger row learn_wf2_2026_12_audit.
- **REJECTED 2026-12-06 - the first learning-filter study (learn_wf_2026-12), stopped at step 1.** Reason: UNDERPOWERED, not run - 5,831 graded setups give about 1,166 taken trades, enough to detect only 0.1275 R against a bar of 0.12 R; no outcome was computed (swing_research/learn_wf_2026-12/CLOSED.md). Its count also showed about 52 placeable trades a year under the one-dollar-bet cap: not an FTMO route.
- **REJECTED 2026-12-05 - the Nasdaq opening-range breakout as a standalone 16-variant test (nas_orb_2026-12).** Reason: stopped before lock, nothing run - three independent tests of the idea failed after costs, the source's filters have no published support, and OANDA has no real index spread before 2012-03, so the 2005-2009 exam would have graded the assumed spread; its published form is one setup family inside learn_wf_2026-12 (swing_research/nas_orb_2026-12/PAUSED.md).
- **REJECTED 2026-12-05 - a UK (OANDA Europe) demo account so the DIP index book places practice orders (owner, "drop it").** Reason: the existing practice account (division 001, US-registered: currencies only, no hedging, 50:1) cannot hold index CFDs, and the DIP record is an implementation check of a rule already closed as an FTMO route, which its tracked record at live OANDA prices already gives; FTMO trades on its own platforms, not OANDA. DIP stays a model record; the read-only account probe built for this (37149dc6) is removed.
- **SHIPPED 2026-11-27 - the paper lab (owner, 2026-11-27: "just trade ... and log all the details").** Acceptance: `scripts/paper_lab.py` runs S26X (S26 on seven USD pairs, practice orders) and DIP (RSI(2) index dip-buy, model record only) on the VPS tick, journals every setup with a chart, is pre-registered in `reports/paper_lab/PREREGISTRATION.md`, and `tests/fx/test_paper_lab.py` is green inside `scripts/verify_fx.sh`.
- **SHIPPED 2026-11-26 - multi-asset test gate and risk engine (owner approval 2026-11-26).** Acceptance: `scripts/verify_engine.sh` is ALL GREEN only when `scripts/verify_fx.sh` passes (96 checks: S26 paper book, risk engine, OANDA practice order module, prop_rules known-answer cases, FTMO cost model); the options-era checks run as `scripts/verify_options_legacy.sh`; `scripts/fx_risk_engine.py` sizes every paper order (2.5% day stop on the Prague-midnight balance, 6% pause, 2.5% open-risk cap, one-bet clusters for same-direction USD and equity-index longs). CLAUDE.md gate wording applied 2026-11-26 with the owner's approval of NORTH_STAR v1.10.
- **SHIPPED 2026-11-26 - the 4% day cushion in the risk engine (NORTH_STAR v1.10, the fixed safety rules).** Shipped as a refusal: a trade that, at the size it would open, would pass the cushion is refused with the reason "4% cushion", never cut (tests/fx/test_fx_risk_engine.py, six cushion cases; FX gate 126/126). `scripts/fx_risk_engine.py:assess` refuses a new trade when today's loss from the Prague-midnight balance plus the initial risk of all open trades, the new one included, would pass 4% of the start balance. Accept: a known-answer case in tests/fx allows a trade that lands exactly on 4%, refuses one just above it, and `scripts/verify_fx.sh` stays green.
- **QUEUED - the continuous watch and the close at the 6% pause (NORTH_STAR v1.10, the fixed safety rules).** A watch reads the practice account between the book's runs. Accept: once equity is 6% below the start balance it closes every position, latches the pause and pages once, proven by a drill in tests/fx, with nothing reopened until the owner says yes.
- **IN-FLIGHT - the paper veto in shadow on the S26 book (NORTH_STAR v1.10, the paper veto, decision V1).** Built 2026-11-26 (dossier, runner, playbook, `.github/workflows/fx_s26_veto.yml`, tests/fx/test_fx_veto.py); closes when the workflow is pushed from the owner's GitHub account, the CLAUDE_CODE_OAUTH_TOKEN secret is set and the first live S26 signal carries a verdict. Accept: for every S26 signal a GitHub job on the CLAUDE_CODE_OAUTH_TOKEN secret, with no ANTHROPIC_API_KEY in its environment, records one APPROVE or VETO with a one-line reason, a timestamp and the exact model id before the order time; no S26 order changes because of it; a missing or malformed verdict is logged "no verdict" and pages.
- **IN-FLIGHT - the veto's scoreboard (NORTH_STAR v1.10, decisions V2 and V3).** The shadow scoreboard `scripts/fx_veto_scoreboard.py` is built (raw and vetoed ledgers per mechanical signal, random-veto chance, no verdict printed); it scores the model record's R, which leaves out financing, and the 95% keep-or-stop verdict waits for a validated rule. Accept: the raw and vetoed ledgers are built from the same records at executable prices with all costs, net expectancy is per mechanical signal, a random-veto test of the same number of vetoes is run at 95%, and no verdict is printed before 60 live signals of a validated rule.
- **QUEUED - index-CFD and gold checks in the gate (NORTH_STAR v1.10, the multi-asset test gate).** Accept: before the first index-CFD or gold practice order, `scripts/verify_fx.sh` carries that class's cost-model and rule checks, overnight financing included, and is green.
- **QUEUED - gold and the dollar cluster (NORTH_STAR v1.10, decision K1).** Accept: the idx_gold study reports how gold longs move with the short-dollar cluster and the owner rules whether gold joins it; the risk engine keeps gold out of every cluster until that ruling.
- **SHIPPED 2026-10-26 - process fixes from the owner's Instagram review.** `docs/HYPOTHESIS_LEDGER.md` records
  every hypothesis tested since June with its configurations and verdict and states the luck bar (about 4.4 at
  ~14,700 recorded tries); CLAUDE.md carries two new standing rules (enter a test in the ledger before reading its
  data; a language model never supplies a number); SYSTEM_ARCHITECTURE states who acts on what. Accept: every
  test after 2026-10-26 has its ledger row, with its configuration count, before its data is read.
- **SHIPPED 2026-10-26 - the proof stint judge is retired.** Its two crons are removed (owner, after the final week
  was judged: streak 3 of 8, curve +$141); its freshness-sentinel row and FIRST_RUN entry go with them so the
  08:00 sentinel never pages its frozen log; the daily digest stops naming it. MOT 6.44 r and 6.46.
- **REJECTED 2026-10-25 - CREDIT_SPREAD_W, the weekly XSP 2%/4% put credit spread (wound down by the owner).** The
  crash test (C:/Users/savva/swing_research/crash_test_2026-10, PROTOCOL_EOD.md sha256 0dc799a0, one run) replayed the
  live rule on end-of-day SPY option quotes 2008-2025 after the archive matched our real quotes on 112 of 112 weeks:
  705 traded weeks, 91% winners, +$12.75 a traded week after a $5 XSP charge (t 1.41), but a worst fall of $4,856 per
  contract at today's size (2018) against the GBP 2,500 lifetime cap, and $2.24 a week behind $5,000 held in SPY.
  Entries are off on both books; open records settle. Not to be re-seated without a NORTH_STAR amendment.
- **SHIPPED 2026-10-17 - the short leg is awaited, re-quoted once, or recorded as wings (the discovery book's lone long put
  of 2026-10-12).** The discovery book's short, sold at the indicative bid, rested unfilled until the discovery stale-order
  audit cancelled it at 39.5 minutes, leaving a long put for the week; the proof book's identical order filled at its limit
  about 1h40m later (BREAKDOWNS 2026-10-17). `fivek_probes.py` awaits the short like the long, cancels it unfilled, re-sells
  it once at the fresh bid minus five cents while the credit stays above two cents, and otherwise records wings only and
  pages, as before. Accept: MOT 6.49 green; each book's next Monday log shows either no `not filled within` line on the
  short or the retry's `selling once at` line followed by an `entered` line or one INCOMPLETE page, and the stale-order
  audit never again names a fivek short.

