# AXIS: Another Xtreme Industry Set

AXIS is the official successor to XIS (Xtreme Industry Set).

## Table of contents

- 1.0 [Overview](#10-overview)
- 2.0 [Economies](#20-economies)
- 3.0 [Source code](#30-source-code)
- 4.0 [Developer Notices](#40-developer-notices)
- 5.0 [Credits](#50-credits-and-license)

## 1.0 Overview

AXIS replaces OpenTTD’s industries and cargos with connected production chains. A route from a farm to a brewery can grow into a network delivering food, building materials and finished vehicles.

For networks with several suppliers and customers, we recommend JGR’s Patch Pack with asymmetric equal distribution for all cargos and Balanced cargo delivery distribution. Compatible vehicle NewGRFs offer more transport options. They are optional in recent OpenTTD versions.

### Supplying secondary industries

Check the industry window for **required** and **optional** cargos. Deliver every required cargo at least once every three months. Each cargo has its own timer. While any requirement is missing, deliveries are consumed without output. Once all requirements are met, optional deliveries also count towards production. If every input is optional, any one works.

Two AXIS NewGRF parameters are on by default. Turn off **Require inputs for secondary industries** to allow production from any accepted cargo. Turn off **Allow farms to plant fields** to decorate the land around farms yourself without changing production.

## 2.0 Economies

Choose one of three economies in the AXIS NewGRF parameters before starting a game.

**Extreme Classic** builds on the original XIS economy. It combines farming, mining and manufacturing on any type of map.

**Steel City** focuses on steelmaking and petrochemicals. Its specialised factories produce goods such as cleaning agents and electrical machines.

Steel City is suitable for representing any region that is heavily industrialised with a focus on steel production. Examples include Japan, China, Germany and the Northeast USA.

**Tropical Paradise** combines large-scale agriculture with resource extraction and manufacturing.

Tropical Paradise is suitable for representing industrialised regions in tropical or subtropical areas. Examples include India, Southeast Asia and parts of South Africa and South America.

## 3.0 Source code

Clone [AXIS](https://github.com/EmperorJake/AXIS) with Git, including tags and full history. The build uses the repository revision count. With GNU Make and Python 3 installed, run these commands from the repository root in a POSIX shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install Chameleon Markdown Pillow nml
make
```

If you already have a build environment, activate it and run `make`. The build writes `generated/axis.grf` and the manual at `docs/index.html`.

Run `make html_docs` for the manual alone, or `make check-docs` to build and test it. Edit [the templates](src/docs_templates) and [the documentation renderer](src/render_docs.py) to change the manual. The build replaces the contents of `docs/`.

If [AXISmanual](https://github.com/EmperorJake/AXISmanual) is checked out beside AXIS, `make`, `make grf` and `make html_docs` use `rsync` to copy new and changed files into `../AXISmanual/`. Matching files are overwritten. Other files and Git history are left alone. Review, commit and push the manual separately.

Use `make MANUAL_DIR=` to skip copying, or set `MANUAL_DIR` in `Makefile.local` to point to a different checkout. `make check-docs` always runs locally.

### Industry previews

The [preview renderer](src/industry_preview.py) builds a transparent PNG for each registered industry from its first layout, using flat land, the latest completed buildings and animation frame zero. Edit the industry definition or sprite sheet and run `make html_docs` to regenerate the previews. The industry directory and economy cards share the same images.

Base-game graphics come from [OpenGFX2 Classic 0.9](https://github.com/OpenTTD/OpenGFX2/releases/tag/0.9) by the OpenGFX2 contributors (GPL v2). The required sprites and drawing offsets are included in `src/graphics/opengfx2.png` and `opengfx2.json`. Normal builds work offline.

If a layout introduces a new base sprite, extract `ogfx21_base_8.grf` from the Classic release or build it from the [OpenGFX2 source](https://github.com/OpenTTD/OpenGFX2/tree/0.9). From the AXIS root, run the following commands and include both updated files in your changes.

```sh
python3 bin/import-opengfx2 /path/to/ogfx21_base_8.grf
make check-docs
```

### Economy flows

`make html_docs` generates the economy lists, routes and Graphviz `.dot` downloads from each economy's enabled cargos and industries. The [interactive diagram](src/docs_templates/html/static/js/cargoflow.js) reads the lists directly and uses the bundled Dagre library for the network layout. It runs offline without a web server or Graphviz.

Select a cargo or industry to follow its connections. **All flows** groups routes by cargo. **Network** shows the whole economy and lets you pan, zoom or locate an item using the menu. Use the arrows marked ↗ to open the reference pages.

### Translations

Translations are welcome. Compare your language file in [src/lang](src/lang) with [english.lng](src/lang/english.lng) and keep the string identifiers and formatting codes intact.

## 4.0 Developer notices

Each AXIS economy uses all 64 cargo slots. Avoid combining AXIS with other NewGRFs that define cargos. Use four-character cargo labels when checking vehicle compatibility.

As of version 2.3.0, AXIS uses the FRAX cargo classes.

## 5.0 Credits and license

Emperor Jake designed and coded AXIS using earlier work by andythenorth, FooBar, planetmaker, Terkhen, Yexo and other contributors. Graphics are by the original industry set artists, with additions by Emperor Jake and GarryG.

Special thanks to Tintinfan, Romazoon, Erato, Azusa, and everyone else who played on Tin’s server.

All content is licensed under [GPL v2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.en.html).
