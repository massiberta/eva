import importlib.util
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class EvaTool(BaseModel):
    name: str
    description: str
    requires_confirmation: bool = False
    handler: Callable[..., Coroutine[Any, Any, dict[str, Any]]]


class EvaPlugin(BaseModel):
    name: str
    version: str = "0.1.0"
    tools: list[EvaTool] = []


def load_plugins(plugins_dir: Path) -> dict[str, EvaPlugin]:
    loaded: dict[str, EvaPlugin] = {}
    for plugin_file in sorted(plugins_dir.glob("*/plugin.py")):
        module_name = f"eva_plugin_{plugin_file.parent.name}"
        spec = importlib.util.spec_from_file_location(module_name, plugin_file)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if hasattr(module, "register"):
            plugin: EvaPlugin = module.register()
            loaded[plugin.name] = plugin
    return loaded
