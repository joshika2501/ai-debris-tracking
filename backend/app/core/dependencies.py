"""Dependency injection providers for FastAPI.

Each provider function is designed to be used with ``Depends()`` in
API routers.  Concrete implementations are instantiated here; routers
and services receive them as injected arguments and never import
infrastructure modules directly.

Providers are added incrementally as modules are implemented.  The
settings provider is available immediately.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings

SettingsDep = Annotated[Settings, Depends(get_settings)]
