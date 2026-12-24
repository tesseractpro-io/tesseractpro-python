# tesseractpro-python

Official Python client for the [Tesseract Pro](https://tesseractpro.io) API: market data,
layouts, charts, drawings and paper trading over REST, and live quotes, candles, trades,
layout, drawing and trading events over the realtime WebSocket.

- Sync (`TesseractPro`) and async (`AsyncTesseractPro`) clients, fully typed
- Every operation of the API, with typed errors per problem code
- Retries with backoff for `429` and `503` that honour `Retry-After`
- An automatic `Idempotency-Key` on every `POST`
- Lists that page themselves with `for` / `async for`
- A typed realtime client that refreshes its token and recovers missed events

Requires Python 3.10 or later. The API is available on the Pro plan.

> **API keys are secrets.** Use this library on servers only. Never ship a key in code that
> runs on users' devices or in a web page, and never paste it into an issue.

## Install

The package is installed from GitHub for now:

```sh
pip install "tesseractpro @ git+https://github.com/tesseractpro-io/tesseractpro-python"
```

Pin a release tag in production (`…/tesseractpro-python@vX.Y.Z`).

## Quick start

Create a key in Tesseract Pro under Settings → API keys and put it in the environment:

```sh
export TESSERACTPRO_API_KEY=tpro_…
```

### First request

```python
from tesseractpro import TesseractPro

client = TesseractPro()  # reads TESSERACTPRO_API_KEY

me = client.me.get()
print(me.key.scopes, me.rate_limits.reads_per_minute)

page = client.markets.candles("btcusdt", timeframe="1h", limit=100)
for candle in page.data:
    print(candle.time, candle.open, candle.high, candle.low, candle.close, candle.closed)
```

### First subscription

```python
from tesseractpro import Resync, TesseractPro

client = TesseractPro()

with client.realtime() as realtime:
    for event in realtime.quotes("btcusdt"):
        if isinstance(event, Resync):
            continue  # reconnected: read what you missed over REST
        print(event.data.market, event.data.price)
```

### Async

```python
import asyncio
from tesseractpro import AsyncTesseractPro

async def main() -> None:
    async with AsyncTesseractPro() as client:
        quotes = await client.markets.quotes(["btcusdt", "eurusd"])
        async with client.realtime() as realtime:
            async for event in realtime.candles("btcusdt", "1m"):
                print(event)

asyncio.run(main())
```

## The client

```python
TesseractPro(
    api_key=None,       # default: TESSERACTPRO_API_KEY
    base_url=None,      # default: TESSERACTPRO_BASE_URL, else https://api.tesseractpro.io/v1
    timeout=30.0,       # seconds per attempt
    max_retries=2,
    http_client=None,   # your own httpx.Client (proxies, transports)
)
```

`AsyncTesseractPro` takes the same arguments (with an `httpx.AsyncClient`). Both close their
HTTP client with `close()` (`await client.close()`) or a `with` / `async with` block.

| Resource | Methods | Scope |
|---|---|---|
| `client.me` | `get()` | any |
| `client.markets` | `list()`, `get(market)`, `quotes(markets)`, `candles(market, timeframe=…)`, `trades(market)` | `market:read` |
| `client.layouts` | `list()`, `get(layout_id)` | `layouts:read` |
| `client.layouts.charts` | `get(layout_id, chart_id)`, `update(layout_id, chart_id, market=…, timeframe=…)` | `layouts:read`, `layouts:write` |
| `client.views` | `list()`, `get(view_id)`, `set_range(view_id, span=…)`, `add_indicator(view_id, script_id=…, inputs=…)` | `layouts:read`, `layouts:write` |
| `client.indicators` | `list(query=…)` | `layouts:read` |
| `client.drawing_tools` | `list()` | `drawings:read` |
| `client.drawings` | `list(layout_id, market=…)`, `create(layout_id, …)`, `get(id)`, `update(id, …)`, `delete(id)` | `drawings:read`, `drawings:write` |
| `client.trading.accounts` | `list()`, `create(name=…, market_type=…)`, `get(id)`, `delete(id)`, `reset(id)`, `balance(id)` | `trading:read`, `trading:write` |
| `client.trading.orders` | `list(account_id, state=…)`, `place(account_id, …)`, `get(account_id, order_id)`, `modify(account_id, order_id, …)`, `cancel(account_id, order_id)` | `trading:read`, `trading:write` |
| `client.trading.positions` | `list(account_id)`, `get(account_id, market)`, `update(account_id, market, stop_loss_price=…, take_profit_price=…)`, `close(account_id, market)` | `trading:read`, `trading:write` |
| `client.trading.fills` | `list(account_id, market=…, realized=…)` | `trading:read` |
| `client.realtime_tokens` | `create()` | any |
| `client.docs` | `search(query, book=…, language=…, limit=…)`, `get(book, path=…, language=…)` | any |
| `client.scripts` | `list()`, `get(script_id)`, `create(name=…, source=…)`, `update(script_id, …)`, `check(source)` | `scripts:read`, `scripts:write` |
| `client.layouts.charts.indicators` | `list(layout_id, chart_id)`, `add(layout_id, chart_id, script_id=…, inputs=…)`, `remove(layout_id, chart_id, indicator_id)`, `output(layout_id, chart_id, indicator_id, bars=…)` | `layouts:read`, `layouts:write` |
| `client.realtime()` | `quotes(market)`, `candles(market, timeframe)`, `trades(market)`, `layouts()`, `drawings()`, `orders()`, `fills()`, `positions()`, `trading_accounts()` | per channel |

Responses are Pydantic models from `tesseractpro.types`. Unknown fields are ignored and fields
documented as open sets accept values added later, so the client keeps working when the API
grows within v1. Market data times (`time`, `start`, `end`) are epoch milliseconds; the
methods also accept timezone-aware `datetime`s.

### Pagination

List methods return one page: `page.data` holds its items and `page.next_cursor` the cursor
of the next. Iterating the page walks every page:

```python
for market in client.markets.list(asset_type="crypto"):
    print(market.id)

page = client.markets.list(limit=50)
while page.has_next_page():
    page = page.next_page()
```

With the async client: `async for market in await client.markets.list()`. Candle pages walk
back in time: each page is oldest first, and the next page holds older bars.

### Errors

Every non-2xx response raises a subclass of `tesseractpro.APIError` with `status`, `code`,
`request_id` and the RFC 9457 `problem`:

| Error | Status | Codes |
|---|---|---|
| `BadRequestError` | 400 | `invalid-request`, `idempotency-key-required` |
| `AuthenticationError` | 401 | `unauthenticated`, `invalid-api-key`, `api-key-expired` |
| `PlanRequiredError` | 402 | `plan-required` |
| `PermissionDeniedError` | 403 | `insufficient-scope` (with `scope`), `api-key-blocked`, `api-access-suspended`, `account-blocked`; `TradingSuspendedError`: `trading-suspended`; `TradingAccountDisabledError`: `trading-account-disabled` |
| `NotFoundError` | 404 | `not-found`, `trades-not-recorded` |
| `ConflictError` | 409 | `idempotency-in-progress` |
| `PreconditionFailedError` | 412 | `precondition-failed` (with `current_etag`) |
| `ValidationError` | 422 | `validation-failed` (with `errors`), `unsupported-timeframe`, `idempotency-key-reused`; `OrderRejectedError`: `order-rejected` (with `reason`) |
| `RateLimitError` | 429 | `rate-limited` (with `retry_after`) |
| `ServerError` | 5xx | `internal`, `unavailable`; `TradingDisabledError`: `trading-disabled` |

The classes after a semicolon are subclasses of the one on their row, so
`except PermissionDeniedError` also catches `TradingSuspendedError`. Requests that get no
response raise `APIConnectionError` (`APITimeoutError` on a timeout). All errors derive from
`TesseractProError`.

```python
from tesseractpro import PermissionDeniedError, ValidationError

try:
    client.drawings.create(layout_id, market="btcusdt", timeframe="1h", tool_id=tool_id,
                           points=[{"time": t0, "price": p0}])
except ValidationError as error:
    for field_error in error.errors:
        print(field_error.field, field_error.message)
except PermissionDeniedError as error:
    print("missing scope:", error.scope)
```

### Retries

A request is retried up to `max_retries` times (default 2):

- after a `429`, for every method: the API refuses a rate-limited request before acting on it;
- after a `503` or a network error, for `GET` and `DELETE`, and for `POST`, which always
  carries an `Idempotency-Key`. `PATCH` requests are not retried after those.

The client waits as long as `Retry-After` says. Without it the wait grows exponentially from
0.5 seconds with jitter, up to 8 seconds. A `Retry-After` over 60 seconds is not waited for:
the error is raised with its `retry_after`.

### Idempotency

Every `POST` sends a UUIDv4 `Idempotency-Key`, reused by its retries, so a retried create
never draws twice and a retried order is never placed twice. Pass your own to make a create
safe across process restarts:

```python
client.drawings.create(layout_id, …, idempotency_key=f"signal-{signal_id}")
client.trading.orders.place(account_id, …, idempotency_key=f"signal-{signal_id}")
```

### Concurrency

Resources read or written one at a time carry the `ETag` they came with as `.etag`. Pass the
resource (or the tag) as `if_match` to change it only while nobody else has:

```python
drawing = client.drawings.get(drawing_id)
client.drawings.update(drawing.id, points=new_points, if_match=drawing)
```

A stale tag raises `PreconditionFailedError`. Charts take the layout's tag:
`client.layouts.charts.update(layout.id, chart.id, timeframe="4h", if_match=layout)`.

### Rate limits

`client.rate_limit` holds the `RateLimit-Limit`, `-Remaining` and `-Reset` values of the last
response (`None` before the first). `client.me.get().rate_limits` lists the budgets of the key.

### Timeframes

Timeframes are a count and a case-sensitive unit: `s`, `m`, `h`, `D`, `W`, `M` (`1m`, `15m`,
`4h`, `1D`). Methods take the string or a `Timeframe` and check it before sending:

```python
from tesseractpro import Timeframe

Timeframe(4, "h")          # str() is "4h"
Timeframe.parse("1D")      # raises TimeframeError (a ValueError) for "1d" or "0.5"
```

## Paper trading

`client.trading` trades paper accounts: play money at live prices, the same accounts, orders
and positions as the Trading panel in the app. Nothing reaches a broker. The key needs
`trading:read` to read and `trading:write` to trade.

```python
from tesseractpro import OrderRejectedError, TesseractPro, quantity_from_amount, round_to_tick

client = TesseractPro()
account = client.trading.accounts.create(name="Breakout plan", market_type="futures")
market = client.markets.get("btcusdt")
price = client.markets.quotes("btcusdt")[0].price

try:
    (order,) = client.trading.orders.place(
        account.id,
        market="btcusdt",
        side="buy",
        type="limit",
        quantity=quantity_from_amount(1000, price, market.lot_size),  # $1000 worth
        price=round_to_tick(price * 0.98, market),
        leverage=10,
    )
except OrderRejectedError as error:
    print("rejected:", error.reason)  # insufficient-margin, limit-would-fill, …
```

- **Orders**: `type` is `market`, `limit`, `stop`, `stop_limit`, `oco` or `trailing_stop`;
  `place()` returns a list with the new order, or both orders of an `oco`. `modify()` moves an
  open order's `price`, `stop_price` or `activation_price`; `cancel()` returns the cancelled
  order and the other orders of its group. Every order fills completely, in one fill.
- **Positions**: one per market. `update(account_id, market, stop_loss_price=…,
  take_profit_price=…)` sets or moves them; `None` removes one, and one not passed stays as
  it is. `close()` closes the whole position with a market order and never opens the other
  side; to close part of it, place a `reduce_only` order on the other side.
- **Grid**: quantities must be whole multiples of the market's `lot_size` and prices must be
  on its tick: its `tick_size` (0.25 for `es`), or `10^-precision` when that is `None`. The
  API refuses off-grid values instead of rounding them.
  `quantity_from_amount(amount, price, lot_size)` sizes an order in dollars, rounded down to
  the lot; `round_to_tick(price, market)` puts a price on the tick;
  `required_margin(quantity, price, leverage)` and
  `estimated_liquidation_price(side, entry_price, leverage)` do the panel's margin and
  liquidation arithmetic.
- **Idempotency**: `accounts.create()`, `accounts.reset()`, `orders.place()` and
  `positions.close()` require an `Idempotency-Key`; the client sends one (see above).
- **Limits**: trading writes have their own budget, `client.me.get().rate_limits.orders_per_minute`
  per key.

## Realtime

`client.realtime()` opens a WebSocket connection for the key. It gets a 15-minute token from
`POST /v1/realtime/token`, refreshes it before it expires and reconnects after network
failures. Each channel method returns a subscription; iterating it subscribes and yields typed
events:

| Method | Events (`tesseractpro.types`) |
|---|---|
| `quotes(market)` | `QuoteEnvelope` |
| `candles(market, timeframe)` | `CandleEnvelope` (the forming bar; `closed: true` when it closes) |
| `trades(market)` | `TradesEnvelope` |
| `layouts()` | `LayoutEnvelope` (`layout.created`, `layout.updated`), `LayoutDeletedEnvelope` |
| `drawings()` | `DrawingEnvelope` (`drawing.created`, `drawing.updated`), `DrawingDeletedEnvelope`, `DrawingsClearedEnvelope` |
| `orders()` | `OrderEnvelope` (`order.updated`, with the whole order) |
| `fills()` | `FillEnvelope` |
| `positions()` | `PositionsEnvelope` (all open positions of an account), `PositionClosedEnvelope` (with `reason`), `MarginWarningEnvelope` |
| `trading_accounts()` | `BalanceEnvelope`, `TradingAccountEnvelope` (`trading_account.created`, `trading_account.updated`), `TradingAccountDeletedEnvelope` |

Event types the library does not know are skipped. `layouts()` and `drawings()` recover
events missed during short disconnects. When events were missed and could not be recovered,
and after every reconnect of a market channel, which keeps no history, the subscription
yields a `Resync`: re-read what you show over REST. The trading channels (`orders()`,
`fills()`, `positions()`, `trading_accounts()`) keep no history either and yield a `Resync`
after every subscribe, the first included: read accounts, balances, positions, open orders
and fills over REST then.

```python
from tesseractpro import Resync
from tesseractpro.types import DrawingEnvelope

with client.realtime() as realtime:
    for event in realtime.drawings():
        if isinstance(event, Resync):
            reload_drawings()
        elif isinstance(event, DrawingEnvelope):
            print(event.type, event.data.drawing.id, "from", event.data.origin.source)
```

Subscriptions end with typed errors: `SubscriptionPermissionError` (code 103: a channel the
key's scopes do not allow), `SubscriptionLimitError` (code 1429: over the market subscription
limit) and `RealtimeDisconnectedError` (the server closed the connection, for example after the
key was revoked). When no new token is issued, the subscription raises the API error, such as
`AuthenticationError` for a revoked key. `with sub:` or `sub.unsubscribe()` ends a
subscription; closing the connection ends all of them.

The async client's `client.realtime()` returns an `AsyncRealtime` with the same methods, used
with `async with` and `async for`. The sync `Realtime` runs the same client on an event loop in
a background thread.

## Examples

Runnable scripts in [`examples/`](examples):

- [`candles.py`](examples/candles.py): the last 100 one-hour candles of a market
- [`draw.py`](examples/draw.py): draw a trend line on a layout's chart
- [`watch_drawings.py`](examples/watch_drawings.py): follow drawing changes made in the app
- [`stream_quotes.py`](examples/stream_quotes.py): stream quotes of three markets (async)
- [`orders.py`](examples/orders.py): place a paper limit order, move it, cancel it
- [`position.py`](examples/position.py): open a paper position, set its stop loss and take
  profit, close it
- [`watch_fills.py`](examples/watch_fills.py): follow fills live, reading the latest over REST
  on every `Resync`

```sh
TESSERACTPRO_API_KEY=tpro_… python examples/candles.py btcusdt
```

## Versioning

The library targets API v1 and the spec pinned in [`spec/`](spec) ([`spec/VERSION`](spec/VERSION)
names its version). Versions are 0.x until the API is generally available.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). In short:

```sh
uv sync                                    # or: pip install -e . --group dev (pip 25.1+)
make check PYTHON=.venv/bin/python         # ruff, mypy --strict, pytest
```

## License

[MIT](LICENSE)
