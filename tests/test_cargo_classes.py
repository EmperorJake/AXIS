"""Check that cargo definitions follow the FRAX handling conventions."""

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
with redirect_stdout(io.StringIO()):
    import firs


class CargoClassTests(unittest.TestCase):
    def test_freight_classes_follow_frax_conventions(self):
        potable_classes = {"CC_POTABLE", "CC_NON_POTABLE"}
        basic_fallbacks = {"CC_PIECE_GOODS", "CC_OPEN_BULK", "CC_LIQUID_BULK"}
        specialised_bulk = {"CC_COVERED_BULK", "CC_POWDER_BULK", "CC_GAS_BULK"}
        special_handling = {"CC_FLATBED", "CC_REFRIGERATED"}
        freight_classes = (
            potable_classes | basic_fallbacks | specialised_bulk | special_handling
            | {"CC_EXPRESS", "CC_ARMOURED", "CC_WEIRD"}
        )

        for cargo in firs.registered_cargos:
            if cargo.is_freight != "1":
                continue
            classes = {
                name.strip()
                for name in cargo.cargo_classes.partition("(")[2].rstrip(")").split(",")
            }
            with self.subTest(cargo=cargo.id):
                self.assertLessEqual(classes, freight_classes)

                # FRAX allows purely armoured cargo such as diamonds to omit potable status.
                if classes != {"CC_ARMOURED"}:
                    self.assertEqual(len(classes & potable_classes), 1)

                if classes & specialised_bulk:
                    self.assertTrue(classes & basic_fallbacks)

                if classes & special_handling:
                    self.assertTrue(classes & {"CC_PIECE_GOODS", "CC_EXPRESS"})

                if "CC_REFRIGERATED" in classes:
                    self.assertIn("CC_POTABLE", classes)


if __name__ == "__main__":
    unittest.main()
