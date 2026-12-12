import ast
import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

class Retry(unittest.IsolatedAsyncioTestCase):
    async def test_read_retry(self):
        path = Path(__file__).resolve().parents[1] / "custom_components/gree_water_heater/__init__.py"
        cls = next(n for n in ast.parse(path.read_text()).body if isinstance(n, ast.ClassDef) and n.name == "WaterCoordinator")
        method = next(n for n in cls.body if getattr(n, "name", "") == "_async_update_data")
        env = dict(asyncio=asyncio, UpdateFailed=RuntimeError)
        exec(compile(ast.Module([method], []), str(path), "exec"), env)
        guard = NS(query_lock=asyncio.Lock(), ensure_bound=AsyncMock())
        obj = NS(connection=lambda: (None, guard), query_locked=AsyncMock(side_effect=[TimeoutError(), 42, TimeoutError(), 43]))
        async def check_delay(seconds):
            self.assertFalse(guard.query_lock.locked())
            self.assertEqual(seconds, 2)
        with patch.object(asyncio, "sleep", side_effect=check_delay) as delay:
            self.assertEqual(await env["_async_update_data"](obj), 42)
            with self.assertRaises(RuntimeError):
                await env["_async_update_data"](obj)
            self.assertEqual(await env["_async_update_data"](obj), 43)
            delay.assert_awaited_once()
