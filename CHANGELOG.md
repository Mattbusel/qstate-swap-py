# Changelog

## 0.1.0

- `Swap` and `AsyncSwap`: `quote`, `price` (dry), `deposit_address`, `deposit_status`, `receipt`, `create_policy`,
  `get_policy`, `cow_order`, `info`, `sanctions`, `partners`, `partner_stats`.
- `partner` on the client or per call for the revenue share.
- Errors: `SanctionedAddress` (451), `ApprovalRequired` (403 with the approval message), `QstateSwapError`.
- `NATIVE`, `USDC`, `USDT` token ids per chain; `to_base_units`, `from_base_units`.
- `qstate-swap` command line.
