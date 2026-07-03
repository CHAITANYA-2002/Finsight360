"""Portfolio analytics: allocation, diversification, risk, rebalancing.

Risk metrics come from stored daily price history (asset_prices):
- daily portfolio returns are the value-weighted sum of holding returns;
- annualized volatility = stdev(daily) * sqrt(252);
- Sharpe = (annualized return - risk-free) / annualized volatility,
  risk-free 6.5% (10Y G-Sec, documented assumption);
- beta = cov(portfolio, benchmark) / var(benchmark) vs NIFTY50 series;
- VaR(95%, 1d) = 5th percentile of historical daily returns.
When price history is insufficient (<30 overlapping days) the metrics are
returned as null with a data_note instead of fabricated numbers.
"""

import statistics
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.investing import BENCHMARK_SYMBOL, AssetPrice, Holding
from app.schemas.investing import (
    AllocationSlice,
    InvestmentOverview,
    RebalanceSuggestion,
    RiskMetrics,
)

TWO_PLACES = Decimal("0.01")
RISK_FREE_RATE = 0.065
TRADING_DAYS = 252

# Naive strategic targets by asset class for the rebalancing engine.
TARGET_ALLOCATION = {
    "equity": 50.0,
    "mutual_fund": 20.0,
    "debt": 15.0,
    "gold": 10.0,
    "cash": 5.0,
}
CONCENTRATION_LIMIT_PCT = 30.0  # single holding above this triggers a flag


def tenant_holdings(db: Session, tenant_id: int, portfolio_id: int | None = None) -> list[Holding]:
    q = select(Holding).where(Holding.tenant_id == tenant_id)
    if portfolio_id is not None:
        q = q.where(Holding.portfolio_id == portfolio_id)
    return list(db.scalars(q))


def current_value(holdings: list[Holding]) -> Decimal:
    return sum(
        (Decimal(h.quantity) * Decimal(h.current_price) for h in holdings), Decimal("0")
    ).quantize(TWO_PLACES)


def invested_value(holdings: list[Holding]) -> Decimal:
    return sum(
        (Decimal(h.quantity) * Decimal(h.avg_buy_price) for h in holdings), Decimal("0")
    ).quantize(TWO_PLACES)


def _allocation(holdings: list[Holding], key) -> list[AllocationSlice]:
    total = current_value(holdings)
    buckets: dict[str, Decimal] = {}
    for h in holdings:
        label = key(h) or "unclassified"
        buckets[label] = buckets.get(label, Decimal("0")) + Decimal(h.quantity) * Decimal(h.current_price)
    slices = [
        AllocationSlice(
            label=label,
            value=value.quantize(TWO_PLACES),
            pct=round(float(value / total * 100), 2) if total else 0.0,
        )
        for label, value in buckets.items()
    ]
    slices.sort(key=lambda s: s.value, reverse=True)
    return slices


def diversification_score(holdings: list[Holding]) -> float:
    """100 - normalized Herfindahl index over holdings, blended with an
    asset-class spread bonus. 0 = fully concentrated, 100 = well spread."""
    total = float(current_value(holdings))
    if total <= 0 or not holdings:
        return 0.0
    weights = [float(Decimal(h.quantity) * Decimal(h.current_price)) / total for h in holdings]
    hhi = sum(w * w for w in weights)  # 1/n .. 1
    n = len(holdings)
    min_hhi = 1.0 / n
    normalized = (hhi - min_hhi) / (1 - min_hhi) if n > 1 else 1.0
    holding_component = (1 - normalized) * 70
    class_count = len({h.asset_class for h in holdings})
    class_component = min(class_count, 5) / 5 * 30
    return round(holding_component + class_component, 1)


def overview(db: Session, tenant_id: int) -> InvestmentOverview:
    holdings = tenant_holdings(db, tenant_id)
    value = current_value(holdings)
    invested = invested_value(holdings)
    by_class = _allocation(holdings, lambda h: h.asset_class)
    concentration = None
    if value > 0:
        for h in holdings:
            pct = float(Decimal(h.quantity) * Decimal(h.current_price) / value * 100)
            if pct > CONCENTRATION_LIMIT_PCT:
                concentration = f"{h.symbol} is {pct:.1f}% of the portfolio (limit {CONCENTRATION_LIMIT_PCT:.0f}%)"
                break
    return InvestmentOverview(
        current_value=value,
        invested_value=invested,
        unrealized_pnl=(value - invested).quantize(TWO_PLACES),
        allocation_by_class=by_class,
        allocation_by_sector=_allocation(holdings, lambda h: h.sector),
        diversification_score=diversification_score(holdings),
        concentration_flag=concentration,
    )


def _price_series(db: Session, symbol: str) -> dict[str, float]:
    rows = db.execute(
        select(AssetPrice.price_date, AssetPrice.close)
        .where(AssetPrice.symbol == symbol)
        .order_by(AssetPrice.price_date)
    ).all()
    return {d.isoformat(): float(c) for d, c in rows}


def _daily_returns(series: list[float]) -> list[float]:
    return [(b - a) / a for a, b in zip(series, series[1:]) if a > 0]


def risk_metrics(db: Session, tenant_id: int) -> RiskMetrics:
    holdings = tenant_holdings(db, tenant_id)
    value = current_value(holdings)
    invested = invested_value(holdings)
    pnl = (value - invested).quantize(TWO_PLACES)
    pnl_pct = round(float(pnl / invested * 100), 2) if invested > 0 else 0.0

    base = dict(
        invested_value=invested, current_value=value, unrealized_pnl=pnl, unrealized_pnl_pct=pnl_pct,
        annualized_volatility=None, sharpe_ratio=None, beta=None,
        var_95_1d_pct=None, var_95_1d_amount=None,
    )

    # build overlapping dated series for priced holdings
    priced = []
    for h in holdings:
        series = _price_series(db, h.symbol)
        if len(series) >= 30:
            priced.append((h, series))
    if not priced or value <= 0:
        return RiskMetrics(**base, data_note="Insufficient price history — add holdings with tracked symbols.")

    common_dates = sorted(set.intersection(*(set(s.keys()) for _, s in priced)))
    if len(common_dates) < 30:
        return RiskMetrics(**base, data_note="Fewer than 30 overlapping price days across holdings.")

    weights = [float(Decimal(h.quantity) * Decimal(h.current_price) / value) for h, _ in priced]
    per_holding_returns = [
        _daily_returns([series[d] for d in common_dates]) for _, series in priced
    ]
    portfolio_returns = [
        sum(w * r[i] for w, r in zip(weights, per_holding_returns))
        for i in range(len(common_dates) - 1)
    ]

    daily_vol = statistics.pstdev(portfolio_returns)
    ann_vol = daily_vol * (TRADING_DAYS**0.5)
    ann_return = statistics.fmean(portfolio_returns) * TRADING_DAYS
    sharpe = (ann_return - RISK_FREE_RATE) / ann_vol if ann_vol > 0 else None

    beta = None
    bench = _price_series(db, BENCHMARK_SYMBOL)
    bench_dates = [d for d in common_dates if d in bench]
    if len(bench_dates) >= 30:
        bench_returns = _daily_returns([bench[d] for d in bench_dates])
        # align portfolio returns to benchmark-overlapping dates
        idx = {d: i for i, d in enumerate(common_dates)}
        aligned = [portfolio_returns[idx[d]] for d in bench_dates[:-1] if idx[d] < len(portfolio_returns)]
        m = min(len(aligned), len(bench_returns))
        if m >= 20:
            aligned, bench_returns = aligned[:m], bench_returns[:m]
            bench_var = statistics.pvariance(bench_returns)
            if bench_var > 0:
                mean_a, mean_b = statistics.fmean(aligned), statistics.fmean(bench_returns)
                cov = statistics.fmean(
                    [(a - mean_a) * (b - mean_b) for a, b in zip(aligned, bench_returns)]
                )
                beta = cov / bench_var

    sorted_returns = sorted(portfolio_returns)
    var_index = max(0, int(0.05 * len(sorted_returns)) - 1)
    var_pct = -sorted_returns[var_index] * 100  # loss as positive %
    var_amount = (value * Decimal(str(round(var_pct / 100, 6)))).quantize(TWO_PLACES)

    return RiskMetrics(
        **{**base,
           "annualized_volatility": round(ann_vol, 4),
           "sharpe_ratio": round(sharpe, 3) if sharpe is not None else None,
           "beta": round(beta, 3) if beta is not None else None,
           "var_95_1d_pct": round(var_pct, 3),
           "var_95_1d_amount": var_amount},
        data_note=f"Computed over {len(common_dates)} overlapping trading days.",
    )


def rebalance_suggestions(db: Session, tenant_id: int) -> list[RebalanceSuggestion]:
    holdings = tenant_holdings(db, tenant_id)
    total = current_value(holdings)
    if total <= 0:
        return []
    current_by_class: dict[str, float] = {}
    for s in _allocation(holdings, lambda h: h.asset_class):
        current_by_class[s.label] = s.pct

    suggestions = []
    for asset_class, target in TARGET_ALLOCATION.items():
        current = current_by_class.get(asset_class, 0.0)
        drift = current - target
        if abs(drift) < 5.0:
            action = "hold"
            explanation = f"{asset_class} is {current:.1f}% vs {target:.0f}% target — within the 5% band."
        elif drift > 0:
            action = "reduce"
            explanation = (
                f"{asset_class} is {current:.1f}% vs {target:.0f}% target, {drift:.1f}% overweight. "
                f"Trimming ~₹{float(total) * drift / 100:,.0f} would restore the target mix."
            )
        else:
            action = "increase"
            explanation = (
                f"{asset_class} is {current:.1f}% vs {target:.0f}% target, {-drift:.1f}% underweight. "
                f"Adding ~₹{float(total) * -drift / 100:,.0f} would restore the target mix."
            )
        suggestions.append(
            RebalanceSuggestion(
                asset_class=asset_class, current_pct=round(current, 1),
                target_pct=target, action=action, explanation=explanation,
            )
        )
    order = {"reduce": 0, "increase": 1, "hold": 2}
    suggestions.sort(key=lambda s: order[s.action])
    return suggestions
