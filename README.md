# qstate-swap

Python client for [qstate swap](https://qstate.tensorust.com/#swap): best-price swap quotes and unsigned transactions across 8 EVM chains, Solana, Bitcoin and Tron.

- Compares 0x, KyberSwap, Velora, CoW, Jupiter, Relay, LI.FI, deBridge and THORChain per trade.
- Returns an unsigned transaction. You sign with your own wallet; nothing is held.
- Deposit addresses: send BTC, ETH, SOL or TRC-20 USDT, receive another coin on another chain.
- Screens every address against OFAC's SDN list (HTTP 451 for a listed address).
- Free post-quantum (ML-DSA-87 + SLH-DSA) receipt for every executed swap.
- No dependencies outside the standard library. Python 3.9+.

## Install

```bash
pip install "git+https://github.com/Mattbusel/qstate-swap-py"
```

## Use

```python
from qstate_swap import Swap, USDC, NATIVE

swap = Swap(partner="your-project")
q = swap.quote("base", NATIVE["base"], USDC["base"], sell_amount=10**16, taker="0xYourWallet")
q["buy"]["amount"], q["fee"]["percent"], q["transaction"]   # sign and send q["transaction"]

swap.receipt("base", tx_hash="0x...", quote_id=q["quote_id"])  # post-quantum receipt
```

Convert incoming BTC to USDC on Arbitrum:

```python
d = swap.deposit_address("bitcoin", "BTC", USDC["arbitrum"], recipient="0xMerchant",
                         refund_to="bc1q...", dest_chain="arbitrum", buy_amount=100_000_000)
d["deposit"]["address"]
swap.deposit_status(d["deposit"]["address"])
```

`AsyncSwap` has the same methods for asyncio code. Command line: `qstate-swap price --chain base --sell native --buy 0x8335... --amount 10000000000000000 --taker 0x...`.

## Fee and revenue share

0.85% of each swap, charged through the aggregator's own fee parameter and already deducted from every quoted output (`quote["fee"]`, `quote["disclosure"]`). Pass `partner="<id>"` and your project receives up to half of it: split inside the transaction on KyberSwap and Relay, through a public ledger for the other sources (`swap.partner_stats("<id>")`). Partner ids: mattbusel@tensorust.com.

MIT. Tensorust LLC.
