from __future__ import annotations

import asyncio
import json
from decimal import Decimal

import pytest

from qstate_swap import (
    USDC,
    ApprovalRequired,
    AsyncSwap,
    QstateSwapError,
    SanctionedAddress,
    Swap,
    from_base_units,
    to_base_units,
)
from qstate_swap.__main__ import main

TAKER = "0x1111111111111111111111111111111111111112"


class Recorder:
    def __init__(self, status=200, payload=None, raise_exc=None):
        self.status, self.payload, self.raise_exc = status, payload or {}, raise_exc
        self.calls = []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append({"method": method, "url": url, "headers": dict(headers),
                           "body": json.loads(body) if body else None, "timeout": timeout})
        if self.raise_exc:
            raise self.raise_exc
        return self.status, json.dumps(self.payload).encode()


def test_price_is_dry_and_carries_partner():
    t = Recorder(payload={"dry": True, "fee": {"bps": 85}})
    out = Swap(partner="acme", transport=t).price("base", "native", USDC["base"], 10**16, TAKER)
    assert out["fee"]["bps"] == 85
    call = t.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://qstate.tensorust.com/api/swap/quote?dry=1"
    assert call["body"] == {"chain": "base", "sell_token": "native", "buy_token": USDC["base"],
                            "sell_amount": "10000000000000000", "taker": TAKER, "partner": "acme"}
    assert call["headers"]["user-agent"].startswith("qstate-swap-python/")


def test_quote_omits_unset_fields_and_partner_override():
    t = Recorder(payload={"transaction": {"to": "0xabc"}})
    Swap(partner="acme", transport=t).quote("base", "native", USDC["base"], "5", TAKER, slippage_bps=30,
                                             partner="other")
    body = t.calls[0]["body"]
    assert t.calls[0]["url"].endswith("/api/swap/quote")
    assert body["partner"] == "other" and body["slippage_bps"] == 30
    assert "recipient" not in body and "policy_id" not in body


def test_no_partner_by_default():
    t = Recorder()
    Swap(transport=t).price("base", "native", USDC["base"], 1, TAKER)
    assert "partner" not in t.calls[0]["body"]


@pytest.mark.parametrize("bad", [0, -1, "1.5", "abc", 1.5, True, ""])
def test_amount_must_be_positive_base_units(bad):
    with pytest.raises((ValueError, TypeError)):
        Swap(transport=Recorder()).price("base", "native", USDC["base"], bad, TAKER)


def test_sanctioned_address_raises_451():
    t = Recorder(status=451, payload={"error": "taker is on the OFAC SDN list"})
    with pytest.raises(SanctionedAddress) as e:
        Swap(transport=t).quote("ethereum", "native", USDC["ethereum"], 1, TAKER)
    assert e.value.status == 451 and "SDN" in str(e.value)


def test_policy_breach_raises_approval_required():
    t = Recorder(status=403, payload={"error": "policy needs 2 of 3 approvals",
                                      "approval": {"message": "qstate-swap-approval/v1 ...", "threshold": 2}})
    with pytest.raises(ApprovalRequired) as e:
        Swap(transport=t).quote("base", "native", USDC["base"], 1, TAKER, policy_id="pol_1")
    assert e.value.approval["threshold"] == 2


def test_other_errors_and_nested_error_objects():
    t = Recorder(status=400, payload={"error": {"message": "buy_token must be a 0x token address"}})
    with pytest.raises(QstateSwapError, match="buy_token"):
        Swap(transport=t).quote("base", "native", "USDC", 1, TAKER)


def test_network_error_is_wrapped():
    t = Recorder(raise_exc=OSError("connection refused"))
    with pytest.raises(QstateSwapError) as e:
        Swap(transport=t).info()
    assert e.value.status is None


def test_deposit_address_needs_exactly_one_amount():
    s = Swap(transport=Recorder())
    with pytest.raises(ValueError):
        s.deposit_address("bitcoin", "BTC", USDC["arbitrum"], "0xabc", "bc1q", dest_chain="arbitrum")
    with pytest.raises(ValueError):
        s.deposit_address("bitcoin", "BTC", USDC["arbitrum"], "0xabc", "bc1q", sell_amount=1, buy_amount=1)


def test_deposit_address_body():
    t = Recorder(status=201, payload={"deposit": {"address": "bc1qdeposit"}})
    out = Swap(partner="shop", transport=t).deposit_address(
        "bitcoin", "BTC", USDC["arbitrum"], "0xmerchant", "bc1qrefund", dest_chain="arbitrum", buy_amount=100_000_000)
    assert out["deposit"]["address"] == "bc1qdeposit"
    assert t.calls[0]["body"] == {"chain": "bitcoin", "sell_token": "BTC", "dest_chain": "arbitrum",
                                  "buy_token": USDC["arbitrum"], "recipient": "0xmerchant",
                                  "refund_to": "bc1qrefund", "buy_amount": "100000000", "partner": "shop"}


def test_get_endpoints_encode_query():
    t = Recorder()
    s = Swap(transport=t, base_url="https://example.test/")
    s.deposit_status("TEGL fk")
    s.partner_stats("shkeeper")
    s.get_policy("pol_1")
    assert [c["url"] for c in t.calls] == [
        "https://example.test/api/swap/deposit?address=TEGL+fk",
        "https://example.test/api/swap/partners?id=shkeeper",
        "https://example.test/api/swap/policy?id=pol_1",
    ]
    assert all(c["body"] is None and c["method"] == "GET" for c in t.calls)


def test_receipt_needs_one_reference():
    s = Swap(transport=Recorder())
    with pytest.raises(ValueError):
        s.receipt("base")
    with pytest.raises(ValueError):
        s.receipt("base", tx_hash="0x1", signature="sig")


def test_partner_stats_needs_id():
    with pytest.raises(ValueError):
        Swap(transport=Recorder()).partner_stats()


def test_async_wrapper():
    t = Recorder(payload={"fee": {"bps": 85}})
    out = asyncio.run(AsyncSwap(partner="acme", transport=t).price("base", "native", USDC["base"], 1, TAKER))
    assert out["fee"]["bps"] == 85 and t.calls[0]["body"]["partner"] == "acme"


def test_units():
    assert to_base_units("1.5", 6) == "1500000"
    assert to_base_units(Decimal("0.01"), 18) == "10000000000000000"
    assert from_base_units("1500000", 6) == Decimal("1.5")
    with pytest.raises(ValueError):
        to_base_units("0.0000001", 6)
    with pytest.raises(ValueError):
        to_base_units(0, 6)


def test_cli_reports_errors(capsys, monkeypatch):
    def boom(self, *a, **k):
        raise QstateSwapError("nope", 400)
    monkeypatch.setattr(Swap, "info", boom)
    assert main(["info"]) == 1
    assert "nope" in capsys.readouterr().err
