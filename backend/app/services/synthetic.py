"""
Synthetic transaction data generator.

Generates realistic bank transaction data for demos and model training.
Creates 12 months of transactions for configurable personas with:
- Regular income (salary, biweekly/monthly)
- Fixed bills (rent, utilities, subscriptions)
- Variable spending (food, transport, shopping)
- Seasonal patterns (holidays, summer)
- Injected crises (medical bill, car repair, job loss)
- Realistic noise and randomness
"""

import random
from datetime import date, timedelta
from dataclasses import dataclass, field
from typing import Optional

from ..core.schemas import TransactionType, Category


@dataclass
class PersonaConfig:
    """Configuration for a synthetic financial persona."""
    name: str = "Default User"
    monthly_income: float = 4200.0
    income_frequency: str = "biweekly"  # biweekly, monthly
    rent: float = 1400.0
    has_car: bool = True
    has_student_loans: bool = True
    spending_style: str = "moderate"  # frugal, moderate, spender
    inject_crisis: bool = True
    crisis_type: Optional[str] = None  # medical, car_repair, job_loss
    crisis_month: Optional[int] = None  # month number (1-12) to inject crisis


# Merchant templates per category
MERCHANTS = {
    Category.FOOD_DINING: [
        "Chipotle", "Starbucks", "McDonald's", "Domino's Pizza",
        "Olive Garden", "Panda Express", "Subway", "Taco Bell",
        "Uber Eats", "DoorDash", "Grubhub",
    ],
    Category.GROCERIES: [
        "Walmart Grocery", "Trader Joe's", "Whole Foods", "Kroger",
        "Costco", "Aldi", "Target Grocery", "Safeway",
    ],
    Category.TRANSPORT: [
        "Shell Gas Station", "BP Gas", "Uber", "Lyft",
        "MTA Subway", "EZ Pass Toll", "Chevron", "Parking Meter",
    ],
    Category.ENTERTAINMENT: [
        "Netflix", "Spotify", "AMC Theatres", "Steam Games",
        "Apple iTunes", "Hulu", "YouTube Premium", "Concert Tickets",
    ],
    Category.SHOPPING: [
        "Amazon.com", "Target", "Walmart", "Best Buy",
        "Nike Store", "TJ Maxx", "H&M", "Etsy",
    ],
    Category.MEDICAL_HEALTH: [
        "CVS Pharmacy", "Walgreens", "Dr. Smith Office", "Quest Diagnostics",
        "Urgent Care Visit", "Dental Associates", "Eye Care Center",
    ],
    Category.UTILITIES: [
        "ConEdison Electric", "National Grid Gas", "Spectrum Internet",
        "T-Mobile Wireless", "Water Utility Co",
    ],
    Category.SUBSCRIPTIONS: [
        "Netflix", "Spotify Premium", "Adobe Creative Cloud",
        "GitHub Pro", "iCloud Storage", "ChatGPT Plus", "Gym Membership",
    ],
    Category.INSURANCE: [
        "GEICO Auto Insurance", "State Farm Renters", "Blue Cross Health",
        "MetLife Dental",
    ],
    Category.EDUCATION: [
        "University Tuition", "Coursera", "Udemy", "Student Loan Payment",
        "Textbook Store",
    ],
}

# Spending ranges per category (min, max per transaction)
SPENDING_RANGES = {
    Category.FOOD_DINING: (8, 55),
    Category.GROCERIES: (25, 150),
    Category.TRANSPORT: (5, 65),
    Category.ENTERTAINMENT: (10, 80),
    Category.SHOPPING: (15, 200),
    Category.MEDICAL_HEALTH: (15, 120),
    Category.UTILITIES: (40, 180),
    Category.SUBSCRIPTIONS: (5, 30),
    Category.INSURANCE: (80, 400),
    Category.EDUCATION: (30, 500),
}

# Weekly frequency per category (how many transactions per week, on average)
FREQUENCY_BY_STYLE = {
    "frugal": {
        Category.FOOD_DINING: 2,
        Category.GROCERIES: 1,
        Category.TRANSPORT: 2,
        Category.ENTERTAINMENT: 0.5,
        Category.SHOPPING: 0.3,
    },
    "moderate": {
        Category.FOOD_DINING: 4,
        Category.GROCERIES: 1.5,
        Category.TRANSPORT: 3,
        Category.ENTERTAINMENT: 1,
        Category.SHOPPING: 0.8,
    },
    "spender": {
        Category.FOOD_DINING: 7,
        Category.GROCERIES: 2,
        Category.TRANSPORT: 4,
        Category.ENTERTAINMENT: 2,
        Category.SHOPPING: 2,
    },
}


def generate_transactions(
    persona: Optional[PersonaConfig] = None,
    months: int = 12,
    start_date: Optional[date] = None,
    seed: Optional[int] = None,
) -> list[dict]:
    """
    Generate realistic synthetic bank transactions.

    Args:
        persona: Configuration for the synthetic persona. Uses default if None.
        months: Number of months of data to generate.
        start_date: Start date. Defaults to `months` ago from today.
        seed: Random seed for reproducibility.

    Returns:
        List of transaction dicts sorted by date.
    """
    if seed is not None:
        random.seed(seed)

    if persona is None:
        persona = PersonaConfig()

    if start_date is None:
        start_date = date.today() - timedelta(days=months * 30)

    end_date = start_date + timedelta(days=months * 30)
    transactions = []

    # --- 1. Income ---
    transactions.extend(_generate_income(persona, start_date, end_date))

    # --- 2. Fixed Bills ---
    transactions.extend(_generate_fixed_bills(persona, start_date, end_date))

    # --- 3. Variable Spending ---
    transactions.extend(_generate_variable_spending(persona, start_date, end_date))

    # --- 4. Seasonal Adjustments ---
    transactions.extend(_generate_seasonal(persona, start_date, end_date))

    # --- 5. Crisis Injection ---
    if persona.inject_crisis:
        transactions.extend(_generate_crisis(persona, start_date, end_date))

    # Sort by date
    transactions.sort(key=lambda t: t["date"])
    return transactions


def _generate_income(persona: PersonaConfig, start: date, end: date) -> list[dict]:
    """Generate income transactions (salary deposits)."""
    txns = []
    current = start

    if persona.income_frequency == "biweekly":
        interval = timedelta(days=14)
        amount = persona.monthly_income / 2
    else:
        interval = timedelta(days=30)
        amount = persona.monthly_income

    while current <= end:
        # Add slight variance (+/- 2% for overtime, deductions)
        actual_amount = round(amount * random.uniform(0.98, 1.02), 2)
        # Shift by 0-2 days randomly (pay day variations)
        pay_date = current + timedelta(days=random.randint(0, 2))
        if pay_date <= end:
            txns.append({
                "date": pay_date,
                "amount": actual_amount,
                "description": random.choice([
                    "DIRECT DEPOSIT - EMPLOYER",
                    "ACH PAYROLL",
                    "SALARY DEPOSIT",
                    "PAYROLL DIRECT DEP",
                ]),
                "transaction_type": TransactionType.INCOME.value,
                "category": Category.INCOME_SALARY.value,
            })
        current += interval

    return txns


def _generate_fixed_bills(persona: PersonaConfig, start: date, end: date) -> list[dict]:
    """Generate fixed monthly bills (rent, utilities, subscriptions, insurance)."""
    txns = []
    current_month = start.replace(day=1)

    while current_month <= end:
        # Rent — 1st of each month
        rent_date = current_month.replace(day=min(1, _days_in_month(current_month)))
        if start <= rent_date <= end:
            txns.append({
                "date": rent_date,
                "amount": -persona.rent,
                "description": "RENT PAYMENT - APT",
                "transaction_type": TransactionType.EXPENSE.value,
                "category": Category.RENT_MORTGAGE.value,
            })

        # Utilities — around 15th
        util_date = current_month.replace(day=min(15, _days_in_month(current_month)))
        util_date += timedelta(days=random.randint(-2, 2))
        if start <= util_date <= end:
            for merchant in random.sample(MERCHANTS[Category.UTILITIES], min(3, len(MERCHANTS[Category.UTILITIES]))):
                amount = round(random.uniform(40, 130), 2)
                txns.append({
                    "date": util_date + timedelta(days=random.randint(0, 3)),
                    "amount": -amount,
                    "description": merchant,
                    "transaction_type": TransactionType.EXPENSE.value,
                    "category": Category.UTILITIES.value,
                })

        # Subscriptions — scattered through month
        num_subs = random.randint(2, 4)
        for merchant in random.sample(MERCHANTS[Category.SUBSCRIPTIONS], num_subs):
            sub_day = min(random.randint(1, 28), _days_in_month(current_month))
            sub_date = current_month.replace(day=sub_day)
            if start <= sub_date <= end:
                txns.append({
                    "date": sub_date,
                    "amount": -round(random.uniform(5, 25), 2),
                    "description": merchant,
                    "transaction_type": TransactionType.EXPENSE.value,
                    "category": Category.SUBSCRIPTIONS.value,
                })

        # Car insurance — quarterly
        if persona.has_car and current_month.month % 3 == 0:
            ins_day = min(12, _days_in_month(current_month))
            ins_date = current_month.replace(day=ins_day)
            if start <= ins_date <= end:
                txns.append({
                    "date": ins_date,
                    "amount": -round(random.uniform(300, 420), 2),
                    "description": random.choice(MERCHANTS[Category.INSURANCE]),
                    "transaction_type": TransactionType.EXPENSE.value,
                    "category": Category.INSURANCE.value,
                })

        # Student loan — monthly
        if persona.has_student_loans:
            loan_day = min(20, _days_in_month(current_month))
            loan_date = current_month.replace(day=loan_day)
            if start <= loan_date <= end:
                txns.append({
                    "date": loan_date,
                    "amount": -round(random.uniform(250, 350), 2),
                    "description": "STUDENT LOAN PAYMENT",
                    "transaction_type": TransactionType.EXPENSE.value,
                    "category": Category.EDUCATION.value,
                })

        # Advance to next month
        if current_month.month == 12:
            current_month = current_month.replace(year=current_month.year + 1, month=1)
        else:
            current_month = current_month.replace(month=current_month.month + 1)

    return txns


def _generate_variable_spending(persona: PersonaConfig, start: date, end: date) -> list[dict]:
    """Generate variable daily spending (food, transport, shopping, etc.)."""
    txns = []
    freq = FREQUENCY_BY_STYLE.get(persona.spending_style, FREQUENCY_BY_STYLE["moderate"])

    current = start
    while current <= end:
        # For each spending category
        for category, weekly_freq in freq.items():
            # Decide if a transaction happens today
            daily_prob = weekly_freq / 7.0
            if random.random() < daily_prob:
                lo, hi = SPENDING_RANGES[category]
                amount = round(random.uniform(lo, hi), 2)
                merchant = random.choice(MERCHANTS[category])

                # Weekend spending boost (20% more on weekends)
                if current.weekday() >= 5:
                    amount = round(amount * random.uniform(1.0, 1.2), 2)

                txns.append({
                    "date": current,
                    "amount": -amount,
                    "description": merchant,
                    "transaction_type": TransactionType.EXPENSE.value,
                    "category": category.value,
                })

        # Occasional medical visit (roughly once every 2 months)
        if random.random() < 1 / 60:
            lo, hi = SPENDING_RANGES[Category.MEDICAL_HEALTH]
            txns.append({
                "date": current,
                "amount": -round(random.uniform(lo, hi), 2),
                "description": random.choice(MERCHANTS[Category.MEDICAL_HEALTH]),
                "transaction_type": TransactionType.EXPENSE.value,
                "category": Category.MEDICAL_HEALTH.value,
            })

        current += timedelta(days=1)

    return txns


def _generate_seasonal(persona: PersonaConfig, start: date, end: date) -> list[dict]:
    """Generate seasonal spending spikes (holidays, summer)."""
    txns = []
    current_month = start.replace(day=1)

    while current_month <= end:
        month = current_month.month

        # Holiday spending (November-December)
        if month in (11, 12):
            num_gifts = random.randint(3, 8)
            for _ in range(num_gifts):
                gift_day = min(random.randint(1, 28), _days_in_month(current_month))
                gift_date = current_month.replace(day=gift_day)
                if start <= gift_date <= end:
                    txns.append({
                        "date": gift_date,
                        "amount": -round(random.uniform(25, 200), 2),
                        "description": random.choice(["Amazon.com", "Target", "Best Buy", "Apple Store", "Gift Shop"]),
                        "transaction_type": TransactionType.EXPENSE.value,
                        "category": Category.SHOPPING.value,
                    })

        # Summer travel (June-August)
        if month in (6, 7, 8) and random.random() < 0.3:
            travel_day = min(random.randint(5, 25), _days_in_month(current_month))
            travel_date = current_month.replace(day=travel_day)
            if start <= travel_date <= end:
                txns.append({
                    "date": travel_date,
                    "amount": -round(random.uniform(200, 800), 2),
                    "description": random.choice(["Airbnb", "Delta Airlines", "Hotel Booking", "Vacation Rental"]),
                    "transaction_type": TransactionType.EXPENSE.value,
                    "category": Category.ENTERTAINMENT.value,
                })

        if current_month.month == 12:
            current_month = current_month.replace(year=current_month.year + 1, month=1)
        else:
            current_month = current_month.replace(month=current_month.month + 1)

    return txns


def _generate_crisis(persona: PersonaConfig, start: date, end: date) -> list[dict]:
    """Inject a financial crisis event."""
    txns = []

    crisis_type = persona.crisis_type or random.choice(["medical", "car_repair", "job_loss"])
    # Default to month 8 if not specified
    crisis_month_offset = (persona.crisis_month or 8) - 1
    crisis_date = start + timedelta(days=crisis_month_offset * 30 + random.randint(5, 25))

    if crisis_date > end:
        crisis_date = end - timedelta(days=30)

    if crisis_type == "medical":
        # Large unexpected medical bill
        txns.append({
            "date": crisis_date,
            "amount": -round(random.uniform(800, 2500), 2),
            "description": "HOSPITAL EMERGENCY ROOM",
            "transaction_type": TransactionType.EXPENSE.value,
            "category": Category.MEDICAL_HEALTH.value,
        })
        # Follow-up visits
        for i in range(2, 4):
            followup = crisis_date + timedelta(days=i * 14)
            if followup <= end:
                txns.append({
                    "date": followup,
                    "amount": -round(random.uniform(150, 400), 2),
                    "description": "MEDICAL FOLLOW-UP VISIT",
                    "transaction_type": TransactionType.EXPENSE.value,
                    "category": Category.MEDICAL_HEALTH.value,
                })

    elif crisis_type == "car_repair":
        txns.append({
            "date": crisis_date,
            "amount": -round(random.uniform(600, 1800), 2),
            "description": "AUTO REPAIR SHOP - ENGINE",
            "transaction_type": TransactionType.EXPENSE.value,
            "category": Category.TRANSPORT.value,
        })

    elif crisis_type == "job_loss":
        # Income stops for 2 months after crisis
        # (handled by removing income in the calling code — here we add
        #  unemployment deposit at reduced rate)
        for week in range(8):
            ui_date = crisis_date + timedelta(days=week * 7)
            if ui_date <= end:
                txns.append({
                    "date": ui_date,
                    "amount": round(persona.monthly_income * 0.4 / 4, 2),
                    "description": "UNEMPLOYMENT INSURANCE DEP",
                    "transaction_type": TransactionType.INCOME.value,
                    "category": Category.INCOME_SALARY.value,
                })

    return txns


def _days_in_month(d: date) -> int:
    """Return number of days in the given month."""
    if d.month == 12:
        return 31
    return (d.replace(month=d.month + 1, day=1) - timedelta(days=1)).day


def generate_sample_csv(
    output_path: str,
    persona: Optional[PersonaConfig] = None,
    months: int = 12,
    seed: int = 42,
):
    """Generate sample transactions and save as CSV."""
    import csv

    txns = generate_transactions(persona=persona, months=months, seed=seed)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "amount", "description", "transaction_type", "category"])
        writer.writeheader()
        for txn in txns:
            writer.writerow({
                "date": txn["date"].isoformat() if isinstance(txn["date"], date) else txn["date"],
                "amount": txn["amount"],
                "description": txn["description"],
                "transaction_type": txn["transaction_type"],
                "category": txn["category"],
            })

    return len(txns)
