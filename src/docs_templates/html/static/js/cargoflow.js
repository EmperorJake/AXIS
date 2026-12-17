// The generated directories carry the graph, so this also works from file://.
(() => {
    const dialog = document.querySelector(".flow-dialog");
    const tabs = document.querySelector(".economy-tabs");
    const sections = [...document.querySelectorAll(".economy-section")];
    const views = new Map();
    const svgNS = "http://www.w3.org/2000/svg";

    function element(tag, className, text) {
        const el = document.createElement(tag);
        el.className = className;
        if (text) el.textContent = text;
        return el;
    }

    function svg(tag, attributes) {
        const el = document.createElementNS(svgNS, tag);
        for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
        return el;
    }

    // A cargo may be required by one customer and optional for another.
    function connection(from, to) {
        const role = to.requirements?.[from.key];
        const name = from.name + " → " + to.name + (role ? " (" + role + ")" : "");
        return {role, name};
    }

    // Lay out the whole network only when requested. Cycles (e.g. supplies)
    // affect placement, but arrows always follow the real cargo direction.
    function network(nodes, cargos, town, slug) {
        const graph = new dagre.graphlib.Graph().setGraph({
            rankdir: "LR", ranksep: 72, nodesep: 32, edgesep: 12,
            acyclicer: "greedy", ranker: "tight-tree", marginx: 40, marginy: 40
        }).setDefaultEdgeLabel(() => ({}));
        for (const node of [...nodes.values(), town]) {
            const cargo = node.key.startsWith("c-");
            graph.setNode(node.key, {width: cargo ? 148 : 192, height: cargo ? 48 : 78, node});
        }
        for (const cargo of cargos) {
            for (const from of cargo.inputs) graph.setEdge(from.key, cargo.key, {cargo});
            for (const to of cargo.outputs) graph.setEdge(cargo.key, to.key, {cargo});
        }
        dagre.layout(graph);
        const map = element("div", "network");
        const {width, height} = graph.graph();
        map.style.width = width + "px";
        map.style.height = height + "px";
        const lines = svg("svg", {width, height, class: "network-lines"});
        const marker = svg("marker", {id: slug + "-arrow", markerWidth: 7, markerHeight: 7,
            refX: 7, refY: 3.5, orient: "auto"});
        marker.append(svg("path", {d: "M0 0L7 3.5L0 7Z", fill: "#86ddff", stroke: "none"}));
        lines.append(marker);
        map.append(lines);
        for (const edge of graph.edges()) {
            const data = graph.edge(edge);
            const {name, role} = connection(graph.node(edge.v).node, graph.node(edge.w).node);
            const line = svg("a", {class: "trace", href: "#" + data.cargo.row.id, "aria-label": name});
            if (role) line.classList.add(role);
            const title = svg("title", {});
            title.textContent = name;
            const d = "M" + data.points.map(p => p.x + "," + p.y).join(" L");
            line.append(title, svg("path", {d, class: "hit"}),
                svg("path", {d, "marker-end": "url(#" + slug + "-arrow)"}));
            data.line = line;
            lines.append(line);
        }
        for (const key of graph.nodes()) {
            const pos = graph.node(key);
            const link = pos.node === town ? element("span", "", town.name)
                : pos.node.row.querySelector("a").cloneNode(true);
            link.className = "network-node " + (pos.node === town ? "" : "trace");
            if (pos.node !== town) link.href = "#" + pos.node.row.id;
            if (pos.node.key.startsWith("c-")) link.classList.add("cargo");
            Object.assign(link.style, {
                left: (pos.x - pos.width / 2) + "px", top: (pos.y - pos.height / 2) + "px",
                width: pos.width + "px", height: pos.height + "px"
            });
            pos.link = link;
            map.append(link);
            const highlight = on => {
                map.classList.toggle("tracing", on);
                for (const edge of graph.nodeEdges(key)) {
                    graph.edge(edge).line.classList.toggle("lit", on);
                    graph.node(edge.v).link.classList.toggle("lit", on);
                    graph.node(edge.w).link.classList.toggle("lit", on);
                }
            };
            for (const event of ["pointerenter", "pointerleave", "focus", "blur"]) {
                link.addEventListener(event, () => highlight(event === "pointerenter" || event === "focus"));
            }
        }
        return {map, graph, width, height};
    }

    function setup(section) {
        const panel = section.querySelector(".flow-panel");
        const canvas = panel.querySelector(".flow-canvas");
        const viewport = panel.querySelector(".flow-viewport");
        const picker = panel.querySelector("select");
        const expand = panel.querySelector(".flow-expand");
        const all = panel.querySelector(".flow-all");
        const nodes = new Map();
        const mapButton = panel.querySelector(".flow-map");
        const fit = panel.querySelector(".fit-map");
        const caption = panel.querySelector(".flow-caption span");
        const hint = caption.textContent;
        let world, current, last = panel.dataset.start;
        let mapping = false;
        let zoom = 100;

        picker.add(new Option("All cargo flows", "all"));
        for (const directory of section.querySelectorAll(".economy-directory")) {
            const rows = [...directory.querySelectorAll("li")];
            const group = document.createElement("optgroup");
            group.label = directory.querySelector("ul").getAttribute("aria-label");
            for (const row of rows) {
                const key = row.dataset.key;
                const name = row.querySelector(".item-name").textContent;
                const requirements = JSON.parse(row.dataset.requirements || "{}");
                nodes.set(key, {key, name, row, requirements, inputs: [], outputs: []});
                group.append(new Option(name, key));
                row.querySelector(".trace").hidden = false;
            }
            picker.append(group);
            const search = directory.querySelector("input");
            search.hidden = false;
            search.addEventListener("input", () => {
                const term = search.value.trim().toLowerCase();
                let count = 0;
                for (const row of rows) {
                    row.hidden = !row.textContent.toLowerCase().includes(term);
                    if (!row.hidden) count++;
                }
                directory.querySelector("h3 span").textContent = count;
                directory.querySelector(".no-results").hidden = count > 0;
            });
        }

        // Reverse the industry references once to get producers and customers.
        const town = {key: "town", name: "Town buildings"};
        const cargos = [];
        for (const node of nodes.values()) {
            const data = node.row.dataset;
            if (data.inputs === undefined) {
                cargos.push(node);
                if (data.town) {
                    node.inputs.push(town);
                    node.outputs.push(town);
                }
                continue;
            }
            for (const key of data.inputs.split(" ").filter(Boolean)) {
                const cargo = nodes.get(key);
                node.inputs.push(cargo);
                cargo.outputs.push(node);
            }
            for (const key of data.outputs.split(" ").filter(Boolean)) {
                const cargo = nodes.get(key);
                node.outputs.push(cargo);
                cargo.inputs.push(node);
            }
        }

        function card(node, center) {
            if (node === town) return element("span", "flow-node town", node.name);
            const box = element("div", "flow-node" + (center ? " selected" : ""));
            const link = node.row.querySelector("a").cloneNode(true);
            const image = link.querySelector("img");
            if (image) image.loading = "eager";
            if (center) {
                link.append(element("span", "reference-arrow", "↗"));
                link.title = "Open " + node.name + " details";
            } else {
                const details = element("a", "reference-arrow", "↗");
                details.href = link.href;
                details.setAttribute("aria-label", "Open " + node.name + " details");
                link.href = "#" + node.row.id;
                link.title = "Follow " + node.name;
                link.className = "trace";
                box.append(details);
            }
            box.prepend(link);
            return box;
        }

        // Each row is a fan of parallel routes. The SVG and HTML stacks share
        // the same slot count, keeping endpoints aligned at any viewport size.
        function branch(focus, incoming, slots) {
            const neighbors = incoming ? focus.inputs : focus.outputs;
            const stack = element("div", "flow-stack");
            const lines = svg("svg", {
                class: "flow-lines", viewBox: "0 0 100 " + slots * 100,
                preserveAspectRatio: "none"
            });
            if (!neighbors.length) stack.append(element("span", "no-link", incoming ? "No inputs" : "No outputs"));
            neighbors.forEach((other, i) => {
                const {role, name} = incoming ? connection(other, focus) : connection(focus, other);
                const box = card(other, false);
                if (role) {
                    box.querySelector(".item-name").append(element("small", "input-role " + role, role));
                }
                stack.append(box);
                const outer = (slots - neighbors.length + 1 + 2 * i) * 50;
                const inner = slots * 50 + (2 * i + 1 - neighbors.length) * Math.min(9, 28 / neighbors.length);
                const [y1, y2] = incoming ? [outer, inner] : [inner, outer];
                const edge = svg("a", {class: "trace", href: "#" + (other.row || focus.row).id, "aria-label": name});
                if (role) edge.classList.add(role);
                const title = svg("title", {});
                title.textContent = name;
                const d = 'M0 ' + y1 + ' C48 ' + y1 + ' 52 ' + y2 + ' 94 ' + y2;
                edge.append(title, svg("path", {d, class: "hit"}), svg("path", {d}),
                    svg("polygon", {points: '91,' + (y2 - 5) + ' 100,' + y2 + ' 91,' + (y2 + 5)}));
                for (const el of [edge, box]) {
                    for (const event of ["pointerenter", "pointerleave", "focusin", "focusout"]) {
                        el.addEventListener(event, () => {
                            const on = event === "pointerenter" || event === "focusin";
                            box.classList.toggle("lit", on);
                            edge.classList.toggle("lit", on);
                        });
                    }
                }
                lines.append(edge);
            });
            return incoming ? [stack, lines] : [lines, stack];
        }

        function route(focus) {
            const row = element("div", "flow-route");
            const slots = Math.max(1, focus.inputs.length, focus.outputs.length);
            row.style.setProperty("--slots", slots);
            row.append(...branch(focus, true, slots), card(focus, true), ...branch(focus, false, slots));
            return row;
        }

        function locate() {
            const pos = world.graph.node(last);
            viewport.scrollLeft = pos.x * zoom / 100 - viewport.clientWidth / 2;
            viewport.scrollTop = pos.y * zoom / 100 - viewport.clientHeight / 2;
        }

        function draw(key) {
            if (!nodes.has(key) && key !== "all") key = panel.dataset.start;
            if (current === key && !mapping) return;
            if (nodes.has(current)) nodes.get(current).row.removeAttribute("aria-current");
            current = key;
            const focus = nodes.get(key);
            if (focus) {
                last = key;
                focus.row.setAttribute("aria-current", "true");
            }
            picker.value = key;
            all.textContent = focus ? "All flows" : "Single flow";
            if (mapping) {
                world ||= network(nodes, cargos, town, section.id);
                canvas.replaceChildren(world.map);
                world.map.querySelector(".located")?.classList.remove("located");
                world.graph.node(last).link.classList.add("located");
                locate();
                return;
            }
            const headings = element("div", "flow-headings");
            const industry = key.startsWith("i-");
            const labels = industry ? ["Accepts", "Industry", "Produces"] : ["Produced by", "Cargo", "Accepted by"];
            for (const label of labels) headings.append(element("span", "", label));
            canvas.replaceChildren(headings, ...(focus ? [focus] : cargos).map(route));
            canvas.classList.toggle("all-flows", !focus);
            viewport.scrollTop = focus ? (viewport.scrollHeight - viewport.clientHeight) / 2 : 0;
            viewport.scrollLeft = (viewport.scrollWidth - viewport.clientWidth) / 2;
        }

        function setMode(showMap) {
            mapping = showMap;
            nodes.get(last).row.removeAttribute("aria-current");
            current = null;
            canvas.classList.toggle("mapping", mapping);
            mapButton.setAttribute("aria-pressed", String(mapping));
            fit.hidden = !mapping;
            caption.textContent = mapping
                ? "Drag to pan. Select a node or line to follow it. Dashed lines show optional inputs."
                : hint;
            setZoom(100);
        }

        function follow(key) {
            const id = section.id + "--" + key;
            if (location.hash !== "#" + id) history.pushState(null, "", "#" + id);
            draw(key);
            const rect = panel.getBoundingClientRect();
            if (!dialog.open && (rect.top < 80 || rect.bottom > window.innerHeight)) {
                panel.scrollIntoView({block: "start"});
            }
            picker.focus({preventScroll: true});
        }

        section.addEventListener("click", event => {
            const link = event.target.closest("a.trace");
            if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            if (mapping) setMode(false);
            follow(link.getAttribute("href").split("--")[1]);
        });
        picker.addEventListener("change", () => {
            if (mapping && picker.value === "all") setMode(false);
            follow(picker.value);
        });
        all.addEventListener("click", () => {
            if (mapping) setMode(false);
            follow(current === "all" ? last : "all");
        });
        mapButton.addEventListener("click", () => {
            setMode(!mapping);
            follow(last);
        });

        function setZoom(next) {
            const x = (viewport.scrollLeft + viewport.clientWidth / 2) / viewport.scrollWidth;
            const y = (viewport.scrollTop + viewport.clientHeight / 2) / viewport.scrollHeight;
            zoom = next;
            canvas.style.zoom = zoom / 100;
            panel.querySelector('[data-zoom="0"]').textContent = zoom + "%";
            viewport.scrollTop = viewport.scrollHeight * y - viewport.clientHeight / 2;
            viewport.scrollLeft = viewport.scrollWidth * x - viewport.clientWidth / 2;
        }
        for (const button of panel.querySelectorAll("[data-zoom]")) {
            button.addEventListener("click", () => {
                const step = Number(button.dataset.zoom);
                setZoom(step ? Math.max(mapping ? 5 : 50, Math.min(200, zoom + step * 25)) : 100);
                if (mapping && !step) locate();
            });
        }
        fit.addEventListener("click", () => {
            setZoom(Math.max(1, Math.floor(100 * Math.min(
                viewport.clientWidth / world.width, viewport.clientHeight / world.height
            ))));
        });

        let drag;
        viewport.addEventListener("pointerdown", event => {
            if (!mapping || event.pointerType !== "mouse" || event.button !== 0) return;
            drag = {x: event.clientX, y: event.clientY, left: viewport.scrollLeft, top: viewport.scrollTop};
        });
        viewport.addEventListener("dragstart", event => { if (mapping) event.preventDefault(); });
        viewport.addEventListener("pointermove", event => {
            if (!drag || !event.buttons) return;
            const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
            if (Math.abs(dx) + Math.abs(dy) < 4) return;
            viewport.setPointerCapture(event.pointerId);
            viewport.scrollTo(drag.left - dx, drag.top - dy);
        });
        viewport.addEventListener("pointerup", () => { drag = null; });

        // Reparenting into a modal resets scroll offsets. Preserve the point
        // being viewed, including when the user has panned away from a node.
        function toggleDialog() {
            const x = viewport.scrollLeft + viewport.clientWidth / 2;
            const y = viewport.scrollTop + viewport.clientHeight / 2;
            if (dialog.open) {
                dialog.close();
                section.querySelector(".economy-directories").before(panel);
                expand.textContent = "Expand";
                expand.focus({preventScroll: true});
            } else {
                // Keep the panel inside its section for delegated link events.
                section.append(dialog);
                dialog.append(panel);
                expand.textContent = "Close";
                dialog.showModal();
            }
            viewport.scrollLeft = x - viewport.clientWidth / 2;
            viewport.scrollTop = y - viewport.clientHeight / 2;
        }
        expand.addEventListener("click", toggleDialog);
        dialog.addEventListener("cancel", event => {
            if (panel.parentNode !== dialog) return;
            event.preventDefault();
            toggleDialog();
        });
        panel.hidden = false;
        return key => {
            if (mapping) setMode(false);
            draw(key);
        };
    }

    function activate(scrollToTarget) {
        const [id, key] = location.hash.slice(1).split("--");
        if (views.size && (id === "top" || id === "content")) return;
        const active = sections.find(section => section.id === id) || sections[0];
        if (dialog.open && !active.contains(dialog)) dialog.querySelector(".flow-expand").click();
        for (const section of sections) section.hidden = section !== active;
        for (const link of tabs.querySelectorAll("a")) {
            if (link.hash === "#" + active.id) link.setAttribute("aria-current", "true");
            else link.removeAttribute("aria-current");
        }
        if (!views.has(active)) views.set(active, setup(active));
        views.get(active)(key);
        if (scrollToTarget && id === active.id && !dialog.open) {
            (key ? active.querySelector(".flow-panel") : tabs).scrollIntoView({block: "start"});
        }
    }
    // Keep real fragment links for sharing and no-script navigation. Switching
    // economies in place should move neither the tabs nor the document.
    tabs.addEventListener("click", event => {
        const link = event.target.closest("a");
        if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (location.hash !== link.hash) history.pushState(null, "", link.hash);
        activate(false);
    });
    window.addEventListener("hashchange", () => activate(true));
    const initialHash = location.hash;
    activate(false);
    if (initialHash) {
        window.addEventListener("load", () => requestAnimationFrame(() => {
            if (location.hash === initialHash) activate(true);
        }));
    }
})();
