import hashlib
import hmac
import secrets
from datetime import datetime, timezone, timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from cryptography.fernet import Fernet
import pyotp
from sqlalchemy import select, update
from app.models import Audit, LoginSession, Recovery, RateLimit, now

PASSWORDS = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY_HASH = PASSWORDS.hash(secrets.token_urlsafe(32))
SESSION_COOKIE = "__Host-mesa_session"
CSRF_COOKIE = "__Host-mesa_csrf"
ROLE_PERMISSIONS = {
    "solicitante": {"profile.own"},
    "tecnico": {"profile.own"},
    "supervisor": {"profile.own", "audit.read"},
    "administrador": {"profile.own", "profile.any", "users.manage", "audit.read"},
}
PRIVILEGED = {"supervisor", "administrador"}

def utc(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def token():
    return secrets.token_urlsafe(32)

def hash_password(password):
    if not 12 <= len(password) <= 128:
        raise ValueError("La contraseña debe tener entre 12 y 128 caracteres.")
    return PASSWORDS.hash(password)

def verify_password(password, stored):
    if len(password) > 128:
        return False
    try:
        return PASSWORDS.verify(stored or DUMMY_HASH, password)
    except VerificationError:
        return False

def role_names(user):
    return {r.name for r in user.roles}

def permissions(user):
    return {p.code for r in user.roles for p in r.permissions}

def can(user, permission, target_id=None):
    if not user.active:
        return False
    granted = permissions(user)
    if permission == "profile.own":
        return ("profile.any" in granted or
                ("profile.own" in granted and target_id == user.id))
    return permission in granted

def privileged(user):
    return bool(role_names(user) & PRIVILEGED or permissions(user) & {"users.manage", "audit.read"})

def audit(db, action, correlation, actor=None, target=None, result="ok", details=None, entity="user"):
    db.add(Audit(actor_id=actor, action=action, entity=entity,
                 entity_id=target, result=result, details=details or {}, correlation_id=correlation))

def revoke(db, user_id):
    db.execute(update(LoginSession).where(LoginSession.user_id == user_id,
        LoginSession.revoked_at.is_(None)).values(revoked_at=now()))

def issue_recovery(db, settings, user_id):
    db.execute(update(Recovery).where(Recovery.user_id == user_id,
        Recovery.used_at.is_(None)).values(used_at=now()))
    raw = token()
    db.add(Recovery(digest=digest(raw), user_id=user_id,
                    expires_at=now()+timedelta(seconds=settings.recovery_seconds)))
    return raw

def create_session(db, settings, user, verified):
    raw = token()
    moment = now()
    duration = settings.absolute_seconds if verified else settings.mfa_seconds
    db.add(LoginSession(digest=digest(raw), user_id=user.id, created_at=moment,
        last_seen=moment, expires_at=moment+timedelta(seconds=duration), mfa_verified=verified))
    return raw

def valid_session(session, settings):
    return bool(session and session.revoked_at is None and
                utc(session.expires_at) > now() and
                utc(session.last_seen)+timedelta(seconds=settings.idle_seconds) > now())

def rate_allowed(db, keys, limit=5, window=300):
    moment = now()
    allowed = True
    for key in sorted(set(keys)):
        hashed = digest(key)
        row = db.get(RateLimit, hashed)
        if row is None:
            db.add(RateLimit(key=hashed, count=1, window_start=moment))
        elif utc(row.window_start)+timedelta(seconds=window) <= moment:
            row.count, row.window_start = 1, moment
        elif row.count >= limit:
            allowed = False
        else:
            row.count += 1
    return allowed

def equal(a, b):
    return bool(a and b and len(a) <= 128 and len(b) <= 128 and hmac.compare_digest(a.encode(), b.encode()))

def encrypt(settings, secret):
    return Fernet(settings.mfa_key.encode()).encrypt(secret.encode()).decode()

def decrypt(settings, encrypted):
    return Fernet(settings.mfa_key.encode()).decrypt(encrypted.encode()).decode()

def accept_totp(secret, code, last_counter, moment=None):
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    clock = int((moment or now()).timestamp()) // 30
    generator = pyotp.TOTP(secret)
    for counter in (clock, clock-1, clock+1):
        if counter > (last_counter if last_counter is not None else -1) and equal(generator.generate_otp(counter), code):
            return counter
    return None
