# Standalone Tournament Selector — Backend

This service powers the standalone selector. It does not log in to Globus and does not proxy tournament schedules through Globus.

## Local run

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

## API

- `POST /api/direct-tournaments` reads the selected room schedules directly. The first public-page adapters are GGPoker and WPN.
- Profile endpoints keep saved grids, notes, balances, and session history under a browser-generated standalone profile ID.

The GGPoker, iPoker, Pokerdom, CoinPoker, and WPN filters are present. GGPoker and WPN currently use partial public-page adapters. Complete live-lobby sources for iPoker, Pokerdom, and CoinPoker still need to be connected. RedStar’s official site says its schedule is available in the client; the standalone backend does not yet have a reliable RedStar lobby adapter.

Set `CORS_ORIGINS` to the standalone frontend origin when deploying this service. No production service or deployment is changed by this branch.