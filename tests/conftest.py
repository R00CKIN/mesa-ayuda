import os
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select, text, make_url
from app.config import Settings
from app.cli import migrate
from app.db import session_factory
from app.main import create_app
from app.models import Department, User
from app.identity import get_roles
from app.security import hash_password

PASSWORD = "Prueba-identidad-928!"
BACKENDS = ["sqlite"] + (["postgres"] if os.getenv("TEST_DATABASE_URL") else [])

@pytest.fixture(params=BACKENDS)
def env(request, tmp_path):
    if request.param == "postgres":
        url = make_url(os.environ["TEST_DATABASE_URL"])
        assert url.database and url.database.startswith("mesa_test"), "Usar exclusivamente DB de pruebas."
        factory = session_factory(url)
        with factory.begin() as db:
            db.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            db.execute(text("CREATE SCHEMA public"))
    else:
        url = f"sqlite:///{tmp_path/'test.db'}"
        factory = session_factory(url)
    settings = Settings(url, Fernet.generate_key().decode(), ("testserver", "localhost", "127.0.0.1"))
    migrate(settings)
    ids = {}
    encoded = hash_password(PASSWORD)
    with factory.begin() as db:
        dept = db.scalar(select(Department).where(Department.name == "General"))
        for name in ["solicitante", "tecnico", "supervisor", "administrador"]:
            user = User(email=f"{name}@example.com", name=name, password_hash=encoded,
                        department_id=dept.id, roles=get_roles(db, [name]))
            db.add(user)
            db.flush()
            ids[name] = user.id
        ids["department"] = dept.id
    app = create_app(settings, factory)
    with TestClient(app, base_url="https://testserver", follow_redirects=False, raise_server_exceptions=False) as client:
        yield settings, factory, client, ids, app
    factory.kw["bind"].dispose()
