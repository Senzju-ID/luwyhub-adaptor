"""Basic bootstrap tests for LuwyHub Adaptor root plugin package."""


def test_package_import():
    """Root plugin package loaded like Hermes Directory Loading exposes __version__."""
    import luwyhub_adaptor

    assert luwyhub_adaptor.__version__ == "0.3.0"


def test_plugin_object_and_declarations():
    """Root module exposes `plugin` with 4 tools, setup handler, and no legacy register()."""
    import luwyhub_adaptor

    assert hasattr(luwyhub_adaptor, "plugin"), "plugin must be accessible from package"
    assert not hasattr(luwyhub_adaptor, "register"), (
        "Legacy register() must not exist; it shadows hermes_sdk.Plugin in Hermes loader"
    )

    plugin_obj = luwyhub_adaptor.plugin
    assert callable(getattr(plugin_obj, "tool", None))
    assert hasattr(plugin_obj, "_tools"), "plugin must have _tools attribute"

    tools = plugin_obj._tools
    assert isinstance(tools, dict)
    expected_tools = {"send_message", "get_message", "mark_message_read", "resolve_identity"}
    assert set(tools.keys()) == expected_tools

    assert hasattr(plugin_obj, "_setup"), "plugin must have _setup attribute"
    assert callable(plugin_obj._setup), "_setup must be callable"


def test_subpackages_importable_via_root():
    """Root modular subpackages are importable via relative/package imports."""
    import luwyhub_adaptor.config
    import luwyhub_adaptor.hooks
    import luwyhub_adaptor.schemas
    import luwyhub_adaptor.services
    import luwyhub_adaptor.tools

    assert hasattr(luwyhub_adaptor.config, "CoreConfig")
    assert hasattr(luwyhub_adaptor.services, "CoreClient")
    assert luwyhub_adaptor.hooks is not None
    assert luwyhub_adaptor.schemas is not None
    assert luwyhub_adaptor.tools is not None

