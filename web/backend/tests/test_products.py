from tests.helpers import API, make_product, make_store


def test_product_crud(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Blue Shirt", "499.00", 7, description="Soft cotton")
    assert p["slug"] == "blue-shirt" and p["available_stock"] == 7 and len(p["variants"]) == 1 and p["variants"][0]["is_default"]
    r = client.patch(f"{API}/products/{p['id']}", json={"price": "599.00", "discount_percent": "10"}, headers=s.headers)
    assert r.status_code == 200 and r.json()["effective_price"] == "539.10"
    assert client.get(f"{API}/products/{p['id']}", headers=s.headers).json()["price"] == "599.00"
    assert client.delete(f"{API}/products/{p['id']}", headers=s.headers).status_code == 200
    assert client.get(f"{API}/products/{p['id']}", headers=s.headers).status_code == 404
    assert make_product(client, s, "Blue Shirt")["slug"] == "blue-shirt"  # slug/sku reusable after soft delete


def test_search_filter_sort_pagination(client):
    s = make_store(client, "alpha")
    cat = client.post(f"{API}/categories", json={"name": "Shirts"}, headers=s.headers).json()
    for i, (name, price) in enumerate([("Red Shirt", "300"), ("Blue Shirt", "200"), ("Green Hat", "100"), ("Black Hat", "50"), ("White Sock", "20")]):
        make_product(client, s, name, price, stock=3 if i else 0, **({"category_id": cat["id"]} if "Shirt" in name else {}))
    g = lambda qs: client.get(f"{API}/products?{qs}", headers=s.headers).json()  # noqa: E731
    assert {p["name"] for p in g("q=hat")["items"]} == {"Green Hat", "Black Hat"}
    assert {p["name"] for p in g(f"category_id={cat['id']}")["items"]} == {"Red Shirt", "Blue Shirt"}
    assert [p["name"] for p in g("min_price=50&max_price=200&sort=price_asc")["items"]] == ["Black Hat", "Green Hat", "Blue Shirt"]
    assert g("in_stock=false")["total"] == 1
    page = g("page=2&page_size=2&sort=name")
    assert page["total"] == 5 and page["pages"] == 3 and len(page["items"]) == 2 and page["items"][0]["name"] == "Green Hat"


def test_draft_hidden_from_storefront_but_visible_to_staff(client):
    s = make_store(client, "alpha")
    make_product(client, s, "Draft Thing", status="draft")
    make_product(client, s, "Live Thing")
    assert {p["name"] for p in client.get(f"{API}/products", headers=s.public).json()["items"]} == {"Live Thing"}
    assert client.get(f"{API}/products", headers=s.headers).json()["total"] == 2


def test_validation_and_sku_uniqueness(client):
    s = make_store(client, "alpha")
    assert client.post(f"{API}/products", json={"name": "Bad", "price": "-1"}, headers=s.headers).status_code == 422
    assert client.post(f"{API}/products", json={"name": "Bad", "price": "10", "discount_percent": "150"}, headers=s.headers).status_code == 422
    assert client.post(f"{API}/products", json={"name": "Bad", "price": "10.123"}, headers=s.headers).status_code == 422
    make_product(client, s, "One", sku="DUP-1")
    r = client.post(f"{API}/products", json={"name": "Two", "price": "5", "sku": "dup-1"}, headers=s.headers)
    assert r.status_code == 409 and r.json()["error"]["code"] == "sku_taken"
    assert client.post(f"{API}/products", json={"name": "NoAuth", "price": "5"}).status_code == 401


def test_variants_and_images(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Tee", variants=[{"name": "S", "stock": 4}, {"name": "L", "stock": 6, "price_override": "120.00"}])
    assert [v["available_stock"] for v in p["variants"]] == [4, 6] and p["available_stock"] == 10
    r = client.post(f"{API}/products/{p['id']}/images/url", json={"url": "https://example.com/a.png"}, headers=s.headers)
    assert r.status_code == 201 and r.json()["images"][0]["is_primary"]
    assert client.post(f"{API}/products/{p['id']}/images/url", json={"url": "javascript:alert(1)"}, headers=s.headers).status_code == 422
    bad = client.post(f"{API}/products/{p['id']}/images", files={"file": ("x.png", b"<html>not an image</html>", "image/png")}, headers=s.headers)
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "unsupported_file_type"
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    ok = client.post(f"{API}/products/{p['id']}/images", files={"file": ("../../evil.php", png, "image/png")}, headers=s.headers)
    assert ok.status_code == 201 and ok.json()["images"][-1]["url"].endswith(".png") and "evil" not in ok.json()["images"][-1]["url"]
    r = client.delete(f"{API}/products/{p['id']}/variants/{p['variants'][0]['id']}", headers=s.headers)
    assert r.status_code == 200 and len(r.json()["variants"]) == 1 and r.json()["variants"][0]["is_default"]


def test_login_accepts_reserved_demo_domains(client):
    """Seeded demo accounts use *.test addresses; login must not reject them as 'invalid email'."""
    from app.core.database import SessionLocal
    from app.core.security import hash_password
    from app.models.user import User

    with SessionLocal() as db:
        db.add(User(email="demo@shop.test", password_hash=hash_password("Passw0rd!123"), full_name="Demo", account_type="super_admin", email_verified=True))
        db.commit()
    r = client.post(f"{API}/auth/login", json={"email": "Demo@Shop.test", "password": "Passw0rd!123"})
    assert r.status_code == 200, r.text


def test_upload_logo_and_set_layout(client):
    s = make_store(client, "brand")
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    r = client.post(f"{API}/uploads/image", files={"file": ("logo.png", png, "image/png")}, headers=s.headers)
    assert r.status_code == 201, r.text
    url = r.json()["url"]
    assert url.startswith(f"/uploads/{s.id}/")
    r = client.patch(f"{API}/tenants/me", json={"logo_url": url, "storefront": {"layout": "tech", "banner_url": url}}, headers=s.headers)
    assert r.status_code == 200, r.text
    assert r.json()["logo_url"] == url
    pub = client.get(f"{API}/tenants/public", headers=s.public).json()
    assert pub["storefront"]["layout"] == "tech" and pub["logo_url"] == url
    bad = client.patch(f"{API}/tenants/me", json={"storefront": {"layout": "nope"}}, headers=s.headers)
    assert bad.status_code == 422
    junk = client.post(f"{API}/uploads/image", files={"file": ("x.png", b"not an image", "image/png")}, headers=s.headers)
    assert junk.status_code == 400
