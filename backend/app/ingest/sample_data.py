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
    names = ["Johnson Family", "Chen Family", "Williams Family", "Taylor Family", "Brown Family", "Davis Family", "Hernandez Family", "Baker Family"]
    name = names[index]
    
    last_meeting_days_ago = random.randint(30, 300)
    if index == 0: # Johnson has meeting > 6 months ago for query #1
        last_meeting_days_ago = 200
        
    last_meeting_date = (datetime.now() - timedelta(days=last_meeting_days_ago)).strftime("%Y-%m-%d")
    
    # Customizing AUM based on requirements
    if index < 3: # 3 clients > $1M
        aum = random.uniform(1100000, 5000000)
    elif index < 5: # 2 clients $500K - $1M
        aum = random.uniform(500000, 1000000)
    else: # 3 clients < $500K
        aum = random.uniform(100000, 450000)
        
    risk_tolerances = ["Conservative", "Moderate", "Aggressive"]
    risk = random.choice(risk_tolerances)
    
    # Financial planning fields
    portfolios = {
        "Conservative": {"stocks": 0.3, "bonds": 0.7, "cash": 0.0},
        "Moderate": {"stocks": 0.6, "bonds": 0.3, "cash": 0.1},
        "Aggressive": {"stocks": 0.8, "bonds": 0.2, "cash": 0.0}
    }
    
    return Household(
        id=h_id,
        name=name,
        age=random.randint(35, 75),
        spouse=fake.first_name() if random.random() > 0.2 else None,
        dependents=random.randint(0, 3),
        employer=fake.company(),
        address=fake.address().replace("\n", ", "),
        risk_tolerance=risk,
        aum=round(aum, 2),
        account_types=["Brokerage", "IRA", "401k"][:random.randint(1, 3)],
        last_meeting_date=last_meeting_date,
        portfolio=portfolios[risk],
        target_withdrawal_rate=0.045
    )

def create_pdf_statement(household: Household, date_str: str, file_path: str):
    c = canvas.Canvas(file_path, pagesize=letter)
    width, height = letter
    
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, f"Account Statement: {household.name}")
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 70, f"Date: {date_str}")
    c.drawString(50, height - 90, f"Household ID: {household.id}")
    
    c.drawString(50, height - 130, "Holdings Summary:")
    y = height - 150
    
    # Generate some synthetic holdings
    stocks = [("AAPL", "Apple Inc."), ("MSFT", "Microsoft Corp."), ("GOOGL", "Alphabet Inc."), 
              ("AMZN", "Amazon.com Inc."), ("TSLA", "Tesla Inc."), ("V", "Visa Inc."), 
              ("JPM", "JPMorgan Chase & Co."), ("VTI", "Vanguard Total Stock Market ETF")]
    
    total_val = 0
    # One client has concentration risk (>20% in single name) - let's pick index 0 (Johnson Family)
    if household.id == "H000":
        # Concentrate in AAPL
        val = household.aum * 0.25
        c.drawString(70, y, f"AAPL (Apple Inc.): {val:,.2f}")
        total_val += val
        y -= 20
        # Rest in VTI
        val = household.aum * 0.75
        c.drawString(70, y, f"VTI (Vanguard Total Stock Market ETF): {val:,.2f}")
        total_val += val
    else:
        num_holdings = random.randint(3, 6)
        selected_stocks = random.sample(stocks, num_holdings)
        for symbol, name in selected_stocks:
            val = (household.aum / num_holdings) * random.uniform(0.8, 1.2)
            c.drawString(70, y, f"{symbol} ({name}): {val:,.2f}")
            total_val += val
            y -= 20
            
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y - 20, f"Total Account Value: {total_val:,.2f}")
    
    c.showPage()
    c.save()

def create_tax_return(household: Household, year: int, file_path: str):
    c = canvas.Canvas(file_path, pagesize=letter)
    width, height = letter
    
    c.setFont("Helvetica-Bold", 18)
    c.drawString(200, height - 50, f"Form 1040 - {year}")
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 80, f"Name: {household.name}")
    c.drawString(50, height - 100, f"Address: {household.address}")
    c.drawString(50, height - 120, f"Filing Status: {'Married Filing Jointly' if household.spouse else 'Single'}")
    
    agi = household.aum * 0.15 * random.uniform(0.5, 1.5)
    c.drawString(50, height - 150, f"Adjusted Gross Income (AGI): ${agi:,.2f}")
    c.drawString(50, height - 170, f"Dependents: {household.dependents}")
    
    c.showPage()
    c.save()

def create_meeting_note(household: Household, date_str: str, file_path: str, note_type: str):
    notes = [
        f"# Meeting Note: {note_type}\nDate: {date_str}\n\nParticipants: {household.name}, Advisor\n\nDiscussion Topics:\n",
        "- Reviewed portfolio performance over the last quarter.\n",
        f"- Risk tolerance remains {household.risk_tolerance}.\n"
    ]
    
    if household.id == "H001": # Chen Family - Job change flag
        notes.append("- Mentioned a recent job change. Need to review 401k rollover options.\n")
    
    if "Johnson" in household.name: # For query #2
        notes.append("- Detailed discussion about retirement timing. Target retirement age is 65.\n")
        notes.append("- Thinking about moving to a smaller home in 3 years.\n")
        
    with open(file_path, "w") as f:
        f.writelines(notes)

def create_misc_doc(household: Household, file_path: str):
    doc_content = f"# Miscellaneous Document\nClient: {household.name}\n\nSummary of Insurance Policy:\n- Term Life Insurance: $1,000,000\n- Disability coverage: 60% of income\n"
    with open(file_path, "w") as f:
        f.write(doc_content)

def main():
    os.makedirs(CLIENTS_DIR, exist_ok=True)
    
    households = []
    for i in range(8):
        h = generate_household_data(i)
        households.append(h)
        
        h_dir = os.path.join(CLIENTS_DIR, h.id)
        os.makedirs(h_dir, exist_ok=True)
        
        # Contact Record
        with open(os.path.join(h_dir, f"contact_record.json"), "w") as f:
            json.dump(h.model_dump(), f, indent=2)
            
        # 2 Quarterly Statements
        create_pdf_statement(h, "2025-12-31", os.path.join(h_dir, "statement_2025_Q4.pdf"))
        create_pdf_statement(h, "2026-03-31", os.path.join(h_dir, "statement_2026_Q1.pdf"))
        
        # 1 Tax Return
        create_tax_return(h, 2025, os.path.join(h_dir, "tax_return_2025.pdf"))
        
        # 2 Meeting Notes
        create_meeting_note(h, h.last_meeting_date, os.path.join(h_dir, "meeting_note_annual_review.md"), "Annual Review")
        create_meeting_note(h, "2026-04-15", os.path.join(h_dir, "meeting_note_followup.md"), "Ad-hoc Call")
        
        # 1 Misc Doc
        create_misc_doc(h, os.path.join(h_dir, "insurance_summary.md"))
        
    print(f"Generated data for {len(households)} households in {CLIENTS_DIR}")

if __name__ == "__main__":
    main()
