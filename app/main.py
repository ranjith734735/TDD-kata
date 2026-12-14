import os
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from .database import Base, engine, get_db, SessionLocal
from .models import Booking, Event, User
from .security import create_access_token, decode_access_token, hash_password, verify_password

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Event Ticket Booking System", version="1.0.0")


def bootstrap_admin_from_env():
    """Create the initial admin once, without requiring a paid Render shell."""
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or len(password) < 12:
        return

    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            return
        name = os.getenv("ADMIN_NAME", "Event Admin")
        db.add(User(name=name, email=email, password_hash=hash_password(password), role="admin"))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()


bootstrap_admin_from_env()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class EventIn(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=180)
    venue: str = Field(min_length=2, max_length=180)
    category: str = Field(min_length=2, max_length=60)
    starts_at: datetime
    ticket_price: Decimal = Field(ge=0)
    seats_available: int = Field(ge=0, strict=True)

class AddSeatsIn(BaseModel):
    seats: int = Field(ge=1, strict=True)

class BookIn(BaseModel):
    tickets: int = Field(ge=1, strict=True)

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    model_config = ConfigDict(from_attributes=True)

class EventOut(BaseModel):
    id: int
    code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    ticket_price: Decimal
    seats_available: int
    model_config = ConfigDict(from_attributes=True)

class BookingOut(BaseModel):
    id: int
    event_id: int
    tickets: int
    total_price: Decimal
    booked_at: datetime
    status: str
    model_config = ConfigDict(from_attributes=True)

def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    subject = decode_access_token(authorization[7:])
    if not subject:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.get(User, int(subject))
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

def event_is_future(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value > datetime.now(timezone.utc)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/auth/register", response_model=UserOut, status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    user = User(name=payload.name, email=payload.email.lower(), password_hash=hash_password(payload.password), role="user")
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")
    return user

@app.post("/api/auth/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {"access_token": create_access_token(str(user.id)), "token_type": "bearer", "user": UserOut.model_validate(user)}

@app.get("/api/events", response_model=list[EventOut])
def list_events(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return db.query(Event).filter(Event.starts_at > now).order_by(Event.starts_at).all()

@app.get("/api/events/search", response_model=list[EventOut])
def search_events(
    name: str | None = None, venue: str | None = None, category: str | None = None,
    from_date: datetime | None = None, to_date: datetime | None = None,
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Event)
    if name: query = query.filter(Event.name.ilike(f"%{name}%"))
    if venue: query = query.filter(Event.venue.ilike(f"%{venue}%"))
    if category: query = query.filter(Event.category.ilike(f"%{category}%"))
    if from_date: query = query.filter(Event.starts_at >= from_date)
    if to_date: query = query.filter(Event.starts_at <= to_date)
    if min_price is not None: query = query.filter(Event.ticket_price >= min_price)
    if max_price is not None: query = query.filter(Event.ticket_price <= max_price)
    return query.order_by(Event.starts_at).all()

@app.post("/api/events", response_model=EventOut, status_code=201)
def create_event(payload: EventIn, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    event = Event(**payload.model_dump())
    db.add(event)
    try:
        db.commit()
        db.refresh(event)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Event code already exists")
    return event

@app.put("/api/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, payload: EventIn, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(status_code=404, detail="Event not found")
    for key, value in payload.model_dump().items(): setattr(event, key, value)
    try:
        db.commit()
        db.refresh(event)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Event code already exists")
    return event

@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: int, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(status_code=404, detail="Event not found")
    if db.query(Booking).filter(Booking.event_id == event_id, Booking.status == "confirmed").first():
        raise HTTPException(status_code=409, detail="Cannot delete an event with confirmed bookings")
    db.delete(event)
    db.commit()

@app.post("/api/events/{event_id}/add-seats", response_model=EventOut)
def add_seats(event_id: int, payload: AddSeatsIn, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(status_code=404, detail="Event not found")
    event.seats_available += payload.seats
    db.commit()
    db.refresh(event)
    return event

@app.post("/api/events/{event_id}/book", response_model=BookingOut, status_code=201)
def book_event(event_id: int, payload: BookIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    # Conditional UPDATE prevents two concurrent requests from overselling the last seats.
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    result = db.execute(
        update(Event).where(Event.id == event_id, Event.seats_available >= payload.tickets, Event.starts_at > now)
        .values(seats_available=Event.seats_available - payload.tickets)
    )
    if result.rowcount != 1:
        db.rollback()
        event = db.get(Event, event_id)
        if not event: raise HTTPException(status_code=404, detail="Event not found")
        if not event_is_future(event.starts_at): raise HTTPException(status_code=400, detail="Event has already started")
        raise HTTPException(status_code=409, detail="Not enough seats available")
    event = db.get(Event, event_id)
    booking = Booking(user_id=user.id, event_id=event_id, tickets=payload.tickets,
                      total_price=Decimal(event.ticket_price) * payload.tickets, status="confirmed")
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking

@app.get("/api/bookings/me", response_model=list[BookingOut])
def my_bookings(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Booking).options(joinedload(Booking.event)).filter(Booking.user_id == user.id).order_by(Booking.booked_at.desc()).all()

@app.post("/api/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only cancel your own bookings")
    if booking.status == "cancelled":
        raise HTTPException(status_code=409, detail="Booking already cancelled")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    event = db.get(Event, booking.event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    if not event_is_future(event.starts_at):
        raise HTTPException(status_code=400, detail="Cancellation is closed because the event has started")

    # Conditional update ensures a repeated/concurrent cancellation restores seats only once.
    changed = db.execute(
        update(Booking).where(
            Booking.id == booking_id,
            Booking.user_id == user.id,
            Booking.status == "confirmed",
        ).values(status="cancelled")
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Booking already cancelled")

    db.execute(update(Event).where(Event.id == booking.event_id).values(
        seats_available=Event.seats_available + booking.tickets
    ))
    db.commit()
    return db.get(Booking, booking_id)


# Serve the production React build from the same FastAPI process.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONTEND_DIST.is_dir() and (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def frontend_home():
    index_file = FRONTEND_DIST / "index.html"
    if not index_file.is_file():
        return JSONResponse(
            status_code=503,
            content={"detail": "Frontend build not found. Build frontend/dist before starting the production server."},
        )
    return FileResponse(index_file)


@app.get("/{full_path:path}", include_in_schema=False)
def frontend_routes(full_path: str):
    # Unknown API paths should remain API 404s, not return the React page.
    if full_path == "api" or full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "Not Found"})

    # Serve existing public files safely (for example, a favicon).
    requested_file = (FRONTEND_DIST / full_path).resolve()
    if FRONTEND_DIST.resolve() in requested_file.parents and requested_file.is_file():
        return FileResponse(requested_file)

    # Support client-side React routes by returning the SPA entry point.
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return JSONResponse(status_code=404, content={"detail": "Not Found"})
