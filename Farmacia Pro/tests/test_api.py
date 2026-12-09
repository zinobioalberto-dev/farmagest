import pytest
from httpx import ASGITransport, AsyncClient

import main
from app.database import async_session_maker, init_db
from app.services import seed_default_users


@pytest.fixture(scope="session", autouse=True)
def _setup_db():
    import asyncio

    async def _seed():
        await init_db()
        async with async_session_maker() as session:
            await seed_default_users(session)

    asyncio.run(_seed())


@pytest.fixture
async def client():
    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _token(client, username, password):
    r = await client.post("/api/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


async def test_login_required(client):
    r = await client.get("/api/produtos")
    assert r.status_code == 401


async def test_admin_full_access(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    assert (await client.get("/api/me", headers=h)).status_code == 200
    assert (await client.get("/api/reports", headers=h)).status_code == 200
    assert (await client.get("/api/users", headers=h)).status_code == 200


async def test_director_no_reports(client):
    tok = await _token(client, "director", "director")
    h = {"Authorization": f"Bearer {tok}"}
    assert (await client.get("/api/reports", headers=h)).status_code == 403
    assert (await client.get("/api/users", headers=h)).status_code == 403
    assert (await client.get("/api/produtos", headers=h)).status_code == 200


async def test_product_and_stock(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    r = await client.post("/api/produtos", json={"nome": "Teste", "preco": 2.5, "estoque": 4}, headers=h)
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r2 = await client.patch(f"/api/produtos/{pid}/stock", json={"estoque": 9}, headers=h)
    assert r2.status_code == 200
    assert r2.json()["estoque"] == 9


async def test_security_headers(client):
    r = await client.get("/health")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert "camera" in (r.headers.get("Permissions-Policy") or "")


async def test_count_and_filter(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    await client.post("/api/produtos", json={"nome": "ZinobioFilter", "preco": 1.0, "estoque": 1}, headers=h)
    cnt = await client.get("/api/produtos/count", headers=h)
    assert cnt.status_code == 200 and cnt.json()["total"] >= 1
    q = await client.get("/api/produtos", params={"q": "ZinobioFilter"}, headers=h)
    assert q.status_code == 200 and len(q.json()) == 1
    page = await client.get("/api/produtos", params={"limit": 1, "offset": 0}, headers=h)
    assert len(page.json()) == 1


async def test_barcode_and_lookup(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    r = await client.post("/api/produtos", json={"nome": "CodTest", "preco": 3.0, "estoque": 2}, headers=h)
    pid = r.json()["id"]
    code = "7891000100001"
    rc = await client.put(f"/api/produtos/{pid}/codigo", params={"codigo": code}, headers=h)
    assert rc.status_code == 200
    assert rc.json()["codigo"] == code
    by = await client.get(f"/api/produtos/by-codigo/{code}", headers=h)
    assert by.status_code == 200 and by.json()["id"] == pid


async def test_refresh_via_cookie(client):
    r = await client.post("/api/login", json={"username": "admin", "password": "admin"})
    assert r.status_code == 200
    assert "access_token" in r.cookies and "refresh_token" in r.cookies
    rr = await client.post("/api/refresh")
    assert rr.status_code == 200, rr.text
    me = await client.get("/api/me")
    assert me.status_code == 200


async def test_password_change_flow(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    cu = await client.post("/api/users", json={"username": "pwuser", "nome": "PW", "password": "abcd1234", "role": "director_tecnico"}, headers=h)
    assert cu.status_code == 201, cu.text
    uid = cu.json()["id"]
    r = await client.post("/api/login", json={"username": "pwuser", "password": "abcd1234"})
    assert r.status_code == 200
    assert "access_token" in r.cookies
    ch = await client.put("/api/me/password", json={"current_password": "abcd1234", "new_password": "abcd5678"})
    assert ch.status_code == 204, ch.text
    old = await client.post("/api/login", json={"username": "pwuser", "password": "abcd1234"})
    assert old.status_code == 401
    new = await client.post("/api/login", json={"username": "pwuser", "password": "abcd5678"})
    assert new.status_code == 200
    await client.delete(f"/api/users/{uid}", headers=h)


async def test_weak_password_rejected(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    r = await client.post("/api/users", json={"username": "weakuser", "nome": "W", "password": "1234", "role": "director_tecnico"}, headers=h)
    assert r.status_code == 422


async def test_prescription_and_localizacao(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    p = await client.post("/api/produtos", json={"nome": "LocalTest", "preco": 4.0, "estoque": 5, "localizacao": "A1-P2"}, headers=h)
    assert p.status_code == 201, p.text
    assert p.json()["localizacao"] == "A1-P2"
    pid = p.json()["id"]
    e = await client.post("/api/encomendas", json={"cliente_nome": "Cliente Rx", "prescricao": "Rx: 1x/dia", "itens": [{"produto_id": pid, "quantidade": 2}]}, headers=h)
    assert e.status_code == 201, e.text
    assert e.json()["prescricao"] == "Rx: 1x/dia"


async def test_alertas_endpoints(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    # Create product with zero stock to trigger ruptura alert
    p = await client.post("/api/produtos", json={"nome": "AlertTest", "preco": 1.0, "estoque": 5}, headers=h)
    assert p.status_code == 201
    pid = p.json()["id"]
    # Create pending encomenda to trigger pedido_pendente alert
    e = await client.post("/api/encomendas", json={"cliente_nome": "Cli Alert", "itens": [{"produto_id": pid, "quantidade": 1}]}, headers=h)
    assert e.status_code == 201
    # Set product stock to 0 to trigger ruptura
    await client.patch(f"/api/produtos/{pid}/stock", json={"estoque": 0}, headers=h)
    # Generate alerts
    r = await client.post("/api/encomendas/alertas/gerar", headers=h)
    assert r.status_code == 200
    # List alerts
    r = await client.get("/api/encomendas/alertas", headers=h)
    assert r.status_code == 200
    alerts = r.json()
    assert isinstance(alerts, list)
    assert len(alerts) >= 2  # ruptura + pedido_pendente
    tipos = {a["tipo"] for a in alerts}
    assert "ruptura" in tipos
    assert "pedido_pendente" in tipos
    # Filter unread only
    r = await client.get("/api/encomendas/alertas", params={"apenas_nao_lidos": True}, headers=h)
    assert r.status_code == 200
    unread = r.json()
    assert all(a["lido"] is False for a in unread)
    # Mark one as read
    alerta_id = unread[0]["id"]
    r = await client.patch(f"/api/encomendas/alertas/{alerta_id}/ler", headers=h)
    assert r.status_code == 200
    assert r.json()["lido"] is True
    # Verify it's no longer in unread
    r = await client.get("/api/encomendas/alertas", params={"apenas_nao_lidos": True}, headers=h)
    unread2 = r.json()
    assert all(a["id"] != alerta_id for a in unread2)


async def test_rastreabilidade_endpoints(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    # Create product and encomenda to generate movements
    p = await client.post("/api/produtos", json={"nome": "RastTest", "preco": 5.0, "estoque": 10}, headers=h)
    assert p.status_code == 201
    pid = p.json()["id"]
    e = await client.post("/api/encomendas", json={"cliente_nome": "Cli Rast", "itens": [{"produto_id": pid, "quantidade": 3}]}, headers=h)
    assert e.status_code == 201
    # List rastreabilidade
    r = await client.get("/api/encomendas/rastreabilidade", headers=h)
    assert r.status_code == 200
    movs = r.json()
    assert isinstance(movs, list)
    # Should have at least saida_encomenda movement
    tipos = {m["tipo"] for m in movs}
    assert "saida_encomenda" in tipos
    # Filter by tipo
    r = await client.get("/api/encomendas/rastreabilidade", params={"tipo": "saida_encomenda"}, headers=h)
    assert r.status_code == 200
    filtered = r.json()
    assert all(m["tipo"] == "saida_encomenda" for m in filtered)
    # Filter by produto_id
    r = await client.get("/api/encomendas/rastreabilidade", params={"produto_id": pid}, headers=h)
    assert r.status_code == 200
    filtered = r.json()
    assert all(m["produto_id"] == pid for m in filtered)


async def test_encomenda_photo_and_status(client):
    tok = await _token(client, "admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    p = await client.post("/api/produtos", json={"nome": "PhotoTest", "preco": 2.0, "estoque": 5}, headers=h)
    assert p.status_code == 201
    pid = p.json()["id"]
    e = await client.post("/api/encomendas", json={"cliente_nome": "Cli Photo", "itens": [{"produto_id": pid, "quantidade": 1}]}, headers=h)
    assert e.status_code == 201
    eid = e.json()["id"]
    # Upload photo
    files = {"file": ("test.png", b"fake image data", "image/png")}
    r = await client.post(f"/api/encomendas/{eid}/foto", files=files, headers=h)
    assert r.status_code == 200, r.text
    assert "foto_url" in r.json()
    foto_url = r.json()["foto_url"]
    assert foto_url.replace("\\", "/").startswith("/uploads/encomendas/")
    # Update status: pendente -> preparacao
    r = await client.patch(f"/api/encomendas/{eid}", json={"status": "preparacao"}, headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "preparacao"
    # Update status: preparacao -> entregue
    r = await client.patch(f"/api/encomendas/{eid}", json={"status": "entregue"}, headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "entregue"
    # Verify rastreabilidade has status change movements
    r = await client.get("/api/encomendas/rastreabilidade", params={"encomenda_id": eid}, headers=h)
    assert r.status_code == 200
    movs = r.json()
    # Should have movements for status changes (ajuste or similar)
    assert len(movs) >= 1