"""Offline checks for the generated AXIS manual. Run with make check-docs."""

import json
import re
import sys
import unittest
from contextlib import redirect_stdout
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image

DOCS = Path("docs").resolve()


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = []
        self.options = []
        self.links = []
        self.entries = []
        self.filters = {}
        self.economy_rows = {}
        self.flow_items = {}
        self.input_roles = {}
        self.role = None
        self.text = path.read_text(encoding="utf-8")
        self.feed(self.text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "li" and "data-key" in attrs:
            self.flow_items[attrs["id"]] = attrs
        if tag == "button" and "data-filter" in attrs:
            self.filters[attrs["data-filter"]] = attrs["aria-pressed"]
        if tag == "tr" and "data-economy" in attrs:
            self.economy = attrs["data-economy"]
            self.economy_rows.setdefault(self.economy, []).append(self.entries[-1])
        if tag == "strong" and "input-role" in attrs.get("class", "").split():
            self.role = next((r for r in ("required", "optional") if r in attrs["class"]), None)
        if tag == "a" and self.role:
            self.input_roles[self.economy, self.entries[-1], attrs["href"]] = self.role
        if "id" in attrs:
            self.ids.append(attrs["id"])
            if "row" in attrs.get("class", "").split():
                self.entries.append(attrs["id"])
        for attr in ("href", "src", "data"):
            if attr in attrs:
                self.links.append(attrs[attr])
        if tag == "option" and attrs["value"] != "#":
            self.options.append(attrs["value"].lstrip("#"))
            self.links.append(attrs["value"])
        if tag == "meta" and attrs.get("http-equiv") == "refresh":
            self.links.append(attrs["content"].split("url=")[1])
        self.links.extend(re.findall(r"""url\(['"]?([^'")]+)""", attrs.get("style", "")))

    def handle_endtag(self, tag):
        if tag == "div":
            self.role = None


class ManualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {p: Page(p) for p in DOCS.rglob("*.html")}

    def test_local_links(self):
        self.assertIn(DOCS / "index.html", self.pages)
        for path, page in self.pages.items():
            self.assertEqual(len(page.ids), len(set(page.ids)), path)
            for link in page.links:
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                target = (path.parent / unquote(url.path)).resolve() if url.path else path
                self.assertTrue(target.is_file(), f"{path.name} → {link}")
                if url.fragment:
                    self.assertIn(unquote(url.fragment), self.pages[target].ids, link)

    def test_directory_coverage(self):
        reference = self.pages[DOCS / "html/code_reference.html"]
        for kind in ("cargos", "industries"):
            page = self.pages[DOCS / "html" / (kind + ".html")]
            count = int(re.search(r'<span id="entry-count">(\d+)</span>', page.text)[1])
            self.assertEqual(len(page.entries), count)
            self.assertCountEqual(page.options, page.entries)
            for entry in page.entries:
                self.assertIn(f"{kind}.html#{entry}", reference.links)
        self.assertTrue({"lumber", "timber"} <= set(self.pages[DOCS / "html/cargos.html"].ids))
        self.assertIn("<code>CC_", reference.text)
        self.assertNotRegex(reference.text, r'<td class="text">\s*</td>')

    def test_directory_filters(self):
        economies = self.pages[DOCS / "html/economies.html"]
        for directory, prefix in (("cargos", "c-"), ("industries", "i-")):
            page = self.pages[DOCS / "html" / (directory + ".html")]
            self.assertEqual(page.filters, {"": "true", **dict.fromkeys(economies.entries, "false")})
            self.assertEqual(set(page.economy_rows), set(economies.entries))
            for slug in economies.entries:
                start = slug + "--" + prefix
                expected = [key[len(start):] for key in economies.flow_items if key.startswith(start)]
                self.assertCountEqual(page.economy_rows[slug], expected, (directory, slug))

    def test_industry_previews(self):
        directory = DOCS / "html/static/img/industries"
        page = self.pages[DOCS / "html/industries.html"]
        self.assertCountEqual(page.entries, [p.stem for p in directory.glob("*.png")])
        for entry in page.entries:
            with self.subTest(industry=entry):
                path = directory / (entry + ".png")
                version = sha256(path.read_bytes()).hexdigest()[:12]
                self.assertIn(f"static/img/industries/{entry}.png?v={version}", page.links)
                with Image.open(path) as image:
                    alpha = image.convert("RGBA").getchannel("A")
                    self.assertEqual(alpha.getextrema(), (0, 255))
                    self.assertEqual(alpha.getbbox(), (0, 0, image.width, image.height))

    def test_visible_economies(self):
        expected = ["extreme_classic", "steel_city", "tropical_paradise"]
        self.assertEqual(self.pages[DOCS / "html/economies.html"].entries, expected)
        for name in ("get_started", "cargos", "industries"):
            page = self.pages[DOCS / "html" / (name + ".html")]
            targets = {link.partition("#")[2].partition("--")[0] for link in page.links
                       if link.startswith("economies.html#")}
            self.assertEqual(targets, set(expected), name)
        for name in ("html/get_started.html", "html/economies.html", "readme.txt"):
            self.assertNotIn("incomplete", (DOCS / name).read_text(encoding="utf-8").lower(), name)

    def test_economy_flows(self):
        # Load the game definitions independently of the docs renderer.
        sys.path.insert(0, str(DOCS.parent / "src"))
        try:
            with redirect_stdout(None):
                import firs
                from industry import IndustrySecondary
        finally:
            sys.path.pop(0)
        page = self.pages[DOCS / "html/economies.html"]
        industry_roles, cargo_roles = {}, {}
        self.assertEqual(len(page.entries), len(firs.registered_economies))
        for slug, economy in zip(page.entries, firs.registered_economies):
            with self.subTest(economy=slug):
                cargos = {c.cargo_label: "c-" + c.id for c in firs.registered_cargos
                          if c.id in economy.cargo_ids}
                industries = {"i-" + i.id: i for i in firs.registered_industries
                              if i.economy_variations[economy.id].enabled}
                nodes = set(cargos.values()) | set(industries)
                rows = {row["data-key"]: row for id_, row in page.flow_items.items()
                        if id_.startswith(slug + "--")}
                self.assertEqual(set(rows), nodes)
                edges = []
                roles = {}
                for key, industry in industries.items():
                    inputs = [cargos[c] for c in industry.get_accept_cargo_types(economy)
                              if c in cargos]
                    outputs = [cargos[c] for c, _ in industry.get_prod_cargo_types(economy)
                               if c in cargos]
                    self.assertCountEqual(rows[key]["data-inputs"].split(), inputs, key)
                    self.assertCountEqual(rows[key]["data-outputs"].split(), outputs, key)
                    expected = {}
                    if isinstance(industry, IndustrySecondary):
                        for label, role in industry.get_property("accept_cargos_with_requirements", economy):
                            if label not in cargos:
                                continue
                            cargo = cargos[label]
                            expected[cargo] = role
                            roles[cargo, key] = role
                            industry_roles[slug, industry.id, "cargos.html#" + cargo[2:]] = role
                            cargo_roles[slug, cargo[2:], "industries.html#" + industry.id] = role
                    self.assertEqual(json.loads(rows[key].get("data-requirements", "{}")), expected, key)
                    edges.extend((c, key) for c in inputs)
                    edges.extend((key, c) for c in outputs)
                town = {"c-mail", "c-passengers"} & nodes
                self.assertEqual({k for k, r in rows.items() if r.get("data-town")}, town)
                for key in town:
                    edges.extend([("town", key), (key, "town")])
                dot = (DOCS / "html" / (slug + ".dot")).read_text(encoding="utf-8")
                self.assertCountEqual(re.findall(r'"([^"]+)" \[label=', dot), nodes | {"town"})
                self.assertCountEqual(re.findall(r'"([^"]+)" -> "([^"]+)"', dot), edges)
                labels = re.findall(r'"([^"]+)" -> "([^"]+)" .*label="(required|optional)"', dot)
                self.assertEqual({(src, dst): role for src, dst, role in labels}, roles)
                self.assertNotIn("&amp;", dot)
        self.assertEqual(self.pages[DOCS / "html/industries.html"].input_roles, industry_roles)
        self.assertEqual(self.pages[DOCS / "html/cargos.html"].input_roles, cargo_roles)

    def test_input_guide(self):
        guide = self.pages[DOCS / "html/get_started.html"]
        for setting in ("Require inputs for secondary industries", "Allow farms to plant fields"):
            self.assertIn(setting, guide.text)
            self.assertIn(setting, (DOCS / "readme.txt").read_text(encoding="utf-8"))
        self.assertIn("inputs", guide.ids)
        self.assertIn("required, missing", guide.text)

    def test_content(self):
        for path in [*self.pages, DOCS / "readme.txt", DOCS / "changelog.txt"]:
            text = path.read_text(encoding="utf-8")
            self.assertIn("AXIS", text, path)
            if path.name in ("changelog.html", "changelog.txt"):
                # Versioned upstream references in release notes are intentional.
                text = re.sub(r"\bFIRS \d+\.\d+\.\d+\b", "", text)
            self.assertNotRegex(text, r"(?i)\bfirs\b|NO[ _]NAME|\$\{|\b(?:TTD_)?STR_\w+", path)


if __name__ == "__main__":
    unittest.main()
