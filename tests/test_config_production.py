"""生产配置启动门禁：默认口令、过短密钥与过宽 CORS 必须直接失败。"""

from __future__ import annotations

import pytest

from huida.config import Settings


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "production",
        "admin_api_key": "a" * 16,
        "widget_api_key": "w" * 16,
        "internal_api_token": "i" * 16,
        "cors_origins": "https://kb.example.com",
        "database_url": "postgresql://huida:strong-password@db:5432/huida",
        "readonly_database_url": "postgresql://ro:strong-password@db:5432/huida",
    }
    values.update(overrides)
    return Settings(**values)


def test_production_accepts_strong_configuration() -> None:
    _production_settings().validate_production()


@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({"database_url": "postgresql://huida:huida_dev_only@db:5432/huida"}, "开发默认密码"),
        ({"readonly_database_url": "postgresql://ro:readonly_dev_only@db:5432/huida"}, "开发默认密码"),
        ({"cors_origins": "*"}, "CORS_ORIGINS"),
        ({"admin_api_key": "short"}, "ADMIN_API_KEY"),
        ({"widget_api_key": "short"}, "WIDGET_API_KEY"),
        ({"internal_api_token": ""}, "INTERNAL_API_TOKEN"),
    ],
)
def test_production_rejects_insecure_defaults(overrides: dict[str, object], expected: str) -> None:
    with pytest.raises(RuntimeError) as exc:
        _production_settings(**overrides).validate_production()
    assert expected in str(exc.value)


def test_development_skips_production_guard() -> None:
    Settings(app_env="development").validate_production()


def test_widget_suggested_questions_are_config_driven() -> None:
    assert Settings(widget_suggested_questions="").suggested_questions() == []
    assert Settings(widget_suggested_questions='["年假制度", "退款审批"]').suggested_questions() == [
        "年假制度",
        "退款审批",
    ]
    assert Settings(widget_suggested_questions="年假制度|退款审批\n库存查询").suggested_questions() == [
        "年假制度",
        "退款审批",
        "库存查询",
    ]


def test_explicit_llm_override_uses_separate_key_and_endpoint() -> None:
    settings = Settings(
        llm_provider="dashscope",
        dashscope_api_key="embedding-key",
        llm_api_key="llm-plan-key",
        llm_base_url="https://token-plan.example/v1",
        llm_model="qwen3.8-max",
    )
    assert settings.get_llm_config() == ("llm-plan-key", "https://token-plan.example/v1", "qwen3.8-max")
