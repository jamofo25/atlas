import glob, os, re, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frontmatter_lines(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if not text.startswith("---\n"):
        return []
    return text[4:text.index("\n---", 4)].split("\n")


class Frontmatter(unittest.TestCase):
    def test_descriptions_have_no_angle_brackets(self):
        # claude.ai Upload plugin rejects descriptions that look like they contain XML tags.
        bad = []
        for path in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md")) + \
                glob.glob(os.path.join(ROOT, "agents", "*.md")) + glob.glob(os.path.join(ROOT, "commands", "*.md")):
            for line in frontmatter_lines(path):
                if line.startswith("description:") and re.search(r"[<>]", line):
                    bad.append(os.path.relpath(path, ROOT))
        self.assertEqual(bad, [], "Use [placeholder] instead of <placeholder> in descriptions")


if __name__ == "__main__":
    unittest.main()
