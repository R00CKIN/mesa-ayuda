import os
import socket
import threading
import time
from pathlib import Path
import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from app.tls import generate
from conftest import PASSWORD

def test_tls_generation(tmp_path):
    generate(tmp_path)
    key=tmp_path/"localhost.key"
    cert=tmp_path/"localhost.crt"
    before=key.read_bytes()
    generate(tmp_path)
    assert key.read_bytes()==before and b"BEGIN CERTIFICATE" in cert.read_bytes()
    if os.name!="nt":
        assert key.stat().st_mode & 0o777 == 0o600

@pytest.mark.skipif(not os.getenv("RUN_BROWSER"), reason="Activar RUN_BROWSER=1 para Chromium real")
def test_browser_login_logout(env, tmp_path, capsys):
    _,_,_,_,app=env
    generate(tmp_path)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(app, host="127.0.0.1",port=port,log_level="error",
                    ssl_keyfile=str(tmp_path/"localhost.key"),ssl_certfile=str(tmp_path/"localhost.crt")))
    thread=threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
            context=browser.new_context(ignore_https_errors=True)
            page=context.new_page()
            page.goto(f"https://127.0.0.1:{port}/login")
            page.get_by_label("Correo").fill("tecnico@example.com")
            page.get_by_label("Contraseña").fill(PASSWORD)
            with page.expect_response(
                lambda response: response.request.method == "POST"
                and response.url == f"https://127.0.0.1:{port}/login"
            ) as login_response:
                page.get_by_role("button",name="Ingresar").click()
            response = login_response.value
            page.wait_for_load_state("domcontentloaded")
            visible = page.locator("body").inner_text()
            # Never expose enrollment/recovery codes, even on unexpected redirects.
            for selector in ("#enrollment-secret", "#recovery-code"):
                if page.locator(selector).count():
                    visible = visible.replace(page.locator(selector).inner_text(), "[REDACTADO]")
            visible = visible.replace(PASSWORD, "[REDACTADO]")
            diagnostic = (
                f"Login HTTP={response.status}; Origin={response.request.header_value('origin')!r}; "
                f"URL final={page.url}; texto visible={visible!r}"
            )
            with capsys.disabled():
                print(diagnostic, flush=True)
            assert response.status == 303, diagnostic
            assert response.request.header_value("origin") == f"https://127.0.0.1:{port}", diagnostic
            assert page.url == f"https://127.0.0.1:{port}/", diagnostic
            page.get_by_role("heading",name="Hola, tecnico").wait_for()
            assert not page.get_by_text("Administrar usuarios").is_visible()
            page.get_by_role("button",name="Cerrar sesión").click()
            page.get_by_role("heading",name="Iniciar sesión").wait_for()
            assert context.request.get(f"https://127.0.0.1:{port}/api/me").status==401
            browser.close()
    finally:
        server.should_exit=True
        thread.join(timeout=10)

def test_real_https_http_client(env,tmp_path):
    import ssl
    import httpx
    import re
    _,_,_,_,app=env
    generate(tmp_path)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=port,log_level="error",
                    ssl_keyfile=str(tmp_path/"localhost.key"),ssl_certfile=str(tmp_path/"localhost.crt")))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        tls=ssl.create_default_context(cafile=str(tmp_path/"localhost.crt"))
        with httpx.Client(base_url=f"https://127.0.0.1:{port}",verify=tls,trust_env=False) as c:
            assert c.get("/health").json()=={"status":"ok"}
            form=c.get("/login")
            csrf=re.search(r'name="csrf" value="([^"]+)"',form.text).group(1)
            assert c.post("/login",data={"csrf":csrf,"email":"tecnico@example.com","password":PASSWORD}).status_code==303
            assert c.get("/api/me").status_code==200
            csrf=c.cookies["__Host-mesa_csrf"]
            assert c.post("/logout",data={"csrf":csrf}).status_code==303
            assert c.get("/api/me").status_code==401
    finally:
        server.should_exit=True
        thread.join(timeout=10)
