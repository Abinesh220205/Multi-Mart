from dataclasses import dataclass

PASSWORD = "Passw0rd!123"
API = "/api/v1"


@dataclass
class Store:
    slug: str
    headers: dict  # owner auth
    tenant: dict

    @property
    def id(self) -> str:
        return self.tenant["id"]

    @property
    def public(self) -> dict:
        return {"X-Tenant-Slug": self.slug}


def make_store(client, slug: str, email: str | None = None) -> Store:
    email = email or f"owner@{slug}.com"
    r = client.post(f"{API}/auth/register", json={"email": email, "password": PASSWORD, "full_name": "Owner", "account_type": "owner"})
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.post(f"{API}/tenants", json={"name": f"{slug.title()} Store", "slug": slug}, headers=headers)
    assert r.status_code == 201, r.text
    return Store(slug, headers, r.json())


def make_customer(client, store: Store, email: str | None = None) -> dict:
    email = email or f"cust@{store.slug}.com"
    r = client.post(f"{API}/auth/register", json={"email": email, "password": PASSWORD, "full_name": "Test Customer"}, headers=store.public)
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD}, headers=store.public)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}", **store.public}


def make_product(client, store: Store, name="Widget", price="100.00", stock=10, **extra) -> dict:
    r = client.post(f"{API}/products", json={"name": name, "price": price, "initial_stock": stock, **extra}, headers=store.headers)
    assert r.status_code == 201, r.text
    return r.json()


def make_address(client, cust: dict) -> dict:
    r = client.post(f"{API}/customers/me/addresses", headers=cust, json={
        "full_name": "Test Customer", "phone": "9876543210", "line1": "1 Main St", "city": "Pune", "state": "MH", "postal_code": "411001"})
    assert r.status_code == 201, r.text
    return r.json()


def add_to_cart(client, cust: dict, product: dict, qty=1, variant_id=None):
    body = {"product_id": product["id"], "quantity": qty}
    if variant_id:
        body["variant_id"] = variant_id
    return client.post(f"{API}/cart/items", json=body, headers=cust)


def place_order(client, cust: dict, method="cod", key=None):
    addr = make_address(client, cust)
    headers = dict(cust)
    if key:
        headers["Idempotency-Key"] = key
    return client.post(f"{API}/orders", json={"address_id": addr["id"], "payment_method": method}, headers=headers)


def buy(client, store: Store, cust: dict, product: dict, qty=1, method="cod"):
    r = add_to_cart(client, cust, product, qty)
    assert r.status_code == 201, r.text
    r = place_order(client, cust, method)
    assert r.status_code == 201, r.text
    return r.json()
