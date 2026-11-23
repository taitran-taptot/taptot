from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import (
    require_admin,
    require_admin_write,
    require_ops,
    require_ops_write,
    require_staff,
    require_staff_write,
)
from app.core.security import Role
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.pagination import PaginatedResponse, PaginationParams
from app.models.entities import Equipment, Exercise, ExerciseEquipment, MuscleGroup
from app.schemas.auth import (
    CreateEmployeeRequest,
    CreateStaffRequest,
    UserResponse,
    _password_has_letter_and_digit,
)
from app.services.admin_exercise_service import AdminExerciseService, exercise_to_dict
from app.services.admin_food_service import AdminFoodService
from app.services.admin_stats_service import AdminStatsService
from app.services.auth_service import AuthService
from app.services.trainer_contact_service import TrainerContactService

router = APIRouter(prefix="/admin", tags=["Admin"])


class TrainerContactPatch(BaseModel):
    status: str | None = None
    admin_note: str | None = Field(default=None, max_length=2000)


@router.get("/trainer-contacts")
def admin_list_trainer_contacts(
    pagination: Annotated[PaginationParams, Depends()],
    db: Session = Depends(get_db),
    _user=Depends(require_ops),
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    created_from: date | None = Query(default=None),
    created_to: date | None = Query(default=None),
):
    return TrainerContactService(db).list_leads(
        pagination,
        q=q,
        status=status,
        created_from=created_from,
        created_to=created_to,
    )


@router.patch("/trainer-contacts/{lead_id}")
def admin_update_trainer_contact(
    lead_id: int,
    payload: TrainerContactPatch,
    db: Session = Depends(get_db),
    _user=Depends(require_ops_write),
):
    return TrainerContactService(db).update_lead(lead_id, payload.model_dump(exclude_unset=True))


@router.get("/stats")
def admin_stats(
    db: Session = Depends(get_db),
    user=Depends(require_ops),
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
):
    service = AdminStatsService(db)
    if user.role == Role.NV:
        return service.ops_stats()
    return service.year_stats(year, month=month)


class EquipmentIdsIn(BaseModel):
    equipment_ids: list[int] = Field(default_factory=list)


class UpdateEmployeeIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool | None = None

    @field_validator("password")
    @classmethod
    def password_complexity(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return _password_has_letter_and_digit(value)

    @model_validator(mode="after")
    def require_a_change(self) -> "UpdateEmployeeIn":
        if (
            self.display_name is None
            and self.email is None
            and self.password is None
            and self.is_active is None
        ):
            raise ValueError("Cần ít nhất một trường để cập nhật")
        return self


@router.get("/employees")
def admin_list_employees(
    pagination: Annotated[PaginationParams, Depends()],
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
    q: str | None = Query(default=None),
    created_from: date | None = Query(default=None),
    created_to: date | None = Query(default=None),
    status: str | None = Query(default=None),
    sort: str = Query(default="created_desc"),
):
    return AuthService(db).list_employees(
        pagination,
        q=q,
        created_from=created_from,
        created_to=created_to,
        status=status,
        sort=sort,
    )


@router.patch("/employees/{user_id}")
def admin_update_employee(
    user_id: str,
    payload: UpdateEmployeeIn,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin_write),
):
    return AuthService(db).update_employee(
        user_id,
        display_name=payload.display_name,
        email=str(payload.email) if payload.email is not None else None,
        password=payload.password,
        is_active=payload.is_active,
    )


@router.delete("/employees/{user_id}", status_code=204)
def admin_delete_employee(
    user_id: str,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin_write),
):
    AuthService(db).delete_employee(user_id)
    return None


@router.post("/employees", response_model=UserResponse, status_code=201)
def admin_create_employee(
    payload: CreateEmployeeRequest,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin_write),
) -> UserResponse:
    user = AuthService(db).create_employee(payload.email, payload.password, payload.display_name)
    return UserResponse(
        id=str(user.id),
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        email_verified=user.email_verified_at is not None,
    )


@router.post("/staff", response_model=UserResponse, status_code=201)
def admin_create_staff(
    payload: CreateStaffRequest,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin_write),
) -> UserResponse:
    user = AuthService(db).create_staff(
        payload.email, payload.password, payload.display_name, payload.role
    )
    return UserResponse(
        id=str(user.id),
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        email_verified=user.email_verified_at is not None,
    )


@router.get("/exercises")
def admin_list_exercises(
    pagination: Annotated[PaginationParams, Depends()],
    db: Session = Depends(get_db),
    user=Depends(require_staff),
    q: str | None = Query(default=None),
    muscle_group_id: int | None = None,
    movement_pattern: str | None = None,
    movement_role: str | None = None,
    venue: str | None = None,
    difficulty: int | None = None,
    is_active: bool | None = None,
    exercise_type: str | None = None,
    mine: bool = Query(default=False),
):
    query = (
        db.query(Exercise, MuscleGroup)
        .join(MuscleGroup, MuscleGroup.id == Exercise.muscle_group_id)
        .filter(Exercise.owner_user_id.is_(None))
    )
    if mine:
        query = query.filter(Exercise.created_by == user.id)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            (Exercise.name_vi.ilike(term)) | (Exercise.name_en.ilike(term))
        )
    if muscle_group_id is not None:
        query = query.filter(Exercise.muscle_group_id == muscle_group_id)
    if movement_pattern:
        query = query.filter(Exercise.movement_pattern == movement_pattern)
    if movement_role:
        query = query.filter(Exercise.movement_role == movement_role)
    if venue:
        query = query.filter(Exercise.venue == venue)
    if difficulty is not None:
        query = query.filter(Exercise.difficulty == difficulty)
    if is_active is not None:
        query = query.filter(Exercise.is_active.is_(is_active))
    if exercise_type:
        query = query.filter(Exercise.exercise_type == exercise_type)
    total = query.count()
    rows = (
        query.order_by(Exercise.id.asc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
        .all()
    )
    items: list[dict[str, Any]] = []
    for ex, mg in rows:
        items.append(exercise_to_dict(ex, mg))
    return PaginatedResponse.create(items, total, pagination.page, pagination.page_size)


class AdminExerciseIn(BaseModel):
    name_vi: str = Field(min_length=1, max_length=200)
    name_en: str | None = None
    muscle_group_id: int
    exercise_type: str = "main"
    movement_role: str | None = None
    movement_pattern: str | None = None
    venue: str | None = None
    difficulty: int = 2
    notes_vi: str | None = None
    is_active: bool = True


class AdminExercisePatch(BaseModel):
    name_vi: str | None = Field(default=None, min_length=1, max_length=200)
    name_en: str | None = None
    muscle_group_id: int | None = None
    exercise_type: str | None = None
    movement_role: str | None = None
    movement_pattern: str | None = None
    venue: str | None = None
    difficulty: int | None = None
    notes_vi: str | None = None
    is_active: bool | None = None


@router.get("/exercises/{exercise_id}/equipment")
def admin_get_exercise_equipment(
    exercise_id: int,
    db: Session = Depends(get_db),
    _staff=Depends(require_staff),
):
    if not db.get(Exercise, exercise_id):
        raise NotFoundError("Exercise", exercise_id)
    rows = (
        db.query(ExerciseEquipment.equipment_id)
        .filter(ExerciseEquipment.exercise_id == exercise_id)
        .all()
    )
    return {"equipment_ids": [int(r[0]) for r in rows]}


@router.put("/exercises/{exercise_id}/equipment")
def admin_put_exercise_equipment(
    exercise_id: int,
    payload: EquipmentIdsIn,
    db: Session = Depends(get_db),
    _staff=Depends(require_staff_write),
):
    if not db.get(Exercise, exercise_id):
        raise NotFoundError("Exercise", exercise_id)
    ids = sorted({int(i) for i in payload.equipment_ids if int(i) > 0})
    if ids:
        found = {
            int(r[0])
            for r in db.query(Equipment.id).filter(Equipment.id.in_(ids)).all()
        }
        missing = [i for i in ids if i not in found]
        if missing:
            raise BadRequestError(f"Không tìm thấy equipment_id: {missing}")
    db.query(ExerciseEquipment).filter(ExerciseEquipment.exercise_id == exercise_id).delete()
    for eid in ids:
        db.add(ExerciseEquipment(exercise_id=exercise_id, equipment_id=eid))
    db.commit()
    return {"equipment_ids": ids}


@router.post("/exercises", status_code=201)
def admin_create_exercise(
    payload: AdminExerciseIn,
    db: Session = Depends(get_db),
    user=Depends(require_admin_write),
):
    return AdminExerciseService(db).create(payload.model_dump(), created_by=user.id)


@router.patch("/exercises/{exercise_id}")
def admin_update_exercise(
    exercise_id: int,
    payload: AdminExercisePatch,
    db: Session = Depends(get_db),
    user=Depends(require_staff_write),
):
    return AdminExerciseService(db).update(
        exercise_id, payload.model_dump(exclude_unset=True), actor=user
    )


class AdminFoodIn(BaseModel):
    name_vi: str = Field(min_length=1, max_length=200)
    category_id: int | None = None
    serving_size: str = "100g"
    serving_grams: float = Field(default=100, gt=0)
    kcal_100g: float = Field(ge=0)
    protein_100g: float = Field(ge=0)
    carbs_100g: float = Field(ge=0)
    fat_100g: float = Field(ge=0)
    image_url: str | None = None
    is_common: bool = False
    prep_state: str | None = None
    status: str = "active"
    slug: str | None = Field(default=None, max_length=150)


class AdminFoodPatch(BaseModel):
    name_vi: str | None = Field(default=None, min_length=1, max_length=200)
    category_id: int | None = None
    serving_size: str | None = None
    serving_grams: float | None = Field(default=None, gt=0)
    kcal_100g: float | None = Field(default=None, ge=0)
    protein_100g: float | None = Field(default=None, ge=0)
    carbs_100g: float | None = Field(default=None, ge=0)
    fat_100g: float | None = Field(default=None, ge=0)
    image_url: str | None = None
    is_common: bool | None = None
    prep_state: str | None = None
    status: str | None = None
    slug: str | None = Field(default=None, max_length=150)


@router.get("/foods")
def admin_list_foods(
    pagination: Annotated[PaginationParams, Depends()],
    db: Session = Depends(get_db),
    user=Depends(require_staff),
    q: str | None = Query(default=None),
    category_id: int | None = None,
    status: str | None = None,
    mine: bool = Query(default=False),
):
    return AdminFoodService(db).list_admin(
        pagination,
        q=q,
        category_id=category_id,
        status=status,
        mine_user_id=user.id if mine else None,
    )


@router.post("/foods", status_code=201)
def admin_create_food(
    payload: AdminFoodIn,
    db: Session = Depends(get_db),
    user=Depends(require_staff_write),
):
    return AdminFoodService(db).create(**payload.model_dump(), created_by=user.id)


@router.patch("/foods/{food_id}")
def admin_update_food(
    food_id: int,
    payload: AdminFoodPatch,
    db: Session = Depends(get_db),
    user=Depends(require_staff_write),
):
    return AdminFoodService(db).update(
        food_id, payload.model_dump(exclude_unset=True), actor=user
    )
