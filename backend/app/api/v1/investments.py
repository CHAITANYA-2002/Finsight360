from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.core.events import DomainEvent, bus
from app.models.investing import Holding, Portfolio
from app.models.tenancy import User
from app.schemas.investing import (
    HoldingIn,
    HoldingOut,
    InvestmentOverview,
    PortfolioIn,
    PortfolioOut,
    RebalanceSuggestion,
    RiskMetrics,
)
from app.services import investment_service
from app.services.audit_service import write_audit

router = APIRouter(prefix="/investments", tags=["investments"])


@router.get("/portfolios", response_model=list[PortfolioOut])
def list_portfolios(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(Portfolio)
            .options(selectinload(Portfolio.holdings))
            .where(Portfolio.tenant_id == user.tenant_id)
        )
    )


@router.post("/portfolios", response_model=PortfolioOut, status_code=201)
def create_portfolio(
    req: PortfolioIn,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    portfolio = Portfolio(tenant_id=user.tenant_id, name=req.name)
    db.add(portfolio)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="portfolio.created",
                entity_type="portfolio", entity_id=portfolio.id, meta={"name": req.name})
    db.commit()
    return PortfolioOut(id=portfolio.id, name=portfolio.name, holdings=[])


@router.post("/portfolios/{portfolio_id}/holdings", response_model=HoldingOut, status_code=201)
def add_holding(
    portfolio_id: int,
    req: HoldingIn,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    portfolio = db.scalar(
        select(Portfolio).where(Portfolio.tenant_id == user.tenant_id, Portfolio.id == portfolio_id)
    )
    if portfolio is None:
        raise HTTPException(404, "Portfolio not found")
    holding = Holding(tenant_id=user.tenant_id, portfolio_id=portfolio.id,
                      **{**req.model_dump(), "symbol": req.symbol.upper()})
    db.add(holding)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="holding.added",
                entity_type="holding", entity_id=holding.id,
                meta={"symbol": holding.symbol, "quantity": str(holding.quantity)})
    bus.publish(db, DomainEvent(name="holding.changed", tenant_id=user.tenant_id, user_id=user.id))
    db.commit()
    return holding


@router.delete("/holdings/{holding_id}", status_code=204)
def remove_holding(
    holding_id: int,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    holding = db.scalar(
        select(Holding).where(Holding.tenant_id == user.tenant_id, Holding.id == holding_id)
    )
    if holding is None:
        raise HTTPException(404, "Holding not found")
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="holding.removed",
                entity_type="holding", entity_id=holding.id, meta={"symbol": holding.symbol})
    db.delete(holding)
    bus.publish(db, DomainEvent(name="holding.changed", tenant_id=user.tenant_id, user_id=user.id))
    db.commit()


@router.get("/overview", response_model=InvestmentOverview)
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return investment_service.overview(db, user.tenant_id)


@router.get("/risk", response_model=RiskMetrics)
def risk(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return investment_service.risk_metrics(db, user.tenant_id)


@router.get("/rebalance", response_model=list[RebalanceSuggestion])
def rebalance(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return investment_service.rebalance_suggestions(db, user.tenant_id)
