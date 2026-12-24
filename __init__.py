"""LuwyHub Hermes Adapter - Plugin root entry point."""

try:
    from hermes_sdk import Plugin
    plugin = Plugin()
except ImportError:
    plugin = None

__all__ = ["plugin"]
