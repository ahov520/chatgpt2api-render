from __future__ import annotations

import os
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock
from unittest.mock import patch

os.environ.setdefault("CHATGPT2API_AUTH_KEY", "test-auth")

from api.support import start_limited_account_watcher
from services.account_service import AccountService
from services.storage.json_storage import JSONStorageBackend


class RefreshLimitTests(unittest.TestCase):
    def test_refresh_limit_is_shared_across_requests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir, patch.dict(
            os.environ,
            {"CHATGPT2API_REFRESH_MAX_WORKERS": "2"},
        ):
            service = AccountService(JSONStorageBackend(Path(tmp_dir) / "accounts.json"))
            active = 0
            peak = 0
            counter_lock = Lock()

            def fake_fetch(token: str, event: str, defer_invalid_removal: bool):
                nonlocal active, peak
                with counter_lock:
                    active += 1
                    peak = max(peak, active)
                try:
                    time.sleep(0.03)
                    return {"access_token": token}
                finally:
                    with counter_lock:
                        active -= 1

            service.fetch_remote_info = fake_fetch
            with ThreadPoolExecutor(max_workers=3) as executor:
                futures = [
                    executor.submit(service.refresh_accounts, [f"token-{index}-a", f"token-{index}-b"])
                    for index in range(3)
                ]
                for future in futures:
                    future.result()

            self.assertEqual(peak, 2)

    def test_watcher_only_refreshes_one_batch(self) -> None:
        stop_event = Event()
        refreshed: list[list[str]] = []

        def record_refresh(tokens: list[str]):
            refreshed.append(tokens)
            stop_event.set()
            return {"refreshed": len(tokens), "errors": []}

        env = {
            "CHATGPT2API_WATCHER_INITIAL_DELAY_SECONDS": "0",
            "CHATGPT2API_WATCHER_BATCH_SIZE": "2",
        }
        with (
            patch.dict(os.environ, env),
            patch("api.support.account_service.list_limited_tokens", return_value=[]),
            patch("api.support.account_service.list_normal_tokens", return_value=["a", "b", "c", "d"]),
            patch("api.support.account_service.list_expiring_access_tokens", return_value=[]),
            patch("api.support.account_service.list_refresh_token_keepalive_tokens", return_value=[]),
            patch("api.support.account_service.refresh_accounts", side_effect=record_refresh),
        ):
            thread = start_limited_account_watcher(stop_event)
            thread.join(timeout=1)

        self.assertFalse(thread.is_alive())
        self.assertEqual(refreshed, [["a", "b"]])


if __name__ == "__main__":
    unittest.main()
