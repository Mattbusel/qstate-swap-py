"""Amount conversion and the token ids most integrations need."""
from __future__ import annotations

from decimal import Decimal
from typing import Union

Number = Union[int, str, Decimal, float]

# Token id for the chain's own coin, as the service expects it.
NATIVE = {
    "ethereum": "native",
    "base": "native",
    "arbitrum": "native",
    "optimism": "native",
    "polygon": "native",
    "bsc": "native",
    "avalanche": "native",
    "linea": "native",
    "solana": "native",
    "bitcoin": "BTC",
    "tron": "TRX",
}

# Native USDC per chain (Circle-issued contracts / mints).
USDC = {
    "ethereum": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "base": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    "arbitrum": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
    "optimism": "0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85",
    "polygon": "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359",
    "bsc": "0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d",
    "avalanche": "0xB97EF9Ef8734C71904D8002F8b6Bc66Dd9c48a6E",
    "solana": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    "tron": "TEkxiTehnzSmSe2XqrBj4w32RUN966rdz8",
}

USDT = {
    "ethereum": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "arbitrum": "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9",
    "optimism": "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58",
    "polygon": "0xc2132D05D31c914a87C6611C10748AEb04B58e8F",
    "bsc": "0x55d398326f99059fF775485246999027B3197955",
    "avalanche": "0x9702230A8Ea53601f5cD2dc00fDBc13d4dF4A8c7",
    "solana": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
    "tron": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
}


def to_base_units(amount: Number, decimals: int) -> str:
    """``to_base_units("1.5", 6) == "1500000"``. Rejects zero, negatives and sub-unit dust."""
    value = Decimal(str(amount))
    if value <= 0:
        raise ValueError("amount must be positive")
    scaled = value.scaleb(decimals)
    if scaled != scaled.to_integral_value():
        raise ValueError(f"{amount} has more than {decimals} decimals")
    return str(int(scaled))


def from_base_units(amount: Union[int, str], decimals: int) -> Decimal:
    """``from_base_units("1500000", 6) == Decimal("1.5")``."""
    return Decimal(int(amount)).scaleb(-decimals).normalize()
