import argparse
from uuid import uuid4
from sqlalchemy import select, text
from alembic import command
from alembic.config import Config
from app.config import Settings
from app.db import session_factory, serialize
from app.models import User, Department
from app.identity import create_user, normalize_email
from app.security import audit, issue_recovery, revoke, role_names

GRANTS = (
    "REVOKE ALL ON SCHEMA public FROM PUBLIC",
    "GRANT USAGE ON SCHEMA public TO mesa_app",
    "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM mesa_app",
    "GRANT SELECT ON departments, roles, permissions, role_permissions TO mesa_app",
    "GRANT SELECT, INSERT, UPDATE ON users, sessions, recovery_tokens, rate_limits TO mesa_app",
    "GRANT SELECT, INSERT, DELETE ON user_roles TO mesa_app",
    "GRANT SELECT, INSERT ON audit_logs TO mesa_app",
)

def migrate(settings, grant=False):
    cfg = Config("alembic.ini")
    cfg.attributes["database_url"] = settings.database_url
    command.upgrade(cfg, "head")
    if grant:
        with session_factory(settings.database_url).begin() as db:
            for statement in GRANTS:
                db.execute(text(statement))

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    migration = sub.add_parser("migrate")
    migration.add_argument("--grant", action="store_true")
    bootstrap = sub.add_parser("bootstrap")
    bootstrap.add_argument("--email", required=True)
    bootstrap.add_argument("--name", required=True)
    reset = sub.add_parser("reset-mfa")
    reset.add_argument("--email", required=True)
    args = parser.parse_args()
    settings = Settings.from_env()
    if args.cmd == "migrate":
        migrate(settings, args.grant)
        return
    with session_factory(settings.database_url).begin() as db:
        serialize(db)
        correlation = str(uuid4())
        if args.cmd == "bootstrap":
            if db.scalar(select(User.id).limit(1)):
                parser.error("Bootstrap permitido únicamente en una base sin usuarios.")
            dept = db.scalar(select(Department).where(Department.name == "TI"))
            user, raw = create_user(db, settings, args.email, args.name, dept.id, ["administrador"], None, correlation)
        else:
            # Operator-only local console procedure; verify real identity out of band first.
            if input("Confirma identidad y autorización del operador (escribe VERIFICADO): ") != "VERIFICADO":
                parser.error("Cancelado.")
            user = db.scalar(select(User).where(User.email == normalize_email(args.email)))
            if not user or not user.active or not role_names(user) & {"administrador", "supervisor"}:
                parser.error("Cuenta privilegiada activa no encontrada.")
            user.mfa_encrypted = None
            user.mfa_last_counter = None
            # Immediately disable old password too; require recovery token.
            from app.security import DUMMY_HASH
            user.password_hash = DUMMY_HASH
            revoke(db, user.id)
            raw = issue_recovery(db, settings, user.id)
            audit(db, "mfa.operator_reset", correlation, target=user.id)
    print("Código de activación/recuperación (30 minutos; entregar en privado):")
    print(raw)

if __name__ == "__main__":
    main()
