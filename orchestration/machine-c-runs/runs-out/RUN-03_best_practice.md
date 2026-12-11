# RUN-03: External best practice — research and transcripts to structured, forward-looking portfolio inputs

Date of research: 2026-12-10. Read-only web research; no repo file changed except this report. Web pages are treated as untrusted data; text is paraphrased. Source IDs `[S#]` point to the source list at the end. "(snippet)" means I saw only the search-result abstract because the page blocked my fetch; "(illustrative)" means a number I invented to show the arithmetic, not a market fact.

## Bottom line

1. Professionals do not store "what the analyst said". They store a small typed record per claim: who/what it is about, direction, size, horizon, condition, confidence, the exact quote, source and two dates. IPOS already stores almost none of those fields today (spec §5 BP3, BP5).
2. A view becomes a number only against a baseline: view minus what the market already prices. For rates that baseline is fed funds futures/OIS (CME FedWatch-style), so "a hike is likely" is worth something only if the market prices less than "likely".
3. The safest chain is: LLM extracts and quotes → code checks the quote exists in the source → code scores surprise, decays it, maps it with fixed sensitivities → a capped, expiring tilt or a watch item that a human accepts. The LLM never produces the number.
4. For a small private portfolio with a "never trades" rule, the best fits are dated watchlist items, scenario overlays and hard-capped tilts shown to the owner. Full Black-Litterman optimisation fits poorly; use it only as a diagnostic.
5. Recommended highlight types: rates-path view, inflation view, growth/recession view, sector/asset-class call, single-name trade idea, dated risk event, FX/gold/commodity view (7). Only the first three and the event type feed Machine A; trade ideas and sector calls feed Machine B; the rest stay watch-only until the record carries direction, horizon and expiry.

---

## 1. Extraction schemas: how research is dissected into structured records

### 1.1 Comparison of approaches

| # | Approach | Typical record it produces | Strength | Weakness for IPOS | Source |
|---|---|---|---|---|---|
| A | **Vendor event + entity analytics** (RavenPack-style): every detected entity/event gets a taxonomy label, relevance, novelty and an impact/sentiment score; event dates are kept separately | entity, event type, relevance, novelty, sentiment/impact, event date | Proven taxonomy; separates "new" from "repeat"; relevance filter | Commercial, closed models; sentiment is a vendor score, not an analyst's stated view or horizon | [S9] |
| B | **Sentence-level stance/hawk-dove classification** (FOMC, ECB, 169 central banks) | per sentence: topic, stance, sentiment, audience; aggregated to a document or day index | Cheap, reproducible, backtestable against market moves; IMF version adds a "directional index" that tracks future policy-rate moves | Gives a tone, not a falsifiable claim; no entity/horizon; official-text-only models do not transfer to newsletters | [S1] [S2] [S3] |
| C | **Forward-looking-statement (FLS) detection** in filings/calls (naive Bayes in 2010; LLM stance on financial targets today) | sentence flagged as forward-looking; stance toward a named target | Isolates predictions from description; supported by accounting research on information content | Flags that something is forward-looking but not its size or date | [S10] [S11] |
| D | **LLM text-to-JSON event extraction with character spans** (fine-tuned or prompted) | JSON: event type, arguments (entities), exact span offsets | Spans make every field checkable against the source; works on long, overlapping events | Needs a fixed schema and eval set; quality depends on model | [S7] [S8] |
| E | **LLM structured extraction with quote grounding as a tool** (LangExtract; Anthropic Citations; "quote first, then answer") | user-defined schema; every extraction mapped to its exact location in the source text | Directly supports "code verifies the quote"; schema is ours; open-source (Apache-2.0) for LangExtract | Model can still pick a wrong but real quote; needs code-side checks | [S4] [S5] [S6] |

Notes. [S8] adds a validation step that matches extracted tickers to the article with a string-similarity check, an example of "code audits the LLM". [S6] states the quote-first technique for long documents (over about 20k tokens).

### 1.2 Field set that these systems converge on (assessment)

Taken together, the sources above support one view record. Fields marked * are my addition from the forecasting/uncertainty literature [S35] [S34], not something a single system lists.

| Field | Content | Filled by |
|---|---|---|
| `entity` | instrument, sector, economy or central bank, mapped to one canonical taxonomy (spec BP1) | LLM proposes, code maps to IDs |
| `claim_type` | one of the highlight types in section 5 | LLM from a closed list |
| `direction` | up / down / neutral / relative (A over B) | LLM, closed list |
| `magnitude` | stated number and unit, or `null`; never inferred | LLM copies, code parses |
| `horizon` | explicit date or window; `null` means "unspecified" and triggers a default expiry | LLM copies, code normalises |
| `condition` | the "if/unless" clause, verbatim, or `null` | LLM copies |
| `stated_confidence` | analyst's own words ("likely", "high conviction") kept verbatim; code maps to a number via a fixed scale* | LLM copies, code maps |
| `quote` | exact sentence(s), with offsets | LLM copies, code verifies by exact match |
| `source_id`, `source_date`, `ingest_date` | immutable pointer and two dates (spec BP3 gap: created_at is the email date) | code |
| `extractor_version`, `status` | model/prompt/schema version, lifecycle state | code |

---

## 2. Forward-looking views: from words to a quantity

### 2.1 Method table

| Step | Method | What the code computes | Main caution | Source |
|---|---|---|---|---|
| 1. Words to probability | Fixed verbal scale, e.g. IPCC-style "likely" = 66–100 %, "about as likely as not" = 33–66 % | `p_view` = a configured point value inside the range | LLMs and people read "unlikely/likely" inconsistently across models; map by code table, not by LLM | [S35] [S34] |
| 2. Market-implied baseline | Fed funds futures (ZQ) or OIS give an average expected rate per month; a binomial step-path converts this to per-meeting probabilities (CME FedWatch builds a binary probability tree from ZQ prices) | `p_mkt` per meeting; implied path | Probabilities are risk-neutral and contain a term premium; near-term premium adjustments can change the hike probability materially; CME page itself blocked my fetch (snippet only) | [S13] [S14] [S15] |
| 3. Surprise | Surprise = new information vs what was priced. Academic measure: realised change minus futures-implied expected change in a narrow window around the event | `surprise_bp` = outcome − expected; for a *view*: `p_view − p_mkt` times step size | Futures-based surprise needs month-end scaling corrections and has a premium error (Kuttner shows 1 bp premium becomes 15 bp with 2 days left) | [S16] [S19] |
| 4. Orthogonalise | Modern surprise series are "cleaned" of predictable variation and separate target (current move) from path/communication (guidance) news | Use published series (SF Fed MPS, USMPD) as the empirical calibration set, not hand-built ones | Press conferences move prices more than statements; a single "rate hike" number hides guidance news | [S19] [S20] [S18] |
| 5. Horizon and decay | Anchor the view to its event date; after the event, replace the view with the outcome. Undated views get a half-life | `w = 0.5^(age_days / half_life)`; hard `expires_at` | Half-life is a judgment parameter; keep it in config and report it | assessment (no single source) |
| 6. Sensitivity map | Estimate per-asset response to a rate surprise from event studies, then apply as fixed coefficients: equity broad index, long-duration/growth equity, banks, USD, gold, bonds | `impact_i = beta_i × surprise_bp` | Sign and size vary by regime and by *why* rates move (growth vs pure discounting vs risk shocks); banks are ambiguous | [S17] [S21] [S22] [S23] [S24] |

Evidence for the sensitivity step:
- Equities: one often-cited estimate is that an unanticipated 25 bp cut is associated with about +1 % on broad US indexes (sample 1989–2002, hence dated) [S17]. Bond yields respond to unanticipated moves, essentially not to anticipated ones [S16].
- Duration: only the "pure discounting" part of a real-rate change passes one-for-one into equity valuations; rate moves driven by growth or risk expectations transmit little or negatively [S21]. This is why a code step must tag the *reason* for a rate view (inflation vs growth).
- Banks: the net effect of higher rates on net interest margins is not clear in advance; it depends on deposit competition, balance sheets and longer-term rates [S23]. After contractionary shocks larger, more leveraged, wholesale-funded banks fall more [S22].
- Gold: WGC reports a consistently negative link to currency purchasing power and higher rate sensitivity when inflation expectations are high; it argues US real rates would need to exceed about 2.5 % for a lasting negative effect [S24] (vendor-industry source; treat as one view).
- Dollar: high-frequency Fed-announcement databases exist for estimating FX response; IPOS should calibrate, not assume [S20].

### 2.2 Worked example: "a rate hike is expected"

All market numbers are **illustrative (invented), not real quotes.** A code step does every line; the LLM supplies only the extracted record and the narration.

**Extracted record (LLM output, quote verified by code):**
`claim_type=rates_path, entity=FED, direction=up, magnitude=25bp, horizon=next FOMC (2027-01-28, illustrative), stated_confidence="likely", quote="…a hike at the January meeting is likely…"`

**Code step:**

| # | Computation | Value |
|---|---|---|
| 1 | Verbal map: "likely" → configured point inside 66–100 % [S35] | `p_view = 0.70` |
| 2 | Inputs: current effective rate 4.00 %; meeting on day 18 of a 30-day month; ZQ price 95.95 → implied month average 4.05 % | given |
| 3 | Days before meeting = 17 at 4.00 %; days after = 13. Solve `(17×4.00 + 13×R) / 30 = 4.05` → `R = 4.1154 %` | expected move = 11.54 bp |
| 4 | Market probability of a 25 bp hike = 11.54 / 25 (ignores term premium and effective-vs-target spread; a premium haircut would lower it [S13]) | `p_mkt = 0.46` |
| 5 | Probability gap (view minus priced) | `+0.24` |
| 6 | Expected surprise if the view is believed: 0.24 × 25 bp | `+6.0 bp` |
| 7 | Scenario surprises: hike happens → 25 − 11.54 = +13.46 bp; hold → 0 − 11.54 = −11.54 bp. Check: 0.70×13.46 + 0.30×(−11.54) = +5.96 bp ✓ | two scenarios |
| 8 | Confidence weight: `conf = source_reliability(0.6) × quote_ok(1) × decay(age 3 d, half-life 14 d → 0.86)` | `conf ≈ 0.52` |
| 9 | Effective surprise = 6.0 × 0.52 | `+3.1 bp` |
| 10 | Illustrative sensitivities per +10 bp surprise: broad equity −0.4 %; growth/tech −0.6 %; 10-year bond price −0.24 % (duration 8 × +3 bp yield); banks ±, no sign asserted; USD +; gold − | config table, to be re-estimated from [S19] [S20] |
| 11 | Result ×0.31 (3.1 bp / 10 bp): broad equity −0.12 %; growth/tech −0.19 %; 10-year bond −0.07 % | **information shown to owner** |
| 12 | Expiry: `expires_at` = meeting date; on that date code compares outcome with `p_view` and `p_mkt`, stores a Brier score (squared probability error) for the source [S37 weak] | scoring |

Reading: the view adds information only because it exceeds the 46 % priced. If the market had priced 90 %, step 5 would be negative and the same quote would be a "no edge" record. The result is small (about 0.1–0.2 %); that is the honest size of one rate view and is itself a useful guard against over-reaction.

---

## 3. Portfolio integration patterns that keep a human in charge

Fit rating is for a small private portfolio under the rule "IPOS never buys, sells or sends an order; owner trades by hand". Scale: High / Medium / Low.

| Pattern | What it changes | Risk of misuse | Fit | Source |
|---|---|---|---|---|
| **Black-Litterman with views and confidence** | Shifts expected returns from market-equilibrium toward the view in proportion to a confidence/uncertainty matrix; views may cover a subset of assets and propagate via covariance; Idzorek maps a 0–100 % confidence to the tilt size | Optimiser turns weak views into large, concentrated weights; confidence is a free parameter people inflate; output looks like an order list | **Low–Medium.** Use only to *show* "implied tilt" next to a cap; Riskfolio-Lib/PyPortfolioOpt already implement it | [S25] [S26] [S27] [S41] |
| **Scenario overlay** (hike vs hold, each with probability and mapped impact, as in §2.2) | Adds a "what if" panel on existing holdings; no weights change | Spurious precision if shown as one number; stale scenarios linger | **High** | assessment, built on [S16] [S21] |
| **Tilt caps** (maximum shift per asset/sector/risk bucket per review, summed across all views) | Bounds the effect any view can have on a target weight | Caps set too high act as no cap; many small tilts add up unless summed globally | **High**, if the cap is global and per-source | assessment |
| **Watchlist / alert with trigger** | Puts the item in front of the owner; no number changes | Alert fatigue; items never closed (spec BP5: two ideas still active after 378 and 372 days) | **High**, if it carries `expires_at` | spec §1, §5 |
| **Review-by date and forced re-confirm** | Every active view expires unless the owner re-confirms; ties to event date | Rubber-stamping | **High** | assessment |
| **Shadow mode / view ledger** | Record each view with probability; after the event score it (Brier) and track source hit-rate; weight sources by track record | Small sample; hindsight-edited records; look-ahead bias if an LLM already knows the outcome | **Medium–High** for the ledger; **Low** for automated reweighting at this sample size | [S37 weak] [S32] [S33] |

Caveat on all patterns: central-bank-surprise estimates are regime-dependent and based on large samples; a private portfolio has too few views to estimate its own sensitivities, so it should reuse published event-study series [S19] [S20].

---

## 4. Quality-control checklist

| # | Control | Pass condition (checkable by code) | Source |
|---|---|---|---|
| 1 | **Provenance** | Each record carries immutable source id/hash, source date and ingest date; derived items link to source record; extractor/prompt version stored. PROV-O is the W3C vocabulary for entity–activity–agent lineage | [S36] (spec BP3) |
| 2 | **Quote grounding** | `quote` is a normalised exact (or near-exact) substring of the source; offsets stored; record rejected on mismatch. Use quote-first extraction or a citations feature, then still verify in code | [S4] [S5] [S6] [S8] |
| 3 | **Number grounding** | Every number in `magnitude`/`horizon` appears in the quote; LLM never creates a figure (axiom) | [S6] [S8] |
| 4 | **Expiry/decay** | Every record has `expires_at`; undated views get a default half-life; a scheduled job flips status; reports hide expired items | assessment (spec BP5) |
| 5 | **Deduplication / novelty** | Hash for exact copies; semantic or near-duplicate key (entity + claim type + horizon window) for repeats; repeated views from the same source or syndicated text do not add confidence. RavenPack-style novelty is the vendor analogue | [S9] |
| 6 | **Conflicting views** | Keep both with source and date; never average silently; show disagreement as a spread; resolve only by owner or by track record | assessment |
| 7 | **Closed vocabularies** | direction, claim type, entity IDs from fixed lists; unknown → `unmapped`, not guessed | [S4] [S7] |
| 8 | **Prompt-injection defence** | Treat all text as data: mark it (delimiting/datamarking/encoding) — one study reports attack success falling from over 50 % to under 2 %; keep an LLM that reads untrusted text away from tools and from decisions; code, not the model, controls the program flow. Principle: LLMs make no architectural split between instructions and data | [S28] [S29] [S30] [S31] |
| 9 | **Backtesting views** | Score each view when its event resolves (Brier or hit/miss vs priced baseline); evaluate only with point-in-time data; watch for LLM look-ahead bias (the model may "know" the outcome from training) — test with entity-masked text or post-cutoff data | [S32] [S33] [S37 weak] |
| 10 | **Calibration of words** | Verbal-to-number table fixed in config, versioned; do not ask an LLM to convert "likely" to a probability | [S34] [S35] |
| 11 | **Human gate** | A record changes a displayed target only after an owner status flag; output labelled information only (project rule) | project rule |
| 12 | **Fail loud** | Unreadable input or failed verification raises a visible state, never "nothing found" (spec BP2, BP7) | spec §5 |

Not retrieved (so no source given): a primary paper on deflated Sharpe/backtest overfitting (Bailey, López de Prado) and a Good Judgment Project paper; both blocked my fetch. Items 9 and the Brier scoring rest on the general definition [S37, weak] and the look-ahead papers.

---

## 5. Assessment: highlight types a research record should yield for IPOS

Assessment = my recommendation from the evidence above, not a verified fact. Receivers: **A** = Machine A dashboard (market data to risk budget), **B** = Machine B portfolio (portfolio to BUY/TRIM/HOLD display), **W** = watch-only (shown to owner, no number consumed).

| # | Highlight type | Fields beyond the common set (§1.2) | Receiver | Why / gate |
|---|---|---|---|---|
| 1 | **Rates-path view** (Fed/ECB: hike, cut, hold, pace) | central bank, meeting date, direction, size in bp, `p_view`, `p_mkt`, `surprise_bp`, scenario impacts | **A** (risk-budget input as a labelled scenario); W for B | Only type with a clean market baseline [S13] [S16]; needs a futures/OIS data feed |
| 2 | **Inflation view** (CPI/PCE up or down vs consensus) | measure, release date, level or direction vs consensus, horizon | **A** | Baseline is consensus/breakevens; USMPD links surprises to breakevens [S20] |
| 3 | **Growth / recession view** | region, window, probability of negative growth, indicator cited | **A** | Compare with survey probabilities (SPF publishes probability of negative growth) [S39]; otherwise W |
| 4 | **Sector / asset-class call** (e.g. banks, tech, gold, long bonds) | asset class or sector ID, direction, relative-to benchmark, driver (rates, growth, inflation), horizon | **B** (as a capped tilt candidate); W if no driver | Sensitivity depends on driver [S21] [S23] [S24]; map via the canonical taxonomy (spec BP1) |
| 5 | **Single-stock/ETF trade idea** (analyst's open idea) | instrument ID, side, entry/target/stop if stated, analyst, open/closed, review-by | **B** only if held or on the owner's list; else **W** | Exact current IPOS use case (ACTION/WATCH notes); must expire and close (spec BP5) |
| 6 | **Dated risk event** (FOMC, CPI, earnings, election, auction) | event type, date/time, instruments affected, importance | **A** (calendar, event-risk flag); W | Hard date makes expiry trivial; lowest hallucination risk, cheapest to verify |
| 7 | **FX / commodity view** (USD, EUR/USD, gold, oil) | pair/commodity, direction, driver, level if stated, horizon | **W** until a baseline (forward/real-yield) is wired; then **B** for held positions | Gold/USD response is regime-dependent [S24] [S20] |

Rules that apply to all seven: closed-vocabulary fields; verified quote; `expires_at` mandatory; `confidence = f(source reliability, quote check, decay)` computed by code; owner flag before any effect on a displayed target; no order or ticket generated (owner rule).

Suggested order of build (product-first): types 6 and 5 (cheapest to verify, closest to today's register), then 1 (best baseline), then 4; defer 2, 3 and 7 until a baseline feed exists.

---

## Source list

Weak sources are marked. Dates are shown where the page showed them.

| ID | Source | URL |
|---|---|---|
| S1 | Shah, Paturi, Chava, "Trillion Dollar Words" (FOMC hawkish-dovish dataset, RoBERTa-large), arXiv, 13 May 2023 | https://arxiv.org/abs/2305.07972 |
| S2 | ECB WP 2085, "Between hawks and doves: measuring central bank communication" (media-perception HD indicator) | https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp2085.en.pdf ; abstract https://ideas.repec.org/p/ecb/ecbwps/20172085.html |
| S3 | IMF WP 2025/109, "From Text to Quantified Insights" (sentence-level topic/stance/sentiment/audience, 74,882 documents, directional index), 2025 | https://ideas.repec.org/p/imf/imfwpa/2025-109.html (imf.org page returned access denied) |
| S4 | Google LangExtract (source grounding, user-defined schema), Apache-2.0 | https://github.com/google/langextract |
| S5 | Anthropic, Citations (sentence-level chunking, pointers to provided documents) | https://platform.claude.com/docs/en/build-with-claude/citations |
| S6 | Anthropic, Reduce hallucinations (quote-first for long documents) | https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations |
| S7 | "Harnessing Generative LLMs for Enhanced Financial Event Entity Extraction" (JSON with character spans), arXiv 2504.14633 | https://arxiv.org/abs/2504.14633 |
| S8 | "Extracting Structured Insights from Financial News: An Augmented LLM…", arXiv 2407.15788, 2024 | https://arxiv.org/html/2407.15788v1 |
| S9 | RavenPack News Analytics (vendor; relevance, novelty, impact per entity/event) — vendor marketing page, weak on method detail | https://www.ravenpack.com/products/edge/data/news-analytics |
| S10 | Li (2010), forward-looking statements in filings, J. Accounting Research (snippet) | https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1475-679X.2010.00382.x |
| S11 | "Evaluating LLMs for Stance Detection on Financial Targets from SEC Filings and Earnings Call Transcripts", arXiv 2510.23464, 27 Oct 2025 (snippet) | https://arxiv.org/abs/2510.23464 |
| S12 | "Mind the Shift: Decoding Monetary Policy Stance from FOMC Statements with LLMs", arXiv 2603.14313 (snippet; not cited in text) | https://arxiv.org/abs/2603.14313 |
| S13 | Federal Reserve Board FEDS Note, "Front-End Term Premiums in Federal Funds Futures Rates and Implied Probabilities of Future Rate Hikes", 18 Nov 2016 | https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/front-end-term-premiums-in-federal-funds-futures-rates-and-implied-probabilities-of-future-rate-hikes-20161118.html |
| S14 | Federal Reserve Board FEDS Note, "A new way to visualize the evolution of monetary policy expectations", 20 Sep 2019 (probabilities are risk-neutral) | https://www.federalreserve.gov/econres/notes/feds-notes/new-way-to-visualize-the-evolution-of-monetary-policy-expectations-20190920.html |
| S15 | CME Group, "Understanding the CME Group FedWatch Tool Methodology", 2023 (snippet only; fetch blocked by site) | https://www.cmegroup.com/articles/2023/understanding-the-cme-group-fedwatch-tool-methodology.html |
| S16 | Kuttner (2001), "Monetary policy surprises and interest rates: evidence from the Fed funds futures market", NY Fed Staff Report 99 / J. Monetary Economics 47(3) | https://www.newyorkfed.org/research/staff_reports/sr99.html ; PDF https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr99.pdf |
| S17 | Bernanke & Kuttner (2004), "What explains the stock market's reaction to Federal Reserve policy?", FEDS 2004-16 | https://www.federalreserve.gov/econres/feds/what-explains-the-stock-market39s-reaction-to-federal-reserve-policy.htm |
| S18 | Gürkaynak, Sack, Swanson (2004), "Do actions speak louder than words?", FEDS 2004-66 (target vs path factor; snippet) | https://www.federalreserve.gov/econres/feds/do-actions-speak-louder-than-words-the-response-of-asset-prices-to-monetary-policy-actions-and-statements.htm |
| S19 | Federal Reserve Bank of San Francisco, Monetary Policy Surprises data series | https://www.frbsf.org/research-and-insights/data-and-indicators/monetary-policy-surprises/ |
| S20 | Acosta, Ajello, Bauer, Loria, Miranda-Agrippino, "Financial Market Effects of FOMC Communication: Evidence from a New Event-Study Database" (USMPD), Aug 2026; database page https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/ | https://www.michaeldbauer.com/files/fed-mps.pdf |
| S21 | Gormsen & Lazarus, "Interest Rates and Equity Valuations", NBER WP 34814, Jul 2025 | https://www.nber.org/system/files/working_papers/w34814/w34814.pdf (read via https://ebenlazarus.github.io/StockBondDuration.pdf) |
| S22 | Federal Reserve Board FEDS Note, "What Do Bank Stock Returns Say About Monetary Policy Transmission?", 4 Aug 2025 | https://www.federalreserve.gov/econres/notes/feds-notes/what-do-bank-stock-returns-say-about-monetary-policy-transmission-20250804.html |
| S23 | Federal Reserve Board FEDS Note, "Changes in Monetary Policy and Banks' Net Interest Margins: A Comparison", 19 Apr 2019 | https://www.federalreserve.gov/econres/notes/feds-notes/changes-in-monetary-policy-and-banks-net-interest-margins-a-comparison-20190419.html |
| S24 | World Gold Council, "Investment Update: Rates pose risks but also unlock opportunities for gold" (industry body; one viewpoint) | https://www.gold.org/goldhub/research/investment-update-rates-pose-risks-also-unlock-opportunities-gold |
| S25 | PyPortfolioOpt 1.5.4 documentation, Black-Litterman allocation | https://pyportfolioopt.readthedocs.io/en/latest/BlackLitterman.html |
| S26 | Idzorek, "A Step-by-Step Guide to the Black-Litterman Model: Incorporating User-Specified Confidence Levels", draft 20 Jul 2004 | https://people.duke.edu/~charvey/Teaching/BA453_2006/Idzorek_onBL.pdf |
| S27 | He & Litterman (1999), "The Intuition Behind Black-Litterman Model Portfolios" (SSRN abstract snippet; full text blocked) | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=334304 |
| S28 | OWASP GenAI Security Project, LLM01:2026 Prompt Injection | https://genai.owasp.org/llm2026/llm012026-prompt-injection/ |
| S29 | "Defending Against Indirect Prompt Injection Attacks With Spotlighting", arXiv 2403.14720, Microsoft, 2024 | https://arxiv.org/abs/2403.14720 |
| S30 | CaMeL paper (title not verified; abstract describes a protective system layer around the LLM), arXiv 2503.18813, 2025 | https://arxiv.org/abs/2503.18813 |
| S31 | "Design Patterns for Securing LLM Agents against Prompt Injections", arXiv 2506.08837 | https://arxiv.org/abs/2506.08837 |
| S32 | "Assessing Look-Ahead Bias in Stock Return Predictions Generated By GPT Sentiment Analysis", arXiv 2309.17322, 29 Sep 2023 | https://arxiv.org/abs/2309.17322 |
| S33 | "Look-Ahead Bias and Point-in-Time Modeling in LLM-Based Financial Forecasting: A Survey", arXiv 2612.13003, 8 Dec 2026 | https://arxiv.org/abs/2612.13003 |
| S34 | "How Unlikely Is 'Unlikely'? Verbal Probability Perception Across LLMs", arXiv 2608.26327, 26 Aug 2026 (snippet); "Calibrating Verbalized Probabilities for LLMs", arXiv 2410.06707, 9 Oct 2024 (snippet) | https://arxiv.org/abs/2608.26327 ; https://arxiv.org/abs/2410.06707 |
| S35 | IPCC Guidance Note on Consistent Treatment of Uncertainties (likelihood scale: likely 66–100 %, very likely 90–100 %) | https://www.ipcc.ch/site/assets/uploads/2018/05/uncertainty-guidance-note.pdf |
| S36 | W3C Recommendation, PROV-O: The PROV Ontology, 30 Apr 2013 | https://www.w3.org/TR/prov-o/ |
| S37 | Wikipedia, "Brier score" (definition only; **weak source**) | https://en.wikipedia.org/wiki/Brier_score |
| S39 | Federal Reserve Bank of Philadelphia, Survey of Professional Forecasters (probability of negative GDP growth series) | https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters |
| S41 | Riskfolio-Lib documentation, parameter estimation incl. Black-Litterman (snippet) | https://portfoliooptimization.org/riskfoliolib/parameters.html |

Fetch limits: CME, IMF, ScienceDirect, SSRN (full text), NBER landing page and AMS blocked automated access; claims from them use search-result abstracts only and are marked. No instruction found in any fetched page was followed.
