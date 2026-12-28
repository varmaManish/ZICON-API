# Zicon API

REST API for **Zicon**, a live crypto charting terminal.

> This page describes the technical architecture of Zicon for public readers. It does not cover deployment, credentials or internal configuration.

## The three repositories

| Repo | Role |
|---|---|
| [ZICON-API](https://github.com/varmaManish/ZICON-API) | REST API: accounts, saved layouts and drawings, price history, plan limits, administration |
| [ZICON-SERVICE](https://github.com/varmaManish/ZICON-SERVICE) | Market data: the ingestor and the live WebSocket gateway |
| [ZICON-WEB](https://github.com/varmaManish/ZICON-WEB) | Web app: landing page, charting terminal, account pages, admin |

## System overview

```
 Binance (REST + WebSocket)
          |
          v
 +----------------------+   closed candles    +----------------+
 |  ZICON-SERVICE       | ------------------> |  PostgreSQL    |
 |  ingestor            |                     +----------------+
 |                      |   live bar, quotes  +----------------+
 |                      | ------------------> |  Redis         |
 +----------------------+                     +----------------+
          |                                          |
          | price ticks (pub/sub)                    | tickets, limits
          v                                          |
 +----------------------+   WebSocket         +------+---------+
 |  ZICON-SERVICE       | ------------------> |                |
 |  live gateway        | <------------------ |   ZICON-WEB    |
 +----------------------+   subscribe         |   (browser)    |
                                              |                |
 +----------------------+   HTTPS + JWT       |                |
 |  ZICON-API           | <------------------ |                |
 |  REST + background   | ------------------> |                |
 |  jobs                |   history, account  +----------------+
 +----------------------+   layouts, drawings
```

## Design decisions

- **Live prices bypass the API.** Ticks go from the ingestor through Redis to the gateway and straight to the browser. The API serves history and account data, so a busy API cannot slow the live chart.
- **Open candles live in Redis, closed candles in Postgres.** A candle is written to the database about a second after it closes, with an upsert so repeats are harmless. If the ingestor stops, it backfills the gap from the exchange on restart.
- **One ingestor leads at a time.** A leader lock in Redis lets a standby take over without duplicating writes.
- **A rolling 24-hour window.** The database stays small. A scheduled job clears older candles in batches.
- **Single-use WebSocket tickets.** The browser asks the API for a short-lived ticket and presents it to the gateway once. The gateway never calls the API or the database.
- **Plan limits are enforced on the server.** Timeframes, drawings, indicators and live streams are limited by plan in the API and the gateway, not only in the interface.
- **Per-account data isolation.** Each account's private data (watchlists, layouts, drawings) is kept separate from every other account's.
- **Charting only.** Zicon does not place orders or connect to a broker. Market data comes from Binance and may be delayed. Nothing here is financial advice.

## This repository: the API

**Stack:** Python, Django, Django REST Framework, JWT authentication, Celery with a scheduler, PostgreSQL, Redis.

**Responsibilities**

- Accounts: sign up, sign in, token refresh, email verification, password reset.
- Saved workspace: watchlists, layouts and chart drawings, with plan-based limits.
- Price history: candles for the chart, read from the database with the newest bar merged in from Redis so there is no gap at a candle rollover.
- Tickets for the live WebSocket connection.
- Administration: system health, symbol management, contact inbox, plans and an audit log.
- Background jobs: scheduled cleanup of candles outside the history window.

The API never subscribes to live ticks and never writes candles. That belongs to the service.
