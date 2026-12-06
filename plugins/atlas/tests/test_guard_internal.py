import os, subprocess, sys, unittest

import support

sys.path.insert(0, support.SCRIPTS)
import guard_internal  # noqa: E402

LEAK = "The sponsor privately told us the budget is capped at forty hours this quarter and no more."


class GuardInternal(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.ws = self.world[2]

    def test_sentence_and_run_overlap(self):
        w = guard_internal.check("Hello.\n" + LEAK, "acme", self.ws)
        self.assertEqual(len(w), 1)
        self.assertIn("INTERNAL OVERLAP", w[0])

    def test_case_punctuation_whitespace_ignored(self):
        text = "the SPONSOR   privately told us -- the budget is capped at forty hours this quarter, and no more"
        self.assertTrue(guard_internal.check(text, "acme", self.ws))

    def test_eight_word_window_inside_longer_sentence(self):
        text = "We think that, in short, the budget is capped at forty hours this quarter and we are fine."
        self.assertTrue(guard_internal.check(text, "acme", self.ws))

    def test_short_sentence_of_six_words_flagged(self):
        with open(os.path.join(self.ws, "clients", "acme", "internal.md"), "a") as f:
            f.write("\nTaylor is the weak link here.\n")
        w = guard_internal.check("Fine. Taylor is the weak link here.", "acme", self.ws)
        self.assertEqual(len(w), 1)
        self.assertIn("sentence", w[0])

    def test_under_six_words_and_clean_text_pass(self):
        self.assertEqual(guard_internal.check("Short note here.", "acme", self.ws), [])
        self.assertEqual(guard_internal.check("Nothing shared with the file at all in this sentence.", "acme", self.ws), [])
        self.assertEqual(guard_internal.check(LEAK, "globex", self.ws), [])
        self.assertEqual(guard_internal.check(LEAK, "nope", self.ws), [])

    def test_slug_from_path(self):
        self.assertEqual(guard_internal.slug_from_path("/x/clients/acme/projects/p/outputs/a.md"), "acme")
        self.assertEqual(guard_internal.slug_from_path("/x/clients/_template/a.md"), None)
        self.assertEqual(guard_internal.slug_from_path("/x/other/a.md"), None)

    def test_roster_names_and_aliases(self):
        f = guard_internal.slugs_in_text
        self.assertEqual(f("Notes for Acme Industries", self.ws), ["acme"])
        self.assertEqual(f("the ACME rollout", self.ws), ["acme"])
        self.assertEqual(f("globex status", self.ws), ["globex"])
        self.assertEqual(f("nothing relevant", self.ws), [])

    def test_roster_unreadable_checks_every_client(self):
        os.remove(os.path.join(self.ws, "clients", "roster.md"))
        self.assertEqual(guard_internal.slugs_in_text("anything", self.ws), ["acme", "globex"])

    def test_cli(self):
        f = os.path.join(self.ws, "draft.md")
        with open(f, "w") as fh:
            fh.write(LEAK)
        p = subprocess.run([sys.executable, os.path.join(support.SCRIPTS, "guard_internal.py"), "--client", "acme",
                            "--workspace", self.ws, f], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn("INTERNAL OVERLAP", p.stdout)


if __name__ == "__main__":
    unittest.main()
