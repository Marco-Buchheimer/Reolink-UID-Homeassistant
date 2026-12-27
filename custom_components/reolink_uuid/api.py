"""HTTP client for the Reolink UUID add-on."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout


class ReolinkUuidApiError(Exception):
    """Raised when the add-on API cannot be reached or returns an error."""


class ReolinkUuidApi:
    """Talk to the add-on integration API."""

    def __init__(
        self,
        session: ClientSession,
        host: str,
        port: int,
        token: str,
        ssl: bool = False,
    ) -> None:
        self._session = session
        self._host = host
        self._port = port
        self._token = token
        self._ssl = ssl

    @property
    def base_url(self) -> str:
        scheme = "https" if self._ssl else "http"
        return f"{scheme}://{self._host}:{self._port}"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}"}

    async def _request(self, method: str, path: str) -> Any:
        url = f"{self.base_url}{path}"
        try:
            async with self._session.request(
                method,
                url,
                headers=self._headers(),
                timeout=ClientTimeout(total=45),
            ) as response:
                if response.status == 401:
                    raise ReolinkUuidApiError("Ungültiges API-Token.")
                if response.status >= 400:
                    raise ReolinkUuidApiError(f"Add-on antwortete mit HTTP {response.status}.")
                if response.content_type.startswith("image/"):
                    return await response.read()
                payload = await response.json(content_type=None)
        except ClientError as err:
            raise ReolinkUuidApiError("Das Reolink-UUID-Add-on ist nicht erreichbar.") from err
        if isinstance(payload, dict) and payload.get("ok") is False:
            raise ReolinkUuidApiError(payload.get("error") or "Unbekannter Add-on-Fehler.")
        return payload

    async def async_health(self) -> bool:
        payload = await self._request("GET", "/api/v1/health")
        return bool(payload.get("ok"))

    async def async_get_cameras(self) -> list[dict[str, Any]]:
        payload = await self._request("GET", "/api/v1/cameras")
        return list(payload.get("cameras") or [])

    async def async_get_snapshot(self, uid: str, channel: int = 0) -> bytes | None:
        data = await self._request("GET", f"/api/v1/cameras/{uid}/snapshot?channel={channel}")
        if isinstance(data, bytes):
            return data
        return None
