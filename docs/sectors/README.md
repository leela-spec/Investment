# Sector and industry trends (weekly)

Shows which sectors and industries are favorable or not and whether that is improving. Information only, no trading. It never feeds the Machine A risk budget (`configs/registry.yaml` is untouched).

## Universe, sources
`configs/sectors.yaml`: 11 US sector ETFs (XL*), 19 US industry ETFs (SMH, IGV, CIBR, AIQ, FINX, KWEB, ITA, DFNS, ICLN, KBE, KIE, XBI, XOP, OIH, GDX, COPX, BLOK, WGMI, XRT), BTC and ETH, 19 STOXX Europe 600 sector ETFs (iShares, EUR). Benchmarks: SPY for US/global lines, EXSA.DE (STOXX 600) for Europe. 35 of 51 lines map to a portfolio cluster of `configs/portfolio_mapping.yaml`; the other 16 are context.
- Yahoo (existing `ipos/etl/yahoo.py` + archive/stale replay in `ipos/etl/base.py`): 53 of 53 tickers worked on 2026-12-11. Adjusted close (dividends included). History from 2014; WGMI from 2022-02, DFNS from 2023-03.
- Stooq FAILED: now answers with an HTML JavaScript challenge instead of CSV. Dropped, not faked. `DFND.DE` and `SXLK.DE` gave 404 and are not used.
- Weekly close = last trading day of the week (Friday label). A week still running is never classified.

## Rule (thresholds in `configs/sectors.yaml` `rule:`)
Per sector and week, all windows trailing (no look-ahead). Relative strength RS = sector / benchmark. Noise unit = stdev of weekly change of log RS over 52 weeks, so volatile and calm sectors are comparable. Four votes, each -1, 0 or +1:
1. 26-week excess return over the benchmark in noise units: >= +0.5 is +1, <= -0.5 is -1.
2. Same for 13 weeks.
3. Trend: price above a rising 40-week average (rising = vs 10 weeks ago) is +1; below a falling one is -1; else 0.
4. Percentile of RS within its own last 156 weeks: >= 70 is +1, <= 30 is -1.

**State**: score = sum. favorable at >= +2, unfavorable at <= -2, else neutral. It stays favorable until the score drops below +1 (unfavorable until above -1) so a score on the border does not flip the label weekly.
**Direction**: 8-week change of RS in noise units: >= +0.5 improving, <= -0.5 worsening, else stable; ends when |z| < 0.25.
**Cluster** (portfolio view): mean score of its classified sectors, favorable >= +1.0, unfavorable <= -1.0; direction from mean z the same way.
Needs 52 weeks of history; first classification 2014-12. Over the whole history state changes in about 9% of sector-weeks.

## Tables (`data/warehouse.duckdb`)
`sector_weekly` (one row per sector and week with all metrics and the state/direction history: `state, direction, state_prev, direction_prev, weeks_in_state, score`), `cluster_weekly`, `sector_price_weekly`, `sector_dim` (name, group, benchmark, clusters, source, status ok/stale/failed/short_history), `sector_cluster`; views `v_sector_latest` (latest week plus `state_4w_ago`, `state_13w_ago`) and `v_sector_changes` (weeks where state or direction changed).

## Commands (`.venv\Scripts\python.exe -I -m ipos.sectors ...`, also `ipos-sectors` after install)
`run` (pull + compute, about 20 s, idempotent), `pull`, `compute` (no network), `show [--md] [--all]`. `run` never raises on a failed source: it keeps the archive replay (stale) or records `failed`. Tests: `tests/test_sectors.py`.

## Current table
Week ending 2026-12-11.

| Cluster | State | Direction | Sectors | Held names |
|---|---|---|---|---|
| HEALTHCARE_BIOTECH | favorable | improving | 3 fav / 0 unfav of 3 | Definium Therapeutics, Psyched Wellness, Athersys Inc., Compass Pathways, Karyopharm Therapeutics, AtaiBeckley CVR, Novo Nordisk |
| FINANCIALS_VALUE | neutral | stable | 3 fav / 1 unfav of 6 | Allianz SE, Munich Re |
| TECHNOLOGY_AI | neutral | stable | 1 fav / 3 unfav of 8 | DZ Bank MiniL Micron, HSBC TurboC Seagate, MS MiniL Tencent, MS TurboL Broadcom, MS DiscC SoFi 18.12.26, SG MiniL Pinduoduo, Vontobel MiniL Alibaba, Advanced Micro Devices (AMD), Kingsoft Cloud, Micron Technology, NVIDIA Corp, Palo Alto Networks, SoFi Technologies, Tempus AI Inc., Lumentum Holdings, Nebius Group |
| ENERGY_COMMODITIES | unfavorable | worsening | 0 fav / 4 unfav of 9 | MS FaktL Brent Crude, MS TurboL Copper Future, BNP MiniL Gold, Xetra-Gold, Deutsche Rohstoff, Amundi Commodity ETF, Kinetik Holdings, Petrobras, Plug Power |
| DEFENSE_INDUSTRIALS | unfavorable | stable | 0 fav / 2 unfav of 6 | Knaus Tabbert AG, Mutares SE, VanEck Defense ETF, Bloom Energy |
| CRYPTO_DIGITAL_ASSETS | unfavorable | worsening | 0 fav / 4 unfav of 4 | IREN Ltd (Iris Energy), Neptune Digital Assets, 21Shares Ethereum, 21Shares Binance BNB, 21Shares Cardano, 21Shares Solana, VanEck Avalanche, Coinshares XBT (Bitcoin), Bitmine Immersion Tech |

| Sector | State | Direction | 26w vs bench | RS pctl | Weeks in state | Cluster |
|---|---|---|---|---|---|---|
| ETH Ether (ETH-USD) | unfavorable | worsening | -9.3% | 1 | 5 | CRYPTO_DIGITAL_ASSETS |
| WGMI Bitcoin miners (CoinShares WGMI) | unfavorable | worsening | -67.1% | 12 | 9 | CRYPTO_DIGITAL_ASSETS |
| BLOK Blockchain companies (Amplify BLOK) | unfavorable | worsening | -30.8% | 6 | 9 | CRYPTO_DIGITAL_ASSETS |
| BTC Bitcoin (BTC-USD) | unfavorable | worsening | -23.0% | 1 | 5 | CRYPTO_DIGITAL_ASSETS |
| ITA Aerospace and defense (iShares ITA) | neutral | improving | -1.3% | 75 | 1 | DEFENSE_INDUSTRIALS |
| EU_INDUSTR EU Industrial Goods and Services | neutral | stable | -1.3% | 36 | 1 | DEFENSE_INDUSTRIALS |
| DFNS Global defense (VanEck DFNS, USD) | neutral | improving | -0.1% | 58 | 1 | DEFENSE_INDUSTRIALS |
| XLI US Industrials | neutral | improving | -2.4% | 39 | 2 | DEFENSE_INDUSTRIALS |
| EU_AUTOS EU Automobiles and Parts | unfavorable | worsening | -9.9% | 3 | 132 | DEFENSE_INDUSTRIALS |
| XLB US Materials | favorable | improving | +0.8% | 35 | 2 | ENERGY_COMMODITIES |
| XLE US Energy | favorable | worsening | +8.4% | 81 | 22 | ENERGY_COMMODITIES |
| EU_OILGAS EU Oil and Gas | favorable | worsening | +0.1% | 81 | 46 | ENERGY_COMMODITIES |
| GDX Gold miners (VanEck GDX) | neutral | stable | +3.1% | 71 | 2 | ENERGY_COMMODITIES |
| XOP Oil and gas producers (SPDR XOP) | neutral | worsening | +0.4% | 43 | 4 | ENERGY_COMMODITIES |
| EU_RESOURCES EU Basic Resources | unfavorable | worsening | -18.3% | 53 | 7 | ENERGY_COMMODITIES |
| OIH Oil services (VanEck OIH) | unfavorable | stable | -19.1% | 35 | 5 | ENERGY_COMMODITIES |
| COPX Copper miners (Global X COPX) | unfavorable | worsening | -25.5% | 56 | 7 | ENERGY_COMMODITIES |
| ICLN Clean energy (iShares ICLN) | unfavorable | worsening | -27.8% | 13 | 21 | ENERGY_COMMODITIES, DEFENSE_INDUSTRIALS |
| EU_INSUR EU Insurance | favorable | improving | +11.6% | 92 | 23 | FINANCIALS_VALUE |
| KIE Insurance (SPDR KIE) | favorable | improving | +9.0% | 27 | 6 | FINANCIALS_VALUE |
| XLF US Financials | favorable | improving | +7.3% | 31 | 6 | FINANCIALS_VALUE |
| EU_BANKS EU Banks | neutral | worsening | -3.1% | 73 | 7 | FINANCIALS_VALUE |
| EU_FINSVC EU Financial Services | neutral | stable | +0.6% | 15 | 12 | FINANCIALS_VALUE |
| KBE Banks (SPDR KBE) | unfavorable | stable | -8.7% | 4 | 2 | FINANCIALS_VALUE |
| XBI Biotech (SPDR XBI) | favorable | improving | +22.4% | 99 | 26 | HEALTHCARE_BIOTECH |
| EU_HEALTH EU Health Care | favorable | improving | +12.7% | 53 | 7 | HEALTHCARE_BIOTECH |
| XLV US Health Care | favorable | improving | +23.1% | 66 | 9 | HEALTHCARE_BIOTECH |
| CIBR Cybersecurity (First Trust CIBR) | favorable | improving | +30.2% | 99 | 29 | TECHNOLOGY_AI |
| IGV Software (iShares IGV) | neutral | stable | +12.0% | 26 | 6 | TECHNOLOGY_AI |
| XLK US Technology | neutral | worsening | -11.4% | 80 | 6 | TECHNOLOGY_AI |
| SMH Semiconductors (VanEck SMH) | neutral | worsening | -27.9% | 79 | 6 | TECHNOLOGY_AI |
| AIQ AI and big data (Global X AIQ) | unfavorable | worsening | -9.4% | 82 | 4 | TECHNOLOGY_AI |
| KWEB China internet (KraneShares KWEB) | unfavorable | stable | -11.6% | 5 | 45 | TECHNOLOGY_AI |
| FINX Fintech (Global X FINX) | unfavorable | worsening | -7.5% | 1 | 13 | TECHNOLOGY_AI |
| EU_TECH EU Technology | unfavorable | worsening | -13.4% | 9 | 4 | TECHNOLOGY_AI |
