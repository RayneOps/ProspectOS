from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.permissions import MANAGE_INTELLIGENCE
from app.db.session import get_db
from app.schemas.knowledge import KnowledgeCreate, KnowledgeDetail, KnowledgeOut, KnowledgeUpdate
from app.services import knowledge as svc

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("", response_model=list[KnowledgeOut])
def list_knowledge(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    return [svc.to_out(i) for i in svc.list_items(db, ctx)]


@router.post("", status_code=201, response_model=KnowledgeOut)
def add_knowledge(body: KnowledgeCreate, ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
                  db: Session = Depends(get_db)):
    return svc.to_out(svc.create_item(db, ctx, body))


@router.get("/{item_id}", response_model=KnowledgeDetail)
def get_knowledge(item_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    return svc.to_detail(svc.get_item(db, ctx, item_id))


@router.patch("/{item_id}", response_model=KnowledgeDetail)
def update_knowledge(item_id: uuid.UUID, body: KnowledgeUpdate,
                     ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)), db: Session = Depends(get_db)):
    return svc.to_detail(svc.update_item(db, ctx, svc.get_item(db, ctx, item_id), body))


@router.delete("/{item_id}", status_code=204)
def delete_knowledge(item_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
                     db: Session = Depends(get_db)) -> Response:
    db.delete(svc.get_item(db, ctx, item_id))
    db.commit()
    return Response(status_code=204)
