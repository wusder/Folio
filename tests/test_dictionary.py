import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server


class FakeWord:
    def __init__(self, lemma, definition):
        self._lemma = lemma
        self._definition = definition

    def lemma(self):
        return self._lemma

    def definition(self):
        return self._definition


class FakeSynset:
    def __init__(self, words):
        self._words = words

    def get_words(self):
        return self._words


class FakeRussianWordNet:
    def get_synsets(self, lemma):
        if lemma != "медведь":
            return []
        return [FakeSynset([
            FakeWord("медведь", "медведь~ru~медведь~ru~{{зоол.|ru}} крупное млекопитающее {{пример|Белый медведь живёт в Арктике.}}~1~2"),
            FakeWord("мишка", "мишка~ru~мишка~ru~уменьшительное название медведя~3~4"),
        ])]


class DictionaryTests(unittest.TestCase):
    def test_dictionary_packages_are_installed_independently(self):
        plan = server._dictionary_install_plan({
            "pymorphy3": False,
            "pymorphy3_dicts_ru": False,
            "wiki_ru_wordnet": False,
            "nltk": False,
        })
        self.assertEqual(plan, [
            ("pymorphy3", "pymorphy3"),
            ("pymorphy3_dicts_ru", "pymorphy3-dicts-ru"),
            ("nltk", "nltk"),
            ("wiki_ru_wordnet", "wiki-ru-wordnet"),
        ])

    def test_dictionary_install_plan_skips_components_already_ready(self):
        plan = server._dictionary_install_plan({
            "pymorphy3": True,
            "pymorphy3_dicts_ru": True,
            "wiki_ru_wordnet": False,
            "nltk": True,
        })
        self.assertEqual(plan, [("wiki_ru_wordnet", "wiki-ru-wordnet")])

    def test_russian_wiktionary_record_is_cleaned(self):
        raw = "медведь~ru~медведь~ru~{{п.|ru}} сильный и крупный, но неуклюжий человек {{пример|{{выдел|Медведи}} продают акции.}}~30488~17082"
        definition, examples = server._clean_ru_wordnet_definition(raw)
        self.assertEqual(definition, "сильный и крупный, но неуклюжий человек")
        self.assertEqual(examples, ["Медведи продают акции."])

    def test_offline_russian_wordnet_returns_definitions_and_synonyms(self):
        with mock.patch.object(server, "_get_ru_wordnet", return_value=FakeRussianWordNet()):
            result = server._lookup_ru_wordnet("медведь")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["definition"], "крупное млекопитающее")
        self.assertEqual(result[0]["synonyms"], ["мишка"])
        self.assertEqual(result[0]["examples"], ["Белый медведь живёт в Арктике."])

    def test_online_russian_definition_is_cached_for_offline_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(server, "DICT_ROOT", Path(tmp) / "dictionaries"), \
                 mock.patch.object(server, "DICT_DB", Path(tmp) / "dictionaries" / "cache.sqlite3"), \
                 mock.patch.object(server, "_dictionary_modules", return_value={
                     "pymorphy3": False,
                     "pymorphy3_dicts_ru": False,
                     "wiki_ru_wordnet": False,
                     "nltk": False,
                 }), \
                 mock.patch.object(server, "_wiktionary_lookup", return_value=[{
                     "part": "существительное", "definition": "жилое помещение",
                     "examples": ["Он вошёл в дом."],
                 }]) as lookup:
                first = server.dictionary_lookup({"word": "дом"})
                self.assertEqual(first["definitions"][0]["definition"], "жилое помещение")
                lookup.side_effect = AssertionError("cache should avoid a second network lookup")
                second = server.dictionary_lookup({"word": "дом"})
                self.assertTrue(second["cached"])
                self.assertEqual(second["definitions"][0]["definition"], "жилое помещение")


if __name__ == "__main__":
    unittest.main()
