# Data quality report (M1)

Raw file: `orders.csv`, **340,249 rows**, 16 columns, 16 weeks from 3 Aug 2026. The raw file was never edited; all fixes are in `src/data_cleaning.py`.

## Summary: every issue, rows affected, detection, fix

| Issue | Rows affected | How it was detected | How it was corrected | Rows before | Rows after |
|---|---|---|---|---|---|
| Mixed UTC and IST timestamps | 102,224 | created_at ends with 'Z' only for source_system = legacy_pos | Added 5h30m to UTC rows so every timestamp is IST | 340,249 | 340,249 |
| City spelling variants | 102,359 | 13 distinct spellings for 4 cities (20,665 rows also had trailing spaces) | strip + lowercase + mapping dictionary | 340,249 | 340,249 |
| Duplicate order rows | 3,702 | order_id appears twice (1,133 exact copies; the rest differ only in city spelling or timestamp format) | Kept first row per order_id | 340,249 | 336,547 |
| Test orders | 900 | is_test = True / customer C_TEST_QA / order_id starts with 'T' | Removed (counted after de-duplication) | 336,547 | 335,647 |
| Refunds stored as negative rows | 10,005 | status = REFUNDED, gmv < 0, order_id ends with '-R' | Kept as separate rows (not counted as orders); linked to base order; night/day taken from base order | 335,647 | 335,647 |
| Cancelled orders | 8,661 | status = CANCELLED | Kept in table, excluded from delivered-order analysis | 335,647 | 335,647 |

## Row-count waterfall

| Step | Rows removed | Rows remaining |
|---|---|---|
| Raw | | 340,249 |
| Remove duplicate `order_id` rows | 3,702 | 336,547 |
| Remove test orders | 900 | 335,647 |
| **Cleaned table** | | **335,647** = 316,981 delivered + 10,005 refund rows + 8,661 cancelled |

Analysis uses the delivered rows only. Refund rows are kept as separate negative amounts and cancelled rows are excluded.

## 1. Duplicate order rows

- 3,702 extra rows: 3,702 `order_id`s each appear exactly twice.
- Only **1,133** are exact copies. The other 2,569 differ only in city spelling or timestamp format, so a plain `drop_duplicates()` would have missed them.
- 1,547 pairs are a `legacy_pos` (UTC) copy plus an `app` (IST) copy of the same order; 2,155 pairs come from the same system.
- After converting UTC to IST, **3,702 of 3,702** pairs have the identical timestamp, which confirms they are the same order.
- 17 of the pairs are test orders, so the count is 3,685 if test orders are removed first. We report 3,702 (de-duplicate the raw file first).

## 2. Mixed UTC and IST timestamps

- **102,224** rows end in `Z` (UTC); all of them come from `legacy_pos`. The other 238,025 (source `app`) are already IST.
- Fix: add 5h30m to the UTC rows before anything else. Night/day, week and the launch date all use the corrected time.
- Why it matters: filtering `>= 28 Sep` on the raw times keeps 186,694 rows; on corrected IST times it keeps 186,895. That is 201 orders on the launch boundary.
- Sanity check: after conversion the first order of the dataset is at 2026-08-03 06:00:31 IST (consistent with a 6 AM opening); without conversion it would have been at 2026-08-03 00:30:34.

## 3. City spellings

- 13 spellings for 4 real cities; 102,359 rows are not in the canonical spelling.
- 20,665 rows have a **trailing space** (`'bengaluru '`, `'hyderabad '`). A first mapping that ignored this left those rows unmapped; the unmapped-count check caught it.
- Fix: `strip()` + lowercase + a dictionary (bangalore/blr to Bengaluru, bombay to Mumbai, gurgaon to Gurugram, hyd to Hyderabad). After the fix 0 rows are unmapped and the order city equals the store city in every row.

| Raw spelling | Rows |
|---|---|
| 'Bengaluru' | 80,300 |
| 'Mumbai' | 72,839 |
| 'Gurugram' | 42,640 |
| 'Hyderabad' | 42,111 |
| 'Bombay' | 15,687 |
| 'mumbai' | 15,577 |
| 'bengaluru ' | 11,624 |
| 'Bangalore' | 11,578 |
| 'BLR' | 11,501 |
| 'Gurgaon' | 9,228 |
| 'gurugram' | 9,088 |
| 'hyderabad ' | 9,041 |
| 'Hyd' | 9,035 |

## 4. Refunds stored as negative rows

- 10,128 refund rows (`status = REFUNDED`, negative `gmv`, `order_id` ends in `-R`); 10,005 are unique and 123 are duplicated refund rows removed with the other duplicates.
- Each refund is 20% to 100% of the original order's GMV (mean 60%) and is posted exactly 6 hours after the order.
- The original order stays `DELIVERED`; the refund is an additional negative row. Net GMV = delivered GMV + refund rows. Refund rows are never counted as orders.
- **Labelling trap:** because a refund is posted 6 hours later, using its own timestamp would call 2,946 refund rows 'night'; using the original order gives the correct **1,357**. We link each refund to its order (`-R` removed) and use the order's time.

## 5. Test orders

- 917 raw rows: `is_test = True`, customer `C_TEST_QA`, `order_id` starting with `T`. 900 remain after de-duplication and were removed.

## 6. Other checks (no problem found)

- Nulls: `promo_code` 280,899, `delivered_minutes` 18,921. `promo_code` is empty when no promo was used. `delivered_minutes` is empty for cancelled and refund rows and for no delivered row, so these are not errors.
- Every `customer_id`, `store_id` and `rider_id` exists in its dimension table (except the test customer); rider city = store city = cleaned order city in all rows.
- Cancelled orders: 8,661 rows, excluded from delivered-order analysis.

## Validation after cleaning

`data_cleaning.py` stops with an error if any of these fail: `order_id` is unique; no test rows remain; every city is one of the 4 canonical names; every refund row has a matching original order; no night orders exist before launch.