"""Ensure plugin modules and test helpers are importable under host pytest."""
from __future__ import annotations

import asyncio
import gc
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = TESTS_DIR.parent
for entry in (str(PLUGIN_ROOT), str(TESTS_DIR)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

_ORIGINAL_ASYNCIO_RUN = asyncio.run


def _nested_safe_asyncio_run(coro, **kwargs):
    """Run coroutines on the active host loop when pytest runs inside a prebuilt loop."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return _ORIGINAL_ASYNCIO_RUN(coro, **kwargs)
    outer = asyncio.current_task(loop)
    if outer is not None:
        asyncio.tasks._leave_task(loop, outer)
    task = loop.create_task(coro)
    try:
        while not task.done():
            loop._run_once()
        return task.result()
    finally:
        if not task.done():
            task.cancel()
            while not task.done():
                loop._run_once()
        if outer is not None:
            asyncio.tasks._enter_task(loop, outer)


asyncio.run = _nested_safe_asyncio_run


def pytest_sessionfinish(session, exitstatus):
    """Release any lazily opened AstrBot SQLite pool before host cleanup."""
    core_mod = sys.modules.get("astrbot.core")
    if core_mod is None:
        return
    sp = getattr(core_mod, "sp", None)
    db_helper = getattr(core_mod, "db_helper", None)

    async def _dispose():
        if sp is not None:
            writer = getattr(sp, "_writer_task", None)
            if writer is not None and not writer.done():
                writer.cancel()
                try:
                    await writer
                except BaseException:
                    pass
            try:
                await sp.close()
            except Exception:
                pass
        loop = asyncio.get_running_loop()
        current = asyncio.current_task(loop)
        # Cancel any leftover background tasks spawned during tests (e.g. aiosqlite/sp)
        # while leaving the host runner's outer task untouched.
        for task in list(asyncio.all_tasks(loop)):
            if task is current or task.done():
                continue
            coro_name = getattr(getattr(task, "get_coro", lambda: None)(), "__qualname__", "")
            if "generic_plugin_tests" in coro_name or "host_tests" in coro_name:
                continue
            task.cancel()
            try:
                await task
            except BaseException:
                pass
        if db_helper is not None:
            engine = getattr(db_helper, "engine", None)
            if engine is not None:
                try:
                    await engine.dispose()
                except Exception:
                    pass
                sync_engine = getattr(engine, "sync_engine", None)
                if sync_engine is not None:
                    try:
                        sync_engine.dispose()
                    except Exception:
                        pass

    try:
        asyncio.run(_dispose())
    except Exception:
        pass
    gc.collect()
