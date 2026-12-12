"""Plan templates owned by the signed-in user."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, require_staff, require_staff_write
from app.schemas.plans import (
    PlanClientProfile,
    PlanDetailOut,
    PlanSummaryOut,
)
from app.services.plan_service import PlanService

router = APIRouter(tags=["Plan Templates"])


class SaveAsTemplateRequest(BaseModel):
    title_vi: str | None = Field(default=None, max_length=255)


class CopyPlanTemplateRequest(BaseModel):
    title_vi: str = Field(min_length=1, max_length=255)
    share_slug: str | None = Field(default=None, max_length=64)
    client: PlanClientProfile | None = None


@router.get("/my-plans/templates", response_model=list[PlanSummaryOut])
def list_plan_templates(
    user: CurrentUser = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Full workout+meal plan templates owned by the user."""
    return PlanService(db).list_templates(user.id, role=user.role)


@router.post("/my-plans/{plan_id}/save-as-template", response_model=PlanDetailOut, status_code=201)
def save_plan_as_template(
    plan_id: int,
    payload: SaveAsTemplateRequest | None = None,
    user: CurrentUser = Depends(require_staff_write),
    db: Session = Depends(get_db),
) -> dict:
    title = payload.title_vi if payload else None
    return PlanService(db).save_as_template(user.id, plan_id, title, role=user.role)


@router.post(
    "/my-plans/templates/{template_id}/copy",
    response_model=PlanDetailOut,
    status_code=201,
)
def copy_plan_template(
    template_id: int,
    payload: CopyPlanTemplateRequest,
    user: CurrentUser = Depends(require_staff_write),
    db: Session = Depends(get_db),
) -> dict:
    return PlanService(db).copy_template(
        user.id,
        template_id,
        title_vi=payload.title_vi,
        share_slug=payload.share_slug,
        client=payload.client,
        role=user.role,
    )
