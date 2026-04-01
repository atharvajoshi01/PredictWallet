"""
Financial alert engine.

Evaluates 5 alert rules against predictions and transaction history,
producing prioritized, deduplicated alerts with recommended actions.
"""

from datetime import date, datetime, timedelta
from collections import defaultdict
from typing import Optional

from ..core.schemas import (
    Alert,
    AlertResponse,
    AlertSeverity,
    AlertType,
    AnomalyRecord,
    Category,
    Forecast,
    RiskScore,
    Transaction,
    TransactionType,
)
from ..core.config import settings


def evaluate_alerts(
    forecasts: list[Forecast],
    anomalies: list[AnomalyRecord],
    transactions: list[Transaction],
    risk_score: RiskScore,
) -> AlertResponse:
    """
    Evaluate all alert rules and return prioritized alerts.

    Args:
        forecasts: Cash flow forecasts.
        anomalies: Anomaly detection results.
        transactions: Transaction history.
        risk_score: Current risk score.

    Returns:
        AlertResponse with prioritized alerts (max 3).
    """
    all_alerts = []

    # Run all 5 rules
    all_alerts.extend(_check_shortfall(forecasts, transactions))
    all_alerts.extend(_check_spending_spike(transactions))
    all_alerts.extend(_check_income_gap(transactions))
    all_alerts.extend(_check_bill_collision(forecasts, transactions))
    all_alerts.extend(_check_savings_erosion(transactions))

    # Deduplicate (same alert_type should appear only once)
    seen_types = set()
    unique_alerts = []
    for alert in all_alerts:
        if alert.alert_type not in seen_types:
            seen_types.add(alert.alert_type)
            unique_alerts.append(alert)

    # Sort by severity: critical > warning > info
    severity_order = {
        AlertSeverity.CRITICAL: 0,
        AlertSeverity.WARNING: 1,
        AlertSeverity.INFO: 2,
    }
    unique_alerts.sort(key=lambda a: severity_order[a.severity])

    # Cap at max alerts
    capped = unique_alerts[: settings.MAX_ALERTS_PER_EVALUATION]

    return AlertResponse(
        alerts=capped,
        evaluation_timestamp=datetime.now(),
    )


def _check_shortfall(
    forecasts: list[Forecast],
    transactions: list[Transaction],
) -> list[Alert]:
    """
    Rule 1: SHORTFALL ALERT (Critical)
    IF projected_balance < $0 within 90 days
    """
    alerts = []

    for f in forecasts:
        if f.projected_balance < 0:
            # Find the first day balance goes negative
            days_until_negative = f.horizon_days
            for point in f.daily_forecast:
                if point.projected_balance < 0:
                    days_until_negative = (point.date - date.today()).days
                    break

            # Find top contributing expense categories
            expenses = [t for t in transactions if t.transaction_type == TransactionType.EXPENSE]
            category_totals = defaultdict(float)
            for t in expenses[-60:]:  # Last 60 transactions
                category_totals[t.category.value] += abs(t.amount)

            top_categories = sorted(category_totals.items(), key=lambda x: x[1], reverse=True)[:3]
            top_desc = ", ".join(f"{cat} (${amt:.0f})" for cat, amt in top_categories)

            alerts.append(Alert(
                severity=AlertSeverity.CRITICAL,
                alert_type=AlertType.SHORTFALL,
                message=f"Projected shortfall of ${abs(f.projected_balance):.0f} in {days_until_negative} days",
                details=f"Top expense categories: {top_desc}",
                recommended_actions=[
                    f"Reduce spending in {top_categories[0][0] if top_categories else 'top category'} by 20%",
                    "Build an emergency buffer by transferring savings",
                    "Review and cancel unused subscriptions",
                ],
            ))
            break  # One shortfall alert is enough

    return alerts


def _check_spending_spike(transactions: list[Transaction]) -> list[Alert]:
    """
    Rule 2: SPENDING SPIKE (Warning)
    IF any category > 1.5x its 30-day rolling average
    """
    alerts = []
    expenses = [t for t in transactions if t.transaction_type == TransactionType.EXPENSE]

    if len(expenses) < 30:
        return alerts

    # Split into recent (last 30 txns) and historical
    recent = expenses[-30:]
    historical = expenses[:-30] if len(expenses) > 30 else expenses

    # Compute category averages
    hist_category = defaultdict(list)
    for t in historical:
        hist_category[t.category.value].append(abs(t.amount))

    recent_category = defaultdict(float)
    for t in recent:
        recent_category[t.category.value] += abs(t.amount)

    multiplier = settings.SPENDING_SPIKE_MULTIPLIER

    for category, recent_total in recent_category.items():
        if category in hist_category and len(hist_category[category]) >= 5:
            hist_avg = sum(hist_category[category]) / len(hist_category[category]) * len(
                [t for t in recent if t.category.value == category]
            )
            if hist_avg > 0 and recent_total > hist_avg * multiplier:
                increase_pct = ((recent_total - hist_avg) / hist_avg) * 100
                alerts.append(Alert(
                    severity=AlertSeverity.WARNING,
                    alert_type=AlertType.SPENDING_SPIKE,
                    message=f"{category} spending is {increase_pct:.0f}% above average",
                    details=f"Recent: ${recent_total:.0f} vs. typical: ${hist_avg:.0f}",
                    recommended_actions=[
                        f"Set a weekly budget for {category}",
                        f"Track daily {category} expenses for the next 2 weeks",
                    ],
                ))
                break  # One spike alert is enough

    return alerts


def _check_income_gap(transactions: list[Transaction]) -> list[Alert]:
    """
    Rule 3: INCOME GAP (Warning)
    IF days since last income > expected interval * 1.3
    """
    alerts = []
    incomes = sorted(
        [t for t in transactions if t.transaction_type == TransactionType.INCOME],
        key=lambda t: t.date,
    )

    if len(incomes) < 3:
        return alerts

    # Calculate average income interval
    gaps = [(incomes[i + 1].date - incomes[i].date).days for i in range(len(incomes) - 1)]
    avg_gap = sum(gaps) / len(gaps)

    # Check if last income is overdue
    days_since_last = (date.today() - incomes[-1].date).days
    threshold = avg_gap * settings.INCOME_GAP_MULTIPLIER

    if days_since_last > threshold:
        overdue_days = int(days_since_last - avg_gap)
        alerts.append(Alert(
            severity=AlertSeverity.WARNING,
            alert_type=AlertType.INCOME_GAP,
            message=f"Expected income hasn't arrived — {overdue_days} days overdue",
            details=f"Average income interval: {avg_gap:.0f} days. Last received: {incomes[-1].date}",
            recommended_actions=[
                "Check with your employer or income source",
                f"Reduce daily spending to ${incomes[-1].amount / 30:.0f}/day until income arrives",
                "Consider using emergency savings as a bridge",
            ],
        ))

    return alerts


def _check_bill_collision(
    forecasts: list[Forecast],
    transactions: list[Transaction],
) -> list[Alert]:
    """
    Rule 4: BILL COLLISION (Critical)
    IF sum of upcoming recurring bills in next 7 days > 80% of projected balance
    """
    alerts = []

    # Detect recurring bills (same description + similar amount appearing monthly)
    expenses = [t for t in transactions if t.transaction_type == TransactionType.EXPENSE]
    if len(expenses) < 30:
        return alerts

    # Find likely recurring expenses
    desc_amounts = defaultdict(list)
    for t in expenses:
        key = t.description.strip().lower()[:30]
        desc_amounts[key].append({"amount": abs(t.amount), "date": t.date, "day": t.date.day})

    recurring_bills = []
    for desc, entries in desc_amounts.items():
        if len(entries) >= 2:
            amounts = [e["amount"] for e in entries]
            avg_amount = sum(amounts) / len(amounts)
            # Low variance in amount = likely recurring
            if avg_amount > 50 and all(abs(a - avg_amount) / avg_amount < 0.15 for a in amounts):
                typical_day = int(sum(e["day"] for e in entries) / len(entries))
                recurring_bills.append({
                    "description": desc,
                    "amount": avg_amount,
                    "typical_day": typical_day,
                })

    if not recurring_bills:
        return alerts

    # Check next 7 days
    today = date.today()
    upcoming_total = 0
    upcoming_bills = []
    for bill in recurring_bills:
        bill_date = today.replace(day=min(bill["typical_day"], 28))
        if bill_date < today:
            # Try next month
            if today.month == 12:
                bill_date = bill_date.replace(year=today.year + 1, month=1)
            else:
                bill_date = bill_date.replace(month=today.month + 1)

        days_until = (bill_date - today).days
        if 0 <= days_until <= 7:
            upcoming_total += bill["amount"]
            upcoming_bills.append(bill)

    if not upcoming_bills:
        return alerts

    # Get current projected balance (shortest horizon)
    current_balance = 0
    if forecasts:
        shortest = min(forecasts, key=lambda f: f.horizon_days)
        if shortest.daily_forecast:
            current_balance = shortest.daily_forecast[0].projected_balance

    threshold = settings.BILL_COLLISION_THRESHOLD
    if current_balance > 0 and upcoming_total > current_balance * threshold:
        bill_list = ", ".join(
            f"{b['description'][:20]} (${b['amount']:.0f})" for b in upcoming_bills
        )
        alerts.append(Alert(
            severity=AlertSeverity.CRITICAL,
            alert_type=AlertType.BILL_COLLISION,
            message=f"{len(upcoming_bills)} bills totaling ${upcoming_total:.0f} due in 7 days. Buffer: ${current_balance:.0f}",
            details=f"Upcoming: {bill_list}",
            recommended_actions=[
                "Ensure sufficient balance before bill dates",
                "Contact service providers about payment plan options",
                "Prioritize essential bills (housing, utilities) first",
            ],
        ))

    return alerts


def _check_savings_erosion(transactions: list[Transaction]) -> list[Alert]:
    """
    Rule 5: SAVINGS EROSION (Info)
    IF net savings < 0 for 3+ consecutive months
    """
    alerts = []

    if len(transactions) < 60:
        return alerts

    # Compute monthly net (income - expenses)
    monthly_net = defaultdict(float)
    for t in transactions:
        month_key = f"{t.date.year}-{t.date.month:02d}"
        monthly_net[month_key] += t.amount  # Income positive, expenses negative

    if len(monthly_net) < settings.SAVINGS_EROSION_MONTHS:
        return alerts

    # Check last N months
    sorted_months = sorted(monthly_net.keys(), reverse=True)
    consecutive_negative = 0

    for month_key in sorted_months:
        if monthly_net[month_key] < 0:
            consecutive_negative += 1
        else:
            break

    if consecutive_negative >= settings.SAVINGS_EROSION_MONTHS:
        total_deficit = sum(
            monthly_net[m] for m in sorted_months[:consecutive_negative]
        )
        alerts.append(Alert(
            severity=AlertSeverity.INFO,
            alert_type=AlertType.SAVINGS_EROSION,
            message=f"Spending has exceeded income for {consecutive_negative} months straight",
            details=f"Net deficit over this period: ${abs(total_deficit):.0f}",
            recommended_actions=[
                "Review all subscriptions and cancel unused ones",
                "Create a strict monthly budget and track daily",
                "Consider additional income sources or expense reduction",
            ],
        ))

    return alerts
