import os
import json
import random
from datetime import datetime, timedelta
from faker import Faker
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from pydantic import BaseModel, Field
from typing import List, Optional

fake = Faker()
Faker.seed(42)
random.seed(42)

CLIENTS_DIR = "data/clients"

class Holding(BaseModel):
    symbol: str
    name: str
    shares: float
    price: float
    value: float

class Account(BaseModel):
    account_id: str
    account_type: str
    holdings: List[Holding]
    total_value: float

class Household(BaseModel):
    id: str
    name: str
    age: int
    spouse: Optional[str]
    dependents: int
    employer: str
    address: str
    risk_tolerance: str
    aum: float
    account_types: List[str]
    last_meeting_date: str
    portfolio: dict
    target_withdrawal_rate: float

def generate_household_data(index: int) -> Household:
    h_id = f"H{index:03d}"
    names = ["Johnson Family", "Chen Family", "Williams Family", "Taylor Family",
             "Brown Family", "Davis Family", "Hernandez Family", "Baker Family"]
    name = names[index]

    last_meeting_days_ago = random.randint(30, 300)
    if index == 0:
        last_meeting_days_ago = 200  # Johnson > 6 months ago

    last_meeting_date = (datetime.now() - timedelta(days=last_meeting_days_ago)).strftime("%Y-%m-%d")

    if index < 3:
        aum = random.uniform(1100000, 5000000)
    elif index < 5:
        aum = random.uniform(500000, 1000000)
    else:
        aum = random.uniform(100000, 450000)

    risk_tolerances = ["Conservative", "Moderate", "Aggressive"]
    risk = random.choice(risk_tolerances)

    portfolios = {
        "Conservative": {"stocks": 0.3, "bonds": 0.7, "cash": 0.0},
        "Moderate": {"stocks": 0.6, "bonds": 0.3, "cash": 0.1},
        "Aggressive": {"stocks": 0.8, "bonds": 0.2, "cash": 0.0}
    }

    return Household(
        id=h_id, name=name, age=random.randint(35, 75),
        spouse=fake.first_name() if random.random() > 0.2 else None,
        dependents=random.randint(0, 3), employer=fake.company(),
        address=fake.address().replace("\n", ", "), risk_tolerance=risk,
        aum=round(aum, 2),
        account_types=["Brokerage", "IRA", "401k"][:random.randint(1, 3)],
        last_meeting_date=last_meeting_date,
        portfolio=portfolios[risk], target_withdrawal_rate=0.045
    )

def create_pdf_statement(household: Household, date_str: str, file_path: str):
    c = canvas.Canvas(file_path, pagesize=letter)
    width, height = letter

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, f"Account Statement: {household.name}")
    c.setFont("Helvetica", 11)
    c.drawString(50, height - 72, f"Date: {date_str}   |   Household ID: {household.id}   |   Advisor: LedgerMind Wealth")
    c.drawString(50, height - 90, f"Risk Profile: {household.risk_tolerance}   |   Accounts: {', '.join(household.account_types)}")

    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, height - 120, "Holdings Summary (as of statement date):")

    stocks_all = [
        ("AAPL", "Apple Inc.", "Technology"),
        ("MSFT", "Microsoft Corp.", "Technology"),
        ("GOOGL", "Alphabet Inc.", "Communication Services"),
        ("AMZN", "Amazon.com Inc.", "Consumer Discretionary"),
        ("TSLA", "Tesla Inc.", "Consumer Discretionary"),
        ("V", "Visa Inc.", "Financials"),
        ("JPM", "JPMorgan Chase & Co.", "Financials"),
        ("VTI", "Vanguard Total Stock Market ETF", "Broad Market ETF"),
        ("BND", "Vanguard Total Bond Market ETF", "Fixed Income"),
        ("GLD", "SPDR Gold Trust", "Commodities"),
    ]

    y = height - 145
    c.setFont("Helvetica", 10)
    c.drawString(50, y, "Symbol    Name                                  Sector                    Value ($)      % of Portfolio")
    y -= 5
    c.line(50, y, width - 50, y)
    y -= 15

    total_val = 0.0
    holdings = []

    if household.id == "H000":
        # H000 has concentration risk: AAPL at ~25%
        aapl_val = household.aum * 0.25
        vti_val = household.aum * 0.50
        bnd_val = household.aum * 0.20
        cash_val = household.aum * 0.05
        holdings = [
            ("AAPL", "Apple Inc.", "Technology", aapl_val),
            ("VTI", "Vanguard Total Stock Market ETF", "Broad Market ETF", vti_val),
            ("BND", "Vanguard Total Bond Market ETF", "Fixed Income", bnd_val),
        ]
        total_val = aapl_val + vti_val + bnd_val + cash_val
    elif household.id == "H002":
        # H002 also has TSLA concentration >20%
        tsla_val = household.aum * 0.22
        rem = household.aum - tsla_val
        others = [("AMZN", "Amazon.com Inc.", "Consumer Discretionary"),
                  ("V", "Visa Inc.", "Financials"),
                  ("GOOGL", "Alphabet Inc.", "Communication Services"),
                  ("MSFT", "Microsoft Corp.", "Technology")]
        holdings = [("TSLA", "Tesla Inc.", "Consumer Discretionary", tsla_val)]
        per = rem / len(others)
        for sym, name, sector in others:
            v = per * random.uniform(0.85, 1.15)
            holdings.append((sym, name, sector, v))
        total_val = sum(h[3] for h in holdings)
    else:
        num_h = random.randint(4, 7)
        selected = random.sample(stocks_all, num_h)
        base = household.aum / num_h
        for sym, name, sector in selected:
            v = base * random.uniform(0.75, 1.25)
            holdings.append((sym, name, sector, v))
        total_val = sum(h[3] for h in holdings)

    c.setFont("Helvetica", 9)
    for sym, name, sector, val in holdings:
        pct = (val / total_val) * 100 if total_val > 0 else 0
        line = f"{sym:<9} {name:<38} {sector:<25} ${val:>12,.2f}   {pct:>5.1f}%"
        c.drawString(50, y, line)
        y -= 16
        if pct > 15:
            c.setFont("Helvetica-Bold", 9)
            c.drawString(70, y, f"  *** CONCENTRATION ALERT: {sym} represents {pct:.1f}% of portfolio — exceeds 15% threshold ***")
            c.setFont("Helvetica", 9)
            y -= 16

    # Cash
    cash_val = max(0, total_val * random.uniform(0.02, 0.08))
    pct_cash = (cash_val / (total_val + cash_val)) * 100
    c.drawString(50, y, f"{'CASH':<9} {'Cash & Equivalents':<38} {'Money Market':<25} ${cash_val:>12,.2f}   {pct_cash:>5.1f}%")
    y -= 16
    total_val += cash_val

    y -= 10
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, f"Total Portfolio Value: ${total_val:,.2f}")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Target Asset Allocation — Stocks: {household.portfolio['stocks']*100:.0f}%  |  Bonds: {household.portfolio['bonds']*100:.0f}%  |  Cash: {household.portfolio['cash']*100:.0f}%")
    y -= 16
    c.drawString(50, y, f"Target Withdrawal Rate: {household.target_withdrawal_rate*100:.1f}%  |  Risk Tolerance: {household.risk_tolerance}")
    y -= 30

    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "Portfolio Risk Metrics:")
    y -= 16
    c.setFont("Helvetica", 10)
    max_pct = max((h[3] / total_val * 100) for h in holdings) if holdings else 0
    c.drawString(50, y, f"  Largest Single Position: {max_pct:.1f}% of total holdings")
    y -= 14
    c.drawString(50, y, f"  Number of Positions: {len(holdings)+1} (including cash)")
    y -= 14
    num_concentrated = sum(1 for h in holdings if (h[3]/total_val*100) > 15)
    if num_concentrated > 0:
        c.drawString(50, y, f"  Positions exceeding 15% concentration threshold: {num_concentrated}")
        y -= 14
        c.drawString(50, y, "  RISK FLAG: Portfolio has concentration risk in one or more positions.")
        y -= 14

    c.showPage()
    c.save()


def create_tax_return(household: Household, year: int, file_path: str):
    c = canvas.Canvas(file_path, pagesize=letter)
    width, height = letter

    c.setFont("Helvetica-Bold", 18)
    c.drawString(180, height - 50, f"Form 1040 — U.S. Individual Income Tax Return {year}")
    c.setFont("Helvetica", 10)

    agi = household.aum * 0.15 * random.uniform(0.5, 1.5)
    wages = agi * random.uniform(0.6, 0.9)
    div_income = agi * random.uniform(0.05, 0.15)
    cap_gains = agi - wages - div_income
    std_ded = 27700 if household.spouse else 13850
    taxable_income = max(0, agi - std_ded)
    fed_tax = taxable_income * 0.22  # approximate
    state_tax = taxable_income * 0.05
    refund = fed_tax * random.uniform(-0.15, 0.3)

    y = height - 90
    fields = [
        ("Taxpayer Name:", household.name),
        ("Address:", household.address),
        ("Filing Status:", "Married Filing Jointly" if household.spouse else "Single"),
        ("Dependents:", str(household.dependents)),
        ("", ""),
        ("INCOME", ""),
        ("Line 1 — Wages, salaries, tips:", f"${wages:,.2f}"),
        ("Line 3b — Ordinary dividends:", f"${div_income:,.2f}"),
        ("Line 7 — Capital gain or loss:", f"${cap_gains:,.2f}"),
        ("Line 11 — Adjusted Gross Income (AGI):", f"${agi:,.2f}"),
        ("", ""),
        ("DEDUCTIONS", ""),
        ("Line 12 — Standard deduction:", f"${std_ded:,.2f}"),
        ("Line 15 — Taxable income:", f"${taxable_income:,.2f}"),
        ("", ""),
        ("TAX AND PAYMENTS", ""),
        ("Line 16 — Tax (per tax tables):", f"${fed_tax:,.2f}"),
        ("Line 17 — State and local taxes:", f"${state_tax:,.2f}"),
        ("Effective Federal Tax Rate:", f"{(fed_tax/agi*100):.1f}%"),
        ("", ""),
        ("REFUND / AMOUNT OWED", ""),
    ]
    if refund > 0:
        fields.append(("Line 35a — Refund:", f"${refund:,.2f}"))
    else:
        fields.append(("Line 37 — Amount you owe:", f"${abs(refund):,.2f}"))

    c.setFont("Helvetica", 10)
    for label, value in fields:
        if label == "" and value == "":
            y -= 8
            continue
        if value == "" and label:
            c.setFont("Helvetica-Bold", 10)
            c.drawString(50, y, label)
            c.setFont("Helvetica", 10)
            c.line(50, y - 2, width - 50, y - 2)
        else:
            c.drawString(50, y, f"{label}")
            c.drawString(350, y, f"{value}")
        y -= 16
        if y < 100:
            c.showPage()
            y = height - 50

    c.showPage()
    c.save()


def create_meeting_note(household: Household, date_str: str, file_path: str, note_type: str):
    lines = [
        f"# Meeting Note: {note_type}\n",
        f"Date: {date_str}\n",
        f"Household: {household.name} ({household.id})\n",
        f"Participants: {household.name}, Financial Advisor\n",
        f"Meeting Type: {note_type}\n\n",
        "## Agenda & Discussion Topics\n\n",
        "### 1. Portfolio Review\n",
        "- Reviewed overall portfolio performance for the trailing 12 months.\n",
        f"- Current AUM: ${household.aum:,.2f}\n",
        f"- Risk tolerance confirmed: {household.risk_tolerance}.\n",
        f"- Target asset allocation: {household.portfolio['stocks']*100:.0f}% stocks, {household.portfolio['bonds']*100:.0f}% bonds, {household.portfolio['cash']*100:.0f}% cash.\n",
        f"- Actual allocation is within acceptable drift bands.\n\n",
    ]

    if household.id == "H000":
        lines += [
            "### 2. Retirement Planning\n",
            "- **Retirement timing**: Detailed discussion about retirement timing. Target retirement age is 65.\n",
            "- Client expressed desire to retire by age 65 if portfolio performance holds.\n",
            "- Considering Social Security optimization — defer to age 70 for maximum benefit.\n",
            "- Action item: Run Monte Carlo simulation on current savings rate and withdrawal plan.\n",
            "- Discussed 4.5% withdrawal rate as baseline planning assumption.\n",
            "- Thinking about moving to a smaller home in 3 years to reduce expenses.\n",
            "- Reviewed projected healthcare costs in retirement.\n\n",
        ]

    if household.id == "H001":
        lines += [
            "### 2. Career and Benefits\n",
            "- Mentioned a recent job change. Need to review 401k rollover options.\n",
            "- New employer offers a 5% match with 3-year vesting — highly recommended to maximize contributions.\n",
            "- Discussed COBRA vs. new employer health insurance options.\n\n",
        ]

    if household.id == "H002":
        lines += [
            "### 2. Concentration Risk Review\n",
            "- Flagged high concentration in TSLA position (~22% of portfolio).\n",
            "- Discussed the risks of single-stock concentration and potential tax-efficient diversification.\n",
            "- Client wants to hold TSLA for at least 12 more months to hit long-term capital gains treatment.\n\n",
        ]

    lines += [
        "### Next Steps\n",
        f"- Follow-up scheduled for 6 months from today.\n",
        f"- Advisor to provide updated financial plan document.\n",
        f"- Client to share updated beneficiary designations.\n",
    ]

    if household.spouse:
        lines.append(f"- {household.spouse} to review estate planning documents with attorney.\n")

    with open(file_path, "w") as f:
        f.writelines(lines)


def create_insurance_summary(household: Household, file_path: str):
    coverage_amt = int(household.aum * random.uniform(5, 10) / 100000) * 100000
    doc_lines = [
        f"# Insurance Summary — {household.name} ({household.id})\n\n",
        "## Life Insurance\n",
        f"- Policy Type: 20-year Term Life Insurance\n",
        f"- Coverage Amount: ${coverage_amt:,}\n",
        f"- Beneficiary: {household.spouse or 'Estate'}\n",
        f"- Annual Premium: ${coverage_amt * 0.003:,.2f}\n\n",
        "## Disability Insurance\n",
        "- Type: Long-Term Disability (LTD)\n",
        "- Benefit: 60% of gross income\n",
        "- Elimination Period: 90 days\n",
        "- Benefit Period: To age 65\n\n",
        "## Umbrella Policy\n",
        "- Coverage: $1,000,000 excess liability\n",
        f"- Annual Premium: $500\n\n",
        "## Notes\n",
        f"- Last reviewed: {household.last_meeting_date}\n",
        "- All policies are current and premiums are up to date.\n",
    ]
    with open(file_path, "w") as f:
        f.writelines(doc_lines)


def main():
    os.makedirs(CLIENTS_DIR, exist_ok=True)

    households = []
    for i in range(8):
        h = generate_household_data(i)
        households.append(h)

        h_dir = os.path.join(CLIENTS_DIR, h.id)
        os.makedirs(h_dir, exist_ok=True)

        with open(os.path.join(h_dir, "contact_record.json"), "w") as f:
            json.dump(h.model_dump(), f, indent=2)

        create_pdf_statement(h, "2025-12-31", os.path.join(h_dir, "statement_2025_Q4.pdf"))
        create_pdf_statement(h, "2026-03-31", os.path.join(h_dir, "statement_2026_Q1.pdf"))
        create_tax_return(h, 2025, os.path.join(h_dir, "tax_return_2025.pdf"))
        create_meeting_note(h, h.last_meeting_date, os.path.join(h_dir, "meeting_note_annual_review.md"), "Annual Review")
        create_meeting_note(h, "2026-04-15", os.path.join(h_dir, "meeting_note_followup.md"), "Ad-hoc Call")
        create_insurance_summary(h, os.path.join(h_dir, "insurance_summary.md"))

    print(f"Generated data for {len(households)} households in {CLIENTS_DIR}")

if __name__ == "__main__":
    main()
