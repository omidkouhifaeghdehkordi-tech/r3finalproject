from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_project import check


class ValidatorTests(unittest.TestCase):
    def test_missing_mesh_is_reported(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "models/obstacles/cup/cup.urdf"
            model.parent.mkdir(parents=True)
            model.write_text('<robot><link name="cup"><visual><geometry><mesh filename="absent.stl"/></geometry></visual></link></robot>')
            self.assertTrue(any("missing local mesh" in issue for issue in check(root)))

    def test_machine_path_is_reported(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "scenarios/local.xml"
            config.parent.mkdir(parents=True)
            config.write_text('<config file="/home/student/private/model.urdf"/>')
            self.assertTrue(any("machine-specific path" in issue for issue in check(root)))


if __name__ == "__main__":
    unittest.main()

