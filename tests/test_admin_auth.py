"""管理接口鉴权默认值测试：production Fail-Closed，development 允许本机调试。"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from huida.api.middleware import require_admin_key, require_widget_key
from huida.config import Settings


def test_production_without_admin_key_fails_closed() -> None:
    settings = Settings(app_env="production", admin_api_key="")
    with pytest.raises(HTTPException) as exc:
        require_admin_key(x_admin_key=None, authorization=None, settings=settings)
    assert exc.value.status_code == 503


def test_development_without_admin_key_is_allowed() -> None:
    settings = Settings(app_env="development", admin_api_key="")
    require_admin_key(x_admin_key=None, authorization=None, settings=settings)


def test_admin_key_must_match_constant_time() -> None:
    settings = Settings(app_env="production", admin_api_key="strong-admin-key")
    require_admin_key(x_admin_key="strong-admin-key", authorization=None, settings=settings)
    with pytest.raises(HTTPException) as exc:
        require_admin_key(x_admin_key="wrong", authorization=None, settings=settings)
    assert exc.value.status_code == 401


def test_widget_key_optional_but_checked_when_configured() -> None:
    dev_settings = Settings(app_env="development", widget_api_key="")
    require_widget_key(x_widget_key=None, x_admin_key=None, settings=dev_settings)

    production_settings = Settings(app_env="production", widget_api_key="")
    with pytest.raises(HTTPException) as exc:
        require_widget_key(x_widget_key=None, x_admin_key=None, settings=production_settings)
    assert exc.value.status_code == 503

    configured = Settings(app_env="production", widget_api_key="widget-key")
    with pytest.raises(HTTPException) as exc:
        require_widget_key(x_widget_key=None, x_admin_key=None, settings=configured)
    assert exc.value.status_code == 401
    require_widget_key(x_widget_key="widget-key", x_admin_key=None, settings=configured)
