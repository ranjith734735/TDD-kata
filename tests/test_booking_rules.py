from datetime import datetime, timedelta, timezone

def make_event(client, admin_token, **overrides):
    payload = {
        "code": "EVT-001", "name": "Python Summit", "venue": "Chennai",
        "category": "conference",
        "starts_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "ticket_price": 100, "seats_available": 5,
    }
    payload.update(overrides)
    return client.post("/api/events", json=payload, headers={"Authorization": f"Bearer {admin_token}"})

def register_and_login(client, email="user@example.com"):
    client.post("/api/auth/register", json={"name": "Test User", "email": email, "password": "password-123"})
    response = client.post("/api/auth/login", json={"email": email, "password": "password-123"})
    return response.json()["access_token"]

def test_register_and_login_returns_jwt(client):
    token = register_and_login(client)
    assert token
    assert client.get("/api/events").status_code == 200

def test_booking_reduces_seats_and_cancellation_restores_them(client, admin_token):
    token = register_and_login(client)
    event = make_event(client, admin_token).json()
    headers = {"Authorization": f"Bearer {token}"}
    booked = client.post(f"/api/events/{event['id']}/book", json={"tickets": 2}, headers=headers)
    assert booked.status_code == 201
    assert booked.json()["total_price"] == 200
    assert client.get("/api/events").json()[0]["seats_available"] == 3
    cancelled = client.post(f"/api/bookings/{booked.json()['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.get("/api/events").json()[0]["seats_available"] == 5

def test_cannot_overbook_or_book_zero_tickets(client, admin_token):
    token = register_and_login(client)
    event = make_event(client, admin_token, seats_available=1).json()
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post(f"/api/events/{event['id']}/book", json={"tickets": 2}, headers=headers).status_code == 409
    assert client.post(f"/api/events/{event['id']}/book", json={"tickets": 0}, headers=headers).status_code == 422
    assert client.get("/api/events").json()[0]["seats_available"] == 1

def test_regular_user_cannot_create_event(client, admin_token):
    token = register_and_login(client)
    response = client.post("/api/events", json={}, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403

def test_duplicate_event_code_is_rejected(client, admin_token):
    assert make_event(client, admin_token).status_code == 201
    duplicate = make_event(client, admin_token, name="Another Summit")
    assert duplicate.status_code == 409

def test_booking_owner_only_can_cancel(client, admin_token):
    first = register_and_login(client, "first@example.com")
    second = register_and_login(client, "second@example.com")
    event = make_event(client, admin_token).json()
    booking = client.post(f"/api/events/{event['id']}/book", json={"tickets": 1}, headers={"Authorization": f"Bearer {first}"}).json()
    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers={"Authorization": f"Bearer {second}"})
    assert response.status_code == 403

def test_past_events_cannot_be_booked(client, admin_token):
    token = register_and_login(client)
    past = make_event(client, admin_token, starts_at=(datetime.now(timezone.utc) - timedelta(days=1)).isoformat()).json()
    response = client.post(f"/api/events/{past['id']}/book", json={"tickets": 1}, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 400
