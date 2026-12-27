"""Pydantic models for API requests and persisted camera records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator

from .const import DEFAULT_USERNAME, FEATURE_KEYS
from .uid import validate_uid


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class FeatureFlags(BaseModel):
    stream: bool = True
    snapshot: bool = True
    motion: bool = True
    person: bool = True
    vehicle: bool = True
    animal: bool = True
    doorbell: bool = True
    wifi: bool = True


class CameraCreateRequest(BaseModel):
    uid: str
    password: str = Field(min_length=1, max_length=128)
    username: str = Field(default=DEFAULT_USERNAME, min_length=1, max_length=64)
    name: str | None = Field(default=None, max_length=64)
    host: str | None = Field(default=None, max_length=255)

    @field_validator("uid")
    @classmethod
    def _validate_uid(cls, value: str) -> str:
        return validate_uid(value)

    @field_validator("username", "password", "name", "host")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()


class CameraUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=64)
    username: str | None = Field(default=None, min_length=1, max_length=64)
    password: str | None = Field(default=None, min_length=1, max_length=128)
    host: str | None = Field(default=None, max_length=255)
    features: FeatureFlags | None = None

    @field_validator("username", "password", "name", "host")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class UidValidateRequest(BaseModel):
    uid: str


class CameraRecord(BaseModel):
    uid: str
    name: str
    username: str
    password: str
    host: str | None = None
    connection: str = "lan"
    features: FeatureFlags = Field(default_factory=FeatureFlags)
    created_at: str = Field(default_factory=utcnow)
    updated_at: str = Field(default_factory=utcnow)

    def public_dict(self) -> dict[str, Any]:
        data = self.model_dump()
        data.pop("password", None)
        data["has_password"] = True
        return data


def default_features_from_capabilities(capabilities: dict[str, bool]) -> FeatureFlags:
    flags = FeatureFlags()
    for key in FEATURE_KEYS:
        if key in capabilities:
            setattr(flags, key, bool(capabilities[key]))
    return flags
