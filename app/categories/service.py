from uuid import UUID

from sqlalchemy.orm import Session

import app.budgets.repository
import app.transactions.repository
from app.categories import exceptions, repository, schemas
from app.models import category as category_model

DEFAULT_CATEGORIES = (
    ("Food & Dining", "expense"),
    ("Groceries", "expense"),
    ("Transport", "expense"),
    ("Rent", "expense"),
    ("Utilities", "expense"),
    ("Shopping", "expense"),
    ("Health", "expense"),
    ("Entertainment", "expense"),
    ("Education", "expense"),
    ("Other Expense", "expense"),
    ("Salary", "income"),
    ("Freelance", "income"),
    ("Business", "income"),
    ("Investment", "income"),
    ("Gift", "income"),
    ("Other Income", "income"),
)


def seed_default_categories(db: Session, user_id: UUID) -> None:
    repository.create_default_categories(db, user_id, DEFAULT_CATEGORIES)


def get_category_for_user(
    db: Session, category_id: UUID, user_id: UUID
) -> category_model.Category:
    category = repository.get_category_by_id_for_user(db, category_id, user_id)
    if not category:
        raise exceptions.CategoryNotFoundError("Category not found")
    return category


def list_categories(
    db: Session, user_id: UUID, page: int, limit: int
) -> schemas.CategoryListResponse:
    offset = (page - 1) * limit
    categories, total = repository.list_categories_for_user(db, user_id, offset, limit)
    total_pages = (total + limit - 1) // limit if total else 0
    return schemas.CategoryListResponse(
        items=[
            schemas.CategoryRead.model_validate(category) for category in categories
        ],
        page=page,
        limit=limit,
        total=total,
        total_pages=total_pages,
    )


def create_category(
    db: Session, user_id: UUID, category_data: schemas.CategoryCreate
) -> schemas.CategoryRead:
    existing = repository.get_category_by_name_for_user(db, user_id, category_data.name)
    if existing:
        raise exceptions.CategoryAlreadyExistsError("Category already exists")

    category = repository.create_category(
        db,
        user_id=user_id,
        name=category_data.name,
        category_type=category_data.type,
    )
    db.commit()
    db.refresh(category)
    return schemas.CategoryRead.model_validate(category)


def update_category(
    db: Session,
    user_id: UUID,
    category_id: UUID,
    update_data: schemas.CategoryUpdate,
) -> schemas.CategoryRead:
    category = repository.get_category_by_id_for_user(db, category_id, user_id)
    if not category:
        raise exceptions.CategoryNotFoundError("Category not found")

    if update_data.name is not None:
        existing = repository.get_category_by_name_for_user(
            db,
            user_id,
            update_data.name,
            exclude_category_id=category_id,
        )
        if existing:
            raise exceptions.CategoryAlreadyExistsError("Category already exists")

    if update_data.type is not None and update_data.type != category.type:
        has_transactions = (
            app.transactions.repository.count_transactions_for_category(
                db, user_id, category_id
            )
            > 0
        )
        has_budgets = (
            app.budgets.repository.count_budgets_for_category(db, user_id, category_id)
            > 0
        )
        if has_transactions or has_budgets:
            raise exceptions.CategoryTypeChangeNotAllowedError(
                "Category type cannot be changed while transactions or budgets use it"
            )

    updated = repository.update_category(
        db,
        category,
        name=update_data.name,
        category_type=update_data.type,
    )
    db.commit()
    db.refresh(updated)
    return schemas.CategoryRead.model_validate(updated)


def delete_category(db: Session, user_id: UUID, category_id: UUID) -> None:
    category = repository.get_category_by_id_for_user(db, category_id, user_id)
    if not category:
        raise exceptions.CategoryNotFoundError("Category not found")

    app.transactions.repository.clear_category_from_transactions(
        db, user_id, category_id
    )
    app.budgets.repository.delete_budgets_for_category(db, user_id, category_id)
    repository.delete_category(db, category)
    db.commit()
