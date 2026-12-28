import re
from datetime import timedelta
import pyotp
import pytest
from sqlalchemy import select, text, inspect
from sqlalchemy.exc import IntegrityError, DBAPIError
from app.models import User, Audit, LoginSession, Recovery, Role, Department, now
from app.security import SESSION_COOKIE, CSRF_COOKIE, digest, accept_totp, hash_password, verify_password, can
from app.cli import migrate, GRANTS
from conftest import PASSWORD

def csrf(client):
    return client.cookies[CSRF_COOKIE]

def post(client, path, **fields):
    return client.post(path, data={"csrf": csrf(client), **fields})

def login(client, role, complete=True):
    client.get("/login")
    result = post(client, "/login", email=role+"@example.com", password=PASSWORD)
    assert result.status_code == 303, result.text
    if role in {"supervisor", "administrador"} and complete:
        page = client.get("/mfa")
        secret = re.search(r'id="enrollment-secret">([^<]+)', page.text).group(1)
        assert post(client, "/mfa", code=pyotp.TOTP(secret).now()).status_code == 303
        return secret

@pytest.mark.parametrize("role", ["solicitante", "tecnico", "supervisor", "administrador"])
def test_roles_and_idor(env, role):
    _, _, c, ids, _ = env
    login(c, role)
    assert c.get("/api/me").json()["roles"] == [role]
    assert c.get("/api/users/"+ids[role]+"/profile").status_code == 200
    expected = 200 if role == "administrador" else 403
    other = "tecnico" if role != "tecnico" else "solicitante"
    assert c.get("/api/users/"+ids[other]+"/profile").status_code == expected
    assert c.get("/admin/users").status_code == expected
    assert c.get("/audit").status_code == (200 if role in {"administrador","supervisor"} else 403)
    assert c.get("/incidents").status_code == 404

def test_login_logout_cookies_csrf(env):
    _, factory, c, ids, _ = env
    form = c.get("/login")
    assert form.headers["Referrer-Policy"] == "same-origin"
    assert c.post("/login", data={"email":"tecnico@example.com","password":PASSWORD,"csrf":"wrong"}).status_code == 403
    assert c.post("/login", data={"email":"tecnico@example.com","password":PASSWORD,"csrf":csrf(c)}, headers={"Origin":"https://evil.example"}).status_code == 403
    assert c.post("/login", data={"email":"tecnico@example.com","password":PASSWORD,"csrf":csrf(c)}, headers={"Origin":"null"}).status_code == 403
    resp = c.post("/login", data={"email":"tecnico@example.com","password":PASSWORD,"csrf":csrf(c)}, headers={"Origin":"https://testserver"})
    assert resp.status_code == 303
    cookies = resp.headers.get_list("set-cookie")
    assert all("Secure" in v and "HttpOnly" in v and "SameSite=strict" in v for v in cookies)
    raw = c.cookies[SESSION_COOKIE]
    with factory() as db:
        assert db.get(LoginSession, digest(raw)) is not None
        assert raw not in str(db.get(LoginSession, digest(raw)).__dict__)
    assert post(c, "/logout").status_code == 303
    c.cookies.set(SESSION_COOKIE, raw)
    assert c.get("/api/me").status_code == 401

def test_wrong_password_throttling_and_validation(env):
    _, factory, c, _, _ = env
    c.get("/login")
    responses = [post(c, "/login", email="tecnico@example.com", password="incorrecta") for _ in range(6)]
    assert [r.status_code for r in responses] == [401]*5+[429]
    invalid = c.post("/login", data={"password":"SECRETO_NO_ECO"})
    assert invalid.status_code == 422 and "SECRETO_NO_ECO" not in invalid.text
    with factory() as db:
        events = db.scalars(select(Audit)).all()
        assert sum(a.action == "login.failed" for a in events) == 5
        assert any(a.action == "login.throttled" for a in events)
        assert "incorrecta" not in str([a.details for a in events])

def test_mfa_rotation_replay(env):
    settings, factory, c, ids, _ = env
    login(c, "administrador", False)
    pending = c.cookies[SESSION_COOKIE]
    assert c.get("/admin/users").status_code == 401
    page = c.get("/mfa")
    secret = re.search(r'id="enrollment-secret">([^<]+)', page.text).group(1)
    code = pyotp.TOTP(secret).now()
    assert post(c,"/mfa",code="abcdef").status_code == 401
    assert post(c,"/mfa",code=code).status_code == 303
    assert pending != c.cookies[SESSION_COOKIE]
    with factory() as db:
        assert db.get(LoginSession,digest(pending)).revoked_at
        assert db.get(User,ids["administrador"]).mfa_encrypted != secret
    post(c,"/logout")
    login(c,"administrador",False)
    assert post(c,"/mfa",code=code).status_code == 401

def test_expiry(env):
    _, factory, c, _, _ = env
    login(c,"tecnico")
    raw=c.cookies[SESSION_COOKIE]
    with factory.begin() as db:
        db.get(LoginSession,digest(raw)).last_seen=now()-timedelta(minutes=31)
    assert c.get("/api/me").status_code==401
    login(c,"tecnico")
    raw=c.cookies[SESSION_COOKIE]
    with factory.begin() as db:
        db.get(LoginSession,digest(raw)).expires_at=now()-timedelta(seconds=1)
    assert c.get("/api/me").status_code==401

def test_admin_create_recover_update_revoke(env):
    _, factory, c, ids, app = env
    login(c,"administrador")
    assert post(c,"/admin/users/"+ids["administrador"],roles=["solicitante"],active="true").status_code==400
    result=post(c,"/admin/users",email="NUEVO@example.com",name="Nuevo",department_id=ids["department"],roles=["tecnico"])
    assert result.status_code==201, result.text
    raw=re.search(r'id="recovery-code">([^<]+)',result.text).group(1)
    with factory() as db:
        user=db.scalar(select(User).where(User.email=="nuevo@example.com"))
        target=user.id
        assert db.get(Recovery,digest(raw))
    from fastapi.testclient import TestClient
    with TestClient(app,base_url="https://testserver",follow_redirects=False) as other:
        other.get("/recover")
        assert post(other,"/recover",recovery=raw,password=PASSWORD).status_code==303
        other.get("/recover")
        assert post(other,"/recover",recovery=raw,password=PASSWORD).status_code==400
        login(other,"nuevo")
        assert other.get("/api/me").status_code==200
        assert post(c,"/admin/users/"+target,roles=["solicitante"],active="true").status_code==303
        assert other.get("/api/me").status_code==401
        login(other,"nuevo")
        assert post(c,"/admin/users/"+target,roles=["solicitante"]).status_code==303
        assert other.get("/api/me").status_code==401
        other.get("/login")
        assert post(other,"/login",email="nuevo@example.com",password=PASSWORD).status_code==401
    with factory() as db:
        actions=[a.action for a in db.scalars(select(Audit))]
        assert "user.created" in actions and "user.updated" in actions and "recovery.completed" in actions
        assert raw not in str([a.details for a in db.scalars(select(Audit))])

def test_recovery_expired_and_unauthorized(env):
    _, factory,c,ids,_=env
    login(c,"tecnico")
    assert post(c,"/admin/users/"+ids["tecnico"]+"/recovery").status_code==403
    post(c,"/logout")
    login(c,"administrador")
    result=post(c,"/admin/users/"+ids["tecnico"]+"/recovery")
    raw=re.search(r'id="recovery-code">([^<]+)',result.text).group(1)
    with factory.begin() as db:
        db.get(Recovery,digest(raw)).expires_at=now()-timedelta(seconds=1)
    c.get("/recover")
    assert post(c,"/recover",recovery=raw,password=PASSWORD).status_code==400

def test_migrations_constraints(env):
    settings,factory,c,ids,_=env
    migrate(settings)
    with factory() as db:
        assert len(db.scalars(select(Role)).all())==4
        assert "incidents" not in inspect(db.bind).get_table_names()
    with pytest.raises(IntegrityError):
        with factory.begin() as db:
            db.add(Department(name="General",active=True))
    with pytest.raises(IntegrityError):
        with factory.begin() as db:
            db.add(User(email="bad@example.com",name="bad",password_hash="unusable",
                        department_id="00000000-0000-0000-0000-000000000001"))
    assert c.get("/health").json()=={"status":"ok"}

def test_audit_database_grants(env):
    _,factory,_,_,_=env
    if factory.kw["bind"].dialect.name!="postgresql":
        pytest.skip("Permisos nativos PostgreSQL")
    with factory.begin() as db:
        db.execute(text("DO $$ BEGIN CREATE ROLE mesa_app; EXCEPTION WHEN duplicate_object THEN NULL; END $$"))
        for grant in GRANTS:
            db.execute(text(grant))
        db.execute(text("SET LOCAL ROLE mesa_app"))
        assert db.scalar(text("SELECT count(*) FROM audit_logs"))==0
    for query in ("DELETE FROM audit_logs", "UPDATE audit_logs SET result='bad'", "DELETE FROM users", "UPDATE roles SET name='bad'"):
        with pytest.raises(DBAPIError):
            with factory.begin() as db:
                db.execute(text("SET LOCAL ROLE mesa_app"))
                db.execute(text(query))

def test_password_and_totp_unit():
    hashed=hash_password(PASSWORD)
    assert hashed.startswith("$argon2id$")
    assert verify_password(PASSWORD,hashed)
    assert not verify_password("wrong",hashed)
    with pytest.raises(ValueError):
        hash_password("short")
    secret=pyotp.random_base32()
    moment=now()
    code=pyotp.TOTP(secret).at(moment)
    counter=accept_totp(secret,code,None,moment)
    assert counter is not None
    assert accept_totp(secret,code,counter,moment) is None

def test_restricted_runtime_and_audit_rollback(env):
    settings,factory,_,ids,_=env
    if factory.kw["bind"].dialect.name!="postgresql":
        pytest.skip("Rol real PostgreSQL solamente")
    from sqlalchemy import event
    from app.db import session_factory
    from app.main import create_app
    from fastapi.testclient import TestClient
    with factory.begin() as db:
        db.execute(text("DO $$ BEGIN CREATE ROLE mesa_app; EXCEPTION WHEN duplicate_object THEN NULL; END $$"))
        for grant in GRANTS:
            db.execute(text(grant))
    restricted = session_factory(settings.database_url)
    @event.listens_for(restricted.kw["bind"], "connect")
    def set_role(connection, _):
        connection.execute("SET ROLE mesa_app")
        connection.commit()
    try:
        with TestClient(create_app(settings,restricted),base_url="https://testserver",follow_redirects=False,raise_server_exceptions=False) as c:
            login(c,"administrador")
            assert c.get("/admin/users").status_code==200
            # If mandatory audit insertion fails, password/user/recovery changes roll back.
            with factory.begin() as db:
                db.execute(text("REVOKE INSERT ON audit_logs FROM mesa_app"))
            result=post(c,"/admin/users",email="rollback@example.com",name="Rollback",department_id=ids["department"],roles=["tecnico"])
            assert result.status_code==500
            assert "permission denied" not in result.text.lower()
            with factory.begin() as db:
                assert not db.scalar(select(User).where(User.email=="rollback@example.com"))
                db.execute(text("GRANT INSERT ON audit_logs TO mesa_app"))
            assert post(c,"/admin/users",email="rollback@example.com",name="Rollback",department_id=ids["department"],roles=["tecnico"]).status_code==201
    finally:
        restricted.kw["bind"].dispose()
