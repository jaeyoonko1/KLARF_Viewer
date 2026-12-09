"""Local web app entry point. Run with `python -m app.main [--port 8765] [--no-browser]`."""
import argparse
import json
import mimetypes
import os
import socket
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.request import urlopen

# Windows registry can map .js to text/plain, which blocks ES modules. Register explicitly.
for _ext, _kind in ((".js", "text/javascript"), (".mjs", "text/javascript"), (".css", "text/css"),
                    (".json", "application/json"), (".svg", "image/svg+xml"), (".wasm", "application/wasm")):
    mimetypes.add_type(_kind, _ext)

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app import APP_NAME  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
DEFAULT_PORT = 8765


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write_json_atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def create_app(data_dir=None):
    data = Path(data_dir or os.environ.get("APP_DATA_DIR") or ROOT / "data")
    settings_path = data / "settings.json"
    app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def no_cache_static(request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(HTTPException)
    async def error_body(request, exc):
        return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)

    @app.get("/api/health")
    def health():
        return {"ok": True, "app": APP_NAME}

    @app.get("/api/settings")
    def get_settings():
        return read_json(settings_path, {})

    @app.put("/api/settings")
    async def put_settings(request: Request):
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "설정 형식이 올바르지 않습니다.")
        if not isinstance(body, dict):
            raise HTTPException(400, "설정은 이름과 값의 묶음이어야 합니다.")
        write_json_atomic(settings_path, body)
        return body

    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
    return app


def port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", port)) == 0


def is_this_app(url):
    try:
        with urlopen(url + "/api/health", timeout=2) as response:
            return json.loads(response.read().decode("utf-8")).get("app") == APP_NAME
    except (OSError, ValueError):
        return False


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--port", type=int, default=int(os.environ.get("APP_PORT", DEFAULT_PORT)))
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    url = "http://127.0.0.1:%d" % args.port

    if port_in_use(args.port):
        if is_this_app(url):
            print("이미 실행 중입니다. 브라우저만 엽니다: " + url)
            if not args.no_browser:
                webbrowser.open(url)
            return 0
        print("포트 %d를 다른 프로그램이 쓰고 있습니다. --port 로 다른 번호를 지정하세요." % args.port)
        return 1

    import uvicorn

    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    print("%s 실행: %s (종료는 Ctrl+C)" % (APP_NAME, url))
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
