"""Savings goals: creation, contributions, and pace tracking.

Progress is computed from contributions on every read. "On track" compares
the amount saved against where a straight-line schedule (created_at →
target_date) says you should be today, so the user gets an honest pace signal
and a monthly-needed figure to hit the target.
"""

from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.events import DomainEvent, bus
from app.models.goals import GoalContribution, SavingsGoal
from app.models.tenancy import User
from app.schemas.goals import ContributionIn, GoalIn, GoalOut
from app.services.audit_service import write_audit
from app.services.notification_service import notify

TWO_PLACES = Decimal("0.01")


def _saved_amount(db: Session, goal_id: int) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(GoalContribution.amount), 0)).where(
            GoalContribution.goal_id == goal_id
        )
    )
    return Decimal(total or 0).quantize(TWO_PLACES)


def _months_between(start: date, end: date) -> float:
    return max(0.0, (end.year - start.year) * 12 + (end.month - start.month) + (end.day - start.day) / 30.0)


def goal_view(db: Session, goal: SavingsGoal, today: date | None = None) -> GoalOut:
    today = today or date.today()
    target = Decimal(goal.target_amount)
    saved = _saved_amount(db, goal.id)
    remaining = max(Decimal("0"), target - saved).quantize(TWO_PLACES)
    progress = float(min(saved / target, Decimal("1")) * 100) if target > 0 else 0.0

    monthly_needed: Decimal | None = None
    on_track = True
    pace_note = "No deadline — contribute at your own pace."

    if goal.status == "achieved" or saved >= target:
        on_track = True
        pace_note = "🎉 Goal reached."
    elif goal.target_date:
        created = goal.created_at.date()
        total_span = _months_between(created, goal.target_date)
        elapsed = _months_between(created, today)
        months_left = _months_between(today, goal.target_date)
        if goal.target_date < today:
            on_track = False
            pace_note = f"Deadline passed — ₹{remaining:,.0f} still to go."
        elif total_span > 0:
            expected = target * Decimal(str(min(elapsed / total_span, 1.0)))
            on_track = saved >= expected
            monthly_needed = (remaining / Decimal(str(max(months_left, 0.5)))).quantize(TWO_PLACES)
            if on_track:
                pace_note = f"On track — about ₹{monthly_needed:,.0f}/month keeps you on pace."
            else:
                behind = (expected - saved).quantize(TWO_PLACES)
                pace_note = f"₹{behind:,.0f} behind schedule — ₹{monthly_needed:,.0f}/month to catch up."

    return GoalOut(
        id=goal.id, name=goal.name, category=goal.category,
        target_amount=target.quantize(TWO_PLACES), saved_amount=saved, remaining=remaining,
        target_date=goal.target_date, status="achieved" if saved >= target else goal.status,
        progress_pct=round(progress, 1), monthly_needed=monthly_needed,
        on_track=on_track, pace_note=pace_note, created_at=goal.created_at,
    )


def list_goals(db: Session, tenant_id: int) -> list[GoalOut]:
    goals = db.scalars(
        select(SavingsGoal).where(SavingsGoal.tenant_id == tenant_id).order_by(SavingsGoal.created_at.desc())
    ).all()
    return [goal_view(db, g) for g in goals]


def _get(db: Session, tenant_id: int, goal_id: int) -> SavingsGoal:
    goal = db.scalar(
        select(SavingsGoal)
        .options(selectinload(SavingsGoal.contributions))
        .where(SavingsGoal.tenant_id == tenant_id, SavingsGoal.id == goal_id)
    )
    if goal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Goal not found")
    return goal


def create_goal(db: Session, user: User, data: GoalIn) -> GoalOut:
    if data.target_date and data.target_date < date.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Target date is in the past")
    goal = SavingsGoal(
        tenant_id=user.tenant_id, name=data.name, category=data.category,
        target_amount=data.target_amount, target_date=data.target_date,
    )
    db.add(goal)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="goal.created",
                entity_type="savings_goal", entity_id=goal.id,
                meta={"name": goal.name, "target": str(goal.target_amount)})
    bus.publish(db, DomainEvent(name="goal.changed", tenant_id=user.tenant_id, user_id=user.id))
    db.commit()
    return goal_view(db, goal)


def delete_goal(db: Session, user: User, goal_id: int) -> None:
    goal = _get(db, user.tenant_id, goal_id)
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="goal.deleted",
                entity_type="savings_goal", entity_id=goal.id, meta={"name": goal.name})
    db.delete(goal)
    db.commit()


def add_contribution(db: Session, user: User, goal_id: int, data: ContributionIn) -> GoalOut:
    goal = _get(db, user.tenant_id, goal_id)
    was_achieved = _saved_amount(db, goal.id) >= Decimal(goal.target_amount)
    db.add(GoalContribution(
        tenant_id=user.tenant_id, goal_id=goal.id, amount=data.amount,
        note=data.note, contributed_on=data.contributed_on or date.today(),
    ))
    db.flush()
    saved = _saved_amount(db, goal.id)
    newly_achieved = not was_achieved and saved >= Decimal(goal.target_amount)
    if newly_achieved:
        goal.status = "achieved"
        notify(db, tenant_id=user.tenant_id, kind="goal",
               title=f"Goal achieved: {goal.name} 🎉",
               body=f"You've saved ₹{saved:,.0f} toward your ₹{goal.target_amount:,.0f} target.")
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="goal.contribution_added",
                entity_type="savings_goal", entity_id=goal.id,
                meta={"amount": str(data.amount), "achieved": newly_achieved})
    bus.publish(db, DomainEvent(name="goal.changed", tenant_id=user.tenant_id, user_id=user.id))
    db.commit()
    return goal_view(db, goal)
