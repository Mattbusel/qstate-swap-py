"""``qstate-swap`` command line: price, quote, deposit status, partner stats, service info."""
from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import QstateSwapError, Swap, __version__


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="qstate-swap", description="qstate swap client (amounts in base units)")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--partner", help="partner id for the revenue share")
    p.add_argument("--base-url", default=None)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="fee, sources, chains")
    for name in ("price", "quote"):
        s = sub.add_parser(name, help="dry price only" if name == "price" else "quote + unsigned transaction")
        s.add_argument("--chain", required=True)
        s.add_argument("--sell", required=True, help="token address or 'native'")
        s.add_argument("--buy", required=True)
        s.add_argument("--amount", required=True, help="sell amount in base units")
        s.add_argument("--taker", required=True)
        s.add_argument("--dest-chain")
        s.add_argument("--recipient")
        s.add_argument("--slippage-bps", type=int)
        s.add_argument("--source")
    st = sub.add_parser("deposit-status", help="fills and receipt of a deposit address")
    st.add_argument("address")
    ps = sub.add_parser("partner", help="partner volume and share")
    ps.add_argument("id", nargs="?")
    a = p.parse_args(argv)

    kw = {"partner": a.partner}
    if a.base_url:
        kw["base_url"] = a.base_url
    swap = Swap(**kw)
    try:
        if a.cmd == "info":
            out = swap.info()
        elif a.cmd in ("price", "quote"):
            fn = swap.price if a.cmd == "price" else swap.quote
            out = fn(a.chain, a.sell, a.buy, a.amount, a.taker, dest_chain=a.dest_chain, recipient=a.recipient,
                     slippage_bps=a.slippage_bps, source=a.source)
        elif a.cmd == "deposit-status":
            out = swap.deposit_status(a.address)
        else:
            out = swap.partner_stats(a.id)
    except (QstateSwapError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    json.dump(out, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
