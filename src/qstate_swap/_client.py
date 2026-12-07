from __future__ import annotations

import asyncio
import functools
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple, Union

DEFAULT_BASE_URL = "https://qstate.tensorust.com"
FEE_BPS = 85
_VERSION = "0.1.0"

Json = Dict[str, Any]
Amount = Union[int, str]
# transport(method, url, headers, body, timeout) -> (status, response bytes)
Transport = Callable[[str, str, Mapping[str, str], Optional[bytes], float], Tuple[int, bytes]]


class QstateSwapError(Exception):
    """The service refused the request or could not be reached. ``status`` is None for network errors."""

    def __init__(self, message: str, status: Optional[int] = None, body: Optional[Json] = None) -> None:
        super().__init__(message)
        self.status = status
        self.body = body or {}


class SanctionedAddress(QstateSwapError):
    """HTTP 451: an address in the request is on OFAC's SDN list. Nothing was prepared."""


class ApprovalRequired(QstateSwapError):
    """HTTP 403: the swap breaks its spending policy. ``approval`` holds the message the
    policy's approvers must sign (t-of-n hybrid ML-DSA + SLH-DSA) before a transaction is released."""

    @property
    def approval(self) -> Json:
        return self.body.get("approval") or {}


def _urllib_transport(method: str, url: str, headers: Mapping[str, str], body: Optional[bytes],
                      timeout: float) -> Tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=dict(headers), method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (https base URL)
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _amount(value: Optional[Amount]) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise TypeError("amounts are base units as int or str (use to_base_units for decimals)")
    s = str(value).strip()
    if not s.isdigit() or int(s) <= 0:
        raise ValueError(f"amount must be a positive integer in base units, got {value!r}")
    return s


def _clean(body: Mapping[str, Any]) -> Json:
    return {k: v for k, v in body.items() if v is not None}


class Swap:
    """Client for the qstate swap API.

    ``partner``: your project's partner id. Quotes and deposit addresses created with it credit up
    to half of the 0.85% fee to that partner (split in the transaction on KyberSwap and Relay,
    through the public ledger for other sources: ``Swap().partner_stats(id)``).
    """

    def __init__(self, partner: Optional[str] = None, base_url: str = DEFAULT_BASE_URL, timeout: float = 30.0,
                 transport: Optional[Transport] = None, user_agent: Optional[str] = None) -> None:
        self.partner = partner
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport or _urllib_transport
        self._ua = user_agent or f"qstate-swap-python/{_VERSION}"

    # -- plumbing -----------------------------------------------------------------------------
    def _call(self, method: str, path: str, body: Optional[Mapping[str, Any]] = None,
              query: Optional[Mapping[str, Any]] = None) -> Json:
        url = self.base_url + path
        q = _clean(query or {})
        if q:
            url += "?" + urllib.parse.urlencode(q)
        headers = {"accept": "application/json", "user-agent": self._ua}
        data = None
        if body is not None:
            headers["content-type"] = "application/json"
            data = json.dumps(_clean(body)).encode()
        try:
            status, raw = self._transport(method, url, headers, data, self.timeout)
        except OSError as e:  # URLError, timeouts, DNS
            raise QstateSwapError(f"qstate swap unreachable: {e}") from e
        try:
            payload = json.loads(raw.decode() or "{}") if raw else {}
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {"data": payload}
        if status >= 400:
            msg = payload.get("error") or payload.get("message") or f"HTTP {status}"
            if isinstance(msg, dict):
                msg = msg.get("message") or json.dumps(msg)
            if status == 451:
                raise SanctionedAddress(str(msg), status, payload)
            if status == 403 and payload.get("approval"):
                raise ApprovalRequired(str(msg), status, payload)
            raise QstateSwapError(str(msg), status, payload)
        return payload

    def _with_partner(self, body: Json, partner: Optional[str]) -> Json:
        p = partner if partner is not None else self.partner
        if p:
            body["partner"] = p
        return body

    # -- quotes ---------------------------------------------------------------------------------
    def quote(self, chain: str, sell_token: str, buy_token: str, sell_amount: Amount, taker: str, *,
              dest_chain: Optional[str] = None, recipient: Optional[str] = None,
              slippage_bps: Optional[int] = None, source: Optional[str] = None,
              policy_id: Optional[str] = None, approval: Optional[Json] = None,
              approvals: Optional[List[Json]] = None, partner: Optional[str] = None) -> Json:
        """Best-price quote and an unsigned transaction for ``taker`` to sign.

        Amounts are base units (wei, lamports, satoshis). ``source`` pins one route ("0x",
        "kyberswap", "velora", "cow", "jupiter", "relay", "lifi", "debridge", "thorchain");
        default compares them and keeps the best net output. The response carries ``transaction``
        (EVM ``to``/``data``/``value``), a Solana transaction, a CoW order or deposit instructions,
        plus ``fee``, ``allowance`` and ``disclosure``.
        """
        body = self._with_partner({
            "chain": chain, "sell_token": sell_token, "buy_token": buy_token,
            "sell_amount": _amount(sell_amount), "taker": taker, "dest_chain": dest_chain,
            "recipient": recipient, "slippage_bps": slippage_bps, "source": source,
            "policy_id": policy_id, "approval": approval, "approvals": approvals,
        }, partner)
        return self._call("POST", "/api/swap/quote", body)

    def price(self, chain: str, sell_token: str, buy_token: str, sell_amount: Amount, taker: str, *,
              dest_chain: Optional[str] = None, recipient: Optional[str] = None,
              slippage_bps: Optional[int] = None, source: Optional[str] = None,
              partner: Optional[str] = None) -> Json:
        """Same as :meth:`quote` but prices only: no transaction, nothing recorded."""
        body = self._with_partner({
            "chain": chain, "sell_token": sell_token, "buy_token": buy_token,
            "sell_amount": _amount(sell_amount), "taker": taker, "dest_chain": dest_chain,
            "recipient": recipient, "slippage_bps": slippage_bps, "source": source,
        }, partner)
        return self._call("POST", "/api/swap/quote", body, {"dry": 1})

    # -- deposit addresses ----------------------------------------------------------------------
    def deposit_address(self, chain: str, sell_token: str, buy_token: str, recipient: str, refund_to: str, *,
                        dest_chain: Optional[str] = None, sell_amount: Optional[Amount] = None,
                        buy_amount: Optional[Amount] = None, single_use: Optional[bool] = None,
                        partner: Optional[str] = None) -> Json:
        """An address that converts what is sent to it and delivers ``buy_token`` to ``recipient``.

        ``buy_amount`` (exact output) gives a single-use invoice address; ``sell_amount`` gives a
        reusable conversion address priced on that amount. Works from EVM chains, Solana, Bitcoin
        and Tron. Deposits that cannot be converted go back to ``refund_to``.
        """
        if (sell_amount is None) == (buy_amount is None):
            raise ValueError("pass exactly one of sell_amount (conversion address) or buy_amount (invoice address)")
        body = self._with_partner({
            "chain": chain, "sell_token": sell_token, "dest_chain": dest_chain, "buy_token": buy_token,
            "recipient": recipient, "refund_to": refund_to, "sell_amount": _amount(sell_amount),
            "buy_amount": _amount(buy_amount), "single_use": single_use,
        }, partner)
        return self._call("POST", "/api/swap/deposit", body)

    def deposit_status(self, address: str) -> Json:
        """Fills, refunds and the post-quantum receipt for a deposit address."""
        return self._call("GET", "/api/swap/deposit", query={"address": address})

    # -- receipts, policies, orders -------------------------------------------------------------
    def receipt(self, chain: str, *, tx_hash: Optional[str] = None, signature: Optional[str] = None,
                order_uid: Optional[str] = None, quote_id: Optional[str] = None) -> Json:
        """Free post-quantum (ML-DSA-87 + SLH-DSA) notary receipt of an executed swap, read from the chain."""
        if sum(x is not None for x in (tx_hash, signature, order_uid)) != 1:
            raise ValueError("pass exactly one of tx_hash (EVM), signature (Solana) or order_uid (CoW)")
        return self._call("POST", "/api/swap/receipt", {
            "chain": chain, "tx_hash": tx_hash, "signature": signature, "order_uid": order_uid, "quote_id": quote_id,
        })

    def create_policy(self, policy: Json, signatures: Optional[List[Json]] = None) -> Json:
        """Register a spending policy (approvers, threshold, per-swap/daily USD limits, chains, tokens, takers)."""
        return self._call("POST", "/api/swap/policy", {"policy": policy, "signatures": signatures})

    def get_policy(self, policy_id: str) -> Json:
        return self._call("GET", "/api/swap/policy", query={"id": policy_id})

    def cow_order(self, chain: str, order: Json, signature: str, from_address: str,
                  quote_id: Optional[str] = None) -> Json:
        """Submit a signed CoW Protocol order from a ``source="cow"`` quote."""
        return self._call("POST", "/api/swap/cow-order", {
            "chain": chain, "order": order, "signature": signature, "from": from_address, "quote_id": quote_id,
        })

    # -- service facts --------------------------------------------------------------------------
    def info(self) -> Json:
        """Fee, sources, chains, revenue-share terms."""
        return self._call("GET", "/api/swap")

    def sanctions(self) -> Json:
        """Version of the OFAC SDN list every request is screened against."""
        return self._call("GET", "/api/swap/sanctions")

    def partners(self) -> Json:
        return self._call("GET", "/api/swap/partners")

    def partner_stats(self, partner_id: Optional[str] = None) -> Json:
        """Volume, share paid in-transaction, ledger owed and payouts for a partner id."""
        pid = partner_id or self.partner
        if not pid:
            raise ValueError("partner id required")
        return self._call("GET", "/api/swap/partners", query={"id": pid})


class AsyncSwap:
    """Asyncio wrapper: every :class:`Swap` method, awaited in a worker thread."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._sync = Swap(*args, **kwargs)

    @property
    def partner(self) -> Optional[str]:
        return self._sync.partner

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._sync, name)
        if name.startswith("_") or not callable(attr):
            return attr

        @functools.wraps(attr)
        async def run(*args: Any, **kwargs: Any) -> Any:
            return await asyncio.to_thread(attr, *args, **kwargs)

        return run
