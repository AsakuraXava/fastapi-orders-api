from decimal import Decimal
from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import Numeric, cast
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)
from app.database import get_db
from app.models import Order, Product, User
from app.schemas import (
    OrderCreate,
    OrderOut,
    OrderUpdate,
    ProductOut,
    Token,
    UserCreate,
    UserOut,
)

app = FastAPI(title="Protected Orders API")


def _order_total_expr():
    return cast(Order.quantity * Product.price, Numeric(12, 2)).label("total")


def _order_with_total_query(db: Session):
    return (
        db.query(Order, _order_total_expr())
        .join(Product, Order.product_id == Product.id)
    )


def _to_order_out(row) -> OrderOut:
    order, total = row
    return OrderOut(
        id=order.id,
        user_id=order.user_id,
        product_id=order.product_id,
        quantity=order.quantity,
        status=order.status,
        total=Decimal(str(total)),
        created_at=order.created_at,
    )


def _get_order_row_or_403(order_id: int, db: Session, current_user: User):
    row = _order_with_total_query(db).filter(Order.id == order_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    order, _ = row
    if current_user.role != "admin" and order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этому заказу")
    return row


@app.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.email == payload.email).first()
    if exists:
        raise HTTPException(status_code=409, detail="Email уже зарегистрирован")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role="customer",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/token", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"access_token": token, "token_type": "bearer"}


@app.get("/me", response_model=UserOut)
def read_me(current_user: User = Depends(get_current_user)):
    return current_user


@app.get("/products", response_model=list[ProductOut])
def list_products(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return db.query(Product).all()


@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return product


@app.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if not product:
        raise HTTPException(status_code=400, detail="Указанный product_id не существует")

    order = Order(
        user_id=current_user.id,
        product_id=payload.product_id,
        quantity=payload.quantity,
        status="pending",
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    row = _order_with_total_query(db).filter(Order.id == order.id).one()
    return _to_order_out(row)


@app.get("/orders", response_model=list[OrderOut])
def list_orders(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    order_status: str | None = Query(default=None, alias="status"),
    product_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = _order_with_total_query(db)
    if current_user.role != "admin":
        query = query.filter(Order.user_id == current_user.id)
    if order_status is not None:
        query = query.filter(Order.status == order_status)
    if product_id is not None:
        query = query.filter(Order.product_id == product_id)

    rows = query.offset(skip).limit(limit).all()
    return [_to_order_out(row) for row in rows]


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = _get_order_row_or_403(order_id, db, current_user)
    return _to_order_out(row)


@app.patch("/orders/{order_id}", response_model=OrderOut)
def update_order(
    order_id: int,
    payload: OrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = _get_order_row_or_403(order_id, db, current_user)
    order, _ = row
    if payload.status is not None:
        order.status = payload.status
    if payload.quantity is not None:
        order.quantity = payload.quantity
    db.commit()

    updated_row = _order_with_total_query(db).filter(Order.id == order.id).one()
    return _to_order_out(updated_row)


@app.delete("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    db.delete(order)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
