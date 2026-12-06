"""Public knowledge reads hide unpublished articles."""

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.crud_factory import create_crud_router
from app.api.v1.registry import RESOURCE_CONFIGS
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.entities import KnowledgeArticle


def test_public_knowledge_hides_unpublished_articles():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    KnowledgeArticle.__table__.create(engine)
    session_factory = sessionmaker(bind=engine)
    db = session_factory()
    db.add(
        KnowledgeArticle(
            slug="published-note",
            title_vi="Bai da xuat ban",
            content_md="noi dung",
            is_published=True,
        )
    )
    db.add(
        KnowledgeArticle(
            slug="draft-note",
            title_vi="Ban nhap",
            content_md="noi dung an",
            is_published=False,
        )
    )
    db.commit()
    draft_id = db.query(KnowledgeArticle).filter_by(slug="draft-note").one().id
    published_id = db.query(KnowledgeArticle).filter_by(slug="published-note").one().id
    db.close()

    config = next(item for item in RESOURCE_CONFIGS if item.prefix == "knowledge-articles")
    app = FastAPI()

    @app.exception_handler(AppException)
    async def handle_app(_request, exc: AppException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    def override_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    app.include_router(create_crud_router(config), prefix="/api/v1")
    client = TestClient(app)

    listed = client.get("/api/v1/knowledge-articles")
    assert listed.status_code == 200
    assert [item["slug"] for item in listed.json()["items"]] == ["published-note"]
    assert client.get(f"/api/v1/knowledge-articles/{draft_id}").status_code == 404
    shown = client.get(f"/api/v1/knowledge-articles/{published_id}")
    assert shown.status_code == 200
    assert shown.json()["content_md"] == "noi dung"
