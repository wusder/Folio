import unittest
import server


class StateMergeTests(unittest.TestCase):
    def test_newest_book_position_wins(self):
        older = {"books": {"book1": {"id": "book1", "p": 0.4, "u": 100}}}
        newer = {"books": {"book1": {"id": "book1", "p": 0.5, "u": 200}}}
        merged = server.merge_state(older, newer)
        self.assertEqual(merged["books"]["book1"]["p"], 0.5)

    def test_stale_device_does_not_overwrite_newer_book_position(self):
        newer = {"books": {"book1": {"id": "book1", "p": 0.5, "u": 200}}}
        stale = {"books": {"book1": {"id": "book1", "p": 0.4, "u": 100}}}
        merged = server.merge_state(newer, stale)
        self.assertEqual(merged["books"]["book1"]["p"], 0.5)

    def test_newer_audio_position_wins_even_if_record_timestamp_is_old(self):
        previous = {"audio": {"a1": {"id": "a1", "u": 300, "pos": {"i": 0, "t": 30}, "posSavedAt": 300}}}
        incoming = {"audio": {"a1": {"id": "a1", "u": 250, "pos": {"i": 1, "t": 5}, "posSavedAt": 350}}}
        merged = server.merge_state(previous, incoming)
        self.assertEqual(merged["audio"]["a1"]["pos"], {"i": 1, "t": 5})

    def test_annotations_are_merged_by_id(self):
        previous = {"ann": {"book1": {"h": [{"id": "x", "u": 10, "n": "old"}], "s": [], "b": []}}}
        incoming = {"ann": {"book1": {"h": [{"id": "x", "u": 20, "n": "new"}, {"id": "y", "u": 15}], "s": [], "b": []}}}
        merged = server.merge_state(previous, incoming)
        items = {x["id"]: x for x in merged["ann"]["book1"]["h"]}
        self.assertEqual(items["x"]["n"], "new")
        self.assertIn("y", items)


if __name__ == "__main__":
    unittest.main()
