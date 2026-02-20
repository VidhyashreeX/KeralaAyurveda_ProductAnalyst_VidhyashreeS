# Kerala Ayurveda Funnel Notes (Dec 2025)

## 1) Quick monthly numbers
Date range: Dec 1 to Dec 31, 2025 (IST)

- sessions: 442,524
- users: 337,472
- product view rate: 74.21%
- add to cart rate: 8.43%
- checkout start rate: 4.45%
- purchase CVR: 1.97%
- revenue: INR 5,483,167.51
- orders: 8,871
- AOV: INR 618.10

Transition rates:
- View -> ATC: 10.94%
- ATC -> Checkout: 45.79%
- Checkout -> Purchase: 43.84%

Main drop is from product view to add-to-cart.

## 2) Where it looks good / bad

Device cut:
- mobile has most traffic (402,464 sessions) and CVR 1.99%
- desktop CVR is lower (1.80%) and product view rate is much lower than mobile
- tablet is small and weak

Source-medium cut:
- google/cpc is biggest volume and CVR 1.88%
- facebook/cpc CVR 1.89%
- google/organic CVR 1.10% (lower than paid)
- unknown/unknown is still big volume, so attribution is not fully clean

Smaller but high CVR:
- skendra/affiliate ~9.01%
- Limechat/Internal Channel ~9.38%

## 3) First half vs second half of month

Dec 1-15 vs Dec 16-31:
- sessions: 234,534 -> 207,990 (down)
- purchase CVR: 1.82% -> 2.13% (up)
- revenue: INR 2.71M -> INR 2.77M (slightly up)
- AOV: INR 623.33 -> INR 613.05 (slightly down)

So traffic dropped, but conversion improved and made up for it.

## 4) QA checks
- duplicate transaction IDs in purchase: 1
- purchase sessions without checkout start: 72
- avg unknown source share: 13.50%
- avg unknown medium share: 13.57%
- unknown attribution spike around Dec 16-17
- event order issue found in 2 sessions (purchase before checkout)
- add-to-cart without product-view event in 1,397 sessions

Tracking is usable but needs cleanup for attribution + checkout events.

## 5) Next actions
1. Work on View -> ATC step first (highest traffic leakage).
2. Fix unknown attribution tracking (UTM persistence, session_start params).
3. Tighten checkout and purchase event instrumentation + dedupe guard on transaction_id.
