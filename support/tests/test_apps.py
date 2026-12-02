"""The support app is a platform app of the SaaS: always on, with a permission only the platform holds."""

from django.apps import apps
from live.meta import LiveAppConfig


def test_it_is_an_installed_platform_app():
    config = apps.get_app_config("support")

    assert isinstance(config, LiveAppConfig)
    assert (config.name, config.label, config.kind) == ("support", "support", "platform")


def test_no_account_gets_the_permission_that_writes_a_message_of_either_side():
    """``support.message.add`` writes as the customer or as the agent, for any account: only the platform runs it."""
    config = apps.get_app_config("support")

    assert "support.manage" in config.permissions
    granted = [name for names in getattr(config, "role_permissions", {}).values() for name in names]
    assert not {"support.manage", "support.*", "*"} & set(granted)
