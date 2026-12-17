"""Check secondary-industry production rules and supply dependencies."""

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
with redirect_stdout(io.StringIO()):
    import firs
    from industry import IndustrySecondary


class SecondaryProductionTests(unittest.TestCase):
    def test_regular_product_output_is_limited_to_input(self):
        for economy in firs.registered_economies:
            for industry in firs.registered_industries:
                if (
                    isinstance(industry, IndustrySecondary)
                    and industry.economy_variations[economy.id].enabled
                ):
                    with self.subTest(economy=economy.id, industry=industry.id):
                        byproducts = industry.get_property("byproduct_cargo_types", economy) or []
                        outputs = industry.get_prod_cargo_types(economy)
                        regular_output = sum(
                            ratio for label, ratio in outputs if label not in byproducts
                        )
                        self.assertLessEqual(regular_output, 8)
                        self.assertTrue(any(label not in byproducts for label, _ in outputs))

    def test_byproduct_exceptions_are_industry_specific(self):
        economy = next(e for e in firs.registered_economies if e.id == "BASIC_TEMPERATE")
        industries = {industry.id: industry for industry in firs.registered_industries}
        oil_refinery = industries["oil_refinery"]
        self.assertEqual(dict(oil_refinery.get_prod_cargo_types(economy))["CTAR"], 4)
        self.assertIn("CTAR", oil_refinery.get_property("byproduct_cargo_types", economy))
        self.assertGreater(sum(ratio for _, ratio in oil_refinery.get_prod_cargo_types(economy)), 8)
        # Scrap metal is the junk yard's main product, while body plants recover it as waste.
        self.assertNotIn("SCMT", industries["junk_yard"].get_property("byproduct_cargo_types", economy) or [])
        steel_city = next(e for e in firs.registered_economies if e.id == "STEELTOWN")
        self.assertIn("SCMT", industries["body_plant"].get_property("byproduct_cargo_types", steel_city))

    def test_required_cargos_are_available(self):
        for economy in firs.registered_economies:
            available = {
                cargo.cargo_label for cargo in firs.registered_cargos
                if cargo.id in economy.cargo_ids
            }
            for industry in firs.registered_industries:
                if (
                    isinstance(industry, IndustrySecondary)
                    and industry.economy_variations[economy.id].enabled
                ):
                    with self.subTest(economy=economy.id, industry=industry.id):
                        self.assertLessEqual(
                            set(industry.get_required_cargo_types(economy)), available
                        )

    def test_required_inputs_do_not_create_production_deadlocks(self):
        # An industry with date restrictions must not block another industry
        # before that supplier appears. Start from primary and town output, and
        # repeatedly add the products of reachable processing industries.
        for economy in firs.registered_economies:
            cargo_labels = {
                cargo.cargo_label for cargo in firs.registered_cargos
                if cargo.id in economy.cargo_ids
            }
            industries = [
                industry for industry in firs.registered_industries
                if industry.economy_variations[economy.id].enabled
            ]
            introduction_years = {
                int(industry.get_intro_year(economy)) for industry in industries
            }
            expiry_years = {
                int(industry.get_expiry_year(economy)) + 1 for industry in industries
            }
            for year in sorted(introduction_years | expiry_years):
                with self.subTest(economy=economy.id, year=year):
                    enabled = [
                        industry for industry in industries
                        if int(industry.get_intro_year(economy)) <= year
                        <= int(industry.get_expiry_year(economy))
                    ]
                    available = {
                        label for industry in enabled if not isinstance(industry, IndustrySecondary)
                        for label, _ in industry.get_prod_cargo_types(economy) if label in cargo_labels
                    }
                    pending = [
                        industry for industry in enabled
                        if isinstance(industry, IndustrySecondary)
                    ]
                    while pending:
                        reachable = [
                            industry for industry in pending
                            if set(industry.get_required_cargo_types(economy)) <= available
                            and set(industry.get_accept_cargo_types(economy)) & available
                        ]
                        if not reachable:
                            self.fail(
                                f"Unreachable industries: {', '.join(industry.id for industry in pending)}"
                            )
                        for industry in reachable:
                            available.update(
                                label for label, _ in industry.get_prod_cargo_types(economy)
                                if label in cargo_labels
                            )
                            pending.remove(industry)


if __name__ == "__main__":
    unittest.main()
