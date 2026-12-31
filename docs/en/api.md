[nalogx](../../README.en.md) · [Русский](../ru/api.md)

# API reference

Use `await` for requests and `async for` with `iter_incomes`. Responses preserve API field names and use `Decimal` for fractional numbers.

| Call | Result or action |
| --- | --- |
| `api.profile()`, `api.taxes()` | A dictionary of profile details or tax accruals |
| `api.payment_types()` | A list of dictionaries with payment details |
| `api.incomes(start=…, end=…, offset=0, limit=50)` | A page with `content` and `hasMore`, newest first |
| `api.iter_incomes(start=…, end=…, limit=50)` | An async iterator over records. Dates are optional and use UTC offsets |
| `api.receipt(tax_id, receipt_id)` | Receipt data for the seller’s tax ID and receipt ID |
| `api.cancel_receipt(receipt_id, Reason.ERROR)` | Cancels an erroneous receipt. For a refund, use `Reason.REFUND` from `nalogx` |
| `api.create_invoice(items, phone=…, bank=…, buyer=…)` | Creates an invoice. Provide the recipient’s phone in `7XXXXXXXXXX` format and the bank name. Returns a dictionary with `id`, preserving the original `invoiceId` field when present |
| `api.invoice(invoice_id)` | Fetch invoice details and status by ID |
| `api.approve_invoice(invoice_id)` | Marks an invoice as paid |
| `api.cancel_invoice(invoice_id)` | Cancels an invoice |

If the list changes while it is being paged, the offset may shift. The iterator
raises `ProtocolError` if it receives a page again or `currentOffset`
does not match. For exports, fix the end of the date range and compare IDs.

## Items

`Item(name, price, quantity=1)` represents one line on a receipt or invoice.

- Names must contain 3 to 256 UTF-16 units after trimming.
- Prices start at one kopeck and allow up to 18 digits before the decimal point. Pass rubles as a string, integer or `Decimal`. Floats and fractions of a kopeck are rejected.
- Quantity is a positive integer. Use `item.total` for the total in rubles, exact to the kopeck.

## Receipts

Use `await api.create_receipt(items, buyer=buyer, payment="WIRE")` to register income. It returns the receipt ID. Omit the buyer for an individual. Use a 10-digit INN for a Russian company, 12 digits for a sole proprietor or `Buyer("Example", foreign=True)` for a foreign company. Only the INN format is checked.

Payment defaults to `CASH`. Pass a timezone-aware `sold_at` to override the local time of the process. `print_url(tax_id, receipt_id)` builds a link locally. Keep it out of logs because it contains both IDs.
For example, `sold_at=datetime.fromisoformat("2026-01-01T00:30:00+03:00")` preserves the Moscow date and time even on a UTC host.
