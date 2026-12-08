"""Exercise successful replacement and compensation through the installed command."""
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

OLD = b'<svg xmlns="http://www.w3.org/2000/svg"><title>Old vase</title></svg>'
VASE = b'<svg xmlns="http://www.w3.org/2000/svg"><title>New vase</title></svg>'
BOWL = b'<svg xmlns="http://www.w3.org/2000/svg"><title>Blue bowl</title></svg>'


class PhotoTests(unittest.TestCase):
    """Check catalog relationships as well as file contents."""

    def test_batch_and_rollback(self):
        """Fail the second catalog write, recover both files, and retry successfully."""
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / "catalog"
            command = ["exhibit-photo-rollback", root]
            subprocess.run([*command, "init"], check=True, timeout=5)
            for name, data in [("old", OLD), ("vase", VASE), ("bowl", BOWL)]:
                (Path(work) / name).write_bytes(data)
            subprocess.run([*command, "apply", f"vase={work}/old"], check=True, timeout=5)
            with closing(sqlite3.connect(root / "catalog.sqlite3")) as db:
                db.execute("""
                    CREATE TRIGGER reject_bowl BEFORE INSERT ON photos WHEN NEW.exhibit='bowl'
                    BEGIN SELECT RAISE(ABORT, 'bowl rejected'); END
                """)
                args = [*command, "apply", f"vase={work}/vase", f"bowl={work}/bowl"]
                result = subprocess.run(args, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"bowl rejected", result.stderr)
                self.assertEqual(db.execute("SELECT * FROM photos").fetchall(), [("vase", "vase.svg")])
                self.assertEqual(subprocess.check_output([*command, "show", "vase"], timeout=5), OLD)
                self.assertFalse((root / "photos/bowl.svg").exists())
                db.execute("DROP TRIGGER reject_bowl")
            subprocess.run(args, check=True, timeout=5)
            self.assertEqual(subprocess.check_output([*command, "show", "vase"], timeout=5), VASE)
            self.assertEqual(subprocess.check_output([*command, "show", "bowl"], timeout=5), BOWL)
        print("Batch failure restored the old vase and removed the unlisted bowl; retry opened both.")


if __name__ == "__main__":
    unittest.main()
