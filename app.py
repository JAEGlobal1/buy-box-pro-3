
import streamlit as st
import pandas as pd
import math
from datetime import datetime

st.set_page_config(page_title="Buy Box Pro™ (Personal)", layout="centered")

st.title("Buy Box Pro™ (Personal)")
st.caption("Cash-flow first. Conservative. Private decision engine (not financial advice).")

# -----------------------------
# Helpers
# -----------------------------
def pmt(rate_m: float, nper: int, pv: float) -> float:
    """Excel-like PMT (positive payment)."""
    if nper <= 0:
        return 0.0
    if rate_m == 0:
        return pv / nper
    return pv * (rate_m * (1 + rate_m) ** nper) / ((1 + rate_m) ** nper - 1)

def score_cashflow_per_door(x: float) -> int:
    if x >= 300: return 30
    if x >= 200: return 22
    if x >= 100: return 12
    return 0

def score_dscr(x: float) -> int:
    if x >= 1.25: return 20
    if x >= 1.15: return 14
    if x >= 1.05: return 6
    return 0

def score_grm(x: float) -> int:
    if x <= 8.5: return 15
    if x <= 9.5: return 10
    if x <= 10.5: return 5
    return 0

def score_expense_ratio(x: float) -> int:
    if x <= 0.35: return 10
    if x <= 0.40: return 7
    if x <= 0.45: return 3
    return 0

def score_financing(dp: float) -> int:
    if dp >= 0.25: return 10
    if dp >= 0.20: return 6
    return 0

def fmt_money(x: float) -> str:
    return f"${x:,.0f}"

def init_state():
    if "portfolio" not in st.session_state:
        st.session_state.portfolio = []  # list[dict]
    if "goal_monthly" not in st.session_state:
        st.session_state.goal_monthly = 10000.0
    if "goal_timeline_years" not in st.session_state:
        st.session_state.goal_timeline_years = 5
    if "goal_name" not in st.session_state:
        st.session_state.goal_name = "Replace earned income"
    if "goal_buffer_pct" not in st.session_state:
        st.session_state.goal_buffer_pct = 0.25  # +25% buffer (optional)

init_state()

# -----------------------------
# Goal Setup (Personal)
# -----------------------------
with st.expander("Goal Setup (Personal)", expanded=False):
    presets = {
        "Cover basic living expenses": (6000, 5),
        "Replace earned income": (10000, 5),
        "Financial independence (+25% buffer)": (10000, 7),
        "Conservative retirement income": (8000, 7),
        "Legacy / surplus income": (15000, 10),
    }
    preset = st.selectbox("Goal preset (optional)", ["(custom)"] + list(presets.keys()), index=0)
    if preset != "(custom)":
        st.session_state.goal_name = preset
        st.session_state.goal_monthly = float(presets[preset][0])
        st.session_state.goal_timeline_years = int(presets[preset][1])

    st.session_state.goal_name = st.text_input("Goal name", st.session_state.goal_name)
    st.session_state.goal_monthly = st.number_input("Target passive income (monthly $)", min_value=0.0, value=float(st.session_state.goal_monthly), step=500.0)
    st.session_state.goal_timeline_years = st.number_input("Timeline (years, optional)", min_value=1, max_value=30, value=int(st.session_state.goal_timeline_years), step=1)

    st.session_state.goal_buffer_pct = st.slider(
        "Conservative buffer (optional)", 0.0, 0.50, float(st.session_state.goal_buffer_pct), step=0.05,
        help="Adds a buffer to your goal for safety. Example: 25% buffer makes $10k goal behave like $12.5k."
    )

effective_goal_monthly = st.session_state.goal_monthly * (1 + st.session_state.goal_buffer_pct)

# -----------------------------
# Deal Inputs
# -----------------------------
with st.expander("Deal Inputs", expanded=True):
    address = st.text_input("Address", "280 N Center St, Waterloo, IN 46793")
    property_type = st.selectbox("Property Type", ["SFH", "Multifamily"], index=1)
    units = st.number_input("Units", min_value=1, max_value=200, value=2, step=1)

    list_price = st.number_input("List Price ($)", min_value=0.0, value=180000.0, step=1000.0, format="%.0f")
    use_default_offer = st.checkbox("Use default offer (85% of list)", value=True, help="Your default discipline rule.")
    offer_price = (list_price * 0.85) if use_default_offer else st.number_input(
        "Offer Price ($)", min_value=0.0, value=float(list_price * 0.85), step=1000.0, format="%.0f"
    )

    down_payment_pct = st.number_input("Down Payment (%)", min_value=0.0, max_value=100.0, value=25.0, step=1.0) / 100.0
    rate = st.number_input("Interest Rate (APR %)", min_value=0.0, max_value=25.0, value=6.5, step=0.1) / 100.0
    term_years = st.number_input("Term (years)", min_value=1, max_value=40, value=30, step=1)

    rent_per_unit = st.number_input("Underwritten Rent per Unit (Monthly $)", min_value=0.0, value=1300.0, step=50.0)
    vacancy_pct = st.number_input("Vacancy (%)", min_value=0.0, max_value=50.0, value=8.0, step=0.5) / 100.0

    taxes_annual = st.number_input("Taxes (Annual $)", min_value=0.0, value=2400.0, step=100.0)
    insurance_annual = st.number_input("Insurance (Annual $)", min_value=0.0, value=1200.0, step=100.0)

    repairs_pct = st.number_input("Repairs (% of EGI)", min_value=0.0, max_value=30.0, value=8.0, step=0.5) / 100.0
    mgmt_pct = st.number_input("Management (% of EGI)", min_value=0.0, max_value=30.0, value=8.0, step=0.5) / 100.0
    capex_pct = st.number_input("CapEx Reserve (% of EGI)", min_value=0.0, max_value=30.0, value=5.0, step=0.5) / 100.0

    utilities_annual = st.number_input("Utilities (Annual $)", min_value=0.0, value=0.0, step=100.0)
    other_opex_annual = st.number_input("Other OpEx (Annual $)", min_value=0.0, value=0.0, step=100.0)

with st.expander("Market & Risk Inputs", expanded=False):
    market_stability = st.slider("Market Stability Score (0–10)", 0, 10, 10)
    override_fin_risk = st.checkbox("Override Financing Risk Score?")
    fin_risk_score = st.slider("Financing Risk Score (0–10)", 0, 10, 10) if override_fin_risk else None

# -----------------------------
# Cash Flow Engine (uses OFFER price for underwriting)
# -----------------------------
gross_rent_annual = units * rent_per_unit * 12
vacancy_loss = gross_rent_annual * vacancy_pct
egi = gross_rent_annual - vacancy_loss

repairs = egi * repairs_pct
mgmt = egi * mgmt_pct
capex = egi * capex_pct

opex = taxes_annual + insurance_annual + repairs + mgmt + capex + utilities_annual + other_opex_annual
noi = egi - opex

loan_amount = offer_price * (1 - down_payment_pct)
monthly_pi = pmt(rate/12, int(term_years*12), loan_amount)
debt_service_annual = monthly_pi * 12

cashflow_annual = noi - debt_service_annual
cashflow_monthly = cashflow_annual / 12
cashflow_per_door_monthly = cashflow_monthly / units

cash_invested = offer_price * down_payment_pct
coc = (cashflow_annual / cash_invested) if cash_invested > 0 else 0.0
dscr = (noi / debt_service_annual) if debt_service_annual > 0 else 0.0
grm = (offer_price / gross_rent_annual) if gross_rent_annual > 0 else 0.0
expense_ratio = (opex / egi) if egi > 0 else 0.0

# Stress test: rent -10%, opex +10%, rate +1%
stress_rent = gross_rent_annual * 0.90
stress_egi = stress_rent * (1 - vacancy_pct)
stress_opex = opex * 1.10
stress_noi = stress_egi - stress_opex
stress_monthly_pi = pmt((rate + 0.01)/12, int(term_years*12), loan_amount)
stress_ds_annual = stress_monthly_pi * 12
stress_cf_annual = stress_noi - stress_ds_annual
stress_pass = stress_cf_annual > 0

# -----------------------------
# Scorecard
# -----------------------------
s1 = score_cashflow_per_door(cashflow_per_door_monthly)
s2 = score_dscr(dscr)
s3 = score_grm(grm)
s4 = score_expense_ratio(expense_ratio)
s5 = int(market_stability)
s6 = int(fin_risk_score) if fin_risk_score is not None else score_financing(down_payment_pct)
s7 = 5 if stress_pass else 0
total_score = s1+s2+s3+s4+s5+s6+s7

# Decision gates
auto_fail_reason = None
if dscr < 1.05:
    auto_fail_reason = "FAIL (DSCR < 1.05)"
elif cashflow_monthly < 0:
    auto_fail_reason = "FAIL (Negative cash flow)"

if auto_fail_reason:
    decision = auto_fail_reason
else:
    if property_type == "SFH":
        if (total_score >= 85) and (dscr >= 1.15) and (coc >= 0.06) and (cashflow_monthly >= 250) and stress_pass:
            decision = "PROCEED"
        else:
            decision = "RENEGOTIATE / VERIFY"
    else:
        if (total_score >= 80) and (dscr >= 1.20) and (coc >= 0.08) and (cashflow_per_door_monthly >= 300) and stress_pass:
            decision = "PROCEED"
        else:
            decision = "RENEGOTIATE / VERIFY"

# -----------------------------
# Outputs
# -----------------------------
st.subheader("Key Outputs")
k1, k2, k3 = st.columns(3)
k1.metric("Monthly Cash Flow", fmt_money(cashflow_monthly))
k2.metric("DSCR", f"{dscr:.2f}")
k3.metric("Cash-on-Cash", f"{coc*100:.1f}%")

k4, k5, k6 = st.columns(3)
k4.metric("GRM", f"{grm:.2f}")
k5.metric("Expense Ratio", f"{expense_ratio*100:.1f}%")
k6.metric("Stress Test", "PASS" if stress_pass else "FAIL")

st.subheader("Buy Box Pro™ Score")
st.metric("Total Score (0–100)", f"{total_score:.0f}",
          help="Weights: CF(30), DSCR(20), GRM(15), OpEx(10), Market(10), Financing(10), Stress(5).")
if decision == "PROCEED":
    st.success(f"Decision: {decision}")
elif decision.startswith("FAIL"):
    st.error(f"Decision: {decision}")
else:
    st.warning(f"Decision: {decision}")

# -----------------------------
# Goal Progress + Portfolio
# -----------------------------
st.subheader("Goal Progress")
st.caption(f"Goal: {st.session_state.goal_name} • Target (with buffer): {fmt_money(effective_goal_monthly)}/mo")

portfolio_df = pd.DataFrame(st.session_state.portfolio) if st.session_state.portfolio else pd.DataFrame(columns=[
    "date","address","property_type","units","list_price","offer_price","rent_per_unit","cashflow_monthly","cashflow_per_door",
    "dscr","coc","grm","score","decision","status"
])

qualifying_statuses = {"Acquired", "Stabilized"}
qual_df = portfolio_df[portfolio_df["status"].isin(qualifying_statuses)] if not portfolio_df.empty else portfolio_df

current_passive_monthly = float(qual_df["cashflow_monthly"].sum()) if not qual_df.empty else 0.0
remaining = max(effective_goal_monthly - current_passive_monthly, 0.0)
progress = 0.0 if effective_goal_monthly <= 0 else min(current_passive_monthly / effective_goal_monthly, 1.0)

st.progress(progress)
c1, c2, c3 = st.columns(3)
c1.metric("Current qualifying passive income", fmt_money(current_passive_monthly))
c2.metric("Remaining to goal", fmt_money(remaining))
c3.metric("Progress", f"{progress*100:.0f}%")

st.caption(f"This deal's underwritten cash flow impact: {fmt_money(cashflow_monthly)}/mo (per door: {fmt_money(cashflow_per_door_monthly)}/mo)")

avg_qual = float(qual_df["cashflow_monthly"].mean()) if not qual_df.empty else (cashflow_monthly if cashflow_monthly > 0 else 0.0)
est_deals_remaining = math.inf if avg_qual <= 0 else math.ceil(remaining / avg_qual)

if est_deals_remaining != math.inf:
    st.info(f"Estimated deals remaining at average cash flow: **{est_deals_remaining}**")
else:
    st.info("Estimated deals remaining: add at least one acquired/stabilized deal with positive cash flow to calculate.")

with st.expander("Portfolio Tracking", expanded=False):
    left, right = st.columns([2,1])
    with left:
        status = st.selectbox("Deal status", ["Analyzed", "Under Contract", "Acquired", "Stabilized"], index=0,
                              help="Only Acquired/Stabilized deals count toward goal progress.")
    with right:
        if st.button("Add / Update this deal"):
            record = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "address": address,
                "property_type": property_type,
                "units": int(units),
                "list_price": float(list_price),
                "offer_price": float(offer_price),
                "rent_per_unit": float(rent_per_unit),
                "cashflow_monthly": float(cashflow_monthly),
                "cashflow_per_door": float(cashflow_per_door_monthly),
                "dscr": float(dscr),
                "coc": float(coc),
                "grm": float(grm),
                "score": float(total_score),
                "decision": decision,
                "status": status,
            }
            updated = False
            for i, rec in enumerate(st.session_state.portfolio):
                if rec.get("address") == address:
                    st.session_state.portfolio[i] = record
                    updated = True
                    break
            if not updated:
                st.session_state.portfolio.append(record)
            st.success("Saved to portfolio.")

    st.markdown("### Portfolio Deals")
    if portfolio_df.empty:
        st.write("No deals saved yet.")
    else:
        st.dataframe(portfolio_df.sort_values(by=["date","address"], ascending=[False,True]), use_container_width=True)

    st.markdown("### Import / Export")
    export_df = portfolio_df.copy()
    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button("Download portfolio CSV", data=csv_bytes, file_name="buy_box_pro_portfolio.csv", mime="text/csv")

    up = st.file_uploader("Upload a previously exported portfolio CSV", type=["csv"])
    if up is not None:
        try:
            imp = pd.read_csv(up)
            required_cols = set(export_df.columns)
            if not required_cols.issubset(set(imp.columns)):
                st.error("CSV missing required columns. Please upload a CSV exported from Buy Box Pro™.")
            else:
                st.session_state.portfolio = imp.to_dict(orient="records")
                st.success("Portfolio imported.")
        except Exception as e:
            st.error(f"Could not import CSV: {e}")

# -----------------------------
# LOI Generator (only when PROCEED)
# -----------------------------
st.subheader("LOI")
if decision != "PROCEED":
    st.info("LOI generation is disabled unless the deal is **PROCEED** (discipline gate).")
else:
    st.success("Deal is PROCEED — LOI generator enabled.")

    buyer_name = "James Eurton"
    buyer_entity = "JAE Global Corp., LLC"
    buyer_address = "99-969 Aiea Heights Dr, Unit T, Aiea, HI 96701"
    buyer_email = "jim@jaeglobalcorp.com"
    buyer_web = "jaeglobalcorp.com"

    today = datetime.now().strftime("%B %d, %Y")
    loi_text = f"""LETTER OF INTENT TO PURCHASE REAL PROPERTY

Date: {today}

Buyer:
{buyer_name}
{buyer_entity}
{buyer_address}
Email: {buyer_email}
Website: {buyer_web}

Property Address:
{address}

1. Purchase Price
Buyer proposes to purchase the above-referenced property for: ${offer_price:,.0f}

2. Earnest Money Deposit
Buyer shall deposit $500 earnest money with escrow/title within 3 business days of mutual acceptance.

3. Due Diligence / Inspection Period
Buyer shall have 14 calendar days from acceptance to conduct inspections, investigations, and financial verification, including:
- Rent roll and lease verification
- Operating expense verification
- Utility responsibility confirmation
- Property condition inspections

Buyer may cancel during this period with a full refund of earnest money.

4. Financing
This purchase is subject to Buyer obtaining financing acceptable to Buyer in Buyer’s sole discretion.
Proof of funds and/or pre-qualification letter shall be provided after seller acceptance, upon request during the due diligence period.

5. Closing
Closing shall occur within 60 days of mutual acceptance, subject to extensions reasonably required by lender or title.

6. Assignment
This agreement may not be assigned without Seller’s prior written consent.

7. Condition of Property
Property shall be delivered free of liens, with clear and marketable title, subject only to standard permitted exceptions.

8. Non-Binding Nature
This Letter of Intent is non-binding and intended solely as an expression of Buyer’s intent to negotiate a formal purchase agreement.

Buyer:

______________________________
{buyer_name}
{buyer_entity}

Disclaimer:
This analysis tool is for personal educational and decision-support purposes only. It does not constitute financial, legal, or investment advice.
"""
    st.text_area("Copy/paste LOI text", value=loi_text, height=420)
    st.download_button("Download LOI (TXT)", data=loi_text.encode("utf-8"), file_name="BuyBoxPro_LOI.txt", mime="text/plain")

with st.expander("Detailed Breakdown", expanded=False):
    df = pd.DataFrame([
        ["Address", address],
        ["Property Type", property_type],
        ["Units", units],
        ["List Price", list_price],
        ["Offer Price (underwriting)", offer_price],
        ["Down Payment %", down_payment_pct],
        ["Interest Rate", rate],
        ["Term (years)", term_years],
        ["Rent/unit (monthly)", rent_per_unit],
        ["EGI (annual)", egi],
        ["OpEx (annual)", opex],
        ["NOI (annual)", noi],
        ["Debt Service (annual)", debt_service_annual],
        ["Cash Flow (annual)", cashflow_annual],
        ["Cash Flow (monthly)", cashflow_monthly],
        ["Cash Flow/door (monthly)", cashflow_per_door_monthly],
        ["Cash Invested", cash_invested],
        ["CoC", coc],
        ["DSCR", dscr],
        ["GRM", grm],
        ["Stress CF (annual)", stress_cf_annual],
        ["Stress Test", "PASS" if stress_pass else "FAIL"],
        ["Score", total_score],
        ["Decision", decision],
    ], columns=["Item","Value"])
    st.dataframe(df, use_container_width=True)

st.caption("Disclaimer: For personal educational and decision-support purposes only. Not financial/legal/investment advice.")
