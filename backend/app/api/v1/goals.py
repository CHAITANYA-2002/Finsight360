from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.models.goals import SavingsGoal
from app.models.tenancy import User
from app.schemas.goals import ContributionIn, ContributionOut, GoalIn, GoalOut
from app.services import goal_service

router = APIRouter(prefix="/goals", tags=["goals"])


@router.get("", response_model=list[GoalOut])
def list_goals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return goal_service.list_goals(db, user.tenant_id)


@router.post("", response_model=GoalOut, status_code=201)
def create_goal(
    req: GoalIn,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    return goal_service.create_goal(db, user, req)


@router.delete("/{goal_id}", status_code=204)
def delete_goal(
    goal_id: int,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    goal_service.delete_goal(db, user, goal_id)


@router.post("/{goal_id}/contributions", response_model=GoalOut)
def add_contribution(
    goal_id: int,
    req: ContributionIn,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    return goal_service.add_contribution(db, user, goal_id, req)


@router.get("/{goal_id}/contributions", response_model=list[ContributionOut])
def list_contributions(
    goal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal = db.scalar(
        select(SavingsGoal)
        .options(selectinload(SavingsGoal.contributions))
        .where(SavingsGoal.tenant_id == user.tenant_id, SavingsGoal.id == goal_id)
    )
    if goal is None:
        from fastapi import HTTPException

        raise HTTPException(404, "Goal not found")
    return sorted(goal.contributions, key=lambda c: c.contributed_on, reverse=True)
