"""LuwyHub Hermes Adapter - Plugin root entry point.

Entry point: luwyhub_adapter:plugin
This file simply re-exports the plugin object from the luwyhub_adapter package.
All tool registrations happen in luwyhub_adapter/__init__.py
"""

from luwyhub_adapter import plugin

__all__ = ["plugin"]
