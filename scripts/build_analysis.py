#!/usr/bin/env python3
import os
from pathlib import Path

import duckdb
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")
matplotlib.use("Agg")
sns.set_theme(style="whitegrid")

ROOT = Path(__file__).resolve().parents[1]
DATA = str(ROOT.parents[0] / "events_dump" / "*.parquet")
OUT = ROOT / "outputs"
TB = OUT / "tables"
CH = OUT / "charts"
TB.mkdir(parents=True, exist_ok=True)
CH.mkdir(parents=True, exist_ok=True)

con = duckdb.connect()

con.execute(
    f"""
    CREATE OR REPLACE TEMP VIEW e AS
    SELECT
      user_id, session_id, event, event_ts, date_ist, time_ist, page_location, page_type, device,
      (list_filter(event_params, x -> x.key='source'))[1].value.string_value AS source,
      (list_filter(event_params, x -> x.key='medium'))[1].value.string_value AS medium,
      (list_filter(event_params, x -> x.key='campaign'))[1].value.string_value AS campaign,
      (list_filter(event_params, x -> x.key='transaction_id'))[1].value.string_value AS transaction_id,
      COALESCE(
        (list_filter(event_params, x -> x.key='value'))[1].value.double_value,
        (list_filter(event_params, x -> x.key='value'))[1].value.float_value,
        CAST((list_filter(event_params, x -> x.key='value'))[1].value.int_value AS DOUBLE),
        TRY_CAST((list_filter(event_params, x -> x.key='value'))[1].value.string_value AS DOUBLE)
      ) AS v
    FROM read_parquet('{DATA}')
    WHERE session_id IS NOT NULL AND user_id IS NOT NULL
    """
)

con.execute(
    """
    CREATE OR REPLACE TEMP VIEW s AS
    WITH r AS (
      SELECT
        session_id,
        arg_min(user_id, event_ts) AS user_id,
        arg_min(device, event_ts) FILTER (WHERE device IS NOT NULL AND device <> '') AS device,
        arg_min(page_location, event_ts) FILTER (WHERE page_location IS NOT NULL AND page_location <> '') AS landing_page,
        arg_min(page_type, event_ts) FILTER (WHERE page_type IS NOT NULL AND page_type <> '') AS landing_page_type,
        arg_min(source, event_ts) FILTER (WHERE event='session_start' AND source IS NOT NULL AND source <> '') AS source,
        arg_min(medium, event_ts) FILTER (WHERE event='session_start' AND medium IS NOT NULL AND medium <> '') AS medium,
        arg_min(campaign, event_ts) FILTER (WHERE event='session_start' AND campaign IS NOT NULL AND campaign <> '') AS campaign,
        MIN(date_ist) AS session_date,
        MIN(event_ts) AS session_start_ts
      FROM e
      GROUP BY 1
    )
    SELECT
      session_id,
      user_id,
      COALESCE(device, 'unknown') AS device,
      COALESCE(source, 'unknown') AS source,
      COALESCE(medium, 'unknown') AS medium,
      COALESCE(campaign, 'unknown') AS campaign,
      COALESCE(landing_page, 'unknown') AS landing_page,
      COALESCE(landing_page_type, 'unknown') AS landing_page_type,
      session_date,
      session_start_ts
    FROM r
    """
)

con.execute(
    """
    CREATE OR REPLACE TEMP VIEW f AS
    SELECT
      session_id,
      MAX(CASE WHEN event IN ('view_item', 'view_product_page_loaded') THEN 1 ELSE 0 END) AS product_view_flag,
      MIN(event_ts) FILTER (WHERE event IN ('view_item', 'view_product_page_loaded')) AS product_view_ts,
      MAX(CASE WHEN event IN ('add_to_cart', 'add_to_cart_custom_event') THEN 1 ELSE 0 END) AS add_to_cart_flag,
      MIN(event_ts) FILTER (WHERE event IN ('add_to_cart', 'add_to_cart_custom_event')) AS add_to_cart_ts,
      MAX(CASE WHEN event IN ('begin_checkout', 'gokwik_checkout_initiated') THEN 1 ELSE 0 END) AS begin_checkout_flag,
      MIN(event_ts) FILTER (WHERE event IN ('begin_checkout', 'gokwik_checkout_initiated')) AS begin_checkout_ts,
      MAX(CASE WHEN event='add_shipping_info' THEN 1 ELSE 0 END) AS add_shipping_info_flag,
      MIN(event_ts) FILTER (WHERE event='add_shipping_info') AS add_shipping_info_ts,
      MAX(CASE WHEN event='add_payment_info' THEN 1 ELSE 0 END) AS add_payment_info_flag,
      MIN(event_ts) FILTER (WHERE event='add_payment_info') AS add_payment_info_ts,
      MAX(CASE WHEN event='purchase' THEN 1 ELSE 0 END) AS purchase_flag,
      MIN(event_ts) FILTER (WHERE event='purchase') AS purchase_ts
    FROM e
    GROUP BY 1
    """
)

con.execute(
    """
    CREATE OR REPLACE TEMP VIEW pm AS
    WITH p AS (
      SELECT session_id, event_ts, transaction_id, v
      FROM e
      WHERE event='purchase'
    ),
    k AS (
      SELECT
        session_id,
        CASE
          WHEN transaction_id IS NULL OR transaction_id='' THEN CONCAT('__missing__', CAST(row_number() OVER (PARTITION BY session_id ORDER BY event_ts) AS VARCHAR))
          ELSE transaction_id
        END AS ord_key,
        v
      FROM p
    ),
    d AS (
      SELECT session_id, ord_key, MAX(COALESCE(v, 0.0)) AS ord_val
      FROM k
      GROUP BY 1, 2
    )
    SELECT
      session_id,
      COUNT(DISTINCT ord_key) AS orders,
      SUM(ord_val) AS revenue,
      CASE WHEN COUNT(DISTINCT ord_key)>0 THEN SUM(ord_val)/COUNT(DISTINCT ord_key) ELSE NULL END AS aov
    FROM d
    GROUP BY 1
    """
)

sf = con.execute(
    """
    SELECT
      s.session_id, s.user_id, s.device, s.source, s.medium, s.campaign, s.landing_page, s.landing_page_type,
      s.session_date, s.session_start_ts,
      COALESCE(f.product_view_flag,0) AS product_view_flag, f.product_view_ts,
      COALESCE(f.add_to_cart_flag,0) AS add_to_cart_flag, f.add_to_cart_ts,
      COALESCE(f.begin_checkout_flag,0) AS begin_checkout_flag, f.begin_checkout_ts,
      COALESCE(f.add_shipping_info_flag,0) AS add_shipping_info_flag, f.add_shipping_info_ts,
      COALESCE(f.add_payment_info_flag,0) AS add_payment_info_flag, f.add_payment_info_ts,
      COALESCE(f.purchase_flag,0) AS purchase_flag, f.purchase_ts,
      COALESCE(pm.orders,0) AS orders,
      COALESCE(pm.revenue,0.0) AS revenue,
      CASE WHEN COALESCE(pm.orders,0)>0 THEN COALESCE(pm.revenue,0.0)/pm.orders ELSE NULL END AS aov
    FROM s
    LEFT JOIN f USING (session_id)
    LEFT JOIN pm USING (session_id)
    """
).fetchdf()

sf.to_csv(OUT / "session_funnel.csv", index=False)

kpi = pd.DataFrame(
    [
        {
            "sessions": int(sf["session_id"].nunique()),
            "users": int(sf["user_id"].nunique()),
            "product_view_rate": float(sf["product_view_flag"].mean()),
            "add_to_cart_rate": float(sf["add_to_cart_flag"].mean()),
            "checkout_start_rate": float(sf["begin_checkout_flag"].mean()),
            "purchase_cvr": float(sf["purchase_flag"].mean()),
            "revenue": float(sf["revenue"].sum()),
            "orders": float(sf["orders"].sum()),
        }
    ]
)
kpi["aov"] = kpi["revenue"] / kpi["orders"].replace({0: pd.NA})
kpi.to_csv(TB / "monthly_kpis.csv", index=False)

funnel = pd.DataFrame(
    [("Session", len(sf), 1.0), ("Product View", sf["product_view_flag"].sum(), sf["product_view_flag"].mean()), ("Add to Cart", sf["add_to_cart_flag"].sum(), sf["add_to_cart_flag"].mean()), ("Begin Checkout", sf["begin_checkout_flag"].sum(), sf["begin_checkout_flag"].mean()), ("Purchase", sf["purchase_flag"].sum(), sf["purchase_flag"].mean())],
    columns=["step", "sessions", "session_rate"],
)
funnel.to_csv(TB / "funnel_overall.csv", index=False)
pd.DataFrame([("View -> ATC", sf.loc[sf.product_view_flag == 1, "add_to_cart_flag"].mean()), ("ATC -> Checkout", sf.loc[sf.add_to_cart_flag == 1, "begin_checkout_flag"].mean()), ("Checkout -> Purchase", sf.loc[sf.begin_checkout_flag == 1, "purchase_flag"].mean())], columns=["transition", "conversion"]).to_csv(TB / "step_transitions.csv", index=False)

def cut(df, key):
    return df.groupby(key, as_index=False).agg(sessions=("session_id", "nunique"), purchase_cvr=("purchase_flag", "mean"), view_rate=("product_view_flag", "mean"), atc_rate=("add_to_cart_flag", "mean"), checkout_rate=("begin_checkout_flag", "mean"), revenue=("revenue", "sum")).sort_values("sessions", ascending=False)

dev = cut(sf, "device")
dev.to_csv(TB / "cut_device.csv", index=False)
sf["source_medium"] = sf["source"].astype(str) + " / " + sf["medium"].astype(str)
src = cut(sf, "source_medium")
src.to_csv(TB / "cut_source_medium.csv", index=False)
dn = sf.groupby("session_date", as_index=False).agg(sessions=("session_id", "nunique"), source_unknown=("source", lambda x: (x == "unknown").mean()), medium_unknown=("medium", lambda x: (x == "unknown").mean()))

qa_dup = con.execute(
    """
    WITH p AS (
      SELECT
        transaction_id,
        COUNT(*) AS purchase_rows,
        COUNT(DISTINCT session_id) AS sessions,
        SUM(COALESCE(v,0)) AS raw_value_sum
      FROM e
      WHERE event='purchase' AND transaction_id IS NOT NULL AND transaction_id<>''
      GROUP BY 1
    )
    SELECT *
    FROM p
    WHERE purchase_rows > 1
    ORDER BY purchase_rows DESC, raw_value_sum DESC
    """
).fetchdf()
qa_dup.to_csv(TB / "qa_duplicate_transaction_ids.csv", index=False)

qa_p_wo_chk = sf[(sf["purchase_flag"] == 1) & (sf["begin_checkout_flag"] == 0)]
qa_p_wo_chk[["session_id", "user_id", "session_date", "source", "medium", "orders", "revenue"]].to_csv(TB / "qa_purchase_without_checkout.csv", index=False)

t = sf.copy()
t["period"] = t["session_date"].apply(lambda d: "First Half (Dec 1-15)" if d.day <= 15 else "Second Half (Dec 16-31)")
pc = (
    t.groupby("period", as_index=False)
    .agg(
        sessions=("session_id", "nunique"),
        users=("user_id", "nunique"),
        product_view_rate=("product_view_flag", "mean"),
        add_to_cart_rate=("add_to_cart_flag", "mean"),
        checkout_start_rate=("begin_checkout_flag", "mean"),
        purchase_cvr=("purchase_flag", "mean"),
        revenue=("revenue", "sum"),
        orders=("orders", "sum"),
    )
)
pc["aov"] = pc["revenue"] / pc["orders"].replace({0: pd.NA})
pc.to_csv(TB / "driver_first_half_vs_second_half.csv", index=False)

fig, ax = plt.subplots(figsize=(8, 4.5))
sns.barplot(data=funnel.iloc[1:], x="step", y="session_rate", ax=ax, color="#2f6f9f")
ax.set_title("Overall Funnel Conversion (Session Rate)"); ax.set_xlabel(""); ax.set_ylabel("Rate"); ax.set_ylim(0, 1)
for i, r in enumerate(funnel.iloc[1:]["session_rate"]):
    ax.text(i, r + 0.01, f"{r:.1%}", ha="center", fontsize=9)
fig.tight_layout(); fig.savefig(CH / "01_overall_funnel.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 4.5))
d6 = dev.head(6)
sns.barplot(data=d6, x="device", y="purchase_cvr", ax=ax, color="#c7682e")
ax.set_title("Purchase CVR by Device"); ax.set_xlabel("Device"); ax.set_ylabel("Purchase CVR"); ax.set_ylim(0, max(0.01, d6["purchase_cvr"].max() * 1.2))
for i, r in enumerate(d6["purchase_cvr"]):
    ax.text(i, r + 0.0008, f"{r:.2%}", ha="center", fontsize=9)
fig.tight_layout(); fig.savefig(CH / "02_device_purchase_cvr.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(10, 5))
s10 = src.head(10).sort_values("purchase_cvr", ascending=False)
sns.barplot(data=s10, x="purchase_cvr", y="source_medium", ax=ax, color="#4c9a68")
ax.set_title("Purchase CVR by Top Source/Medium (by sessions)"); ax.set_xlabel("Purchase CVR"); ax.set_ylabel("Source / Medium")
for i, (_, row) in enumerate(s10.iterrows()):
    ax.text(row["purchase_cvr"] + 0.0006, i, f"{row['purchase_cvr']:.2%} | {int(row['sessions']):,} sessions", va="center", fontsize=8)
fig.tight_layout(); fig.savefig(CH / "03_source_medium_cvr.png", dpi=160); plt.close(fig)

p2 = pc.melt(
    id_vars=["period"],
    value_vars=["product_view_rate", "add_to_cart_rate", "checkout_start_rate", "purchase_cvr"],
    var_name="metric",
    value_name="rate",
)
fig, ax = plt.subplots(figsize=(9, 5))
sns.barplot(data=p2, x="metric", y="rate", hue="period", ax=ax)
ax.set_title("Driver Cut: First Half vs Second Half"); ax.set_xlabel(""); ax.set_ylabel("Rate"); ax.set_ylim(0, 1); ax.tick_params(axis="x", rotation=20)
fig.tight_layout(); fig.savefig(CH / "04_driver_first_vs_second_half.png", dpi=160); plt.close(fig)

pd.DataFrame(
    [
        {"check": "Duplicate transaction_id in purchase", "result": int(len(qa_dup)), "notes": "transaction_id values with purchase_rows > 1"},
        {"check": "Purchase sessions without checkout start", "result": int(len(qa_p_wo_chk)), "notes": "purchase_flag=1 and begin_checkout_flag=0"},
        {"check": "Avg unknown source share", "result": float(dn["source_unknown"].mean()), "notes": "daily average unknown share across sessions"},
        {"check": "Avg unknown medium share", "result": float(dn["medium_unknown"].mean()), "notes": "daily average unknown share across sessions"},
    ]
).to_csv(TB / "qa_summary.csv", index=False)
dn.to_csv(TB / "qa_daily_null_spikes.csv", index=False)

print("Built outputs:")
print(f"- {OUT / 'session_funnel.csv'}")
print(f"- {TB}")
print(f"- {CH}")
