from tests.helpers import API, PASSWORD, make_customer, make_store


def test_register_login_me(client):
    store = make_store(client, "alpha")
    r = client.get(f"{API}/auth/me", headers=store.headers)
    assert r.status_code == 200
    assert r.json()["role"] == "owner" and r.json()["tenant"]["slug"] == "alpha"


def test_duplicate_email_and_weak_password(client):
    make_store(client, "alpha", "dup@test.dev")
    r = client.post(f"{API}/auth/register", json={"email": "dup@test.dev", "password": PASSWORD, "full_name": "X", "account_type": "owner"})
    assert r.status_code == 409
    r = client.post(f"{API}/auth/register", json={"email": "new@test.dev", "password": "abcdefgh", "full_name": "X", "account_type": "owner"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "weak_password"


def test_wrong_password_and_unknown_user_same_error(client):
    make_store(client, "alpha", "a@test.dev")
    r1 = client.post(f"{API}/auth/login", json={"email": "a@test.dev", "password": "Wrong-pass1"})
    r2 = client.post(f"{API}/auth/login", json={"email": "ghost@test.dev", "password": "Wrong-pass1"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["error"]["code"] == r2.json()["error"]["code"] == "invalid_credentials"


def test_protected_endpoint_requires_valid_token(client):
    assert client.get(f"{API}/auth/me").status_code == 401
    assert client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_refresh_rotation_and_reuse_detection(client):
    make_store(client, "alpha", "a@test.dev")
    login = client.post(f"{API}/auth/login", json={"email": "a@test.dev", "password": PASSWORD}).json()
    first = login["refresh_token"]
    r = client.post(f"{API}/auth/refresh", json={"refresh_token": first})
    assert r.status_code == 200
    second = r.json()["refresh_token"]
    assert second != first
    # replaying the rotated token revokes the whole family, including the newest token
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": first}).json()["error"]["code"] == "refresh_reuse_detected"
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": second}).status_code == 401


def test_logout_revokes_tokens(client):
    make_store(client, "alpha", "a@test.dev")
    login = client.post(f"{API}/auth/login", json={"email": "a@test.dev", "password": PASSWORD}).json()
    h = {"Authorization": f"Bearer {login['access_token']}"}
    assert client.post(f"{API}/auth/logout", json={"refresh_token": login["refresh_token"]}, headers=h).status_code == 200
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": login["refresh_token"]}).status_code == 401
    assert client.get(f"{API}/auth/me", headers=h).status_code == 401  # access token deny-listed


def test_password_reset_flow(client, monkeypatch):
    sent = {}
    monkeypatch.setattr("app.services.auth_service.send_password_reset_email", lambda to, token: sent.update(token=token))
    make_store(client, "alpha", "a@test.dev")
    assert client.post(f"{API}/auth/forgot-password", json={"email": "nobody@test.dev"}).status_code == 200
    assert "token" not in sent  # no account enumeration
    client.post(f"{API}/auth/forgot-password", json={"email": "a@test.dev"})
    r = client.post(f"{API}/auth/reset-password", json={"token": sent["token"], "new_password": "NewPassw0rd!"})
    assert r.status_code == 200
    assert client.post(f"{API}/auth/reset-password", json={"token": sent["token"], "new_password": "Another1234"}).status_code == 400  # single use
    assert client.post(f"{API}/auth/login", json={"email": "a@test.dev", "password": "NewPassw0rd!"}).status_code == 200


def test_email_verification(client, monkeypatch):
    sent = {}
    monkeypatch.setattr("app.services.auth_service.send_verification_email", lambda to, token: sent.update(token=token))
    make_store(client, "alpha", "a@test.dev")
    login = client.post(f"{API}/auth/login", json={"email": "a@test.dev", "password": PASSWORD}).json()
    assert login["user"]["email_verified"] is False
    assert client.post(f"{API}/auth/verify-email", json={"token": sent["token"]}).status_code == 200
    h = {"Authorization": f"Bearer {login['access_token']}"}
    assert client.get(f"{API}/auth/me", headers=h).json()["user"]["email_verified"] is True


def test_suspended_account_cannot_login_or_use_token(client, admin_headers):
    store = make_store(client, "alpha", "a@test.dev")
    me = client.get(f"{API}/auth/me", headers=store.headers).json()["user"]
    r = client.patch(f"{API}/admin/users/{me['id']}", json={"is_active": False}, headers=admin_headers)
    assert r.status_code == 200
    assert client.get(f"{API}/auth/me", headers=store.headers).status_code == 403
    assert client.post(f"{API}/auth/login", json={"email": "a@test.dev", "password": PASSWORD}).json()["error"]["code"] == "account_suspended"


def test_customer_token_is_bound_to_its_store(client):
    a, b = make_store(client, "alpha"), make_store(client, "beta")
    cust = make_customer(client, a)
    r = client.get(f"{API}/cart", headers={**cust, "X-Tenant-Slug": "beta"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "tenant_mismatch"
    assert client.get(f"{API}/cart", headers=cust).status_code == 200


def test_input_validation_error_shape(client):
    r = client.post(f"{API}/auth/register", json={"email": "not-an-email", "password": "x"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
