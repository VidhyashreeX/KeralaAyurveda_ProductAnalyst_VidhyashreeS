# Kerala Ayurveda Assignment

## What's in this folder
- `analysis_notebook.ipynb`: quick notebook to view outputs
- `scripts/build_analysis.py`: main script
- `outputs/session_funnel.csv`: final session-level table
- `outputs/tables/*.csv`: extra cuts and QA tables
- `outputs/charts/*.png`: charts used in memo
- `memo.md`: summary notes

## Run steps
1. Make env (if needed):
   - `python3 -m venv .venv`
   - `.venv/bin/pip install duckdb pyarrow pandas matplotlib seaborn jupyter nbformat`
2. Run:
   - `.venv/bin/python KeralaAyurveda_ProductAnalyst_Vidya/scripts/build_analysis.py`
3. Optional notebook:
   - `.venv/bin/jupyter notebook KeralaAyurveda_ProductAnalyst_Vidya/analysis_notebook.ipynb`

## Assumptions used
- 1 row = 1 session (`session_id`)
- funnel events:
  - product view: `view_item` or `view_product_page_loaded`
  - add to cart: `add_to_cart` or `add_to_cart_custom_event`
  - checkout start: `begin_checkout` or `gokwik_checkout_initiated`
  - shipping: `add_shipping_info`
  - payment: `add_payment_info`
  - purchase: `purchase`
- source/medium/campaign from `session_start` params
- landing page = first non-empty `page_location`
- order key = `transaction_id`; if missing then fallback key (`__missing__<n>`)

## QA checks
- duplicate `transaction_id`
- purchase without checkout-start
- unknown source/medium by day

## Limits
- only session funnel analysis (no item-level view)
- unknown attribution kept as `unknown`
