Crypto Market Intelligence System

Architecture Design & Architecture Lock

Document Version: 1.0
Status: FINAL — ARCHITECTURE LOCK
Runtime: Python 3.11+
Repository: crypto-market-intelligence
Default Branch: main

---

1. Architecture Objective

এই সিস্টেমের উদ্দেশ্য হলো বিভিন্ন Free/Public Data Source থেকে Crypto, DeFi, Macro, Institutional, On-chain, News এবং Market Psychology সম্পর্কিত তথ্য সংগ্রহ করে যাচাই, সংরক্ষণ ও বিশ্লেষণ করা।

সিস্টেমটি ১৬টি Core Intelligence Module ব্যবহার করে সামগ্রিক Market Risk এবং Final Market Decision তৈরি করবে।

প্রধান আউটপুট:

- Market Intelligence Dashboard
- Market Analysis Reports
- Risk Assessment
- Final Market Decision
- Telegram Alerts
- Historical Data and Reports

এটি একটি Spot Market Intelligence ও Decision Support System। কোনো Futures, Margin অথবা Automated Trading Order Execution থাকবে না।

2. System Architecture

FREE / APPROVED DATA SOURCES
            |
            v
      DATA PROVIDERS
            |
            v
       COLLECTORS
            |
            v
       RAW STORAGE
            |
            v
      NORMALIZATION
            |
            v
        VALIDATION
            |
            v
   DATABASE / HISTORICAL DATA
            |
            v
  16 INTELLIGENCE MODULES
            |
            v
       RESEARCH LAYER
            |
            v
        RISK ENGINE
            |
            v
    FINAL DECISION ENGINE
            |
      +-----+------+
      |            |
      v            v
  DASHBOARD     REPORTING
      |
      v
 TELEGRAM ALERTS

প্রতিটি Layer-এর নির্দিষ্ট দায়িত্ব থাকবে। একটি Layer-এর কাজ অন্য Layer-এর মধ্যে অপ্রয়োজনীয়ভাবে মিশিয়ে ফেলা যাবে না।

3. Technology Stack

Component| Technology
Programming Language| Python 3.11+
Dashboard| Streamlit
Database| PostgreSQL
ORM / Database Access| SQLAlchemy
Migration| Alembic
Data Processing| Pandas, NumPy
Visualization| Plotly
HTTP Client| Requests / HTTPX
Data Validation| Pydantic
Testing| Pytest
Automation| GitHub Actions
Notifications| Telegram Bot API
Configuration| Environment Variables
Logging| Python Logging

বিদ্যমান Configuration, Database, Migration এবং DeFiLlama Integration পুনরায় তৈরি করা যাবে না।

4. Architectural Layers and Responsibilities

4.1 Providers

দায়িত্ব:

- External API communication
- HTTP request management
- Timeout এবং retry handling
- Rate-limit handling
- Response retrieval
- Source-specific connection management

4.2 Collectors

দায়িত্ব:

- নির্ধারিত Data Source থেকে তথ্য সংগ্রহ
- Collection scheduling
- Raw response গ্রহণ
- Collection timestamp সংরক্ষণ
- Collection failure logging

4.3 Raw Storage

দায়িত্ব:

- Original API response সংরক্ষণ
- Source information সংরক্ষণ
- Collection timestamp সংরক্ষণ
- Historical comparison-এর জন্য raw data ধরে রাখা

4.4 Normalization

দায়িত্ব:

- বিভিন্ন Source-এর Data Format একীভূত করা
- Timestamp ও timezone standardization
- Numeric data normalization
- Symbol এবং asset identifier consistency

4.5 Validation

দায়িত্ব:

- JSON ও schema validation
- Missing data detection
- Duplicate detection
- Invalid value detection
- Data freshness verification
- Source conflict identification

Data Status:

- VERIFIED
- STALE
- UNAVAILABLE
- PARTIALLY_VERIFIED
- CONFLICTING

কোনো অনুপস্থিত বা যাচাই না করা তথ্যকে Verified হিসেবে দেখানো যাবে না।

4.6 Database Layer

দায়িত্ব:

- Historical data persistence
- Database repository access
- Query management
- Transaction handling
- Database health monitoring

Raw Data এবং Normalized Data-এর মধ্যে প্রয়োজনীয় পৃথকীকরণ বজায় রাখতে হবে।

4.7 Research Layer

দায়িত্ব:

- ১৬টি Intelligence Module-এর Analysis
- Historical comparison
- Market structure analysis
- Valuation এবং sentiment analysis
- Module-level findings তৈরি

4.8 Risk Engine

দায়িত্ব:

- Market-wide risk calculation
- Cross-module risk aggregation
- Macro ও Global Risk assessment
- Data quality এবং uncertainty consideration
- Risk classification

4.9 Final Decision Engine

দায়িত্ব:

- সব Module-এর ফলাফল সমন্বয়
- Risk Engine-এর ফলাফল বিবেচনা
- Conflicting signals শনাক্ত করা
- Final Market Decision তৈরি
- Decision-এর কারণ এবং confidence প্রকাশ

4.10 Reporting and Notification

দায়িত্ব:

- Dashboard data presentation
- Bengali analysis reports
- Historical reports
- Telegram alerts
- Final Decision communication

5. The 16 Core Intelligence Modules

Module 01 — Market Overview

- Total Crypto Market Capitalization
- Market Volume
- BTC Dominance
- ETH Dominance
- Market Breadth
- Market Performance

Module 02 — Stablecoin Intelligence

- Stablecoin Market Cap
- Supply Changes
- Stablecoin Inflow / Outflow
- USDT / USDC Analysis
- Stablecoin Liquidity

Module 03 — BTC & ETH Analysis

- Price Structure
- Technical Indicators
- Volume
- Market Dominance
- On-chain Metrics
- BTC / ETH Relative Strength

Module 04 — DeFi Intelligence

- Protocol TVL
- Chain TVL
- Historical TVL
- DEX Volume
- Fees
- Revenue
- Protocol Performance

Module 05 — Exchange Liquidity

- Exchange Inflow / Outflow
- Exchange Reserves
- Order Book Liquidity
- Market Depth
- Buy / Sell Pressure

Module 06 — Macro Economy

- Federal Reserve
- Interest Rates
- Inflation
- DXY
- Stock Market
- Gold
- Oil
- VIX
- Global Liquidity

Module 07 — ETF & Institutional

- BTC ETF Flows
- ETH ETF Flows
- Institutional Activity
- Corporate Holdings
- Institutional Demand

Module 08 — Regulation & Global Risk

- Regulatory Developments
- Government Policies
- Sanctions
- Geopolitical Risk
- Legal Restrictions
- Global Financial Risk

Module 09 — PQC & Quantum News

- Post-Quantum Cryptography
- Quantum Computing Developments
- Blockchain Security Implications
- Cryptographic Migration Risks

Module 10 — TRM & Crypto Crime

- Crypto Crime Intelligence
- Hacks and Exploits
- Scam Activity
- Illicit Fund Flows
- Security Incidents

Module 11 — Crypto Cycle Zone

- Bull Cycle
- Bear Cycle
- Accumulation Zone
- Distribution Zone
- Discount Zone
- Premium Zone
- Failed Cycle
- CBBI

Module 12 — Psychological Intelligence

- Psychological Levels
- Fear & Greed
- Anger Zone
- Depression Zone
- Capitulation Zone
- Market Sentiment

Module 13 — News Intelligence

- Crypto News
- Macro News
- Regulatory News
- Project News
- News Reliability
- News Impact
- Duplicate Detection
- News Freshness

Module 14 — Market Risk Engine

- Macro Risk
- Liquidity Risk
- Volatility Risk
- On-chain Risk
- Regulatory Risk
- Security Risk
- Sentiment Risk
- Global Risk Aggregation

Module 15 — Final Market Decision

- Bullish / Bearish / Neutral Assessment
- Risk-adjusted Market Decision
- Supporting Evidence
- Conflicting Evidence
- Confidence Level
- Decision Explanation

Module 16 — Historical Data & Reports

- Historical Market Data
- Historical Module Results
- Historical Risk Assessments
- Historical Decisions
- Performance Reports
- Data Quality History

সব ১৬টি Module Architecture-এর বাধ্যতামূলক অংশ।

6. Database Architecture

বিদ্যমান Database Foundation এবং Migration System ব্যবহার করতে হবে।

প্রধান Logical Data Domains:

- market_snapshots
- stablecoin_metrics
- defi_metrics
- exchange_flows
- macro_metrics
- etf_flows
- onchain_metrics
- sentiment_metrics
- cycle_metrics
- news_articles
- risk_assessments
- market_signals
- collection_logs
- data_quality_logs

প্রতিটি প্রাসঙ্গিক Data Record-এ Source, Timestamp এবং Verification Status সংরক্ষণ করতে হবে।

এগুলো Logical Data Domains; বিদ্যমান Database Schema যাচাই ছাড়া একই নামে নতুন Table তৈরি করা যাবে না।

7. Data Source Policy

প্রথম অগ্রাধিকার Free এবং Public Data Sources।

সম্ভাব্য Source:

- Binance Public API
- DeFiLlama
- CoinGecko
- FRED
- SEC EDGAR
- Farside
- Alternative.me
- CBBI
- NIST
- GDELT
- OFAC
- Coin Metrics Community

TRM-এর মতো Paid Data Service ব্যবহার করতে হলে আগে স্পষ্ট অনুমোদন নিতে হবে।

কোনো Paid API, Subscription অথবা Paid Service অনুমোদন ছাড়া যুক্ত করা যাবে না।

Source-এর License, Rate Limit, Historical Coverage এবং Availability যাচাই করতে হবে।

8. Data Integrity Rules

1. Fake বা fabricated data নিষিদ্ধ।
2. Missing data হলে UNAVAILABLE দেখাতে হবে।
3. Stale data হলে STALE হিসেবে চিহ্নিত করতে হবে।
4. Conflicting sources গোপন করা যাবে না।
5. Source এবং timestamp সংরক্ষণ করতে হবে।
6. Historical records অপ্রয়োজনীয়ভাবে overwrite করা যাবে না।
7. API failure হলে যথাযথ error log তৈরি করতে হবে।
8. Data validation ছাড়া গুরুত্বপূর্ণ Decision তৈরি করা যাবে না।

9. Execution and Scheduling

- Data Collection এবং Analysis-এর লক্ষ্য হবে প্রতি ঘণ্টায় একবার।
- Source-specific rate limit মেনে চলতে হবে।
- GitHub Actions ব্যবহার করে প্রয়োজনীয় scheduled tasks চালানো হবে।
- Collection এবং Analysis-এর failure আলাদাভাবে log করতে হবে।
- Dashboard-এ সর্বশেষ সফল update এবং Data Freshness দেখাতে হবে।

10. Dashboard and Reporting

Dashboard হবে Streamlit ভিত্তিক।

প্রধান Dashboard Sections:

- Global Market Overview
- BTC & ETH
- DeFi
- Stablecoin
- Exchange Liquidity
- Macro Economy
- ETF & Institutional
- Regulation & Global Risk
- PQC & Security
- Crypto Crime
- Cycle Zones
- Psychological Intelligence
- News Intelligence
- Market Risk
- Final Decision
- Historical Reports

ব্যবহারকারীর জন্য Analysis ও Reports সহজ বাংলায় উপস্থাপন করতে হবে।

Timezone: UTC+6 (Bangladesh Standard Time)।

11. Security and Operational Rules

- Secrets Environment Variables / GitHub Secrets-এ রাখতে হবে।
- API Key বা Bot Token Source Code-এ রাখা যাবে না।
- Sensitive credentials log করা যাবে না।
- Database credentials নিরাপদ রাখতে হবে।
- External API timeout এবং error handling থাকতে হবে।
- কোনো Futures / Margin functionality থাকবে না।
- কোনো Automated Trading Order Execution থাকবে না।
- Telegram শুধু Intelligence এবং Alert প্রদান করবে।

12. Existing Project Preservation

এই Architecture বাস্তবায়নের সময়:

- Existing files অপ্রয়োজনীয়ভাবে rewrite করা যাবে না।
- Existing successful integrations অক্ষত রাখতে হবে।
- একই দায়িত্বের duplicate modules তৈরি করা যাবে না।
- Existing Database এবং Migration System ব্যবহার করতে হবে।
- Existing DeFiLlama integration পুনরায় তৈরি করা যাবে না।
- ১৬টি Core Module বাদ দেওয়া যাবে না।
- নতুন File কেবল প্রকৃত প্রয়োজন হলে তৈরি করা যাবে।

13. Architecture Lock Rules

এই Document অনুমোদিত হওয়ার পর Architecture LOCKED থাকবে।

নিয়ম:

1. Architecture-এর Layer এবং দায়িত্ব অনুমোদন ছাড়া পরিবর্তন করা যাবে না।
2. ১৬টি Core Module-এর Scope বাদ বা পরিবর্তন করা যাবে না।
3. নতুন Paid Service অনুমোদন ছাড়া যুক্ত করা যাবে না।
4. Duplicate Architecture বা Duplicate Integration তৈরি করা যাবে না।
5. কোনো বড় Architecture Change করার আগে তার প্রয়োজনীয়তা ও প্রভাব নির্ধারণ করতে হবে।
6. Architecture পরিবর্তনের জন্য ব্যবহারকারীর স্পষ্ট অনুমোদন প্রয়োজন।
7. ছোট Bug Fix বা Implementation Improvement Architecture Change হিসেবে গণ্য হবে না, যদি Layer Boundary ও Core Design অপরিবর্তিত থাকে।

14. Development Execution Standard

প্রতিটি Development Task-এর জন্য:

CODE → TEST → GITHUB ACTIONS → VERIFY → COMMIT → USER CONFIRMATION

একবারে একটি Task সম্পন্ন করতে হবে।

কোনো Task-এর Test Failure থাকলে সেটিকে SUCCESS ঘোষণা করা যাবে না।

বাস্তব Verification ছাড়া কোনো Task DONE ঘোষণা করা যাবে না।

15. Final Architecture Decision

এই System-এর Locked Architecture:

Python-based Modular Intelligence Architecture + PostgreSQL Historical Database + 16 Intelligence Modules + Central Risk Engine + Final Decision Engine + Streamlit Dashboard + Telegram Reporting.

এই Architecture-এর উদ্দেশ্য হলো নির্ভরযোগ্য, সম্প্রসারণযোগ্য, যাচাইযোগ্য এবং দীর্ঘমেয়াদে রক্ষণাবেক্ষণযোগ্য Crypto Market Intelligence System তৈরি করা।

---

END OF ARCHITECTURE DOCUMENT
