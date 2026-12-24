"""LuwyHub Hermes Plugin - Main plugin module.

This module exports the plugin object that Hermes Agent will load.
hermes_sdk is provided by the Hermes Agent runtime and not available as a PyPI package.
"""

# Plugin will be initialized here when hermes_sdk is available from Hermes Agent
# See plugin.yaml for manifest declaration

try:
    from hermes_sdk import Plugin

    # Initialize plugin
    plugin = Plugin()

    @plugin.setup
    def setup(ctx):
        """Initialize plugin resources."""
        # Setup will be implemented in Phase 2+
        pass

except ImportError:
    # hermes_sdk only available when running under Hermes Agent
    # This is expected during development without Hermes runtime
    plugin = None
