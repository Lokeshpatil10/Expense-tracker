from collections.abc import Iterable
from typing import Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import category as category_model


def get_category_by_id_for_user(
    db: Session, category_id: UUID, user_id: UUID
) -> Optional[category_model.Category]:
    return (
        db.query(category_model.Category)
        .filter(
            category_model.Category.id == category_id,
            category_model.Category.user_id == user_id,
        )
        .first()
    )


def get_category_by_name_for_user(
    db: Session,
    user_id: UUID,
    name: str,
    exclude_category_id: Optional[UUID] = None,
) -> Optional[category_model.Category]:
    query = db.query(category_model.Category).filter(
        category_model.Category.user_id == user_id,
        func.lower(category_model.Category.name) == name.lower(),
    )
    if exclude_category_id is not None:
        query = query.filter(category_model.Category.id != exclude_category_id)
    return query.first()


def list_categories_for_user(
    db: Session, user_id: UUID, offset: int, limit: int
) -> tuple[list[category_model.Category], int]:
    query = db.query(category_model.Category).filter(
        category_model.Category.user_id == user_id,
    )
    total = query.count()
    categories = (
        query.order_by(
            func.lower(category_model.Category.name),
            category_model.Category.id,
        )
        .offset(offset)
        .limit(limit)
        .all()
    )
    return categories, total


def create_category(
    db: Session,
    *,
    user_id: UUID,
    name: str,
    category_type: str,
) -> category_model.Category:
    category = category_model.Category(
        user_id=user_id,
        name=name,
        type=category_type,
    )
    db.add(category)
    db.flush()
    return category


def create_default_categories(
    db: Session,
    user_id: UUID,
    defaults: Iterable[tuple[str, str]],
) -> None:
    db.add_all(
        [
            category_model.Category(
                user_id=user_id,
                name=name,
                type=category_type,
            )
            for name, category_type in defaults
        ]
    )
    db.flush()


def update_category(
    db: Session,
    category: category_model.Category,
    *,
    name: Optional[str] = None,
    category_type: Optional[str] = None,
) -> category_model.Category:
    if name is not None:
        category.name = name
    if category_type is not None:
        category.type = category_type
    db.flush()
    return category


def delete_category(db: Session, category: category_model.Category) -> None:
    db.delete(category)
    db.flush()
