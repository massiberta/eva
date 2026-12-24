from pathlib import Path

import pytest

from eva.plugins.loader import load_plugins


@pytest.mark.asyncio
async def test_load_plugins_from_temp_dir(tmp_path: Path) -> None:
    # 1) Plugin valido
    valid_dir = tmp_path / "dummy_skill"
    valid_dir.mkdir()
    (valid_dir / "plugin.py").write_text(
        """
from typing import Any
from eva.plugins.loader import EvaPlugin, EvaTool

async def ping(x: str = "ok") -> dict[str, Any]:
    return {"pong": x}

def register() -> EvaPlugin:
    return EvaPlugin(
        name="dummy_skill",
        version="1.0.0",
        tools=[
            EvaTool(
                name="ping",
                description="Test tool",
                requires_confirmation=False,
                handler=ping,
            )
        ],
    )
""".strip(),
        encoding="utf-8",
    )

    # 2) Cartella senza plugin.py (deve essere ignorata)
    (tmp_path / "empty_folder").mkdir()

    # 3) Modulo senza register() (deve essere ignorato)
    no_reg_dir = tmp_path / "no_register"
    no_reg_dir.mkdir()
    (no_reg_dir / "plugin.py").write_text("VALUE = 42\n", encoding="utf-8")

    loaded = load_plugins(tmp_path)

    assert list(loaded.keys()) == ["dummy_skill"]
    plugin = loaded["dummy_skill"]
    assert plugin.version == "1.0.0"
    assert len(plugin.tools) == 1
    assert plugin.tools[0].name == "ping"

    result = await plugin.tools[0].handler(x="eva")
    assert result == {"pong": "eva"}
