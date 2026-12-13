from datetime import datetime, timedelta, timezone

from app.models import Event, User
from app.security import hash_password


def make_admin(db):
    admin = User(name="Admin", email="admin@example.com", password_hash=hash_password("admin-pass-123"), role="admin")
    db.add(admin)
    db.commit()


def make_event(client, admin_token, **overrides):
    payload = {
        "code": "EVT-001", "name": "Python Summit", "venue": "Chennai",
        "category": "conference",
        "starts_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "ticket_price": 100, "seats_available": 5,
    }
    payload.update(overrides)
    response = client.post("/api/events", json=payload, headers={"Authorization": f"Bearer {admin_token}"})
    return response


def admin_token(client):
    from app.database import get_db
    # The fixture overrides get_db; use the same test session factory via the app's dependency.
    db_gen = app_db()
    db = next(db_gen)
    make_admin(db)
    response = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-pass-123"})
    return response.json()["access_token"]


def app_db():
    from tests.conftest import TestingSession
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


def register_and_login(client, email="user@example.com"):
    client.post("/api/auth/register", json={"name": "Test User", "email": email, "password": "password-123"})
    response = client.post("/api/auth/login", json={"email": email, "password": "password-123"})
    return response.json()["access_token"]


def test_register_and_login_returns_jwt(client):
    token = register_and_login(client)
    assert token
    assert client.get("/api/events").status_code == 200


def test_booking_reduces_seats_and_cancellation_restores_them(client):
    from tests.conftest import TestingSession
    from app.main import app
    token = register_and_login(client)
    db = TestingSession()
    make_admin(db)
    db.close()
    admin = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).json()["access_token"]
    event = make_event(client, admin).json()
    headers = {"Authorization": f"Bearer {token}"}

    booked = client.post(f"/api/events/{event['id']}/book", json={"tickets": 2}, headers=headers)
    assert booked.status_code == 201
    assert booked.json()["total_price"] == 200
    assert client.get("/api/events").json()[0]["seats_available"] == 3

    cancelled = client.post(f"/api/bookings/{booked.json()['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.get("/api/events").json()[0]["seats_available"] == 5


def test_cannot_overbook_or_book_zero_tickets(client):
    token = register_and_login(client)
    from tests.conftest import TestingSession
    db = TestingSession()
    make_admin(db)
    db.close()
    admin = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).json()["access_token"]
    event = make_event(client, admin, seats_available=1).json()
    headers = {"Authorization": f"Bearer {token}"}

    assert client.post(f"/api/events/{event['id']}/book", json={"tickets": 2}, headers=headers).status_code == 409
    assert client.post(f"/api/events/{event['id']}/book", json={"tickets": 0}, headers=headers).status_code == 422
    assert client.get("/api/events").json()[0]["seats_available"] == 1


def test_regular_user_cannot_create_event(client):
    token = register_and_login(client)
    response = client.post("/api/events", json={}, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_duplicate_event_code_is_rejected(client):
    from tests.conftest import TestingSession
    db = TestingSession()
    make_admin(db)
    db.close()
    admin = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).json()["access_token"]
    assert make_event(client, admin).status_code == 201
    duplicate = make_event(client, admin, name="Another Summit")
    assert duplicate.status_code == 409


def test_booking_owner_only_can_cancel(client):
    from tests.conftest import TestingSession
    first = register_and_login(client, "first@example.com")
    second = register_and_login(client, "second@example.com")
    db = TestingSession()
    make_admin(db)
    db.close()
    admin = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).json()["access_token"]
    event = make_event(client, admin).json()
    booking = client.post(f"/api/events/{event['id']}/book", json={"tickets": 1}, headers={"Authorization": f"Bearer {first}"}).json()
    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers={"Authorization": f"Bearer {second}"})
    assert response.status_code == 403
