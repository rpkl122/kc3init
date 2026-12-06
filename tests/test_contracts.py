import json
import tempfile
import unittest
from pathlib import Path

from town.common import ROOT, read
from town.episode import load_episode
from town.film import caption_marks, frames_for


class Contracts(unittest.TestCase):
    def setUp(self):
        self.episode = read(ROOT / "episodes/smoke/episode.json")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "episode.json"

    def validate(self):
        self.path.write_text(json.dumps(self.episode))
        return load_episode(self.path)

    def test_identity_failure_names_the_shot(self):
        self.episode["cast"]["milo"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "milo.*s01"):
            self.validate()

    def test_unknown_wrist_role(self):
        self.episode["shots"][0]["ribbon"]["wrists"][0][0] = "typo"
        with self.assertRaisesRegex(ValueError, "s01: invalid ribbon"):
            self.validate()

    def test_render_profiles_and_endpoints(self):
        self.assertEqual(frames_for(10, "preview"), [1, 9, 10])
        self.assertEqual(frames_for(1, "preview"), [1])
        self.assertEqual(frames_for(10, "final"), list(range(1, 11)))

    def test_caption_rewrite_uses_original_audio_edges(self):
        words = [{"start": 5, "end": 8}, {"start": 10, "end": 12}]
        shot = {
            "text": "Two knocks.",
            "caption_groups": [{"first": 0, "last": 1, "text": "Knock, knock!"}],
        }
        self.assertEqual(caption_marks(shot, words), [("Knock, knock!", 5, 12)])

    def test_pilot_selection_is_reproducible(self):
        archive = read(ROOT / "episodes/ribbon/pitches.json")
        self.assertEqual(len(archive["cards"]), 8)
        self.assertEqual(len({card["id"] for card in archive["cards"]}), 8)
        self.assertEqual(
            {card["rule"] for card in archive["cards"]}, {archive["brief"]["rule"]}
        )


if __name__ == "__main__":
    unittest.main()
