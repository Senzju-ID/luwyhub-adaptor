"""Basic bootstrap tests for LuwyHub Adaptor."""


def test_package_import():
    """Test that luwyhub_adapter package can be imported."""
    import luwyhub_adapter

    assert luwyhub_adapter.__version__ == "0.1.0"


def test_plugin_module_exists():
    """Test that plugin module can be imported."""
    import luwyhub_adapter.plugin

    # plugin object may be None if hermes_sdk not available during bootstrap
    assert hasattr(luwyhub_adapter.plugin, "plugin")
    # plugin may be None during development without Hermes runtime
    plugin = luwyhub_adapter.plugin.plugin
    assert plugin is None or callable(getattr(plugin, "tool", None))
