from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.investing import ASSET_CLASSES


class PortfolioIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class HoldingIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=30)
    name: str = ""
    asset_class: str = Field(default="equity", pattern=f"^({'|'.join(ASSET_CLASSES)})$")
    sector: str = ""
    quantity: Decimal = Field(gt=0)
    avg_buy_price: Decimal = Field(ge=0)
    current_price: Decimal = Field(ge=0)


class HoldingOut(HoldingIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    portfolio_id: int


class PortfolioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    holdings: list[HoldingOut]


class RiskMetrics(BaseModel):
    invested_value: Decimal
    current_value: Decimal
    unrealized_pnl: Decimal
    unrealized_pnl_pct: float
    annualized_volatility: float | None
    sharpe_ratio: float | None
    beta: float | None
    var_95_1d_pct: float | None  # 1-day 95% historical VaR as % of portfolio
    var_95_1d_amount: Decimal | None
    data_note: str


class AllocationSlice(BaseModel):
    label: str
    value: Decimal
    pct: float


class RebalanceSuggestion(BaseModel):
    asset_class: str
    current_pct: float
    target_pct: float
    action: str  # increase | reduce | hold
    explanation: str


class InvestmentOverview(BaseModel):
    current_value: Decimal
    invested_value: Decimal
    unrealized_pnl: Decimal
    allocation_by_class: list[AllocationSlice]
    allocation_by_sector: list[AllocationSlice]
    diversification_score: float  # 0-100
    concentration_flag: str | None
