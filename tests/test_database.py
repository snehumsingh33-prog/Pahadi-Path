import tempfile
import unittest
from pathlib import Path

from database import TrailDatabase


class TrailDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_file = Path(self.temporary_directory.name) / "trails.db"
        self.store = TrailDatabase(self.database_file)

    def tearDown(self):
        self.store.close()
        self.temporary_directory.cleanup()

    def test_seeds_and_filters_starter_trails(self):
        self.assertEqual(len(self.store.list_trails()), 6)
        self.assertEqual(self.store.list_trails(search="pantwari")[0]["id"], "nag-tibba")
        self.assertEqual(
            self.store.list_trails(difficulty="Challenging")[0]["id"], "har-ki-dun"
        )
        self.assertEqual(
            self.store.list_trails(sort="shortest")[0]["id"], "chopta-chandrashila"
        )

    def test_saved_trails_persist_and_follow_trail_deletion(self):
        self.assertTrue(self.store.toggle_saved("nag-tibba"))
        self.store.close()
        self.store = TrailDatabase(self.database_file)
        self.assertEqual(self.store.list_trails(saved_only=True)[0]["id"], "nag-tibba")

        self.assertTrue(self.store.delete_trail("nag-tibba"))
        self.assertEqual(self.store.saved_ids(), set())

    def test_reset_restores_starter_trails_and_clears_saved_trails(self):
        self.store.toggle_saved("nag-tibba")
        self.store.delete_trail("dayara-bugyal")
        self.store.reset_trails()

        self.assertEqual(len(self.store.list_trails()), 6)
        self.assertEqual(self.store.saved_ids(), set())

    def test_empty_directory_stays_empty_after_restart(self):
        for trail in self.store.list_trails():
            self.store.delete_trail(trail["id"])
        self.store.close()

        self.store = TrailDatabase(self.database_file)

        self.assertEqual(self.store.list_trails(), [])


if __name__ == "__main__":
    unittest.main()
