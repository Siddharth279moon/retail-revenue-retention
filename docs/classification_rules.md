# Transaction classification evidence and rules

The categories are implemented in `sql/transformations/02_classified.sql` after source selection. Every canonical line keeps separate flags for C-prefixed invoice, negative quantity, missing customer ID, and excess exact duplicate rank. The primary category is mutually exclusive and follows this order:

1. Missing essential invoice, stock code, quantity, price, or timestamp: `unresolved`.
2. Zero signed line amount: `zero_value`.
3. An exact mapped non-merchandise code: `non_merchandise_adjustment`.
4. Negative price, missing description, or a gift voucher/test code: `unresolved`.
5. C-prefixed invoice with negative quantity and positive price: `merchandise_credit`.
6. Other positive quantity and positive price: `merchandise_purchase`.
7. Negative quantity and positive price without C prefix: `other_negative_adjustment`.
8. Anything remaining: `unresolved`.

The named non-merchandise codes were inspected in the canonical source: `POST` and `DOT` denote postage, `C2` carriage, `D` discount, `M` manual entries, `S` samples, `BANK CHARGES`, `AMAZONFEE`, `B` bad debt, `CRUK` commission, and `ADJUST`/`ADJUST2` named adjustments. Their amounts remain visible separately from merchandise sales and credits. For example, canonical `POST` has 2,079 nonzero lines and £110,430.41 signed amount; `DOT` has 1,418 and £309,844.10; `B` has six and −£147,614.08. A single C-prefixed line has positive quantity: invoice `C496350`, code `M`, description `Manual`, quantity 1, price 373.57. Its mapped manual role takes precedence over merchandise credit.

All 3,393 canonical negative-quantity lines without a C prefix have zero price. They are `zero_value`, including descriptions such as `given away` and blank stock descriptions. They provide no evidence of a monetary customer refund. Five negative-price lines use code `B` and describe bad-debt adjustments. Voucher codes beginning `gift_` and test codes beginning `TEST` remain `unresolved` when nonzero; 92 canonical rows fall in that category, with £1,890.11 signed amount. Voucher issuance is not assumed to be merchandise sales.

Alphanumeric codes are not automatically excluded. Examples `15056BL` (`EDWARDIAN PARASOL BLACK`) and `DCGS0058` (`MISO PRETTY GUM`) remain eligible when their line values and other fields satisfy the purchase or credit rule. `PADS` describes cushion pads and is not treated as a charge merely because its code is unusual.

The canonical source has 11,812 excess exact duplicate occurrences in 11,001 full-row groups. Examples include invoice `555524`, stock code `22698`, description `PINK REGENCY TEACUP AND SAUCER`, quantity 1, price 2.95 appearing 20 times, and stock code `22697` on the same invoice appearing 12 times. Such repetition may represent genuine repeated lines. The primary views retain it; [duplicate sensitivity](../reports/duplicate_sensitivity.md) reports the result under an alternative assumption.

There are 235,287 canonical lines without customer IDs. Their financial amounts remain in the merchandise and adjustment summaries. Customer analysis requires an identified ID and therefore has a smaller population. There are no invoice numbers associated with multiple identified customers. Eighty-three invoice numbers span two line timestamps, at most nine minutes apart and never crossing a day. The invoice summary uses invoice number as its key and exposes first and last timestamps instead of splitting those invoices or hiding the variation. Product descriptions vary for 2,848 stock codes, and countries vary for 13 identified customers. Reference views retain all variants; dimensions do not choose an arbitrary label or country.

These are transaction labels for this analytical policy. A C prefix supports a cancellation or credit interpretation, but the dataset does not establish cash refunded, goods physically returned, accounting recognition, or the original sale being reversed. `Manual`, voucher, and zero-value lines may need finer business mapping later. No uncertain amount is silently forced into merchandise sales.
