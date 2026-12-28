import sys
import re
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.cli import main, migrate
from app.config import Settings
from app.db import session_factory
from app.main import create_app
from app.models import User, Audit
from app.security import CSRF_COOKIE, verify_password
from conftest import PASSWORD

def test_bootstrap_and_operator_reset(tmp_path, monkeypatch, capsys):
    url = f"sqlite:///{tmp_path/'bootstrap.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("MFA_KEY", Fernet.generate_key().decode())
    settings=Settings.from_env()
    migrate(settings)
    monkeypatch.setattr(sys,"argv",["cli","bootstrap","--email","admin@example.com","--name","Admin"])
    main()
    raw=capsys.readouterr().out.strip().splitlines()[-1]
    assert len(raw)==43
    with TestClient(create_app(settings),base_url="https://localhost",follow_redirects=False) as c:
        c.get("/recover")
        assert c.post("/recover",data={"recovery":raw,"password":PASSWORD,"csrf":c.cookies[CSRF_COOKIE]}).status_code==303
    with session_factory(url)() as db:
        user=db.scalar(select(User))
        assert verify_password(PASSWORD,user.password_hash)
    monkeypatch.setattr(sys,"argv",["cli","reset-mfa","--email","admin@example.com"])
    monkeypatch.setattr("builtins.input",lambda _: "VERIFICADO")
    main()
    raw2=capsys.readouterr().out.strip().splitlines()[-1]
    assert raw2!=raw and len(raw2)==43
    with session_factory(url)() as db:
        user=db.scalar(select(User))
        assert not verify_password(PASSWORD,user.password_hash)
        assert user.mfa_encrypted is None
        assert "mfa.operator_reset" in db.scalars(select(Audit.action)).all()
