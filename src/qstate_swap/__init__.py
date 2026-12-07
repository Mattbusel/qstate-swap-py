"""Python client for qstate swap (https://qstate.tensorust.com/#swap).

Best-price swap quotes and unsigned transactions across EVM chains, Solana and cross-chain routes
(including native BTC and Tron), deposit addresses that convert whatever arrives, and post-quantum
receipts for executed swaps. The service never holds funds: you sign with your own wallet.

Tensorust LLC charges a 0.85% integrator fee through each aggregator's own fee parameter. It is
already deducted from every quoted output and itemised in ``quote["fee"]``. A project that passes
its ``partner`` id receives up to half of that fee on the swaps it sends.

    >>> from qstate_swap import Swap
    >>> swap = Swap(partner="my-project")
    >>> q = swap.price(chain="base", sell_token="native", buy_token=USDC["base"],
    ...                sell_amount=10**16, taker="0x...")
    >>> q["buy"]["amount"], q["fee"]["percent"]

No dependencies outside the standard library.
"""
from __future__ import annotations

from ._client import (
    DEFAULT_BASE_URL,
    FEE_BPS,
    ApprovalRequired,
    AsyncSwap,
    QstateSwapError,
    SanctionedAddress,
    Swap,
)
from ._units import NATIVE, USDC, USDT, from_base_units, to_base_units

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_BASE_URL",
    "FEE_BPS",
    "NATIVE",
    "USDC",
    "USDT",
    "ApprovalRequired",
    "AsyncSwap",
    "QstateSwapError",
    "SanctionedAddress",
    "Swap",
    "__version__",
    "from_base_units",
    "to_base_units",
]
