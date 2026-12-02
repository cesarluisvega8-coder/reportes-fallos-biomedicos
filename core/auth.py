from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
import jwt
from fastapi import Depends, HTTPException, Request, status
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.database import get_db
from models.staff_profile import StaffProfile
from services.staff_profile_service import get_staff_profile_by_auth_user_id

logger = logging.getLogger(__name__)


class CurrentUser(BaseModel):
    """Usuario autenticado del portal, mapeado a staff_profiles."""

    auth_user_id: uuid.UUID
    email: str | None = None
    staff_profile_id: str | None = None
    role: str = "viewer"
    full_name: str | None = None

    def has_role(self, *roles: str) -> bool:
        """Devuelve True si el usuario tiene alguno de los roles indicados."""
        return self.role in roles


# Cache simple en memoria para JWKS. No se invalida porque las claves de Supabase
# rotan pocas veces al año; reiniciar el servidor las refresca.
_JWKS: dict[str, Any] | None = None
_JWKS_LAST_FETCH: datetime | None = None
_JWKS_TTL_SECONDS = 3600


def _is_jwks_cache_valid() -> bool:
    if _JWKS is None or _JWKS_LAST_FETCH is None:
        return False
    age = (datetime.now(timezone.utc) - _JWKS_LAST_FETCH).total_seconds()
    return age < _JWKS_TTL_SECONDS


async def _fetch_jwks() -> dict[str, Any]:
    global _JWKS, _JWKS_LAST_FETCH

    if _is_jwks_cache_valid():
        return _JWKS

    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers={"apikey": settings.supabase_anon_key})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo obtener las claves de autenticacion",
            ) from exc

    _JWKS = response.json()
    _JWKS_LAST_FETCH = datetime.now(timezone.utc)
    return _JWKS


def _get_signing_key(jwks: dict[str, Any], token: jwt.PyJWT | None = None) -> jwt.PyJWK:
    """Extrae la primera clave RSA usable del JWKS de Supabase."""
    keys = jwks.get("keys", [])
    for key in keys:
        try:
            return jwt.PyJWK(key)
        except jwt.PyJWKError:
            continue
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="No se encontro una clave de firma valida",
    )


def _get_auth_header(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Falta el header Authorization: Bearer <token>",
        )
    return auth[7:].strip()


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    """Dependencia base que valida el JWT de Supabase y carga el perfil del portal."""
    token_str = _get_auth_header(request)

    jwks = await _fetch_jwks()
    signing_key = _get_signing_key(jwks)
    expected_issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1"

    try:
        unverified_header = jwt.get_unverified_header(token_str)
        logger.info("JWT header recibido: alg=%s, typ=%s", unverified_header.get("alg"), unverified_header.get("typ"))
    except jwt.InvalidTokenError as exc:
        logger.warning("No se pudo leer header del JWT: %s", exc)
        unverified_header = {}

    try:
        payload = jwt.decode(
            token_str,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience="authenticated",
            issuer=expected_issuer,
            options={"require": ["sub", "exp"]},
        )
    except jwt.ExpiredSignatureError as exc:
        logger.warning("JWT expirado")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expirado",
        ) from exc
    except jwt.InvalidTokenError as exc:
        logger.warning("JWT invalido: %s (issuer esperado: %s, alg recibido: %s)", exc, expected_issuer, unverified_header.get("alg"))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token invalido: {exc}",
        ) from exc

    try:
        auth_user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError, TypeError) as exc:
        logger.warning("JWT sin sub valido: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="El token no contiene un identificador de usuario valido",
        ) from exc

    profile = await get_staff_profile_by_auth_user_id(db, auth_user_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario no registrado en el portal. Contacte al administrador.",
        )

    if not profile.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario inactivo",
        )

    return CurrentUser(
        auth_user_id=auth_user_id,
        email=payload.get("email"),
        staff_profile_id=profile.id,
        role=profile.role,
        full_name=profile.full_name,
    )


def require_roles(*roles: str):
    """Factory de dependencias que exige uno de los roles indicados."""

    async def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.has_role(*roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta accion",
            )
        return user

    return _checker


# Atajos comunes para roles del portal
require_admin = require_roles("admin")
require_biomedical = require_roles("admin", "biomedical_engineer")
require_technician_or_higher = require_roles("admin", "biomedical_engineer", "technician")
