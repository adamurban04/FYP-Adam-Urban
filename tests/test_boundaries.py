import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src" / "recon"


class BoundaryTests(unittest.TestCase):
    def test_decision_side_code_cannot_reach_the_answers(self):
        # only recon.benchmark may read the truth tables or the private answer files
        checked = 0
        for path in SOURCE.glob("*.py"):
            text = path.read_text()
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                elif isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                else:
                    continue
                for name in names:
                    self.assertFalse(name.startswith("recon.benchmark"), f"{path.name} imports {name}")
            for word in ["truth_", "labels_", "private/truth"]:
                self.assertNotIn(word, text, f"{path.name} mentions {word}")
            checked += 1
        self.assertGreater(checked, 3)


if __name__ == "__main__":
    unittest.main()
