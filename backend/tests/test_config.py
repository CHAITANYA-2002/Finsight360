"""
Settings validation.

The one rule worth enforcing at startup is that a production deployment must not
run on the JWT signing key that ships in the repository. Everything a token
protects — every tenant's transactions, invoices, loans and holdings — is only
as private as that key.
"""
import pytest
from pydantic import ValidationError

from app.core.config import PLACEHOLDER_SECRET_KEY, Settings


def settings(**overrides):
    """Build Settings from explicit values, ignoring any local .env."""
    base = dict(environment="development", secret_key="a-real-secret", _env_file=None)
    base.update(overrides)
    return Settings(**base)


class TestSecretKeyGuard:
    def test_production_refuses_the_placeholder_key(self):
        with pytest.raises(ValidationError) as exc:
            settings(environment="production", secret_key=PLACEHOLDER_SECRET_KEY)
        assert "SECRET_KEY" in str(exc.value)

    def test_production_boots_with_a_real_key(self):
        s = settings(environment="production", secret_key="0f2b" * 16)
        assert s.is_production
        assert s.secret_key != PLACEHOLDER_SECRET_KEY

    def test_development_still_boots_on_the_placeholder(self):
        # Zero-config local startup is the point of the default; only production
        # is refused.
        s = settings(environment="development", secret_key=PLACEHOLDER_SECRET_KEY)
        assert s.secret_key == PLACEHOLDER_SECRET_KEY
        assert not s.is_production

    def test_the_test_environment_still_boots_on_the_placeholder(self):
        s = settings(environment="test", secret_key=PLACEHOLDER_SECRET_KEY)
        assert not s.is_production

    def test_the_error_names_the_variable_and_how_to_generate_one(self):
        with pytest.raises(ValidationError) as exc:
            settings(environment="production", secret_key=PLACEHOLDER_SECRET_KEY)
        message = str(exc.value)
        assert "SECRET_KEY" in message
        assert "openssl rand -hex 32" in message


class TestDefaults:
    """
    Read the declared defaults off the model rather than instantiating: the test
    suite exports ENVIRONMENT=test, and environment variables outrank both the
    field default and _env_file.
    """

    def defaults(self, name):
        return Settings.model_fields[name].default

    def test_the_default_environment_is_development(self):
        assert self.defaults("environment") == "development"

    def test_sqlite_is_the_zero_dependency_default(self):
        assert self.defaults("database_url").startswith("sqlite")

    def test_an_empty_redis_url_means_the_in_process_fallback(self):
        assert self.defaults("redis_url") == ""

    def test_the_default_signing_key_is_the_placeholder(self):
        assert self.defaults("secret_key") == PLACEHOLDER_SECRET_KEY

    def test_is_production_is_exact_not_a_prefix_match(self):
        assert not settings(environment="production-like").is_production
        assert not settings(environment="prod").is_production
        assert settings(environment="production", secret_key="x" * 32).is_production


class TestCorsParsing:
    def test_a_comma_separated_list_becomes_a_list(self):
        s = settings(cors_origins="http://a.test,http://b.test")
        assert s.cors_origin_list == ["http://a.test", "http://b.test"]

    def test_whitespace_and_empty_entries_are_dropped(self):
        s = settings(cors_origins=" http://a.test , , http://b.test ,")
        assert s.cors_origin_list == ["http://a.test", "http://b.test"]

    def test_an_empty_setting_yields_no_origins(self):
        # An empty list means CORSMiddleware allows nothing, which is the safe
        # failure mode: a misconfigured deployment blocks the browser rather
        # than opening up to every origin.
        assert settings(cors_origins="").cors_origin_list == []
