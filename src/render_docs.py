print("[RENDER DOCS] render docs")

from collections import Counter
from html import unescape
from hashlib import sha256
from pathlib import Path

import shutil
import json
import sys
import os

currentdir = os.curdir
from time import time

import markdown
from PIL import Image

import utils as utils
import global_constants as global_constants
from polar_fox import git_info
import firs
from industry import IndustrySecondary
from industry_preview import render_previews
from incompatible_grfs import incompatible_grfs

docs_src = os.path.join(currentdir, "src", "docs_templates")
docs_output_path = os.path.join(currentdir, "docs")
if os.path.exists(docs_output_path):
    shutil.rmtree(docs_output_path)
os.mkdir(docs_output_path)

shutil.copy(os.path.join(docs_src, "index.html"), docs_output_path)

static_dir_src = os.path.join(docs_src, "html", "static")
static_dir_dst = os.path.join(docs_output_path, "html", "static")
shutil.copytree(static_dir_src, static_dir_dst)
# we'll be processing some extra images and saving them into the img dir
images_dir_dst = os.path.join(static_dir_dst, "img")

from chameleon import PageTemplateLoader  # chameleon used in most template cases

# setup the places we look for templates
docs_templates = PageTemplateLoader(docs_src, format="text")


# get args passed by makefile
makefile_args = utils.get_makefile_args(sys)

# get the strings from base lang file so they can be used in docs
base_lang_strings = utils.parse_base_lang()

# Documentation links are independent of the metadata compiled into the game.
metadata = {
    "css_version": sha256((Path(static_dir_dst) / "css/style.css").read_bytes()).hexdigest()[:12],
    "flow_version": sha256((Path(static_dir_dst) / "js/cargoflow.js").read_bytes()).hexdigest()[:12],
    "directory_version": sha256((Path(static_dir_dst) / "js/directory.js").read_bytes()).hexdigest()[:12],
    "flow_css_version": sha256((Path(static_dir_dst) / "css/cargoflow_styles.css").read_bytes()).hexdigest()[:12],
    "repo_url": "https://github.com/EmperorJake/AXIS",
    "pages": {
        "get_started": "Get started",
        "economies": "Economies",
        "cargos": "Cargos",
        "industries": "Industries",
        "code_reference": "Code reference",
        "changelog": "Changelog",
        "translations": "Translations",
    },
}

# default sort for docs is by id
registered_cargos = sorted(
    firs.registered_cargos, key=lambda registered_cargos: registered_cargos.id
)
registered_industries = sorted(
    firs.registered_industries,
    key=lambda registered_industries: registered_industries.id,
)
registered_economies = firs.registered_economies
economy_schemas = {}
palette = utils.dos_palette_to_rgb()


class DocHelper(object):
    def __init__(self):
        self.cargo_name_counts = Counter(self.get_cargo_name(c) for c in registered_cargos)

    def economy_image(self, economy):
        examples = {
            "BASIC_TEMPERATE": "oil_refinery",
            "STEELTOWN": "blast_furnace",
            "BASIC_TROPIC": "fruit_plantation",
        }
        for industry in economy_schemas[economy]["enabled_industries"]:
            if industry.id == examples.get(economy.id):
                return metadata["previews"][industry.id]
        return None

    def is_complete(self, economy):
        return not self.get_economy_name(economy).startswith("INCOMPLETE ")

    def is_active_industry(self, industry):
        return any(not self.industry_is_unused(industry, e) for e in registered_economies)

    def get_economy_name(self, economy):
        string_id = "STR_PARAM_VALUE_ECONOMIES_" + economy.id
        name_string = base_lang_strings[string_id]
        return name_string.split(" Economy")[
            0
        ]  # name strings contain 'economy', I don't want that in docs

    def get_economy_name_char_safe(self, economy):
        # this uses _ not -, because it's also used in graphviz which chokes on -
        return self.get_economy_name(economy).replace(" ", "_").lower()

    def get_cargo_name(self, cargo):
        # cargos don't store the name directly as a python attr, but in lang - so look it up in base_lang using string id
        name = cargo.type_name
        string_id = utils.unwrap_nml_string_declaration(name)
        return base_lang_strings[string_id]

    def cargo_heading(self, cargo):
        name = self.get_cargo_name(cargo)
        # Timber has two definitions used by different economies.
        return f"{name} ({cargo.id})" if self.cargo_name_counts[name] > 1 else name

    def cargo_class_names(self, cargo):
        # Show the actual identifiers, including new FRAX classes.
        classes = cargo.cargo_classes.partition("(")[2].rstrip(")")
        return [name.strip() for name in classes.split(",")]

    def incompatible_name(self, grf):
        # Retain the IDs of incompatible predecessor versions in the reference.
        return grf.grfname.replace("FIRS v", "Industry Replacement Set v")

    def get_industry_name(self, industry, economy=None):
        # industries don't store the name directly as a python attr, but in lang - so look it up in base_lang using string id
        name = industry.get_property("name", economy)
        string_id = utils.unwrap_nml_string_declaration(name)
        return base_lang_strings[string_id]

    def get_industry_all_name_strings(self, industry):
        # names can vary in each economy
        result = []
        for economy in economy_schemas:
            name = industry.get_property("name", economy)
            result.append(utils.unwrap_nml_string_declaration(name))
        return set(result)

    def get_industry_all_names(self, industry):
        # names can vary in each economy
        return sorted({base_lang_strings[key] for key in self.get_industry_all_name_strings(industry)})

    def get_nearby_station_name(self, industry):
        station_name = utils.unwrap_nml_string_declaration(
            industry.get_property("nearby_station_name", None)
        )
        return base_lang_strings[station_name]

    def get_registered_cargo_sorted_by_name(self):
        # A display name is not a unique key. Preserve every internal ID.
        return sorted(
            ((self.get_cargo_name(c), c) for c in registered_cargos),
            key=lambda item: (item[0], item[1].id),
        )

    def get_registered_industries_sorted_by_name(self):
        return sorted(
            ((self.get_industry_all_names(i)[0], i) for i in registered_industries),
            key=lambda item: (item[0], item[1].id),
        )

    def get_economy_extra_info(self, economy):
        return base_lang_strings.get("ECONOMY_INFO_" + economy.id, "")

    def get_cargo_extra_info(self, cargo):
        return base_lang_strings.get("CARGO_INFO_" + cargo.id.upper(), "")

    def get_industry_extra_info(self, industry):
        return base_lang_strings.get("INDUSTRY_INFO_" + industry.id.upper(), "")

    def industry_is_unused(self, industry, economy):
        if industry in economy_schemas[economy]["enabled_industries"]:
            return False
        else:
            return True

    def industries_producing_cargo(self, cargo, economy):
        result = set()
        if cargo in economy_schemas[economy]["enabled_cargos"]:
            for industry in economy_schemas[economy]["enabled_industries"]:
                cargo_list = industry.get_prod_cargo_types(economy)
                for cargo_label, output_ratio in cargo_list:
                    if cargo.cargo_label == cargo_label:
                        result.add(industry)
        result = sorted(result, key=self.get_industry_name)
        return result

    def industries_accepting_cargo(self, cargo, economy):
        result = set()
        if cargo in economy_schemas[economy]["enabled_cargos"]:
            for industry in economy_schemas[economy]["enabled_industries"]:
                cargo_list = industry.get_accept_cargo_types(economy)
                for cargo_label in cargo_list:
                    if cargo.cargo_label == cargo_label:
                        result.add(industry)
        result = sorted(result, key=self.get_industry_name)
        return result

    def cargo_is_unused(self, cargo, economy):
        # Towns handle some cargos even when no industry accepts or produces them.
        return cargo not in economy_schemas[economy]["enabled_cargos"]

    def get_cargo_objects_from_labels(self, cargo_list):
        result = []
        for cargo_label in cargo_list:
            for cargo in registered_cargos:
                if cargo_label == cargo.cargo_label:
                    result.append(cargo)
        return result

    def filter_cargos_by_active_in_economy(self, cargo_list, economy):
        # For industries, OpenTTD automatically filters non-active cargos in-game, but the docs need to do it manually
        result = []
        for cargo in cargo_list:
            if cargo in economy_schemas[economy]["enabled_cargos"]:
                result.append(cargo)
        return result

    def cargos_produced_by_industry(self, industry, economy):
        result = self.get_cargo_objects_from_labels(
            [label for label, output_ratio in industry.get_prod_cargo_types(economy)]
        )
        result = self.filter_cargos_by_active_in_economy(result, economy)
        result = sorted(result, key=self.get_cargo_name)
        return result

    def cargos_accepted_by_industry(self, industry, economy):
        result = self.get_cargo_objects_from_labels(
            industry.get_accept_cargo_types(economy)
        )
        result = self.filter_cargos_by_active_in_economy(result, economy)
        result = sorted(result, key=self.get_cargo_name)
        return result

    def cargo_requirement(self, industry, economy, cargo):
        if isinstance(industry, IndustrySecondary):
            requirements = dict(industry.get_property("accept_cargos_with_requirements", economy))
            return requirements[cargo.cargo_label]
        return None

    def input_groups(self, economy, *, industry=None, cargo=None):
        """Group either side of an acceptance link by its role in this economy."""
        groups = {"required": [], "optional": [], None: []}
        if industry is not None:
            for item in self.cargos_accepted_by_industry(industry, economy):
                groups[self.cargo_requirement(industry, economy, item)].append(item)
        else:
            for item in self.industries_accepting_cargo(cargo, economy):
                groups[self.cargo_requirement(item, economy, cargo)].append(item)
        return [(role, items) for role, items in groups.items() if items]

    def cargo_is_byproduct(self, industry, economy, cargo):
        return isinstance(industry, IndustrySecondary) and cargo.cargo_label in (
            industry.get_property("byproduct_cargo_types", economy) or []
        )

    def get_industry_colour(self, industry):
        return palette[int(industry.get_property("map_colour", None))]

    def economy_flow(self, economy):
        """Use the same economy-specific definitions as the reference tables."""
        schema = economy_schemas[economy]
        cargos = []
        industries = []
        edges = []
        for cargo in schema["enabled_cargos"]:
            key = "c-" + cargo.id
            href = "cargos.html#" + cargo.id
            town = cargo.id in ("passengers", "mail")
            if town:
                edges.extend([("town", key, href, None), (key, "town", href, None)])
            cargos.append({
                "key": key, "name": self.get_cargo_name(cargo), "href": href,
                "label": cargo.cargo_label, "town": town,
                "x": 20 + 40 * cargo.icon_indices[0], "y": 20 + 40 * cargo.icon_indices[1],
            })
        for industry in schema["enabled_industries"]:
            key = "i-" + industry.id
            inputs = self.cargos_accepted_by_industry(industry, economy)
            outputs = self.cargos_produced_by_industry(industry, economy)
            requirements = {}
            for cargo in inputs:
                source = "c-" + cargo.id
                role = self.cargo_requirement(industry, economy, cargo)
                if role:
                    requirements[source] = role
                edges.append((source, key, "cargos.html#" + cargo.id, role))
            edges.extend((key, "c-" + c.id, "cargos.html#" + c.id, None) for c in outputs)
            industries.append({
                "key": key, "name": self.get_industry_name(industry, economy),
                "href": "industries.html#" + industry.id,
                "src": metadata["previews"][industry.id]["src"],
                "inputs": " ".join("c-" + c.id for c in inputs),
                "requirements": json.dumps(requirements) if requirements else None,
                "outputs": " ".join("c-" + c.id for c in outputs),
            })
        for items in (cargos, industries):
            items.sort(key=lambda item: item["name"].casefold())
        # Choose an illustrative starting point without prescribing any connections.
        examples = {"BASIC_TEMPERATE": "grain", "STEELTOWN": "coke", "BASIC_TROPIC": "fruits"}
        start = "c-" + examples.get(economy.id, "")
        if start not in {item["key"] for item in cargos}:
            start = cargos[0]["key"]
        return {"cargos": cargos, "industries": industries, "edges": edges, "start": start}


def render_docs(doc_list, file_type, use_markdown=False, source_is_repo_root=False):
    if source_is_repo_root:
        doc_path = os.path.join(currentdir)
    else:
        doc_path = docs_src

    docs_templates = PageTemplateLoader(doc_path, format="text")

    for doc_name in doc_list:
        template = docs_templates[
            doc_name + ".pt"
        ]  # .pt is the conventional extension for chameleon page templates
        doc = template(
            registered_cargos=registered_cargos,
            registered_industries=registered_industries,
            registered_economies=registered_economies,
            economy_schemas=economy_schemas,
            incompatible_grfs=incompatible_grfs,
            global_constants=global_constants,
            makefile_args=makefile_args,
            git_info=git_info,
            metadata=metadata,
            utils=utils,
            doc_helper=DocHelper(),
            doc_name=doc_name,
        )
        if use_markdown:
            # the doc might be in markdown format, if so we need to render markdown to html, and wrap the result in some boilerplate html
            markdown_wrapper = PageTemplateLoader(docs_src, format="text")[
                "markdown_wrapper.pt"
            ]
            doc = markdown_wrapper(
                content=markdown.markdown(doc),
                global_constants=global_constants,
                makefile_args=makefile_args,
                git_info=git_info,
                metadata=metadata,
                utils=utils,
                doc_helper=DocHelper(),
                doc_name=doc_name,
            )
        if file_type == "html":
            subdir = "html"
        else:
            subdir = ""
        # save the results of templating
        output = Path(docs_output_path) / subdir / (doc_name + "." + file_type)
        if file_type == "html":
            doc = "\n".join(line.rstrip() for line in doc.splitlines() if line.strip()) + "\n"
        output.write_text(doc, encoding="utf-8")


def main():
    start = time()
    for economy in registered_economies:
        enabled_cargos = [
            cargo for cargo in registered_cargos if cargo.id in economy.cargo_ids
        ]
        enabled_industries = [
            industry
            for industry in registered_industries
            if industry.economy_variations[economy.id].enabled
        ]
        economy_schemas[economy] = {
            "enabled_cargos": enabled_cargos,
            "enabled_industries": enabled_industries,
        }

    metadata["previews"] = render_previews(
        registered_industries, Path(images_dir_dst) / "industries"
    )

    # copy the cargo icons to an oversized image so they're legible
    cargo_icons_src = os.path.join(
        currentdir, "src", "graphics", "other", "cargoicons.png"
    )
    cargo_icons_spritesheet = Image.open(os.path.join(cargo_icons_src))
    processed_cargo_icons_spritesheet = cargo_icons_spritesheet.resize(
        (2 * cargo_icons_spritesheet.size[0], 2 * cargo_icons_spritesheet.size[1]),
        resample=Image.NEAREST,
    )
    output_path = os.path.join(images_dir_dst, "cargoicons.png")
    processed_cargo_icons_spritesheet.save(output_path, optimize=True, transparency=0)

    # render standard docs from a list
    html_docs = [page for page in metadata["pages"] if page != "changelog"]
    txt_docs = ["readme"]
    license_docs = ["license"]
    markdown_docs = ["changelog"]
    helper = DocHelper()
    for economy, schema in economy_schemas.items():
        schema["flow"] = helper.economy_flow(economy)
        dot = docs_templates["cargoflow.pt"](
            name=helper.get_economy_name(economy), flow=schema["flow"]
        )
        filename = helper.get_economy_name_char_safe(economy) + ".dot"
        dot = "\n".join(line for line in unescape(dot).splitlines() if line.strip())
        (Path(docs_output_path) / "html" / filename).write_text(dot + "\n", encoding="utf-8")

    render_docs(html_docs, "html")
    render_docs(txt_docs, "txt")
    render_docs(
        license_docs,
        "txt",
        source_is_repo_root=True,
    )
    # just render the markdown docs twice to get txt and html versions, simples no?
    render_docs(markdown_docs, "txt")
    render_docs(markdown_docs, "html", use_markdown=True)
    print(format((time() - start), ".2f") + "s")


if __name__ == "__main__":
    main()
