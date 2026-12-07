"""Against the live service. Runs only with QSTATE_SWAP_LIVE=1 (CI's live job sets it)."""
from __future__ import annotations

import os

import pytest

from qstate_swap import FEE_BPS, USDC, SanctionedAddress, Swap

pytestmark = pytest.mark.skipif(os.environ.get("QSTATE_SWAP_LIVE") != "1", reason="set QSTATE_SWAP_LIVE=1")

TAKER = "0x1111111111111111111111111111111111111112"
# Lazarus Group address on OFAC's SDN list (Digital Currency Address - ETH).
SDN = "0x098B716B8Aaf21512996dC57EB0615e2383E2f96"


def test_info_states_fee():
    info = Swap().info()
    assert info["fee"]["bps"] == FEE_BPS


def test_base_price_itemises_fee():
    q = Swap().price("base", "native", USDC["base"], 10**16, TAKER)
    assert q["dry"] is True and q["transaction"] is None
    assert q["fee"]["bps"] == FEE_BPS and int(q["buy"]["amount"]) > 0
    assert "0.85%" in q["disclosure"]


def test_solana_price():
    q = Swap().price("solana", "native", USDC["solana"], 10**8, "5xot9PVkphiX2adznghwrAuxGs2zeWisNSxMW6hU6Hkj")
    assert q["fee"]["bps"] == FEE_BPS and int(q["buy"]["amount"]) > 0


def test_sdn_taker_is_refused():
    with pytest.raises(SanctionedAddress):
        Swap().price("ethereum", "native", USDC["ethereum"], 10**16, SDN)
