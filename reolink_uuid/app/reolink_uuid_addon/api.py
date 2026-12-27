"""HTTP API and ingress web UI."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import aiohttp
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .camera_client import CameraClientError
from .camera_manager import CameraManager, CameraNotFoundError, DuplicateCameraError
from .const import INGRESS_PROXY_IP, LOCAL_DEV_HOSTS
from .diagnostics import diagnose_camera
from .models import CameraCreateRequest, CameraUpdateRequest, UidValidateRequest
from .qr import QrDecodeError, decode_reolink_qr
from .security import tokens_match
from .settings import Settings
from .uid import UidValidationError, extract_uid_from_payload, uid_hint, validate_uid

_LOGGER = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"


def create_app(settings: Settings, manager: CameraManager, api_token: str) -> FastAPI:
    app = FastAPI(title="Reolink UID", version="1.1.0", docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.manager = manager
    app.state.api_token = api_token

    def client_ip(request: Request) -> str:
        if request.client:
            return request.client.host
        return ""

    def bearer_token(authorization: str | None) -> str | None:
        if not authorization:
            return None
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() != "bearer":
            return None
        return value.strip()

    async def require_ui_or_token(
        request: Request,
        authorization: str | None = Header(default=None),
        x_api_token: str | None = Header(default=None, alias="X-API-Token"),
    ) -> None:
        ip = client_ip(request)
        if ip == INGRESS_PROXY_IP:
            return
        if settings.allow_local_dev and ip in LOCAL_DEV_HOSTS | {"testclient"}:
            return
        token = bearer_token(authorization) or x_api_token
        if tokens_match(api_token, token):
            return
        _LOGGER.warning("UI-Zugriff verweigert für Peer %s", ip or "unbekannt")
        raise HTTPException(status_code=403, detail="Zugriff verweigert.")

    async def require_token(
        authorization: str | None = Header(default=None),
        x_api_token: str | None = Header(default=None, alias="X-API-Token"),
        token: str | None = Query(default=None),
    ) -> None:
        provided = bearer_token(authorization) or x_api_token or token
        if tokens_match(api_token, provided):
            return
        raise HTTPException(status_code=401, detail="Ungültiges API-Token.")

    def error_response(status: int, message: str, code: str) -> JSONResponse:
        return JSONResponse(status_code=status, content={"ok": False, "error": message, "code": code})

    @app.exception_handler(UidValidationError)
    async def uid_error_handler(_request: Request, exc: UidValidationError) -> JSONResponse:
        return error_response(400, str(exc), "invalid_uid")

    @app.exception_handler(CameraNotFoundError)
    async def not_found_handler(_request: Request, exc: CameraNotFoundError) -> JSONResponse:
        return error_response(404, "Kamera nicht gefunden.", "not_found")

    @app.exception_handler(DuplicateCameraError)
    async def duplicate_handler(_request: Request, exc: DuplicateCameraError) -> JSONResponse:
        return error_response(409, str(exc), "duplicate")

    @app.exception_handler(CameraClientError)
    async def camera_error_handler(_request: Request, exc: CameraClientError) -> JSONResponse:
        status = 401 if exc.code == "invalid_credentials" else 502
        if exc.code in {"not_discovered", "host_unknown"}:
            status = 404
        return error_response(status, str(exc), exc.code)

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "status": "healthy"}

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/bootstrap", dependencies=[Depends(require_ui_or_token)])
    async def bootstrap() -> dict[str, Any]:
        return {
            "ok": True,
            "default_username": settings.default_username,
            "poll_interval": settings.poll_interval,
            "cameras": manager.list_public(),
        }

    @app.post("/api/uid/validate", dependencies=[Depends(require_ui_or_token)])
    async def validate_uid_endpoint(payload: UidValidateRequest) -> dict[str, Any]:
        uid = extract_uid_from_payload(payload.uid)
        return {"ok": True, "uid": uid, "hint": uid_hint(uid)}

    @app.post("/api/qr/decode", dependencies=[Depends(require_ui_or_token)])
    async def decode_qr(file: UploadFile = File(...)) -> dict[str, Any]:
        data = await file.read()
        try:
            result = decode_reolink_qr(data)
        except QrDecodeError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        return {"ok": True, **result, "hint": uid_hint(result["uid"])}

    @app.get("/api/cameras", dependencies=[Depends(require_ui_or_token)])
    async def list_cameras() -> dict[str, Any]:
        return {"ok": True, "cameras": manager.list_public()}

    @app.post("/api/cameras", dependencies=[Depends(require_ui_or_token)])
    async def add_camera(payload: CameraCreateRequest) -> dict[str, Any]:
        camera = await manager.add_camera(payload)
        return {"ok": True, "camera": camera}

    @app.get("/api/cameras/{uid}", dependencies=[Depends(require_ui_or_token)])
    async def get_camera(uid: str) -> dict[str, Any]:
        return {"ok": True, "camera": manager.get_public(uid)}

    @app.patch("/api/cameras/{uid}", dependencies=[Depends(require_ui_or_token)])
    async def update_camera(uid: str, payload: CameraUpdateRequest) -> dict[str, Any]:
        camera = await manager.update_camera(uid, payload)
        return {"ok": True, "camera": camera}

    @app.delete("/api/cameras/{uid}", dependencies=[Depends(require_ui_or_token)])
    async def delete_camera(uid: str) -> dict[str, Any]:
        await manager.remove_camera(uid)
        return {"ok": True}

    @app.post("/api/cameras/{uid}/test", dependencies=[Depends(require_ui_or_token)])
    async def test_camera(uid: str) -> dict[str, Any]:
        camera = await manager.test_camera(uid)
        return {"ok": True, "camera": camera}

    @app.get("/api/cameras/{uid}/diagnose", dependencies=[Depends(require_ui_or_token)])
    async def diagnose(uid: str) -> dict[str, Any]:
        record = manager.get_record(uid)
        client = manager.get_client(uid)
        result = await diagnose_camera(record, client)
        return {"ok": True, "diagnostics": result}

    @app.get("/api/cameras/{uid}/snapshot", dependencies=[Depends(require_ui_or_token)])
    async def snapshot(uid: str, channel: int = 0) -> Response:
        client = manager.get_client(uid)
        image = await client.get_snapshot(channel)
        if not image:
            raise HTTPException(status_code=502, detail="Kein Snapshot verfügbar.")
        return Response(content=image, media_type="image/jpeg")

    @app.post("/api/discover", dependencies=[Depends(require_ui_or_token)])
    async def discover() -> dict[str, Any]:
        devices = await manager.scan()
        return {"ok": True, "devices": devices}

    @app.get("/api/discover", dependencies=[Depends(require_ui_or_token)])
    async def last_discover() -> dict[str, Any]:
        return {"ok": True, "devices": manager.last_scan()}

    @app.get("/api/v1/health", dependencies=[Depends(require_token)])
    async def integration_health() -> dict[str, Any]:
        return {"ok": True, "status": "healthy"}

    def rewrite_stream_urls(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        base = str(request.base_url).rstrip("/")
        cameras = []
        for camera in payload.get("cameras") or []:
            streams = []
            for item in camera.get("streams") or []:
                url = str(item.get("url") or "")
                if url.startswith("p2p:"):
                    quality = url.split(":", 1)[1]
                    url = (
                        f"{base}/api/v1/cameras/{camera['uid']}/hls/{quality}/hls.m3u8"
                        f"?token={api_token}"
                    )
                streams.append({**item, "url": url})
            cameras.append({**camera, "streams": streams})
        return {**payload, "cameras": cameras}

    async def proxy_p2p_stream(uid: str, stream: str, suffix: str) -> Response:
        origin = manager.p2p_stream_origin()
        if origin is None:
            raise HTTPException(status_code=502, detail="Für diese Kamera ist kein UID-Stream aktiv.")
        path = manager.p2p_stream_path(uid, stream, suffix)
        timeout = aiohttp.ClientTimeout(total=20)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(f"{origin}{path}") as response:
                    body = await response.read()
                    if response.status >= 400:
                        raise HTTPException(status_code=502, detail="UID-Stream ist derzeit nicht verfügbar.")
                    media_type = response.headers.get("Content-Type", "application/octet-stream")
                    if suffix.endswith(".m3u8"):
                        text = body.decode("utf-8", errors="replace")
                        rewritten = []
                        for line in text.splitlines():
                            if line and not line.startswith("#"):
                                rewritten.append(f"{line}?token={api_token}")
                            else:
                                rewritten.append(line)
                        return Response(
                            content="\n".join(rewritten) + "\n",
                            media_type="application/vnd.apple.mpegurl",
                        )
                    return Response(content=body, media_type=media_type)
        except aiohttp.ClientError as err:
            raise HTTPException(status_code=502, detail="UID-Stream ist derzeit nicht verfügbar.") from err

    @app.get("/api/v1/cameras", dependencies=[Depends(require_token)])
    async def integration_cameras(request: Request) -> dict[str, Any]:
        payload = await manager.integration_payload()
        return {"ok": True, **rewrite_stream_urls(payload, request)}

    @app.get("/api/v1/cameras/{uid}/hls/{stream}/hls.m3u8", dependencies=[Depends(require_token)])
    async def integration_hls_playlist(uid: str, stream: str) -> Response:
        manager.get_record(uid)
        return await proxy_p2p_stream(uid, stream, "hls.m3u8")

    @app.get(
        "/api/v1/cameras/{uid}/hls/{stream}/segments/{sequence}.ts",
        dependencies=[Depends(require_token)],
    )
    async def integration_hls_segment(uid: str, stream: str, sequence: int) -> Response:
        manager.get_record(uid)
        return await proxy_p2p_stream(uid, stream, f"segments/{sequence}.ts")

    @app.get("/api/v1/cameras/{uid}/snapshot", dependencies=[Depends(require_token)])
    async def integration_snapshot(uid: str, channel: int = 0) -> Response:
        client = manager.get_client(uid)
        image = await client.get_snapshot(channel)
        if not image:
            raise HTTPException(status_code=502, detail="Kein Snapshot verfügbar.")
        return Response(content=image, media_type="image/jpeg")

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Anfrage fehlgeschlagen."
        return error_response(exc.status_code, detail, "http_error")

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(400, "Die Eingaben sind ungültig.", "validation_error")

    @app.exception_handler(ValidationError)
    async def pydantic_handler(_request: Request, exc: ValidationError) -> JSONResponse:
        return error_response(400, "Die Eingaben sind ungültig.", "validation_error")

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    return app
