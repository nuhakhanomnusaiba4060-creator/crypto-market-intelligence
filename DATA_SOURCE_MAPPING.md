
# Crypto Market Intelligence System
# Data Source Mapping

Version: 0.1
Status: Research Mapping — Pending Smoke Tests
Last reviewed: 2026-12-13

## 1. Purpose

This document maps official and publicly accessible data providers
for all 16 research modules.

Documentation availability does not mean that an API has passed
a live connectivity test or is production-ready.

No paid API may be integrated without explicit user approval.

## 2. Global Data Source Rules

1. Prefer official free APIs.
2. Store all timestamps in UTC.
3. Preserve source attribution and collection timestamps.
4. Record provider response status and data freshness.
5. Never fabricate missing metrics.
6. Respect provider rate limits and licensing.
7. Implement retry with exponential backoff.
8. Treat HTTP 429 as rate-limit exhaustion.
9. Do not silently switch to an unverified provider.
10. Mark unavailable data as INSUFFICIENT DATA.
11. Separate official APIs from public web pages.
12. Do not use trading-enabled credentials.

## 3. Provider Registry

### 3.1 Binance Spot API

Purpose:
- Market prices
- OHLCV
- Trading volume
- Order book depth
- Recent trades
- Exchange information

Base URL:
https://data-api.binance.vision

Endpoints:
- GET /api/v3/ping
- GET /api/v3/time
- GET /api/v3/exchangeInfo
- GET /api/v3/klines
- GET /api/v3/ticker/24hr
- GET /api/v3/ticker/price
- GET /api/v3/depth
- GET /api/v3/trades
- GET /api/v3/aggTrades

Authentication:
Not required for public market-data endpoints.

Access:
Free public market data.

Historical coverage:
Kline history is available through time-based pagination.
Public downloadable daily/monthly datasets are also available.

Update frequency:
Live/current endpoints update continuously.
Kline intervals depend on the requested interval.

Rate limits:
Endpoint weights apply. Read exchangeInfo and official API
documentation before setting request schedules.

License:
Follow Binance API terms and public-data usage rules.

Limitations:
Binance order book data represents Binance liquidity only.
It does not represent total market liquidity.
Exchange wallet inflow/outflow cannot be inferred from order book data.

Status:
Documentation identified. Live smoke test pending.

Official documentation:
https://github.com/binance/binance-spot-api-docs

Historical data:
https://github.com/binance/binance-public-data

### 3.2 CoinGecko API

Purpose:
- Market capitalization
- Coin market data
- Market ranking
- Historical prices
- Market volume

Endpoints:
- /api/v3/simple/price
- /api/v3/coins/markets
- /api/v3/coins/{id}/market_chart
- /api/v3/coins/{id}/history

Authentication:
Demo API key for registered Demo access.

Access:
Public API and paid plans are available.

Rate limits:
Public API limits may vary.
Demo plan documentation states 100 calls/minute.
Do not assume Public API has the same limit.

Historical coverage:
Depends on subscription plan and endpoint.
Demo historical range is limited compared with paid plans.

Update frequency:
Depends on endpoint and plan.

License:
Follow CoinGecko API terms and attribution requirements.

Limitations:
Do not use tokenized stocks or securities as genuine cryptocurrencies
in crypto-only market breadth calculations.

Status:
Documentation identified. Live smoke test pending.

Official documentation:
https://docs.coingecko.com/

Pricing:
https://www.coingecko.com/en/api/pricing

### 3.3 DeFiLlama

Purpose:
- Protocol TVL
- Chain TVL
- Historical TVL
- Stablecoin supply
- DEX volume
- Protocol fees
- Protocol revenue

Free base URL:
https://api.llama.fi

Relevant endpoints:
- GET /protocols
- GET /protocol/{protocol}
- GET /v2/chains
- GET /v2/historicalChainTvl
- GET /stablecoins
- GET /stablecoincharts/all
- GET /overview/dexs
- GET /overview/fees

Authentication:
Free endpoints do not require an API key.

Access:
Free and paid services exist.
Do not use paid endpoints without approval.

Historical coverage:
Depends on dataset and endpoint.

Update frequency:
Provider-dependent. Preserve actual collection timestamps.

Limitations:
Check endpoint deprecation notices.
Do not assume every endpoint has identical historical coverage.

Project status:
Existing DeFiLlama integration is user-confirmed successful
for collection, validation, database integration, fees and revenue.

Do not duplicate the existing integration.

Official documentation:
https://api-docs.defillama.com/

### 3.4 Coin Metrics Community API

Purpose:
- BTC and ETH network metrics
- Historical on-chain data
- Asset metrics
- Reference data

Base URL:
https://community-api.coinmetrics.io/v4

Relevant endpoint:
- GET /timeseries/asset-metrics

Authentication:
Community endpoints do not require an API key.

Access:
Free Community Data.
Professional API is paid and excluded without approval.

Rate limits:
Community API documentation states 10 requests per 6 seconds
per IP address.

Historical coverage:
Varies by asset and metric.
Some Community datasets have limited history.

Update frequency:
Metric-dependent.

License:
Community data is provided under Creative Commons terms
for non-commercial use.
Verify exact terms before production use.

Status:
License and endpoint coverage verification pending.

Documentation:
https://docs.coinmetrics.io/

Community data terms:
https://github.com/coinmetrics/product-docs

### 3.5 FRED

Purpose:
- Federal Funds Rate
- CPI-related economic series
- PCE-related series
- Treasury yields
- Employment and macroeconomic indicators

Base URL:
https://api.stlouisfed.org/fred

Endpoint:
GET /series/observations

Required parameters:
- series_id
- api_key
- file_type=json

Authentication:
FRED API key required.

Access:
Free API.

Historical coverage:
Series-dependent.
Observation API supports historical observations and date ranges.

Update frequency:
Depends on the original economic series release schedule.

Rate limits:
Follow current FRED API terms and service limits.
Do not assume an undocumented universal limit.

Project status:
FRED_API_KEY already configured by the user.

Status:
Existing API test is user-confirmed successful.

Documentation:
https://fred.stlouisfed.org/docs/api/fred/

### 3.6 Bureau of Labor Statistics (BLS)

Purpose:
- CPI
- Employment
- Unemployment
- Producer Price Index
- Labor market data

Base URL:
https://api.bls.gov/publicAPI/v2/timeseries/data/

Authentication:
Version 1 does not require registration.
Version 2 requires a registration key.

Rate limits:
Version 1:
- 25 queries per day
- 25 series per query
- 10 years per query

Version 2:
- 500 queries per day
- 50 series per query
- 20 years per query

Request rate:
50 requests per 10 seconds.

Historical coverage:
Up to 10 years for Version 1 and 20 years for Version 2
per documented query limits.

Update frequency:
Depends on the economic series release calendar.

Status:
Documentation identified. Live smoke test pending.

Official documentation:
https://www.bls.gov/developers/

### 3.7 Bureau of Economic Analysis (BEA)

Purpose:
- GDP
- Personal income
- Personal consumption expenditures
- National economic accounts

Base URL:
https://apps.bea.gov/api/data

Common methods:
- GETDATASETLIST
- GETPARAMETERLIST
- GETPARAMETERVALUES
- GETDATA

Authentication:
BEA API key required.

Access:
Free registration-based API.

Rate limits:
Usage throttling applies.
Confirm current limits before scheduling.

Historical coverage:
Dataset-dependent.

Update frequency:
Follows official BEA release schedules.

Status:
API key registration and smoke test pending.

Official documentation:
https://apps.bea.gov/API/

### 3.8 SEC EDGAR

Purpose:
- Public company filings
- Institutional disclosures
- Corporate crypto holdings
- ETF-related filings
- Financial statements

Base URL:
https://data.sec.gov

Relevant endpoints:
- /submissions/CIK##########.json
- /api/xbrl/companyfacts/CIK##########.json

Authentication:
No API key required.

Access:
Free public data.

Rate limits:
SEC Fair Access guideline:
Maximum 10 requests per second.

Historical coverage:
Filing and XBRL coverage depends on company and filing history.
Bulk archives are available.

Update frequency:
Submissions are updated throughout the day.
XBRL data is updated as filings are processed.

Requirements:
Send a descriptive User-Agent.
Respect SEC fair-access policies.

Limitations:
SEC filings are not a direct substitute for daily ETF net-flow data.

Status:
Documentation identified. Live smoke test pending.

Official documentation:
https://www.sec.gov/search-filings/edgar-application-programming-interfaces

Fair access:
https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data

### 3.9 Farside Investors

Purpose:
- Bitcoin ETF daily flows
- Ethereum ETF daily flows

Access:
Public website.

API:
No verified official public API established in this mapping.

Authentication:
Not established.

Historical coverage:
Website-dependent.

Update frequency:
Publication-dependent.

License:
Review website terms before automated extraction.

Limitations:
Never label Farside data as an official API.
Preserve publication timestamp and source URL.

Status:
Public source identified. Automated collection not approved yet.

Website:
https://farside.co.uk/

### 3.10 Regulation Sources

Primary sources:
- SEC
- CFTC
- ESMA
- FCA
- Official government publications

Relevant CFTC page:
https://www.cftc.gov/PressRoom/PressReleases

CFTC RSS:
Temporarily disabled according to its October 2026 notice.
Use official press-release pages as a fallback.

Access:
Public official information.

Authentication:
Generally not required for public pages.

Historical coverage:
Depends on the authority and archive.

Update frequency:
Event-based.

Status:
Individual source extraction and smoke tests pending.

### 3.11 NIST PQC and Quantum Intelligence

Primary source:
https://csrc.nist.gov/projects/post-quantum-cryptography

Relevant publications:
- FIPS 203
- FIPS 204
- FIPS 205
- NIST PQC research publications

Access:
Free official publications.

Authentication:
No API key required for public publications.

Historical coverage:
Publication archive.

Update frequency:
Event-based.

Limitations:
Do not infer that a blockchain is quantum-vulnerable
without technical evidence.

Status:
Official publication source identified.
Automated collection method pending.

### 3.12 OFAC and DOJ

Purpose:
- Sanctions
- Enforcement
- Public crypto-crime information
- Official legal actions

Primary source:
https://ofac.treasury.gov/sanctions-list-service

Secondary source:
https://www.justice.gov/news

Access:
Public official data.

Authentication:
No API key required for public sanctions downloads.

Historical coverage:
Current and archived data availability depends on source.

Update frequency:
Event-based.

Limitations:
A wallet or entity must not be labelled criminal based on
unverified third-party claims.

Status:
Official sources identified. Smoke test pending.

### 3.13 Alternative.me

Purpose:
- Fear and Greed Index
- Historical sentiment readings

Endpoint:
GET https://api.alternative.me/fng/

Parameters:
- limit
- format
- date_format

Authentication:
No API key required.

Access:
Public API.

Historical coverage:
Historical index values are available through the API.

Update frequency:
Provider publication schedule.

License:
Follow Alternative.me usage and attribution requirements.

Limitations:
Fear and Greed is one sentiment indicator.
It must not independently determine the final market decision.

Status:
Documentation identified. Live smoke test pending.

Documentation:
https://alternative.me/crypto/fear-and-greed-index/

### 3.14 GDELT

Purpose:
- Global news discovery
- Event monitoring
- Cross-source news research

API:
GDELT DOC 2.0 API

Base URL:
https://api.gdeltproject.org/api/v2/doc/doc

Common parameters:
- query
- mode
- format
- startdatetime
- enddatetime

Authentication:
Public API access.

Access:
Public service.

Historical coverage:
Depends on endpoint and query constraints.

Update frequency:
GDELT data updates frequently.
Actual delay must be measured.

Rate limits:
No fixed universal production limit is assumed here.
Implement conservative request scheduling.

Limitations:
GDELT results must be verified against original publishers.
Duplicate detection and source reliability are mandatory.

Status:
Documentation identified. Live smoke test pending.

Documentation:
https://www.gdeltproject.org/

### 3.15 CISA

Purpose:
- Cybersecurity advisories
- Known exploited vulnerabilities
- Security incidents
- Infrastructure risk intelligence

Primary source:
https://www.cisa.gov/cybersecurity-advisories

Access:
Public official publications.

Authentication:
Not generally required for public pages.

Historical coverage:
Advisory archive.

Update frequency:
Event-based.

Limitations:
Blockchain-specific relevance must be classified separately.

Status:
Official source identified. Automated ingestion pending.

### 3.16 Internal Research Providers

Modules:
- Crypto Cycle Zone
- CBBI Analysis
- Psychological Intelligence
- Market Risk Engine
- Final Market Decision
- Historical Data & Reports

Primary source:
Validated internal database.

Secondary source:
Approved external providers.

Rules:
- Never fabricate CBBI readings.
- Calculate cycle indicators from documented inputs.
- Define measurable failed-cycle criteria.
- Preserve raw inputs and calculation versions.
- Store confidence and data coverage.
- Reduce confidence when data is stale or incomplete.
- Return INSUFFICIENT DATA when evidence is inadequate.

Status:
Research implementation pending.

## 4. Module-to-Provider Mapping

| Module | Primary | Secondary |
|---|---|---|
| Market Overview | Binance | CoinGecko |
| Stablecoin Intelligence | DeFiLlama | Issuer publications |
| BTC & ETH Analysis | Binance | Coin Metrics |
| DeFi Intelligence | DeFiLlama | Protocol APIs |
| Exchange Liquidity | Binance | Other exchange public APIs |
| Macro Economy | FRED | BLS, BEA |
| ETF & Institutional | SEC | Farside, issuer filings |
| Regulation & Global Risk | SEC, CFTC | ESMA, FCA |
| PQC & Quantum | NIST | CISA, research publications |
| TRM & Crypto Crime | OFAC, DOJ | Public blockchain research |
| Crypto Cycle Zone | Internal historical data | Coin Metrics |
| Psychological Intelligence | Alternative.me | Internal indicators |
| News Intelligence | Official RSS | GDELT |
| Market Risk Engine | Internal validated data | All approved modules |
| Final Market Decision | Internal research modules | Historical database |
| Historical Data & Reports | PostgreSQL | Approved historical sources |

## 5. Provider Verification Status

The following are separate verification stages:

1. DOCUMENTED:
   Official documentation has been identified.

2. CONFIGURED:
   Credentials or application configuration are available.

3. SMOKE_TESTED:
   A real endpoint request has succeeded.

4. VALIDATED:
   Response schema, timestamps, missing values and data quality
   have passed validation.

5. PRODUCTION_READY:
   Access, licensing, historical coverage, update frequency,
   fallback and failure handling have been verified.

A provider must not be called PRODUCTION_READY before all
required stages are complete.

## 6. Outstanding Verification

- [ ] Binance endpoint and rate-limit verification
- [ ] CoinGecko Demo access and history verification
- [ ] DeFiLlama existing endpoint inventory and deprecation check
- [ ] Coin Metrics metric availability and license review
- [ ] FRED series mapping and release schedules
- [ ] BLS series and API access verification
- [ ] BEA API registration and smoke test
- [ ] SEC submissions and XBRL endpoint test
- [ ] Farside collection and usage terms review
- [ ] SEC, CFTC, ESMA and FCA source verification
- [ ] NIST and CISA source verification
- [ ] OFAC and DOJ source verification
- [ ] Alternative.me endpoint test
- [ ] GDELT query and response validation
- [ ] CBBI source verification
- [ ] Exchange wallet flow provider verification
- [ ] Historical coverage and update frequency matrix
- [ ] Fallback source verification

## 7. Production Restrictions

- No paid provider without explicit approval.
- No paid TRM integration without explicit approval.
- No invented CBBI values.
- No unverified ETF flow claims.
- No unverified crime attribution.
- No fabricated exchange wallet flows.
- No unverified source presented as official.
- No stale data presented as live.
- No automatic trading execution.

## 8. Current Status

Task:
Complete Data Source Mapping

Status:
IN PROGRESS

Completed:
- Initial 16-module provider mapping
- Initial endpoint inventory
- Initial authentication and access classification
- Major licensing and data limitations documented

Pending:
- Full provider-by-provider endpoint verification
- Historical coverage and update frequency verification
- Live API smoke tests
- Fallback verification
- Production readiness assessment


## 9. Verified Historical Coverage and Update Frequency

Verification date: 2026-12-13

### 9.1 Binance

Historical coverage:
- Kline endpoint supports historical retrieval using startTime/endTime.
- Maximum 1000 candles per Kline request.
- Public archive provides daily and monthly historical datasets.
- Daily archive data becomes available the following day.
- Monthly archive data becomes available on the first Monday of the month.

Update frequency:
- Live REST endpoints provide current market data.
- Historical archive is not a real-time source.

Decision:
ACCEPTED for market data.

Source:
https://github.com/binance/binance-spot-api-docs
https://github.com/binance/binance-public-data

### 9.2 CoinGecko Demo

Historical coverage:
- Demo historical chart range: up to 1 year.
- Hourly historical data: limited by plan.
- 5-minute historical data: very limited on Demo.
- Full historical availability depends on subscription.

Update frequency:
- Most API endpoints are cached approximately 1–5 minutes.

Decision:
LIMITED FALLBACK.

Source:
https://docs.coingecko.com/
https://www.coingecko.com/en/api/pricing

### 9.3 DeFiLlama

Historical coverage:
- Historical Chain TVL endpoint provides historical observations.
- Protocol TVL and other dataset coverage depends on protocol and endpoint.

Update frequency:
- TVL: hourly.
- Stablecoin Supply: hourly.
- DEX Volume: mostly hourly.
- Fees and Revenue: mostly hourly; some protocols update daily.

Decision:
ACCEPTED.
Existing integration must be reused.

Source:
https://docs.llama.fi/faqs/frequently-asked-questions
https://api-docs.defillama.com/

### 9.4 Coin Metrics Community

Historical coverage:
- Daily reference-rate history is available.
- Intraday reference-rate history is limited.
- Atlas Community has limited asset coverage and historical access.
- Individual metric availability must be checked before use.

Update frequency:
Metric-dependent.

License:
Community data is restricted to permitted community/non-commercial use.
Commercial use requires separate authorization.

Decision:
CONDITIONAL.
Do not use until project usage complies with the license.

Source:
https://github.com/coinmetrics/product-docs

### 9.5 FRED / ALFRED

Historical coverage:
- Historical observations depend on the economic series.
- ALFRED preserves historical data vintages.
- Revised observations can be distinguished from originally published values.

Update frequency:
Depends on the original source's publication schedule.

Decision:
ACCEPTED.

Implementation requirement:
Store observation_date, release_date, vintage_date and retrieved_at separately.

Source:
https://fred.stlouisfed.org/docs/api/fred/
https://fred.stlouisfed.org/docs/api/fred/alfred.html

### 9.6 BLS

Historical coverage:
- Registered API: up to 20 years per request.
- Unregistered API: up to 10 years per request.

Update frequency:
Depends on the official economic release schedule.

API limits:
- Registered: 500 queries/day.
- Unregistered: 25 queries/day.
- Maximum 50 series/request for registered users.
- Maximum 25 series/request for unregistered users.

Decision:
ACCEPTED.

Source:
https://www.bls.gov/developers/api_faqs.htm

### 9.7 BEA

Historical coverage:
Dataset-dependent.

Update frequency:
Official BEA release schedule.

Authentication:
API key required.

Decision:
PENDING LIVE VERIFICATION.

Source:
https://apps.bea.gov/API/

### 9.8 SEC EDGAR

Historical coverage:
- Company submissions history.
- Historical XBRL company facts.
- Bulk archives are available.

Update frequency:
- Submissions API: typically less than one second after dissemination.
- XBRL API: typically under one minute.
- Bulk archives are recompiled nightly.

Authentication:
No API key required for public data.sec.gov APIs.

Decision:
ACCEPTED for filings and disclosures.

Source:
https://www.sec.gov/search-filings/edgar-application-programming-interfaces

## 10. Verification Limitations

The above checks are based on official provider documentation.

They do not constitute live API smoke tests.

The following remain pending:

- Actual historical endpoint responses.
- Per-asset historical availability.
- Missing observation detection.
- Actual publication delay measurement.
- Rate-limit behavior under repeated requests.
- Fallback provider connectivity.
- License approval for intended project usage.

No provider is marked PRODUCTION_READY solely because its documentation exists.

Current task status:
IN PROGRESS

## News Intelligence — Fallback Source Architecture

### 1. Primary Source

| Source | Endpoint | Purpose | Status |
|---|---|---|---|
| GDELT DOC 2.0 | https://api.gdeltproject.org/api/v2/doc/doc | Global news discovery | Rate limited; retry enabled |

### 2. RSS Fallback Sources

| Source | RSS Endpoint | Coverage | Status |
|---|---|---|---|
| CoinDesk | https://www.coindesk.com/arc/outboundfeeds/rss/ | General crypto news | Pending smoke test |
| Cointelegraph | https://cointelegraph.com/rss | Crypto market and regulation | Pending smoke test |
| Decrypt | https://decrypt.co/feed | Crypto, blockchain and Web3 | Pending smoke test |
| Ethereum Foundation | https://blog.ethereum.org/en/feed.xml | Official Ethereum updates | Pending smoke test |
| Bitcoin Magazine | https://bitcoinmagazine.com/feed | Bitcoin news and research | Pending smoke test |

### 3. Fallback Rules

1. GDELT remains the primary global news discovery source.
2. RSS feeds operate as independent fallback sources.
3. GDELT HTTP 429 must not stop RSS collection.
4. One RSS source failure must not stop other RSS sources.
5. Each source must have independent error handling.
6. Duplicate articles must be detected using canonical URL and normalized title.
7. Every article must preserve its original publisher, URL and publication timestamp.
8. Missing publication timestamps must not be fabricated.
9. Collection time must be stored separately from publication time.
10. News impact must not be determined from a single headline or source.

### 4. News Validation Rules

- Validate RSS/XML structure before processing.
- Reject malformed or empty feed responses.
- Preserve source attribution.
- Detect duplicate articles.
- Check article freshness.
- Classify news by topic and event type.
- Cross-verify important events across independent sources.
- Distinguish official project announcements from third-party reporting.
- Never treat unverified news as confirmed fact.

### 5. Licensing and Usage

- Public RSS availability does not automatically grant unrestricted republication rights.
- Respect publisher terms and attribution requirements.
- Store only the information required for research and monitoring.
- Avoid copying full copyrighted articles.

### 6. Verification Status

- GDELT: API previously passed; current test rate-limited.
- CoinDesk: Pending live smoke test.
- Cointelegraph: Pending live smoke test.
- Decrypt: Pending live smoke test.
- Ethereum Foundation: Pending live smoke test.
- Bitcoin Magazine: Pending live smoke test.

No RSS source is considered production-verified until its live response and content structure pass testing.
