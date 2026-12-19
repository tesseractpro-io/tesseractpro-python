from __future__ import annotations

import builtins
import enum
from typing import TYPE_CHECKING, Any, Final, Literal
from uuid import UUID

from .._core import parse_model, path_param
from .._generated.models import (
    CancelledOrders,
    Fill,
    FillPage,
    Order,
    OrderPage,
    OrderPlacement,
    Position,
    PositionList,
    TradingAccount,
    TradingAccountList,
    TradingBalance,
)
from .._pagination import AsyncPage, SyncPage

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = [
    "NOT_GIVEN",
    "AsyncFills",
    "AsyncOrders",
    "AsyncPositions",
    "AsyncTrading",
    "AsyncTradingAccounts",
    "Fills",
    "MarketType",
    "NotGiven",
    "OrderSide",
    "OrderState",
    "OrderType",
    "Orders",
    "Positions",
    "TimeInForce",
    "Trading",
    "TradingAccounts",
]

MarketType = Literal["spot", "futures"]
OrderSide = Literal["buy", "sell"]
OrderType = Literal["market", "limit", "stop", "stop_limit", "oco", "trailing_stop"]
OrderState = Literal["open", "closed"]
TimeInForce = Literal["gtc", "ioc", "fok"]


class NotGiven(enum.Enum):
    """Marks an argument that was not passed, where `None` has a meaning of its own."""

    NOT_GIVEN = enum.auto()

    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN: Final = NotGiven.NOT_GIVEN


def _account_path(account_id: str | UUID) -> str:
    return f"/trading/accounts/{path_param(account_id)}"


def _position_path(account_id: str | UUID, market: str) -> str:
    return f"{_account_path(account_id)}/positions/{path_param(market)}"


def _order_path(account_id: str | UUID, order_id: str | UUID) -> str:
    return f"{_account_path(account_id)}/orders/{path_param(order_id)}"


def _account_body(
    name: str, market_type: MarketType, initial_balance: float | None
) -> dict[str, Any]:
    body: dict[str, Any] = {"name": name, "market_type": market_type}
    if initial_balance is not None:
        body["initial_balance"] = initial_balance
    return body


def _protection_body(
    stop_loss_price: float | NotGiven | None, take_profit_price: float | NotGiven | None
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if stop_loss_price is not NOT_GIVEN:
        body["stop_loss_price"] = stop_loss_price
    if take_profit_price is not NOT_GIVEN:
        body["take_profit_price"] = take_profit_price
    if not body:
        raise ValueError("give stop_loss_price, take_profit_price or both (None removes one)")
    return body


def _order_body(
    market: str,
    side: OrderSide,
    type_: OrderType,
    quantity: float,
    price: float | None,
    stop_price: float | None,
    trail_amount: float | None,
    activation_price: float | None,
    time_in_force: TimeInForce | None,
    post_only: bool | None,
    reduce_only: bool | None,
    leverage: int | None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"market": market, "side": side, "type": type_, "quantity": quantity}
    optional = {
        "price": price,
        "stop_price": stop_price,
        "trail_amount": trail_amount,
        "activation_price": activation_price,
        "time_in_force": time_in_force,
        "post_only": post_only,
        "reduce_only": reduce_only,
        "leverage": leverage,
    }
    body.update({k: v for k, v in optional.items() if v is not None})
    return body


def _modify_body(
    price: float | None, stop_price: float | None, activation_price: float | None
) -> dict[str, float]:
    given = {"price": price, "stop_price": stop_price, "activation_price": activation_price}
    body = {k: v for k, v in given.items() if v is not None}
    if not body:
        raise ValueError("give at least one of price, stop_price, activation_price")
    return body


def _order_params(
    state: OrderState | None, market: str | None, limit: int | None, cursor: str | None
) -> dict[str, str | int | None]:
    return {"state": state, "market": market, "limit": limit, "cursor": cursor}


def _fill_params(
    market: str | None, realized: bool | None, limit: int | None, cursor: str | None
) -> dict[str, str | int | None]:
    return {
        "market": market,
        "realized": None if realized is None else ("true" if realized else "false"),
        "limit": limit,
        "cursor": cursor,
    }


class TradingAccounts:
    """Paper trading accounts and their balances."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(self) -> builtins.list[TradingAccount]:
        """The caller's paper trading accounts, newest first (`listTradingAccounts`)."""
        response = self._client._request("GET", "/trading/accounts")
        return parse_model(TradingAccountList, response).data

    def create(
        self,
        *,
        name: str,
        market_type: MarketType,
        initial_balance: float | None = None,
        idempotency_key: str | None = None,
    ) -> TradingAccount:
        """A new paper account with play money (`createTradingAccount`): `spot`
        trades at 1x, `futures` with leverage up to 100x. `initial_balance`
        defaults to 100000 USDT. The request carries an `Idempotency-Key`
        (generated unless given), so a retry never creates two accounts."""
        response = self._client._request(
            "POST",
            "/trading/accounts",
            json=_account_body(name, market_type, initial_balance),
            idempotency_key=idempotency_key,
        )
        return parse_model(TradingAccount, response)

    def get(self, account_id: str | UUID) -> TradingAccount:
        """One paper trading account (`getTradingAccount`)."""
        return parse_model(TradingAccount, self._client._request("GET", _account_path(account_id)))

    def delete(self, account_id: str | UUID) -> None:
        """Removes the account with all its orders, positions and history; cannot be
        undone (`deleteTradingAccount`)."""
        self._client._request("DELETE", _account_path(account_id))

    def reset(
        self, account_id: str | UUID, *, idempotency_key: str | None = None
    ) -> TradingAccount:
        """Closes the positions, cancels the orders, clears the history and restores
        the initial balance; a liquidated account becomes active again
        (`resetTradingAccount`). Cannot be undone."""
        response = self._client._request(
            "POST", f"{_account_path(account_id)}/reset", idempotency_key=idempotency_key
        )
        return parse_model(TradingAccount, response)

    def balance(self, account_id: str | UUID) -> TradingBalance:
        """Available, locked and total at the latest price (`getTradingBalance`)."""
        response = self._client._request("GET", f"{_account_path(account_id)}/balance")
        return parse_model(TradingBalance, response)


class Positions:
    """Open positions: one per market, with their stop loss and take profit."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(self, account_id: str | UUID) -> builtins.list[Position]:
        """The open positions at the latest price, ordered by market (`listPositions`)."""
        response = self._client._request("GET", f"{_account_path(account_id)}/positions")
        return parse_model(PositionList, response).data

    def get(self, account_id: str | UUID, market: str) -> Position:
        """The open position in one market (`getPosition`); `NotFoundError` when none."""
        return parse_model(
            Position, self._client._request("GET", _position_path(account_id, market))
        )

    def update(
        self,
        account_id: str | UUID,
        market: str,
        *,
        stop_loss_price: float | NotGiven | None = NOT_GIVEN,
        take_profit_price: float | NotGiven | None = NOT_GIVEN,
    ) -> Position:
        """Sets, moves or removes the stop loss and the take profit (`updatePosition`).

        A price sets or moves one, `None` removes it, and one not passed keeps
        its order. Prices must be on the market's tick.
        """
        response = self._client._request(
            "PATCH",
            _position_path(account_id, market),
            json=_protection_body(stop_loss_price, take_profit_price),
        )
        return parse_model(Position, response)

    def close(
        self, account_id: str | UUID, market: str, *, idempotency_key: str | None = None
    ) -> Order:
        """Closes the whole position with a reduce-only market order
        (`closePosition`). It never opens the other side: a position that is
        already gone raises `NotFoundError`. Returns the closing order."""
        response = self._client._request(
            "POST", f"{_position_path(account_id, market)}/close", idempotency_key=idempotency_key
        )
        return parse_model(Order, response)


class Orders:
    """Orders: place, move and cancel, open orders and history."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(
        self,
        account_id: str | UUID,
        *,
        state: OrderState | None = None,
        market: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> SyncPage[Order]:
        """Open orders, oldest first (`state="open"`, the default), or the order
        history, most recently changed first (`state="closed"`) (`listOrders`)."""
        response = self._client._request(
            "GET",
            f"{_account_path(account_id)}/orders",
            params=_order_params(state, market, limit, cursor),
        )
        page = parse_model(OrderPage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                account_id, state=state, market=market, limit=limit, cursor=next_cursor
            ),
        )

    def place(
        self,
        account_id: str | UUID,
        *,
        market: str,
        side: OrderSide,
        type: OrderType,  # noqa: A002 - the API's field name
        quantity: float,
        price: float | None = None,
        stop_price: float | None = None,
        trail_amount: float | None = None,
        activation_price: float | None = None,
        time_in_force: TimeInForce | None = None,
        post_only: bool | None = None,
        reduce_only: bool | None = None,
        leverage: int | None = None,
        idempotency_key: str | None = None,
    ) -> builtins.list[Order]:
        """Places a paper order (`placeOrder`); returns the new order, or for an
        `oco` its limit order and then its stop order.

        `quantity` is in the market's base currency, a whole multiple of its
        `lot_size`; prices are on its tick (`quantity_from_amount` and
        `round_to_tick` help). A refusal raises
        `OrderRejectedError` with its `reason`. The request carries an
        `Idempotency-Key` (generated unless given), so a retry never places a
        second order; pass your own to retry safely across restarts.
        """
        response = self._client._request(
            "POST",
            f"{_account_path(account_id)}/orders",
            json=_order_body(
                market,
                side,
                type,
                quantity,
                price,
                stop_price,
                trail_amount,
                activation_price,
                time_in_force,
                post_only,
                reduce_only,
                leverage,
            ),
            idempotency_key=idempotency_key,
        )
        return parse_model(OrderPlacement, response).orders

    def get(self, account_id: str | UUID, order_id: str | UUID) -> Order:
        """One order, open or in the history (`getOrder`)."""
        return parse_model(Order, self._client._request("GET", _order_path(account_id, order_id)))

    def modify(
        self,
        account_id: str | UUID,
        order_id: str | UUID,
        *,
        price: float | None = None,
        stop_price: float | None = None,
        activation_price: float | None = None,
    ) -> Order:
        """Moves an open order to new prices, as dragging its line on the chart does
        (`modifyOrder`). Quantity, side and type cannot change."""
        response = self._client._request(
            "PATCH",
            _order_path(account_id, order_id),
            json=_modify_body(price, stop_price, activation_price),
        )
        return parse_model(Order, response)

    def cancel(self, account_id: str | UUID, order_id: str | UUID) -> builtins.list[Order]:
        """Cancels an open order and the other orders of its group (`cancelOrder`);
        returns the cancelled order first, then the others. Cancelling a cancelled
        order again returns it again."""
        response = self._client._request("DELETE", _order_path(account_id, order_id))
        return parse_model(CancelledOrders, response).orders


class Fills:
    """Fills: every order fills completely, in one fill."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(
        self,
        account_id: str | UUID,
        *,
        market: str | None = None,
        realized: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> SyncPage[Fill]:
        """Fills, newest first (`listFills`). With `realized=True` only the fills
        that reduced or closed a position, whatever they realized: the closing
        trades of the trade journal, a close at the entry price included."""
        response = self._client._request(
            "GET",
            f"{_account_path(account_id)}/fills",
            params=_fill_params(market, realized, limit, cursor),
        )
        page = parse_model(FillPage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                account_id, market=market, realized=realized, limit=limit, cursor=next_cursor
            ),
        )


class Trading:
    """Paper trading: play money at live prices; nothing reaches a broker
    (scopes `trading:read`, `trading:write`)."""

    def __init__(self, client: TesseractPro) -> None:
        self.accounts = TradingAccounts(client)
        self.positions = Positions(client)
        self.orders = Orders(client)
        self.fills = Fills(client)


class AsyncTradingAccounts:
    """Paper trading accounts and their balances."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(self) -> builtins.list[TradingAccount]:
        """The caller's paper trading accounts, newest first (`listTradingAccounts`)."""
        response = await self._client._request("GET", "/trading/accounts")
        return parse_model(TradingAccountList, response).data

    async def create(
        self,
        *,
        name: str,
        market_type: MarketType,
        initial_balance: float | None = None,
        idempotency_key: str | None = None,
    ) -> TradingAccount:
        """A new paper account with play money (`createTradingAccount`): `spot`
        trades at 1x, `futures` with leverage up to 100x. `initial_balance`
        defaults to 100000 USDT. The request carries an `Idempotency-Key`
        (generated unless given), so a retry never creates two accounts."""
        response = await self._client._request(
            "POST",
            "/trading/accounts",
            json=_account_body(name, market_type, initial_balance),
            idempotency_key=idempotency_key,
        )
        return parse_model(TradingAccount, response)

    async def get(self, account_id: str | UUID) -> TradingAccount:
        """One paper trading account (`getTradingAccount`)."""
        response = await self._client._request("GET", _account_path(account_id))
        return parse_model(TradingAccount, response)

    async def delete(self, account_id: str | UUID) -> None:
        """Removes the account with all its orders, positions and history; cannot be
        undone (`deleteTradingAccount`)."""
        await self._client._request("DELETE", _account_path(account_id))

    async def reset(
        self, account_id: str | UUID, *, idempotency_key: str | None = None
    ) -> TradingAccount:
        """Closes the positions, cancels the orders, clears the history and restores
        the initial balance; a liquidated account becomes active again
        (`resetTradingAccount`). Cannot be undone."""
        response = await self._client._request(
            "POST", f"{_account_path(account_id)}/reset", idempotency_key=idempotency_key
        )
        return parse_model(TradingAccount, response)

    async def balance(self, account_id: str | UUID) -> TradingBalance:
        """Available, locked and total at the latest price (`getTradingBalance`)."""
        response = await self._client._request("GET", f"{_account_path(account_id)}/balance")
        return parse_model(TradingBalance, response)


class AsyncPositions:
    """Open positions: one per market, with their stop loss and take profit."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(self, account_id: str | UUID) -> builtins.list[Position]:
        """The open positions at the latest price, ordered by market (`listPositions`)."""
        response = await self._client._request("GET", f"{_account_path(account_id)}/positions")
        return parse_model(PositionList, response).data

    async def get(self, account_id: str | UUID, market: str) -> Position:
        """The open position in one market (`getPosition`); `NotFoundError` when none."""
        response = await self._client._request("GET", _position_path(account_id, market))
        return parse_model(Position, response)

    async def update(
        self,
        account_id: str | UUID,
        market: str,
        *,
        stop_loss_price: float | NotGiven | None = NOT_GIVEN,
        take_profit_price: float | NotGiven | None = NOT_GIVEN,
    ) -> Position:
        """Sets, moves or removes the stop loss and the take profit (`updatePosition`).

        A price sets or moves one, `None` removes it, and one not passed keeps
        its order. Prices must be on the market's tick.
        """
        response = await self._client._request(
            "PATCH",
            _position_path(account_id, market),
            json=_protection_body(stop_loss_price, take_profit_price),
        )
        return parse_model(Position, response)

    async def close(
        self, account_id: str | UUID, market: str, *, idempotency_key: str | None = None
    ) -> Order:
        """Closes the whole position with a reduce-only market order
        (`closePosition`). It never opens the other side: a position that is
        already gone raises `NotFoundError`. Returns the closing order."""
        response = await self._client._request(
            "POST", f"{_position_path(account_id, market)}/close", idempotency_key=idempotency_key
        )
        return parse_model(Order, response)


class AsyncOrders:
    """Orders: place, move and cancel, open orders and history."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(
        self,
        account_id: str | UUID,
        *,
        state: OrderState | None = None,
        market: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> AsyncPage[Order]:
        """Open orders, oldest first (`state="open"`, the default), or the order
        history, most recently changed first (`state="closed"`) (`listOrders`)."""
        response = await self._client._request(
            "GET",
            f"{_account_path(account_id)}/orders",
            params=_order_params(state, market, limit, cursor),
        )
        page = parse_model(OrderPage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                account_id, state=state, market=market, limit=limit, cursor=next_cursor
            ),
        )

    async def place(
        self,
        account_id: str | UUID,
        *,
        market: str,
        side: OrderSide,
        type: OrderType,  # noqa: A002 - the API's field name
        quantity: float,
        price: float | None = None,
        stop_price: float | None = None,
        trail_amount: float | None = None,
        activation_price: float | None = None,
        time_in_force: TimeInForce | None = None,
        post_only: bool | None = None,
        reduce_only: bool | None = None,
        leverage: int | None = None,
        idempotency_key: str | None = None,
    ) -> builtins.list[Order]:
        """Places a paper order (`placeOrder`); returns the new order, or for an
        `oco` its limit order and then its stop order.

        `quantity` is in the market's base currency, a whole multiple of its
        `lot_size`; prices are on its tick (`quantity_from_amount` and
        `round_to_tick` help). A refusal raises
        `OrderRejectedError` with its `reason`. The request carries an
        `Idempotency-Key` (generated unless given), so a retry never places a
        second order; pass your own to retry safely across restarts.
        """
        response = await self._client._request(
            "POST",
            f"{_account_path(account_id)}/orders",
            json=_order_body(
                market,
                side,
                type,
                quantity,
                price,
                stop_price,
                trail_amount,
                activation_price,
                time_in_force,
                post_only,
                reduce_only,
                leverage,
            ),
            idempotency_key=idempotency_key,
        )
        return parse_model(OrderPlacement, response).orders

    async def get(self, account_id: str | UUID, order_id: str | UUID) -> Order:
        """One order, open or in the history (`getOrder`)."""
        response = await self._client._request("GET", _order_path(account_id, order_id))
        return parse_model(Order, response)

    async def modify(
        self,
        account_id: str | UUID,
        order_id: str | UUID,
        *,
        price: float | None = None,
        stop_price: float | None = None,
        activation_price: float | None = None,
    ) -> Order:
        """Moves an open order to new prices, as dragging its line on the chart does
        (`modifyOrder`). Quantity, side and type cannot change."""
        response = await self._client._request(
            "PATCH",
            _order_path(account_id, order_id),
            json=_modify_body(price, stop_price, activation_price),
        )
        return parse_model(Order, response)

    async def cancel(self, account_id: str | UUID, order_id: str | UUID) -> builtins.list[Order]:
        """Cancels an open order and the other orders of its group (`cancelOrder`);
        returns the cancelled order first, then the others. Cancelling a cancelled
        order again returns it again."""
        response = await self._client._request("DELETE", _order_path(account_id, order_id))
        return parse_model(CancelledOrders, response).orders


class AsyncFills:
    """Fills: every order fills completely, in one fill."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(
        self,
        account_id: str | UUID,
        *,
        market: str | None = None,
        realized: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> AsyncPage[Fill]:
        """Fills, newest first (`listFills`). With `realized=True` only the fills
        that reduced or closed a position, whatever they realized: the closing
        trades of the trade journal, a close at the entry price included."""
        response = await self._client._request(
            "GET",
            f"{_account_path(account_id)}/fills",
            params=_fill_params(market, realized, limit, cursor),
        )
        page = parse_model(FillPage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                account_id, market=market, realized=realized, limit=limit, cursor=next_cursor
            ),
        )


class AsyncTrading:
    """Paper trading: play money at live prices; nothing reaches a broker
    (scopes `trading:read`, `trading:write`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self.accounts = AsyncTradingAccounts(client)
        self.positions = AsyncPositions(client)
        self.orders = AsyncOrders(client)
        self.fills = AsyncFills(client)
