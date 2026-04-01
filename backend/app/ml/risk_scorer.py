"""
Financial risk scorer.

Combines forecaster output, anomaly detection, and financial ratios
into a single 0-100 health score with explainable factors.
"""

from dataclasses import dataclass
from typing import Optional

from ..core.schemas import (
    AnomalyRecord,
    Forecast,
    RiskLevel,
    RiskScore,
    Transaction,
    TransactionType,
)


# Scoring weights
WEIGHT_BALANCE_SAFETY = 0.40
WEIGHT_SPENDING_STABILITY = 0.25
WEIGHT_INCOME_RELIABILITY = 0.20
WEIGHT_ANOMALY_RISK = 0.15


def _score_balance_safety(forecasts: list[Forecast]) -> tuple[float, list[str]]:
    """
    Score based on projected balance health (0-100).
    Higher = safer.
    """
    factors = []

    if not forecasts:
        return 50.0, ["No forecast data available"]

    # Find the worst projection
    min_balance = min(f.projected_balance for f in forecasts)
    shortest = min(forecasts, key=lambda f: f.horizon_days)
    longest = max(forecasts, key=lambda f: f.horizon_days)

    if min_balance < 0:
        # Projected to go negative
        severity = min(abs(min_balance) / 1000, 1.0)  # Cap at $1000 severity
        score = max(0, 30 * (1 - severity))
        factors.append(f"Projected shortfall of ${abs(min_balance):.0f}")
    elif min_balance < 500:
        # Dangerously low buffer
        score = 30 + (min_balance / 500) * 30
        factors.append(f"Low projected balance: ${min_balance:.0f}")
    elif min_balance < 2000:
        # Moderate buffer
        score = 60 + ((min_balance - 500) / 1500) * 25
        factors.append(f"Moderate financial buffer: ${min_balance:.0f}")
    else:
        # Healthy buffer
        score = 85 + min(15, (min_balance - 2000) / 5000 * 15)

    # Trend penalty: if balance is declining
    if longest.projected_balance < shortest.projected_balance:
        decline_rate = (shortest.projected_balance - longest.projected_balance) / max(
            abs(shortest.projected_balance), 1
        )
        penalty = min(15, decline_rate * 30)
        score -= penalty
        if decline_rate > 0.2:
            factors.append("Balance trending downward significantly")

    return max(0, min(100, score)), factors


def _score_spending_stability(transactions: list[Transaction]) -> tuple[float, list[str]]:
    """
    Score based on expense consistency (0-100).
    Higher = more stable spending.
    """
    factors = []
    expenses = [t for t in transactions if t.transaction_type == TransactionType.EXPENSE]

    if len(expenses) < 10:
        return 60.0, ["Insufficient expense history for stability analysis"]

    amounts = [abs(t.amount) for t in expenses]
    mean_expense = sum(amounts) / len(amounts)
    variance = sum((a - mean_expense) ** 2 for a in amounts) / len(amounts)
    std_expense = variance ** 0.5
    cv = std_expense / mean_expense if mean_expense > 0 else 0  # Coefficient of variation

    if cv < 0.5:
        score = 90
    elif cv < 1.0:
        score = 70
        factors.append("Moderate spending variability")
    elif cv < 1.5:
        score = 50
        factors.append("High spending variability")
    else:
        score = 30
        factors.append("Very unpredictable spending patterns")

    # Check for recent spending spikes
    recent = amounts[-30:] if len(amounts) >= 30 else amounts
    older = amounts[:-30] if len(amounts) > 30 else amounts
    recent_avg = sum(recent) / len(recent)
    older_avg = sum(older) / len(older) if older else recent_avg

    if recent_avg > older_avg * 1.3:
        increase_pct = ((recent_avg - older_avg) / older_avg) * 100
        score -= 15
        factors.append(f"Recent spending up {increase_pct:.0f}% vs. prior period")

    return max(0, min(100, score)), factors


def _score_income_reliability(transactions: list[Transaction]) -> tuple[float, list[str]]:
    """
    Score based on income consistency (0-100).
    Higher = more reliable income.
    """
    factors = []
    incomes = [t for t in transactions if t.transaction_type == TransactionType.INCOME]

    if len(incomes) < 2:
        return 40.0, ["Very limited income history"]

    amounts = [t.amount for t in incomes]
    dates = sorted([t.date for t in incomes])

    # Income consistency (amount variance)
    mean_income = sum(amounts) / len(amounts)
    cv = (sum((a - mean_income) ** 2 for a in amounts) / len(amounts)) ** 0.5 / mean_income if mean_income > 0 else 999

    if cv < 0.1:
        amount_score = 95  # Very consistent (salaried)
    elif cv < 0.3:
        amount_score = 75
        factors.append("Some income variability")
    else:
        amount_score = 50
        factors.append("Highly variable income amounts")

    # Income frequency consistency (gap variance)
    gaps = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]
    if gaps:
        avg_gap = sum(gaps) / len(gaps)
        gap_variance = sum((g - avg_gap) ** 2 for g in gaps) / len(gaps)
        gap_cv = gap_variance ** 0.5 / avg_gap if avg_gap > 0 else 999

        if gap_cv < 0.2:
            freq_score = 95  # Regular pay schedule
        elif gap_cv < 0.5:
            freq_score = 70
        else:
            freq_score = 40
            factors.append("Irregular income timing")

        # Check if income is overdue
        if gaps:
            expected_interval = avg_gap
            days_since_last = (dates[-1] - dates[-2]).days if len(dates) >= 2 else 0
            # We can't check "today" without current date, but flag if last gap was unusually long
            if len(gaps) >= 2 and gaps[-1] > avg_gap * 1.3:
                freq_score -= 15
                factors.append("Last income gap was longer than usual")
    else:
        freq_score = 50

    score = (amount_score + freq_score) / 2
    return max(0, min(100, score)), factors


def _score_anomaly_risk(anomalies: list[AnomalyRecord]) -> tuple[float, list[str]]:
    """
    Score based on detected anomalies (0-100).
    Higher = fewer/less severe anomalies.
    """
    factors = []

    if not anomalies:
        return 90.0, []

    flagged = [a for a in anomalies if a.is_anomaly]
    total = len(anomalies)
    anomaly_rate = len(flagged) / total if total > 0 else 0

    if anomaly_rate == 0:
        score = 95
    elif anomaly_rate < 0.03:
        score = 80
    elif anomaly_rate < 0.07:
        score = 60
        factors.append(f"{len(flagged)} unusual transactions detected")
    elif anomaly_rate < 0.15:
        score = 40
        factors.append(f"{len(flagged)} anomalies detected — spending patterns are erratic")
    else:
        score = 20
        factors.append(f"High anomaly rate: {len(flagged)} of {total} transactions flagged")

    # Severity of top anomalies
    if flagged:
        max_score = max(a.anomaly_score for a in flagged)
        if max_score > 0.9:
            score -= 10
            top = max(flagged, key=lambda a: a.anomaly_score)
            factors.append(f"Severe anomaly: ${abs(top.amount):.0f} on {top.date} ({top.category})")

    return max(0, min(100, score)), factors


def compute_risk_score(
    forecasts: list[Forecast],
    anomalies: list[AnomalyRecord],
    transactions: list[Transaction],
) -> RiskScore:
    """
    Compute overall financial risk score (0-100).

    Args:
        forecasts: Cash flow forecasts from forecaster.
        anomalies: Anomaly records from anomaly detector.
        transactions: Original transaction list.

    Returns:
        RiskScore with score, level, and contributing factors.
    """
    all_factors = []

    # Score each component
    balance_score, balance_factors = _score_balance_safety(forecasts)
    stability_score, stability_factors = _score_spending_stability(transactions)
    income_score, income_factors = _score_income_reliability(transactions)
    anomaly_score, anomaly_factors = _score_anomaly_risk(anomalies)

    # Weighted combination
    final_score = (
        balance_score * WEIGHT_BALANCE_SAFETY
        + stability_score * WEIGHT_SPENDING_STABILITY
        + income_score * WEIGHT_INCOME_RELIABILITY
        + anomaly_score * WEIGHT_ANOMALY_RISK
    )

    final_score = int(round(max(0, min(100, final_score))))

    # Determine risk level
    if final_score >= 70:
        level = RiskLevel.HEALTHY
    elif final_score >= 40:
        level = RiskLevel.CAUTION
    else:
        level = RiskLevel.CRISIS

    # Collect top factors (prioritize most impactful)
    scored_factors = []
    for f in balance_factors:
        scored_factors.append((WEIGHT_BALANCE_SAFETY, f))
    for f in stability_factors:
        scored_factors.append((WEIGHT_SPENDING_STABILITY, f))
    for f in income_factors:
        scored_factors.append((WEIGHT_INCOME_RELIABILITY, f))
    for f in anomaly_factors:
        scored_factors.append((WEIGHT_ANOMALY_RISK, f))

    # Sort by weight (most impactful first), take top 3
    scored_factors.sort(key=lambda x: x[0], reverse=True)
    all_factors = [f[1] for f in scored_factors[:3]]

    if not all_factors:
        if level == RiskLevel.HEALTHY:
            all_factors = ["Financial health looks stable"]
        elif level == RiskLevel.CAUTION:
            all_factors = ["Some areas need attention"]
        else:
            all_factors = ["Multiple financial risk indicators detected"]

    return RiskScore(
        score=final_score,
        level=level,
        factors=all_factors,
    )
