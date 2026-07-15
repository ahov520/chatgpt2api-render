from __future__ import annotations

import unittest

from services.storage.git_storage import GitStorageBackend


def account(token: str, quota: int = 10) -> dict[str, object]:
    return {"access_token": token, "quota": quota}


class GitStorageMergeTests(unittest.TestCase):
    def test_preserves_accounts_added_by_another_instance(self) -> None:
        merged = GitStorageBackend._merge_account_snapshots(
            known_items=[account("a")],
            remote_items=[account("a"), account("b")],
            incoming_items=[account("a")],
        )

        self.assertEqual({item["access_token"] for item in merged}, {"a", "b"})

    def test_applies_local_updates_without_reverting_remote_updates(self) -> None:
        merged = GitStorageBackend._merge_account_snapshots(
            known_items=[account("a"), account("b")],
            remote_items=[account("a", 7), account("b"), account("c")],
            incoming_items=[account("a"), account("b", 3)],
        )
        by_token = {item["access_token"]: item for item in merged}

        self.assertEqual(by_token["a"]["quota"], 7)
        self.assertEqual(by_token["b"]["quota"], 3)
        self.assertIn("c", by_token)

    def test_applies_explicit_local_deletions(self) -> None:
        merged = GitStorageBackend._merge_account_snapshots(
            known_items=[account("a"), account("b")],
            remote_items=[account("a"), account("b"), account("c")],
            incoming_items=[account("a")],
        )

        self.assertEqual({item["access_token"] for item in merged}, {"a", "c"})


if __name__ == "__main__":
    unittest.main()
