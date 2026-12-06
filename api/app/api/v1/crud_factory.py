from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.v1.filters import parse_list_filters
from app.core.database import get_db
from app.core.deps import (
    CurrentUser,
    assert_admin_step_up,
    get_current_user,
    get_current_user_optional,
    require_admin_write,
)
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import Role
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.permissions import AccessPolicy
from app.repositories.base import BaseRepository, ResourceConfig
from app.schemas.dynamic import build_schemas, model_to_dict


def _public_required(config: ResourceConfig, user: CurrentUser | None) -> dict[str, Any] | None:
    if not config.public_equals:
        return None
    if user is not None and user.role == Role.ADMIN:
        return None
    return dict(config.public_equals)


def _reject_hidden(config: ResourceConfig, user: CurrentUser | None, instance: Any) -> None:
    required = _public_required(config, user)
    if not required:
        return
    for key, value in required.items():
        if bool(getattr(instance, key)) != bool(value):
            raise NotFoundError(config.name, getattr(instance, config.pk_fields[0], ""))


def _can_read(policy: AccessPolicy, user: CurrentUser | None) -> bool:
    if policy == AccessPolicy.PUBLIC_READ:
        return True
    if policy == AccessPolicy.ADMIN:
        return user is not None and user.role.value == "admin"
    return user is not None


def _can_write(policy: AccessPolicy, user: CurrentUser | None, admin_required: bool) -> bool:
    if admin_required:
        return user is not None and user.role.value == "admin"
    if policy == AccessPolicy.ADMIN:
        return user is not None and user.role.value == "admin"
    if policy in (AccessPolicy.OWNER, AccessPolicy.AUTH_READ):
        return user is not None
    if policy == AccessPolicy.PUBLIC_READ:
        return user is not None and user.role.value == "admin"
    return False


def _owner_id_for_list(policy: AccessPolicy, config: ResourceConfig, user: CurrentUser | None) -> str | None:
    if not user:
        return None
    if policy == AccessPolicy.OWNER:
        return user.id
    if policy == AccessPolicy.AUTH_READ and config.ownership_hops:
        return user.id
    return None


def _assert_access(
    repository: BaseRepository,
    instance: Any,
    user: CurrentUser,
    policy: AccessPolicy,
    config: ResourceConfig,
) -> None:
    if policy == AccessPolicy.ADMIN and user.role.value != "admin":
        raise ForbiddenError()
    if policy == AccessPolicy.OWNER and not repository.check_owner(instance, user.id, user.role.value):
        raise ForbiddenError()
    if policy == AccessPolicy.AUTH_READ and config.ownership_hops:
        repository.verify_parent_ownership(instance, user.id, user.role.value)


def create_crud_router(config: ResourceConfig) -> APIRouter:
    exclude_create = frozenset({config.owner_field}) if config.owner_field else frozenset()
    hidden = frozenset(config.omit_fields)
    read_schema, create_schema, update_schema = build_schemas(
        config.model,
        config.name,
        exclude_create_fields=exclude_create,
        omit_fields=hidden,
    )
    router = APIRouter(prefix=f"/{config.prefix}", tags=[config.tag])
    policy = AccessPolicy(config.policy)

    def _read_dict(instance: Any, *, list_view: bool = False) -> dict[str, Any]:
        skip = hidden | frozenset(config.list_omit_fields) if list_view else hidden
        data = model_to_dict(instance, omit=skip)
        if list_view:
            for field in config.list_omit_fields:
                data.setdefault(field, "")
        return data

    pk_names = config.pk_fields

    if len(pk_names) == 1:
        pk_name = pk_names[0]

        @router.get("", response_model=PaginatedResponse[read_schema])  # type: ignore[valid-type]
        def list_items(
            request: Request,
            pagination: Annotated[PaginationParams, Depends()],
            db: Session = Depends(get_db),
            user: CurrentUser | None = Depends(get_current_user_optional),
        ):
            if not _can_read(policy, user):
                raise ForbiddenError()
            repository = BaseRepository(db, config)
            owner_id = _owner_id_for_list(policy, config, user)
            filters = parse_list_filters(request, config)
            items, total = repository.list(
                pagination,
                owner_id,
                filters,
                required=_public_required(config, user),
            )
            payload = [read_schema.model_validate(_read_dict(item, list_view=True)) for item in items]
            return PaginatedResponse.create(
                payload,
                total,
                pagination.page,
                pagination.page_size,
            )

        if config.allow_detail:

            @router.get(f"/{{{pk_name}}}", response_model=read_schema)  # type: ignore[valid-type]
            def get_item(
                request: Request,
                db: Session = Depends(get_db),
                user: CurrentUser | None = Depends(get_current_user_optional),
            ):
                if not _can_read(policy, user):
                    raise ForbiddenError()
                pk_value = request.path_params[pk_name]
                repository = BaseRepository(db, config)
                instance = repository.get_or_404({pk_name: _cast_pk(pk_value, config.model, pk_name)})
                _reject_hidden(config, user, instance)
                if user and policy in (
                    AccessPolicy.OWNER,
                    AccessPolicy.AUTH_READ,
                    AccessPolicy.ADMIN,
                ):
                    _assert_access(repository, instance, user, policy, config)
                return read_schema.model_validate(_read_dict(instance))

        if not config.read_only and config.allow_create:

            @router.post("", response_model=read_schema, status_code=201)  # type: ignore[valid-type]
            def create_item(
                payload: create_schema,  # type: ignore[valid-type]
                request: Request,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user),
            ):
                admin_only = policy == AccessPolicy.PUBLIC_READ
                if not _can_write(policy, user, admin_only):
                    raise ForbiddenError()
                if admin_only or policy == AccessPolicy.ADMIN:
                    assert_admin_step_up(request, user, request.headers.get("authorization"))
                repository = BaseRepository(db, config)
                data = payload.model_dump(exclude_unset=True)
                if config.owner_field and policy == AccessPolicy.OWNER:
                    data[config.owner_field] = user.id
                if policy == AccessPolicy.AUTH_READ and config.ownership_hops:
                    repository.verify_parent_ownership(data, user.id, user.role.value)
                instance = repository.create(data)
                return read_schema.model_validate(_read_dict(instance))

        if not config.read_only and config.allow_update:

            @router.patch(f"/{{{pk_name}}}", response_model=read_schema)  # type: ignore[valid-type]
            def update_item(
                request: Request,
                payload: update_schema,  # type: ignore[valid-type]
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user),
            ):
                admin_only = policy == AccessPolicy.PUBLIC_READ
                if not _can_write(policy, user, admin_only):
                    raise ForbiddenError()
                if admin_only or policy == AccessPolicy.ADMIN:
                    assert_admin_step_up(request, user, request.headers.get("authorization"))
                pk_value = request.path_params[pk_name]
                repository = BaseRepository(db, config)
                pk = {pk_name: _cast_pk(pk_value, config.model, pk_name)}
                instance = repository.get_or_404(pk)
                _assert_access(repository, instance, user, policy, config)
                data = payload.model_dump(exclude_unset=True)
                if config.owner_field:
                    data.pop(config.owner_field, None)
                instance = repository.update(pk, data)
                return read_schema.model_validate(_read_dict(instance))

        if not config.read_only and config.allow_delete:

            @router.delete(f"/{{{pk_name}}}", status_code=204)
            def delete_item(
                request: Request,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user),
            ):
                admin_only = policy == AccessPolicy.PUBLIC_READ
                if not _can_write(policy, user, admin_only):
                    raise ForbiddenError()
                if admin_only or policy == AccessPolicy.ADMIN:
                    assert_admin_step_up(request, user, request.headers.get("authorization"))
                pk_value = request.path_params[pk_name]
                repository = BaseRepository(db, config)
                pk = {pk_name: _cast_pk(pk_value, config.model, pk_name)}
                instance = repository.get_or_404(pk)
                _assert_access(repository, instance, user, policy, config)
                repository.delete(pk)

    else:
        pk1, pk2 = pk_names

        @router.get("", response_model=PaginatedResponse[read_schema])  # type: ignore[valid-type]
        def list_items(
            pagination: Annotated[PaginationParams, Depends()],
            db: Session = Depends(get_db),
            user: CurrentUser | None = Depends(get_current_user_optional),
        ):
            if not _can_read(policy, user):
                raise ForbiddenError()
            repository = BaseRepository(db, config)
            items, total = repository.list(
                pagination,
                required=_public_required(config, user),
            )
            return PaginatedResponse.create(
                [read_schema.model_validate(_read_dict(i, list_view=True)) for i in items],
                total,
                pagination.page,
                pagination.page_size,
            )

        @router.get(f"/{{{pk1}}}/{{{pk2}}}", response_model=read_schema)  # type: ignore[valid-type]
        def get_item(
            request: Request,
            db: Session = Depends(get_db),
            user: CurrentUser | None = Depends(get_current_user_optional),
        ):
            if not _can_read(policy, user):
                raise ForbiddenError()
            repository = BaseRepository(db, config)
            pk = {
                pk1: _cast_pk(request.path_params[pk1], config.model, pk1),
                pk2: _cast_pk(request.path_params[pk2], config.model, pk2),
            }
            instance = repository.get_or_404(pk)
            _reject_hidden(config, user, instance)
            return read_schema.model_validate(_read_dict(instance))

        if not config.read_only and config.allow_create:

            @router.post("", response_model=read_schema, status_code=201)  # type: ignore[valid-type]
            def create_item(
                payload: create_schema,  # type: ignore[valid-type]
                request: Request,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_admin_write),
            ):
                repository = BaseRepository(db, config)
                instance = repository.create(payload.model_dump(exclude_unset=True))
                return read_schema.model_validate(_read_dict(instance))

        if not config.read_only and config.allow_delete:

            @router.delete(f"/{{{pk1}}}/{{{pk2}}}", status_code=204)
            def delete_item(
                request: Request,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_admin_write),
            ):
                repository = BaseRepository(db, config)
                pk = {
                    pk1: _cast_pk(request.path_params[pk1], config.model, pk1),
                    pk2: _cast_pk(request.path_params[pk2], config.model, pk2),
                }
                repository.delete(pk)

    return router


def _cast_pk(value: str, model: type, field: str) -> Any:
    from sqlalchemy import Integer

    col = getattr(model, field).property.columns[0]
    if isinstance(col.type, Integer):
        return int(value)
    return value
