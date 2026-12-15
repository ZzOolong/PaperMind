from typing import Annotated

from fastapi import APIRouter, Path, Response
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.db.session import DatabaseSession
from app.library.models import Folder, Tag
from app.library.schemas import NameChange, NamedItem, ResourceId
from app.library.service import commit_library, named_item

ItemId = Annotated[ResourceId, Path()]


def classification_router(path: str, model: type[Folder] | type[Tag]) -> APIRouter:
    router = APIRouter(prefix=f"/{path}", tags=[path])

    @router.get("")
    def list_items(user: CurrentUser, session: DatabaseSession) -> list[NamedItem]:
        items = session.scalars(
            select(model).where(model.user_id == user.id).order_by(model.name, model.id)
        )
        return [NamedItem.model_validate(item) for item in items]

    @router.post("", status_code=201)
    def create_item(payload: NameChange, user: CurrentUser, session: DatabaseSession) -> NamedItem:
        item = model(user_id=user.id, name=payload.name)
        session.add(item)
        commit_library(session)
        return NamedItem.model_validate(item)

    @router.patch("/{item_id}")
    def edit_item(
        item_id: ItemId, payload: NameChange, user: CurrentUser, session: DatabaseSession
    ) -> NamedItem:
        item = named_item(session, model, user.id, item_id)
        item.name = payload.name
        commit_library(session)
        return NamedItem.model_validate(item)

    @router.delete("/{item_id}", status_code=204)
    def delete_item(item_id: ItemId, user: CurrentUser, session: DatabaseSession) -> Response:
        session.delete(named_item(session, model, user.id, item_id))
        commit_library(session)
        return Response(status_code=204)

    return router
