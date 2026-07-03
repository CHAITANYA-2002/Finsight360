from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.goals import GOAL_CATEGORIES


class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="other", pattern=f"^({'|'.join(GOAL_CATEGORIES)})$")
    target_amount: Decimal = Field(gt=0)
    target_date: date | None = None


class ContributionIn(BaseModel):
    amount: Decimal = Field(gt=0)
    note: str = Field(default="", max_length=200)
    contributed_on: date | None = None


class ContributionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: Decimal
    note: str
    contributed_on: date


class GoalOut(BaseModel):
    id: int
    name: str
    category: str
    target_amount: Decimal
    saved_amount: Decimal
    remaining: Decimal
    target_date: date | None
    status: str
    progress_pct: float
    monthly_needed: Decimal | None
    on_track: bool
    pace_note: str
    created_at: datetime
