"""Basic bootstrap tests for LuwyHub Adaptor."""


def test_package_import():
    """Test that luwyhub_adapter package can be imported."""
    import luwyhub_adapter

    assert luwyhub_adapter.__version__ == "0.3.0"


def test_plugin_module_exists():
    """Test that plugin object is accessible from package."""
    import luwyhub_adapter

    # plugin object must be accessible as luwyhub_adapter.plugin
    assert hasattr(luwyhub_adapter, "plugin"), "plugin must be accessible from package"

    # plugin object must have tool decorator (in dev mode may be stub or real Plugin)
    plugin_obj = luwyhub_adapter.plugin
    assert (
        plugin_obj is None
        or callable(getattr(plugin_obj, "tool", None))
    ), "plugin must be None or have tool decorator"


def test_register_function():
    """Test that register() function exists and returns valid Plugin object."""
    import luwyhub_adapter

    # Must use luwyhub_adapter.plugin to get the object, not module
    plugin_obj = luwyhub_adapter.plugin
    register_fn = luwyhub_adapter.register

    # register() must be callable
    assert callable(register_fn), "register() must be a callable function"

    # register() must return the plugin object
    registered = register_fn()
    assert registered is plugin_obj, "register() must return the plugin object"

    # plugin object must have _tools dict with 3 tools
    assert hasattr(plugin_obj, "_tools"), "plugin must have _tools attribute"
    tools = plugin_obj._tools
    assert isinstance(tools, dict), "_tools must be a dictionary"
    assert len(tools) == 3, "plugin must have exactly 3 tools registered"

    expected_tools = {"send_message", "get_message", "mark_message_read"}
    actual_tools = set(tools.keys())
    assert (
        actual_tools == expected_tools
    ), f"Tools mismatch: expected {expected_tools}, got {actual_tools}"

    # Each tool must be callable
    for tool_name, tool_fn in tools.items():
        assert callable(
            tool_fn
        ), f"Tool '{tool_name}' must be callable, got {type(tool_fn)}"

    # plugin object must have _setup
    assert hasattr(plugin_obj, "_setup"), "plugin must have _setup attribute"
    assert (
        plugin_obj._setup is not None
    ), "_setup must be registered (not None)"
    assert callable(
        plugin_obj._setup
    ), "_setup must be callable (setup handler function)"
