# NEOMARKET market data

The website reads current public price snapshots from the community-maintained outfit-prices feed and monthly history from `data/market-history.json`.

The GitHub Actions workflow rebuilds the compact monthly dataset daily (08:15 UTC) and can also be started manually from the Actions tab with **Update market history → Run workflow**.

Sources are unofficial community trackers, not an official Standoff 2 API. Names are matched exactly after normalization; unmatched items are omitted rather than guessed. The website caches the last successful snapshot in local storage and shows the source timestamp.

Forecasts are statistical estimates based on recent monthly history. They are not guarantees.
