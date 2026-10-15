"""Contact identities share one login namespace with historical usernames."""

import pytest

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User

PASSWORD = "secret123"


def register(client, username):
    return client.post("/api/auth/register", json={"username": username, "password": PASSWORD})


def headers(client, username):
    response = client.post("/api/auth/login", data={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize("entered,canonical,field,alternate", [
    (" One@Example.COM ", "one@example.com", "email", "ONE@example.com"),
    (" +86 138-00000000 ", "+8613800000000", "phone", "+86 13800000000"),
])
def test_contact_registration_reserves_aliases(client, entered, canonical, field, alternate):
    response = register(client, entered)
    assert response.status_code == 200, response.text
    assert response.json()["username"] == canonical
    assert response.json()[field] == canonical
    headers(client, alternate)
    assert register(client, alternate).status_code == 400

    assert register(client, "another-member").status_code == 200
    response = client.put("/api/users/me", headers=headers(client, "another-member"),
                          json={field: alternate})
    assert response.status_code == 409


@pytest.mark.parametrize("legacy,canonical,field", [
    ("Legacy@Example.COM", "legacy@example.com", "email"),
    ("138-00000000", "13800000000", "phone"),
])
def test_legacy_contact_usernames_match_canonically(client, legacy, canonical, field):
    with SessionLocal() as db:
        db.add(User(username=legacy, password_hash=hash_password(PASSWORD)))
        db.commit()
    headers(client, canonical)
    assert register(client, canonical).status_code == 400
    assert register(client, "another-member").status_code == 200
    response = client.put("/api/users/me", headers=headers(client, "another-member"),
                          json={field: canonical})
    assert response.status_code == 409


def test_blank_login_never_matches_unbound_contacts(client):
    assert register(client, "single-member").status_code == 200
    response = client.post("/api/auth/login", data={"username": "   ", "password": PASSWORD})
    assert response.status_code == 401


@pytest.mark.parametrize("phone", ["1-----", "12345", "1" * 21])
def test_profile_phone_validates_digit_count_after_normalization(client, phone):
    assert register(client, "profile-member").status_code == 200
    response = client.put("/api/users/me", headers=headers(client, "profile-member"),
                          json={"phone": phone})
    assert response.status_code == 422


def test_contact_registration_rejects_invalid_canonical_phone(client):
    assert register(client, "1-----").status_code == 422
    assert register(client, "1" * 21).status_code == 422
