from datetime import datetime, timedelta, timezone

import pytest

from app.services.booking import book_tickets, cancel_booking
from app.models import Event, Booking, User


def event(seats=5, starts_in_hours=2, price=100):
    return Event(
        id=1, code="EVT-001", name="Python Summit", venue="Chennai",
        category="conference",
        starts_at=datetime.now(timezone.utc) + timedelta(hours=starts_in_hours),
        ticket_price=price, seats_available=seats,
    )


def user(user_id=7):
    return User(id=user_id, email="guest@example.com", password_hash="x", role="user")


def test_booking_reduces_available_seats_and_records_price(db_session):
    ev = event()
    db_session.add(ev)
    db_session.commit()

    booking = book_tickets(db_session, user(), ev.id, 2)

    assert booking.tickets == 2
    assert booking.total_price == 200
    assert booking.status == "confirmed"
    assert ev.seats_available == 3


@pytest.mark.parametrize("quantity", [0, -1, 1.5, "2"])
def test_invalid_ticket_quantity_does_not_change_seats(db_session, quantity):
    ev = event()
    db_session.add(ev)
    db_session.commit()

    with pytest.raises(ValueError):
        book_tickets(db_session, user(), ev.id, quantity)

    assert ev.seats_available == 5


def test_cannot_book_more_than_available(db_session):
    ev = event(seats=1)
    db_session.add(ev)
    db_session.commit()

    with pytest.raises(ValueError, match="Not enough seats"):
        book_tickets(db_session, user(), ev.id, 2)

    assert ev.seats_available == 1


def test_cannot_book_past_event(db_session):
    ev = event(starts_in_hours=-1)
    db_session.add(ev)
    db_session.commit()

    with pytest.raises(ValueError, match="already started"):
        book_tickets(db_session, user(), ev.id, 1)


def test_cancellation_restores_seats_and_cannot_repeat(db_session):
    ev = event(seats=5)
    db_session.add(ev)
    db_session.commit()
    booking = book_tickets(db_session, user(), ev.id, 2)

    cancel_booking(db_session, booking, user())

    assert booking.status == "cancelled"
    assert ev.seats_available == 5
    with pytest.raises(ValueError, match="already cancelled"):
        cancel_booking(db_session, booking, user())


def test_only_booking_owner_can_cancel(db_session):
    ev = event()
    db_session.add(ev)
    db_session.commit()
    booking = book_tickets(db_session, user(7), ev.id, 1)

    with pytest.raises(PermissionError):
        cancel_booking(db_session, booking, user(8))
