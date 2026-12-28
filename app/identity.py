from sqlalchemy import select
from app.models import User, Role, Department
from app.security import ROLE_PERMISSIONS, audit, issue_recovery, revoke, role_names, DUMMY_HASH
from email_validator import validate_email, EmailNotValidError

def normalize_email(value):
    try:
        return validate_email(value.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError("Correo no válido.") from exc

def get_roles(db, names):
    if not names or not set(names) <= set(ROLE_PERMISSIONS):
        raise ValueError("Selecciona roles válidos.")
    roles = list(db.scalars(select(Role).where(Role.name.in_(set(names)))))
    if len(roles) != len(set(names)):
        raise ValueError("Roles no disponibles.")
    return roles

def create_user(db, settings, email, name, department_id, names, actor, correlation):
    email = normalize_email(email)
    name = name.strip()
    if not name or len(name) > 120:
        raise ValueError("Nombre no válido.")
    if db.scalar(select(User).where(User.email == email)):
        raise ValueError("La cuenta ya existe.")
    department = db.get(Department, department_id)
    if not department or not department.active:
        raise ValueError("Departamento no válido.")
    user = User(email=email, name=name, department_id=department_id,
                active=True, password_hash=DUMMY_HASH, roles=get_roles(db, names))
    db.add(user)
    db.flush()
    raw = issue_recovery(db, settings, user.id)
    audit(db, "user.created", correlation, actor, user.id, details={"roles": sorted(names)})
    return user, raw

def update_user(db, target, names, active, actor, correlation):
    roles = get_roles(db, names)
    before = {"roles": sorted(role_names(target)), "active": target.active}
    if target.active and "administrador" in before["roles"] and (not active or "administrador" not in names):
        others = db.scalars(select(User).where(User.active.is_(True), User.id != target.id)).all()
        if not any("administrador" in role_names(other) for other in others):
            raise ValueError("Debe quedar al menos un administrador activo.")
    target.roles, target.active = roles, active
    if before != {"roles": sorted(names), "active": active}:
        revoke(db, target.id)
        # Revoke any pending activation/reset links after privilege changes.
        from sqlalchemy import update
        from app.models import Recovery, now
        db.execute(update(Recovery).where(Recovery.user_id == target.id,
            Recovery.used_at.is_(None)).values(used_at=now()))
        audit(db, "user.updated", correlation, actor, target.id,
            details={"before": before, "after": {"roles": sorted(names), "active": active}})
