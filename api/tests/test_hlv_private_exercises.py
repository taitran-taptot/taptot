"""HLV private exercises stay out of the public library."""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.security import Role, create_access_token, hash_password
from app.main import create_app
from app.models.base import Base
from app.models.entities import Exercise, MuscleGroup, User


def _app_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    return TestClient(app), Session


def _add_user(Session, *, email: str, role: str) -> str:
    uid = str(uuid4())
    db = Session()
    db.add(
        User(
            id=uid,
            email=email,
            password_hash=hash_password("Secret12"),
            display_name=email.split("@")[0],
            role=role,
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.close()
    return uid


def _bearer(user_id: str, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, role)}"}


def _seed_muscle(Session) -> int:
    db = Session()
    mg = MuscleGroup(slug="chest", name_vi="Ngực", sort_order=1)
    db.add(mg)
    db.commit()
    mg_id = mg.id
    db.close()
    return mg_id


def test_private_exercise_hidden_from_library_and_admin_catalog():
    client, Session = _app_client()
    a = _add_user(Session, email="a@example.com", role=Role.CTV.value)
    b = _add_user(Session, email="b@example.com", role=Role.CTV.value)
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    mg_id = _seed_muscle(Session)
    now = datetime.now(UTC)
    db = Session()
    db.add(
        Exercise(
            name_vi="Public push",
            muscle_group_id=mg_id,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
    )
    db.commit()
    db.close()

    created = client.post(
        "/api/v1/my-exercises",
        json={"name_vi": "Bài riêng A", "muscle_group_id": mg_id, "exercise_type": "main"},
        headers=_bearer(a, Role.CTV.value),
    )
    assert created.status_code == 201, created.text
    priv_id = created.json()["id"]
    assert created.json()["owner_user_id"] == a
    assert created.json()["is_private"] is True

    public = client.get("/api/v1/search/exercises")
    names = [i["name_vi"] for i in public.json()["items"]]
    assert "Bài riêng A" not in names
    assert "Public push" in names

    with_mine = client.get(
        "/api/v1/search/exercises?include_mine=true",
        headers=_bearer(a, Role.CTV.value),
    )
    mine_names = [i["name_vi"] for i in with_mine.json()["items"]]
    assert "Bài riêng A" in mine_names
    assert "Public push" in mine_names

    only_mine = client.get(
        "/api/v1/search/exercises?mine_only=true",
        headers=_bearer(a, Role.CTV.value),
    )
    only_names = [i["name_vi"] for i in only_mine.json()["items"]]
    assert "Bài riêng A" in only_names
    assert "Public push" not in only_names

    listed = client.get("/api/v1/my-exercises?page=1&page_size=12", headers=_bearer(a, Role.CTV.value))
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["name_vi"] == "Bài riêng A"

    other_mine = client.get(
        "/api/v1/search/exercises?include_mine=true",
        headers=_bearer(b, Role.CTV.value),
    )
    assert "Bài riêng A" not in [i["name_vi"] for i in other_mine.json()["items"]]

    admin_cat = client.get("/api/v1/admin/exercises", headers=_bearer(admin_id, Role.ADMIN.value))
    assert "Bài riêng A" not in [i["name_vi"] for i in admin_cat.json()["items"]]

    detail = client.get(f"/api/v1/search/exercises/{priv_id}")
    assert detail.status_code == 404

    own_detail = client.get(
        f"/api/v1/search/exercises/{priv_id}",
        headers=_bearer(a, Role.CTV.value),
    )
    assert own_detail.status_code == 200


def test_only_owner_can_attach_private_exercise():
    client, Session = _app_client()
    a = _add_user(Session, email="a@example.com", role=Role.CTV.value)
    b = _add_user(Session, email="b@example.com", role=Role.CTV.value)
    mg_id = _seed_muscle(Session)

    priv = client.post(
        "/api/v1/my-exercises",
        json={"name_vi": "Row riêng", "muscle_group_id": mg_id},
        headers=_bearer(a, Role.CTV.value),
    )
    ex_id = priv.json()["id"]

    plan_a = client.post(
        "/api/v1/my-plans",
        json={"title_vi": "Lịch A", "source": "manual", "duration_weeks": 1, "day_count": 1, "days": []},
        headers=_bearer(a, Role.CTV.value),
    )
    assert plan_a.status_code == 201, plan_a.text
    id_a = plan_a.json()["id"]

    ok = client.put(
        f"/api/v1/my-plans/{id_a}/content",
        json={
            "sync_days": True,
            "days": [
                {
                    "day_number": 1,
                    "title_vi": "Ngày 1",
                    "exercises": [{"exercise_id": ex_id, "section": "main", "sets": 3, "reps": "8"}],
                    "meals": [],
                }
            ],
        },
        headers=_bearer(a, Role.CTV.value),
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["days"][0]["exercises"][0]["name_vi"] == "Row riêng"
    token = ok.json()["share_token"]
    shared = client.get(f"/api/v1/plans/share/{token}")
    assert shared.status_code == 200
    assert shared.json()["days"][0]["exercises"][0]["name_vi"] == "Row riêng"

    plan_b = client.post(
        "/api/v1/my-plans",
        json={"title_vi": "Lịch B", "source": "manual", "duration_weeks": 1, "day_count": 1, "days": []},
        headers=_bearer(b, Role.CTV.value),
    )
    id_b = plan_b.json()["id"]
    denied = client.put(
        f"/api/v1/my-plans/{id_b}/content",
        json={
            "sync_days": True,
            "days": [
                {
                    "day_number": 1,
                    "title_vi": "Ngày 1",
                    "exercises": [{"exercise_id": ex_id, "section": "main", "sets": 3, "reps": "8"}],
                    "meals": [],
                }
            ],
        },
        headers=_bearer(b, Role.CTV.value),
    )
    assert denied.status_code == 400

    listed = client.get("/api/v1/my-exercises", headers=_bearer(b, Role.CTV.value))
    assert listed.json()["items"] == []


def test_owner_crud_and_used_delete_hides_without_dropping_plan():
    client, Session = _app_client()
    owner = _add_user(Session, email="owner@example.com", role=Role.CTV.value)
    other = _add_user(Session, email="other@example.com", role=Role.CTV.value)
    mg_id = _seed_muscle(Session)
    owner_h = _bearer(owner, Role.CTV.value)
    other_h = _bearer(other, Role.CTV.value)

    created = client.post(
        "/api/v1/my-exercises",
        json={"name_vi": "Bài gốc", "muscle_group_id": mg_id, "exercise_type": "main"},
        headers=owner_h,
    )
    assert created.status_code == 201, created.text
    ex_id = created.json()["id"]

    renamed = client.patch(
        f"/api/v1/my-exercises/{ex_id}",
        json={"name_vi": "Bài đã sửa"},
        headers=owner_h,
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name_vi"] == "Bài đã sửa"

    assert client.patch(
        f"/api/v1/my-exercises/{ex_id}",
        json={"name_vi": "Không được"},
        headers=other_h,
    ).status_code == 403
    assert client.delete(f"/api/v1/my-exercises/{ex_id}", headers=other_h).status_code == 403

    plan = client.post(
        "/api/v1/my-plans",
        json={"title_vi": "Lịch có bài riêng", "source": "manual", "duration_weeks": 1, "day_count": 1, "days": []},
        headers=owner_h,
    )
    assert plan.status_code == 201, plan.text
    plan_id = plan.json()["id"]
    saved = client.put(
        f"/api/v1/my-plans/{plan_id}/content",
        json={
            "sync_days": True,
            "days": [
                {
                    "day_number": 1,
                    "title_vi": "Ngày 1",
                    "exercises": [{"exercise_id": ex_id, "section": "main", "sets": 3, "reps": "8"}],
                    "meals": [],
                }
            ],
        },
        headers=owner_h,
    )
    assert saved.status_code == 200, saved.text

    hidden = client.delete(f"/api/v1/my-exercises/{ex_id}", headers=owner_h)
    assert hidden.status_code == 204
    listed = client.get("/api/v1/my-exercises", headers=owner_h)
    assert listed.json()["items"] == []
    kept = client.get(f"/api/v1/my-plans/{plan_id}", headers=owner_h)
    assert kept.status_code == 200
    assert kept.json()["days"][0]["exercises"][0]["name_vi"] == "Bài đã sửa"
    db = Session()
    row = db.get(Exercise, ex_id)
    assert row is not None
    assert row.is_active is False
    db.close()

    unused = client.post(
        "/api/v1/my-exercises",
        json={"name_vi": "Bài chưa dùng", "muscle_group_id": mg_id},
        headers=owner_h,
    )
    assert unused.status_code == 201, unused.text
    unused_id = unused.json()["id"]
    gone = client.delete(f"/api/v1/my-exercises/{unused_id}", headers=owner_h)
    assert gone.status_code == 204
    names = [
        item["name_vi"]
        for item in client.get("/api/v1/my-exercises", headers=owner_h).json()["items"]
    ]
    assert "Bài chưa dùng" not in names
    db = Session()
    assert db.get(Exercise, unused_id) is None
    db.close()


def test_generator_name_lookups_skip_private_exercises():
    _client, Session = _app_client()
    owner = _add_user(Session, email="lookup@example.com", role=Role.CTV.value)
    mg_id = _seed_muscle(Session)
    now = datetime.now(UTC)
    db = Session()
    db.add_all(
        [
            Exercise(
                name_vi="Cầu mông",
                muscle_group_id=mg_id,
                exercise_type="main",
                is_active=True,
                owner_user_id=owner,
                created_by=owner,
                created_at=now,
                updated_at=now,
            ),
            Exercise(
                name_vi="Plank riêng",
                name_en="Front Plank on Elbows private",
                muscle_group_id=mg_id,
                exercise_type="main",
                is_active=False,
                owner_user_id=owner,
                created_by=owner,
                created_at=now,
                updated_at=now,
            ),
            Exercise(
                name_vi="Nhảy dang chân riêng",
                name_en="Jumping Jack private",
                muscle_group_id=mg_id,
                exercise_type="cardio",
                is_active=True,
                owner_user_id=owner,
                created_by=owner,
                created_at=now,
                updated_at=now,
            ),
            Exercise(
                name_vi="Giãn riêng",
                name_en="doorway chest private",
                muscle_group_id=mg_id,
                exercise_type="cooldown",
                is_active=True,
                owner_user_id=owner,
                created_by=owner,
                created_at=now,
                updated_at=now,
            ),
        ]
    )
    db.commit()
    from app.services.workout_generation.assemble import (
        _lookup_canonical_stretches,
        _lookup_elbow_plank,
        _lookup_general_warmup,
    )
    from app.services.workout_generation.kit_schedule import _lookup_named

    assert _lookup_named(db, [("Glute Bridge", "Cầu mông")]) is None
    assert _lookup_elbow_plank(shortlists={}, used_ids=set(), db=db) is None
    assert _lookup_canonical_stretches(db, ["chest"], already=set()) == []
    warmup = _lookup_general_warmup(
        meta_by_id=None,
        shortlists=None,
        equipment_slugs=[],
        db=db,
    )
    assert warmup is None
    public = Exercise(
        name_vi="Cầu mông",
        muscle_group_id=mg_id,
        exercise_type="main",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(public)
    db.commit()
    found = _lookup_named(db, [("Glute Bridge", "Cầu mông")])
    assert found is not None
    assert found.id == public.id
    assert found.owner_user_id is None
    db.close()


def test_my_exercises_search_filter_and_sort():
    client, Session = _app_client()
    owner = _add_user(Session, email="mine@example.com", role=Role.CTV.value)
    mg_id = _seed_muscle(Session)
    headers = _bearer(owner, Role.CTV.value)
    for name, kind in (("Zumba riêng", "cardio"), ("Aerobics riêng", "main")):
        created = client.post(
            "/api/v1/my-exercises",
            json={"name_vi": name, "muscle_group_id": mg_id, "exercise_type": kind},
            headers=headers,
        )
        assert created.status_code == 201, created.text

    found = client.get("/api/v1/my-exercises?q=zumba", headers=headers)
    assert found.status_code == 200, found.text
    assert [item["name_vi"] for item in found.json()["items"]] == ["Zumba riêng"]

    cardio = client.get("/api/v1/my-exercises?exercise_type=cardio", headers=headers)
    assert [item["name_vi"] for item in cardio.json()["items"]] == ["Zumba riêng"]

    named = client.get("/api/v1/my-exercises?sort=name", headers=headers)
    assert [item["name_vi"] for item in named.json()["items"]] == ["Aerobics riêng", "Zumba riêng"]

    bad = client.get("/api/v1/my-exercises?sort=nope", headers=headers)
    assert bad.status_code == 400
