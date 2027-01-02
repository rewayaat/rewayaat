/*
 * The rijāl tab: who each man in the isnād is.
 *
 * The chain itself is drawn by the server and is complete without this file: every link in
 * order, the words as the isnād writes them, and a link to the man's page. All this adds is
 * who each man is, when and where he lived, and the one flourish when the chain assembles.
 * No grades: what each book says of him is read on his page, in Tarājim, in the book's own
 * words and with its page; a word lifted out of that, beside a chain, is a verdict the
 * researcher has not been shown the reasons for.
 *
 * The briefs for a whole chain come in one request, and go into the same map the preview
 * card keeps (window.narratorBriefs), so a man looked up here costs nothing when the reader
 * then taps his name in the text, and the other way round. Nothing is fetched until a panel
 * is opened: a chapter page carries twenty of these and most are never looked at.
 */
(function () {
    "use strict";

    // person_id -> brief. narrator-preview.js owns this map; whichever script runs first
    // creates it, so the order the two load in does not matter.
    var held = window.narratorBriefs = window.narratorBriefs || {};

    // How long the assembly takes to finish, so the class that drives it can come off. A
    // CSS animation replays whenever its element is shown again, and the chain must
    // assemble once per card, not every time the reader returns to the tab.
    var STAGGER_MS = 60;
    var LINK_MS = 260;
    var GLOW_MS = 900;

    // The man the whole chain goes back to: last in a list, at the top of a tree, and none
    // where the branches start apart.
    var LAST = ":is(.rijal__chain > li:last-child, .rijal-tree > .rijal-tree__line > li:first-child)";

    function arabic() {
        return (window.I18N_LOCALE || "en") === "ar";
    }

    function t(key, fallback) {
        var value = (window.I18N || {})[key];
        return (typeof value === "string" && value.length) ? value : fallback;
    }

    function digits(value) {
        if (!arabic() || value == null) {
            return String(value == null ? "" : value);
        }
        return String(value).replace(/[0-9]/g, function (d) {
            return String.fromCharCode(0x0660 + Number(d));
        });
    }

    /* «Kufa (Shayban/Mawla)» carries his tribe, which a link has no room for. */
    function town(name) {
        return name ? String(name).replace(/\s*\(.*\)\s*$/, "") : "";
    }

    function reducedMotion() {
        return !!(window.matchMedia
            && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    }

    function show(node, text) {
        if (!node) {
            return;
        }
        node.textContent = text;
        node.hidden = !text;
    }

    function lifeLine(life) {
        if (!life) {
            return "";
        }
        var parts = [];
        var eras = (arabic() ? life.imams_ar : life.imams) || [];
        if (eras.length) {
            parts.push(eras.slice(0, 3).join(" · "));
        }
        var died = arabic() ? (life.died_ar || life.died_reported_ar) : (life.died || life.died_reported);
        if (died) {
            parts.push(t("narrators.died", "d. {0} AH").replace("{0}", digits(died)));
        }
        var where = arabic()
            ? town(life.city_ar || life.city_reported_ar)
            : town(life.city || life.city_reported);
        if (where) {
            parts.push(where);
        }
        return parts.join(" · ");
    }

    /* «Ahmad ibn Muhammad ibn Isa» as the scholars shorten it, for a box in the tree. */
    function shorter(text) {
        return arabic() ? text : String(text || "").replace(/ (?:ibn|bin) /gi, " b. ").replace(/ bint /gi, " bt. ");
    }

    function name(brief) {
        return arabic() ? brief.display_ar : (brief.display_en || brief.display_ar);
    }

    /* A name as its letters alone: no vowel marks, one spelling of hamza and yāʾ, and «أبي» and «أبا» as «أبو». */
    function letters(words) {
        return String(words || "").replace(/[\u0610-\u061a\u0640\u064b-\u065f\u0670\u200b-\u200f]/g, "")
            .replace(/[أإآٱ]/g, "ا").replace(/[یى]/g, "ي").replace(/ک/g, "ك").replace(/ة/g, "ه")
            .replace(/\s+/g, " ").trim().split(" ")
            .map(function (word) { return word === "ابي" || word === "ابا" ? "ابو" : word === "ابن" ? "بن" : word; }).join(" ");
    }

    /* On the Arabic site the man's name under the printed one often only says it again. The words stay in the
       box, hidden, because the line about where the routes meet reads them from there. */
    function onlyOnce(link, who) {
        var printed = arabic() && who && link.querySelector(".rijal-node__ar");
        if (printed && who.textContent
                && (" " + letters(printed.textContent) + " ").indexOf(" " + letters(who.textContent) + " ") !== -1) {
            who.hidden = true;
            link.classList.add("is-once");      // the printed name is all there is now: shown whole, not cut
        }
    }

    /** Fills one link from the brief for its man. */
    function fill(link, brief) {
        var imam = link.classList.contains("rijal-link--imam");
        var who = link.querySelector("[data-rijal-who]");
        var life = link.querySelector("[data-rijal-life]");
        if (imam) {
            // «Imam The Prophet Muḥammad (a.s.)» — the index files all fourteen as «imam»,
            // and this line read that one field. The Prophet is not an Imam, Fāṭima is not
            // an Imam, and the Prophet takes the ṣalawāt rather than «ʿalayhi al-salām».
            // The server says which of the three; the bundles say what each is called. A
            // title or a salutation that is empty for this house is left off, not printed
            // as a stray space or an empty bracket.
            var house = brief.house || "imam";
            var called = name(brief);
            var title = house === "imam" ? t("rijal.imam", "Imam") : "";
            var salute = house === "imam"
                ? t("rijal.salutation", "")
                : t("rijal.salutation." + house, "");
            // «محمد بن عبد الله صلى الله عليه وآله (صلى الله عليه وآله)» — the index stores
            // the Prophet's Arabic name with his ṣalawāt already in it, and saying it twice
            // is not saying it twice over.
            if (salute && called.indexOf(salute) !== -1) {
                salute = "";
            }
            show(who, (title ? title + " " : "") + called
                + (salute ? " (" + salute + ")" : ""));
            return;
        }
        // On the English site the display name is the Latin reading beneath the Arabic
        // words; on the Arabic site it is the Arabic display name, and nothing Latin.
        show(who, link.classList.contains("rijal-tree__step") ? shorter(name(brief)) : name(brief));
        show(life, lifeLine(brief.life));
    }

    function endsAt(body, brief) {
        var ends = body.querySelector("[data-rijal-ends]");
        var last = body.querySelector(LAST + ".rijal-link--imam");
        // A tree starts from him, at the top; saying the chain ends at him would read as a contradiction.
        if (!ends || !last || !brief || body.querySelector(".rijal-tree")) {
            return;
        }
        var text = ends.querySelector("[data-rijal-ends-text]");
        text.textContent = t("rijal.summary.endsAt", "ends at {0}").replace("{0}", name(brief));
        ends.hidden = false;
    }

    function fillAll(body) {
        body.querySelectorAll("[data-rijal-id]").forEach(function (link) {
            var brief = held[link.getAttribute("data-rijal-id")];
            if (brief) {
                fill(link, brief);
                onlyOnce(link, link.querySelector("[data-rijal-who]"));
            }
        });
        // «…, both going back to al-Hasan b. Mahbub»: in the words his own box uses.
        body.querySelectorAll("[data-rijal-from]").forEach(function (from) {
            var box = body.querySelector('.rijal-tree [data-rijal-id="' + from.getAttribute("data-rijal-from")
                + '"] [data-rijal-who]');
            if (box && box.textContent) {
                from.textContent = (from.hasAttribute("data-rijal-both")
                    ? t("rijal.story.fromTwo", ", both going back to {0}")
                    : t("rijal.story.from", ", all going back to {0}")).replace("{0}", box.textContent);
            }
        });
        var last = body.querySelector(LAST + "[data-rijal-id]");
        if (last) {
            endsAt(body, held[last.getAttribute("data-rijal-id")]);
        }
    }

    /* The one request. Ids already in the cache — the reader tapped one of these names in
       the text before opening the tab — are left out, and when none is missing there is no
       request at all. */
    function fetchBriefs(body) {
        var status = body.querySelector("[data-rijal-status]");
        var wanted = (body.getAttribute("data-rijal-ids") || "").split(",")
            .filter(function (id) { return id && !held[id]; });
        if (!wanted.length) {
            fillAll(body);
            return;
        }
        show(status, t("rijal.loading", "Fetching what the books say"));
        fetch("/v1/narrators/briefs?ids=" + encodeURIComponent(wanted.join(",")))
            .then(function (response) { return response.ok ? response.json() : null; })
            .then(function (payload) {
                if (!payload || !payload.narrators) {
                    throw new Error("no briefs");
                }
                Object.keys(payload.narrators).forEach(function (id) {
                    held[id] = payload.narrators[id];
                });
                show(status, "");
                fillAll(body);
            })
            .catch(function () {
                // The chain is already readable; say that the extra is missing, and let the
                // next opening try again.
                show(status, t("rijal.failed", "Could not load what the books say of these men."));
                body.removeAttribute("data-rijal-opened");
            });
    }

    /* Gives a tree, and each frame that offers several routes, the width of its widest route from the start, so
       that turning from one to the next moves nothing else. Returns how many men that is, side by side. */
    function roomForEveryRoute(tree) {
        var across = parseInt(tree.style.getPropertyValue("--across"), 10) || 1;
        tree.querySelectorAll("[data-across]").forEach(function (pick) {
            across = Math.max(across, parseInt(pick.getAttribute("data-across"), 10) || 1);
        });
        tree.style.setProperty("--across", across);
        tree.querySelectorAll(".rijal-supplied").forEach(function (frame) {
            var routes = frame.querySelectorAll(":scope > [data-route]");
            if (routes.length < 2) {
                return;
            }
            var hidden = Array.prototype.map.call(routes, function (route) { return route.hidden; });
            var widest = 0;
            frame.style.removeProperty("--widest-route");
            frame.style.width = "min-content";
            routes.forEach(function (route) {
                routes.forEach(function (one) { one.hidden = one !== route; });
                widest = Math.max(widest, frame.offsetWidth);
            });
            routes.forEach(function (route, i) { route.hidden = hidden[i]; });
            frame.style.width = "";
            frame.style.setProperty("--widest-route", widest + "px");     // used on a phone, where a branch grows to fit
        });
        return across;
    }

    /* A tree too wide for the panel opens on its middle, where the branches come from. */
    function centre(body) {
        var trees = body.querySelectorAll(".rijal-tree");
        var grid = body.closest(".card-body");
        if (trees.length && grid) {
            var across = Math.max.apply(null, Array.prototype.map.call(trees, roomForEveryRoute));
            grid.style.setProperty("--tree-room", across * 138 + 44);
        }
        trees.forEach(function (tree) {
            tree.scrollLeft = (tree.scrollWidth - tree.clientWidth) / 2 * (arabic() ? -1 : 1);
        });
    }

    /* Links fade and rise in turn, the connectors draw as each lands, and one glow runs the
       length of the chain at the end. Applied over markup that is already there, and not at
       all under reduced motion. */
    function assemble(body) {
        if (reducedMotion()) {
            return;
        }
        var count = body.querySelectorAll(".rijal-link").length;
        // The glow waits for the last link to land, so the stylesheet needs the count.
        body.style.setProperty("--n", count);
        body.classList.add("is-assembling");
        var total = (count - 1) * STAGGER_MS + LINK_MS + GLOW_MS + 120;
        window.setTimeout(function () {
            body.classList.remove("is-assembling");
        }, total);
    }

    /* A panel come into view. `first` is false where it was opened before and only drawn
       again, which the search results do on every return to the tab. */
    function opened(body, first) {
        body.setAttribute("data-rijal-opened", "1");
        // hub-pages.js unhides the panel in its own click handler, which runs after this
        // one on the document; waiting a frame lets the animation start on a visible chain.
        window.requestAnimationFrame(function () {
            if (first) {
                assemble(body);
            }
            centre(body);
        });
        fetchBriefs(body);
    }

    // The search results ask the server for the panel, and say here when it has come.
    window.rijalPanelShown = opened;

    document.addEventListener("click", function (event) {
        var button = event.target.closest && event.target.closest('[data-hub-panel="rijal"]');
        if (!button || button.hasAttribute("data-rijal-asked")) {
            return;
        }
        var card = button.closest(".hadith-card");
        var body = card && card.querySelector('[data-hub-panel-body="rijal"]');
        if (body && !body.getAttribute("data-rijal-opened")) {
            opened(body, true);
        }
    });

    /* Al-Ṭūsī gives some men several routes and does not say which one a report came by: the
       reader turns from one to the next. */
    document.addEventListener("click", function (event) {
        var pick = event.target.closest && event.target.closest("[data-route-pick]");
        var frame = pick && pick.closest(".rijal-supplied");
        if (!frame) {
            return;
        }
        var stood = pick.getBoundingClientRect().left;
        frame.querySelectorAll("[data-route-pick]").forEach(function (one) {
            one.setAttribute("aria-pressed", String(one === pick));
        });
        frame.querySelectorAll(":scope > [data-route]").forEach(function (line) {
            line.hidden = line.getAttribute("data-route") !== pick.getAttribute("data-route-pick");
        });
        // The button stays under the finger: the reader is comparing routes here, not starting the tree again.
        var tree = pick.closest(".rijal-tree");
        tree.scrollLeft += pick.getBoundingClientRect().left - stood;
    });

    /* Where routes cross, pointing at a man, or tabbing to him, brings out the lines that are his. */
    function trace(event) {
        var man = event.target.closest && event.target.closest(".rijal-weave-man");
        document.querySelectorAll(".rijal-weave.is-tracing").forEach(function (weave) {
            if (!man || !weave.contains(man)) {
                weave.classList.remove("is-tracing");
            }
        });
        if (!man) {
            return;
        }
        var step = man.getAttribute("data-step");
        var weave = man.closest(".rijal-weave");
        weave.classList.add("is-tracing");
        weave.querySelectorAll("[data-low]").forEach(function (line) {
            line.classList.toggle("is-on", line.getAttribute("data-low") === step || line.getAttribute("data-high") === step);
        });
    }
    document.addEventListener("pointerover", trace);
    document.addEventListener("focusin", trace);
}());
