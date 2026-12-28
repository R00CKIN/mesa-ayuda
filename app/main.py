from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4
import logging
import pyotp
from fastapi import FastAPI, Request, HTTPException, Form
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.templating import Jinja2Templates
from sqlalchemy import select, text
from app.config import Settings
from app.db import session_factory, serialize
from app.models import User, Role, Department, LoginSession, Recovery, Audit, now
from app.security import (SESSION_COOKIE, CSRF_COOKIE, token, digest, equal, verify_password,
    hash_password, privileged, valid_session, create_session, revoke, issue_recovery, audit,
    rate_allowed, encrypt, decrypt, accept_totp, can, role_names, utc)
from app.identity import normalize_email, create_user, update_user

ROOT = Path(__file__).parent
templates = Jinja2Templates(directory=ROOT / "templates")
log = logging.getLogger(__name__)

def create_app(settings=None, factory=None):
    settings = settings or Settings.from_env()
    factory = factory or session_factory(settings.database_url)
    app = FastAPI(title="Mesa de ayuda — Etapa 1", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.hosts))
    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return JSONResponse({"detail": "Datos no válidos"}, status_code=422)

    @app.middleware("http")
    async def headers(request, call_next):
        request.state.correlation = str(uuid4())
        try:
            response = await call_next(request)
        except Exception:
            log.error("Fallo interno; correlación %s", request.state.correlation)
            response = JSONResponse({"detail": "Error interno"}, status_code=500)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            # HTML form POSTs need their same-origin Origin for CSRF validation.
            # Do not send referrer information to cross-origin destinations.
            "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'none'; style-src 'self'; img-src 'self'; script-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
            "Strict-Transport-Security": "max-age=86400",
            "X-Request-ID": request.state.correlation,
        })
        return response

    @contextmanager
    def transaction():
        with factory.begin() as db:
            serialize(db)
            yield db

    def render(request, template, status=200, **context):
        csrf = request.cookies.get(CSRF_COOKIE)
        if not csrf or len(csrf) != 43:
            csrf = token()
        response = templates.TemplateResponse(request=request, name=template,
                                              context={"csrf": csrf, **context}, status_code=status)
        response.set_cookie(CSRF_COOKIE, csrf, secure=True, httponly=True, samesite="strict", path="/")
        return response

    def redirect(path, raw=None, clear=False):
        response = RedirectResponse(path, status_code=303)
        if raw:
            response.set_cookie(SESSION_COOKIE, raw, secure=True, httponly=True, samesite="strict",
                                path="/", max_age=settings.absolute_seconds)
            response.set_cookie(CSRF_COOKIE, token(), secure=True, httponly=True, samesite="strict", path="/")
        if clear:
            response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="strict")
            response.delete_cookie(CSRF_COOKIE, path="/", secure=True, httponly=True, samesite="strict")
        return response

    def check_csrf(request, submitted):
        if not equal(request.cookies.get(CSRF_COOKIE), submitted):
            raise HTTPException(403, "Solicitud no autorizada")
        origin = request.headers.get("origin")
        # Browser sends Origin on cross-site POST; compare host/port, require HTTPS.
        if origin and origin != "https://" + request.headers.get("host", ""):
            raise HTTPException(403, "Solicitud no autorizada")

    def correlation(request):
        return request.state.correlation

    def peer(request):
        return request.client.host if request.client else "unknown"

    def auth(db, request, allow_pending=False):
        raw = request.cookies.get(SESSION_COOKIE, "")
        session = db.get(LoginSession, digest(raw)) if len(raw) == 43 else None
        if not valid_session(session, settings):
            raise HTTPException(401, "Inicia sesión")
        user = db.get(User, session.user_id)
        if not user or not user.active:
            raise HTTPException(401, "Inicia sesión")
        if not session.mfa_verified and not allow_pending:
            raise HTTPException(401, "Completa la verificación")
        session.last_seen = now()
        return user, session

    def permitted(user, permission, target=None):
        if not can(user, permission, target):
            raise HTTPException(403, "Acceso denegado")

    def profile(user):
        return {"id": user.id, "name": user.name, "email": user.email, "roles": sorted(role_names(user))}

    @app.get("/health")
    def health():
        with factory() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        with transaction() as db:
            try:
                user, session = auth(db, request, True)
            except HTTPException:
                return redirect("/login")
            if not session.mfa_verified:
                return redirect("/mfa")
            return render(request, "home.html", user=profile(user),
                          manage=can(user, "users.manage"), auditing=can(user, "audit.read"))

    @app.get("/login", response_class=HTMLResponse)
    def login_form(request: Request):
        return render(request, "login.html")

    @app.post("/login")
    def login(request: Request, email: str = Form(...), password: str = Form(...), csrf: str = Form(...)):
        check_csrf(request, csrf)
        try:
            email = normalize_email(email)
        except ValueError:
            email = ""
        with transaction() as db:
            if not rate_allowed(db, ["login:ip:"+peer(request)], limit=30) or not rate_allowed(db, ["login:email:"+email]):
                audit(db, "login.throttled", correlation(request), result="denied")
                return render(request, "login.html", 429, error="Demasiados intentos. Intenta más tarde.")
            user = db.scalar(select(User).where(User.email == email))
            valid = verify_password(password, user.password_hash if user else None)
            if not user or not user.active or not valid:
                audit(db, "login.failed", correlation(request), user.id if user else None, result="denied")
                return render(request, "login.html", 401, error="Credenciales no válidas.")
            previous = request.cookies.get(SESSION_COOKIE, "")
            if len(previous) == 43:
                old = db.get(LoginSession, digest(previous))
                if old:
                    old.revoked_at = now()
            needs_mfa = privileged(user)
            raw = create_session(db, settings, user, not needs_mfa)
            audit(db, "login.password_ok" if needs_mfa else "login.success", correlation(request), user.id)
            return redirect("/mfa" if needs_mfa else "/", raw)

    @app.get("/mfa")
    def mfa_form(request: Request):
        with transaction() as db:
            user, session = auth(db, request, True)
            if session.mfa_verified:
                return redirect("/")
            secret = None
            if not user.mfa_encrypted:
                if not session.enrollment_encrypted:
                    session.enrollment_encrypted = encrypt(settings, pyotp.random_base32())
                secret = decrypt(settings, session.enrollment_encrypted)
            return render(request, "mfa.html", secret=secret)

    @app.post("/mfa")
    def mfa_submit(request: Request, code: str = Form(...), csrf: str = Form(...)):
        check_csrf(request, csrf)
        with transaction() as db:
            user, session = auth(db, request, True)
            if session.mfa_verified:
                return redirect("/")
            if not rate_allowed(db, ["mfa:"+user.id], limit=5):
                session.revoked_at = now()
                audit(db, "mfa.throttled", correlation(request), user.id, result="denied")
                return render(request, "login.html", 429, error="Demasiados intentos.")
            encrypted = user.mfa_encrypted or session.enrollment_encrypted
            secret = decrypt(settings, encrypted) if encrypted else None
            counter = accept_totp(secret, code, user.mfa_last_counter) if secret else None
            if counter is None:
                audit(db, "mfa.failed", correlation(request), user.id, result="denied")
                return render(request, "mfa.html", 401, error="Código no válido.",
                              secret=secret if not user.mfa_encrypted else None)
            if not user.mfa_encrypted:
                user.mfa_encrypted = encrypted
                audit(db, "mfa.enrolled", correlation(request), user.id)
            user.mfa_last_counter = counter
            session.revoked_at = now()
            session.enrollment_encrypted = None
            raw = create_session(db, settings, user, True)
            audit(db, "login.success", correlation(request), user.id)
            return redirect("/", raw)

    @app.post("/logout")
    def logout(request: Request, csrf: str = Form(...)):
        check_csrf(request, csrf)
        with transaction() as db:
            user, session = auth(db, request, True)
            session.revoked_at = now()
            audit(db, "logout", correlation(request), user.id)
            return redirect("/login", clear=True)

    @app.get("/api/me")
    def me(request: Request):
        with transaction() as db:
            user, _ = auth(db, request)
            return profile(user)

    @app.get("/api/users/{user_id}/profile")
    def own_profile(request: Request, user_id: UUID):
        with transaction() as db:
            user, _ = auth(db, request)
            permitted(user, "profile.own", str(user_id))
            target = db.get(User, str(user_id))
            if not target:
                raise HTTPException(404, "No encontrado")
            return profile(target)

    @app.get("/admin/users")
    def admin_users(request: Request):
        with transaction() as db:
            actor, _ = auth(db, request)
            permitted(actor, "users.manage")
            return admin_page(request, db)

    def admin_page(request, db, status=200, **extra):
        users = db.scalars(select(User).order_by(User.email)).all()
        departments = db.scalars(select(Department).where(Department.active.is_(True))).all()
        roles = db.scalars(select(Role).order_by(Role.name)).all()
        return render(request, "users.html", status, users=users, departments=departments,
                      roles=roles, **extra)

    @app.post("/admin/users")
    def add_user(request: Request, email: str = Form(...), name: str = Form(...),
                 department_id: UUID = Form(...), roles: list[str] = Form(...), csrf: str = Form(...)):
        check_csrf(request, csrf)
        with transaction() as db:
            actor, _ = auth(db, request)
            permitted(actor, "users.manage")
            try:
                user, raw = create_user(db, settings, email, name, str(department_id), roles,
                                        actor.id, correlation(request))
            except ValueError as exc:
                return admin_page(request, db, 400, error=str(exc))
            return admin_page(request, db, 201, recovery=raw, target=user.email)

    @app.post("/admin/users/{user_id}")
    def change_user(request: Request, user_id: UUID, roles: list[str] = Form(...),
                    active: bool = Form(False), csrf: str = Form(...)):
        check_csrf(request, csrf)
        with transaction() as db:
            actor, _ = auth(db, request)
            permitted(actor, "users.manage")
            target = db.get(User, str(user_id))
            if not target:
                raise HTTPException(404, "No encontrado")
            try:
                update_user(db, target, roles, active, actor.id, correlation(request))
            except ValueError as exc:
                return admin_page(request, db, 400, error=str(exc))
            return redirect("/" if actor.id == target.id else "/admin/users")

    @app.post("/admin/users/{user_id}/recovery")
    def reset_user(request: Request, user_id: UUID, csrf: str = Form(...)):
        check_csrf(request, csrf)
        with transaction() as db:
            actor, _ = auth(db, request)
            permitted(actor, "users.manage")
            target = db.get(User, str(user_id))
            if not target or not target.active:
                raise HTTPException(404, "No encontrado")
            raw = issue_recovery(db, settings, target.id)
            audit(db, "recovery.issued", correlation(request), actor.id, target.id)
            return admin_page(request, db, recovery=raw, target=target.email)

    @app.get("/recover")
    def recovery_form(request: Request):
        return render(request, "recover.html")

    @app.post("/recover")
    def recover(request: Request, recovery: str = Form(...), password: str = Form(...),
                csrf: str = Form(...)):
        check_csrf(request, csrf)
        with transaction() as db:
            if not rate_allowed(db, ["recover:"+peer(request)], limit=10):
                audit(db, "recovery.throttled", correlation(request), result="denied")
                return render(request, "recover.html", 429, error="Demasiados intentos.")
            entry = db.get(Recovery, digest(recovery)) if len(recovery) == 43 else None
            user = db.get(User, entry.user_id) if entry else None
            if not entry or entry.used_at or utc(entry.expires_at) <= now() or not user or not user.active:
                audit(db, "recovery.failed", correlation(request), result="denied")
                return render(request, "recover.html", 400, error="Código inválido o caducado.")
            try:
                user.password_hash = hash_password(password)
            except ValueError as exc:
                return render(request, "recover.html", 400, error=str(exc))
            entry.used_at = now()
            revoke(db, user.id)
            audit(db, "recovery.completed", correlation(request), user.id)
            return redirect("/login", clear=True)

    @app.get("/audit")
    def audit_view(request: Request):
        with transaction() as db:
            user, _ = auth(db, request)
            permitted(user, "audit.read")
            rows = db.scalars(select(Audit).order_by(Audit.created_at.desc()).limit(100)).all()
            return render(request, "audit.html", rows=rows)

    return app
