/*
 * Who was that man? — the card a reader gets when he taps a name in an isnād.
 *
 * A chain names eight men and a reader knows three of them. Until now the only way to ask
 * about the fourth was to leave the hadith, read his page and come back, which nobody does
 * mid-sentence. This answers in place: who he is, when and where he lived, how much runs
 * through him, and a way through to the whole page if he turns out to matter.
 *
 * It carries no grades. What each rijāl book says of him is read on his page, in Tarājim,
 * with the book's own words and the page they stand on; a card this size could only
 * shorten that to a word, without the reasoning a researcher reads it for. Nor does it
 * colour a name in the isnād by his standing: a reader must be able to read the chain as
 * the compiler wrote it.
 *
 * One delegated listener, so it works identically on a hadith page, a narrator's narrations
 * and the search results the client renders itself. A modified click is left alone — ctrl,
 * cmd, shift and the middle button still open his page in a tab, because a reader who asked
 * for that asked for that.
 */
(function () {
    "use strict";

    // person_id -> the brief, fetched once a session. Kept on window because the rijāl panel
    // fetches the briefs of a whole chain in one request; filling this same map is what makes
    // the card for any of those men open without asking again.
    var held = window.narratorBriefs = window.narratorBriefs || {};
    var card = null;
    var openedFrom = null;

    function arabic() {
        return (window.I18N_LOCALE || "en") === "ar";
    }

    function rtl() {
        return (window.I18N_DIR || "ltr") === "rtl";
    }

    function prefix() {
        return arabic() ? "/ar" : "";
    }

    function t(key, fallback) {
        return (window.I18N || {})[key] || fallback;
    }

    function escaped(text) {
        var out = document.createElement("span");
        out.textContent = text == null ? "" : String(text);
        return out.innerHTML;
    }

    function digits(value) {
        if (!arabic() || value == null) {
            return String(value == null ? "" : value);
        }
        return String(value).replace(/[0-9]/g, function (d) {
            return String.fromCharCode(0x0660 + Number(d));
        });
    }

    /* «Kufa (Shayban/Mawla)» carries his tribe, which the page has room for and six lines
       do not. The card keeps the town. */
    function town(name) {
        return name ? String(name).replace(/\s*\(.*\)\s*$/, "") : "";
    }

    /** The life line: where he lived, when he died, the Imams he transmitted from. */
    function lifeLine(life) {
        if (!life) {
            return "";
        }
        var parts = [];
        var where = arabic()
            ? town(life.city_ar || life.city_reported_ar)
            : town(life.city || life.city_reported);
        if (where) {
            parts.push(escaped(where));
        }
        var died = arabic()
            ? (life.died_ar || life.died_reported_ar)
            : (life.died || life.died_reported);
        if (died) {
            parts.push(escaped(t("narrators.died", "d. {0} AH").replace("{0}", died)));
        }
        var eras = (arabic() ? life.imams_ar : life.imams) || [];
        if (eras.length) {
            parts.push(escaped(t("narrators.preview.with", arabic() ? "عن {0}" : "with {0}")
                .replace("{0}", eras.slice(0, 3).join(" · "))));
        }
        return parts.join('<span class="pv__dot">·</span>');
    }

    /* ── The seal ─────────────────────────────────────────────────────────────
       The same geometry as NarratorSeal.java, which draws it server-side for the cards;
       this copy exists because the preview is built in the browser. Keep the two in step. */
    var PIGMENT = [
        [220, 52, 38], [212, 50, 39], [202, 48, 38], [194, 46, 36], [186, 42, 35],
        [172, 38, 33], [152, 36, 33], [104, 32, 34], [58, 44, 35], [40, 58, 38],
        [26, 58, 38], [10, 52, 39], [348, 42, 40]
    ];
    var MAX_CHAINS = 8736;   // the most chains any narrator stands in
    var TRACK = "M31,5h38a26,26 0 0 1 26,26v38a26,26 0 0 1 -26,26h-38a26,26 0 0 1 -26,-26v-38a26,26 0 0 1 26,-26z";

    /* The lowest Imam ordinal he transmitted from; null when none is on record. */
    function era(man) {
        var ords = (man.imam_ordinals || []).filter(function (n) {
            return typeof n === "number" && n >= 0 && n < PIGMENT.length;
        });
        return ords.length ? Math.min.apply(null, ords) : null;
    }

    function pigment(index, deep) {
        if (index == null) {
            return deep ? "hsl(213 58% 22%)" : "hsl(213 52% 34%)";
        }
        var p = PIGMENT[index];
        return deep ? "hsl(" + p[0] + " " + (p[1] + 6) + "% " + (p[2] - 13) + "%)"
                    : "hsl(" + p[0] + " " + p[1] + "% " + p[2] + "%)";
    }

    function seal(man, size) {
        var index = era(man);
        var id = "pvs" + String(man.person_id).replace(/\W/g, "") + size;
        var big = size >= 40;   // the ring is only legible from 40px up
        var x = big ? 15 : 3, w = big ? 70 : 94, r = big ? 20 : 26;
        var chains = man.chains || 0;
        var ring = "";
        if (big) {
            var fill = Math.min(1, Math.log(1 + chains) / Math.log(1 + MAX_CHAINS));
            ring = '<path d="' + TRACK + '" pathLength="100" fill="none" class="nseal__track" stroke-width="5"/>'
                + '<path d="' + TRACK + '" pathLength="100" fill="none" class="nseal__ring" stroke-width="5"'
                + ' stroke-linecap="round" stroke-dasharray="' + (fill * 100).toFixed(1) + ' 100"/>';
        }
        var name = (man.display_ar || "").replace(/^\s*ال/, "").trim();
        var letter = name ? Array.from(name)[0] : "\u061F";
        return '<svg class="nseal" viewBox="0 0 100 100" width="' + size + '" height="' + size
            + '" aria-hidden="true" focusable="false"><defs><linearGradient id="' + id
            + '" x1="0" y1="0" x2="0.3" y2="1"><stop offset="0" stop-color="' + pigment(index, false)
            + '"/><stop offset="1" stop-color="' + pigment(index, true) + '"/></linearGradient></defs>'
            + ring
            + '<rect x="' + x + '" y="' + x + '" width="' + w + '" height="' + w + '" rx="' + r
            + '" fill="url(#' + id + ')"/>'
            + '<path d="M' + x + " " + (x + r) + "Q" + x + " " + x + " " + (x + r) + " " + x
            + "h" + (w - 2 * r) + "q" + r + " 0 " + r + " " + r + "v5L" + x + " " + (x + w * 0.52)
            + 'Z" fill="#fff" opacity="0.16"/>'
            + '<text x="50" y="' + (x + w * 0.76).toFixed(2) + '" text-anchor="middle"'
            + ' font-family="Scheherazade New, Amiri, serif" font-size="' + (w * 0.68).toFixed(2)
            + '" fill="#fff">' + escaped(letter) + "</text></svg>";
    }

    /* The generations strip: the Prophet and the twelve Imams as thirteen marks, his own lit
       in his pigment. It says in a glance what the life line says in words, and the words
       stay in the label for a screen reader. A man with no Imam on record gets no strip. */
    function strip(man) {
        var lit = (man.imam_ordinals || []).filter(function (n) {
            return typeof n === "number" && n >= 0 && n < PIGMENT.length;
        });
        if (!lit.length) {
            return "";
        }
        var names = ((arabic() ? (man.life || {}).imams_ar : (man.life || {}).imams) || []);
        var label = names.length
            ? t("narrators.preview.with", arabic() ? "عن {0}" : "with {0}")
                .replace("{0}", names.join(arabic() ? "، " : ", "))
            : "";
        var marks = "";
        for (var i = 0; i < PIGMENT.length; i++) {
            var on = lit.indexOf(i) >= 0;
            marks += '<i class="pv__gen' + (on ? " is-lit" : "") + '"'
                + (on ? ' style="background:hsl(' + PIGMENT[i][0] + " " + (PIGMENT[i][1] + 14) + "% "
                    + (PIGMENT[i][2] + 24) + '%)"' : "") + "></i>";
        }
        return '<div class="pv__gens" role="img"'
            + (label ? ' aria-label="' + escaped(label) + '"' : ' aria-hidden="true"') + ">"
            + marks + "</div>";
    }

    /* «1 books» is wrong in English and «١١ كتب» is wrong in Arabic, which counts one,
       two, a few (three to ten) and many (eleven up) differently. The bare key carries the
       many form; the rest hang off it. Exposed below, because the search results count the
       same things in the same words. */
    /** The key of the plural form for a count: «…One», «…Two», «…Few» (3–10), else the base. */
    function pluralKey(howMany, base) {
        if (howMany === 1) {
            return base + "One";
        }
        if (howMany === 2) {
            return base + "Two";
        }
        return howMany >= 3 && howMany <= 10 ? base + "Few" : base;
    }

    function countPhrase(howMany, base) {
        var form = base;
        if (howMany === 1) {
            form = base + "One";
        } else if (howMany === 2) {
            form = base + "Two";
        } else if (howMany >= 3 && howMany <= 10) {
            form = base + "Few";
        }
        var pattern = (window.I18N || {})[form] || (window.I18N || {})[base]
            || "{0} " + base.replace("narrators.", "");
        return pattern.replace("{0}", digits(howMany));
    }

    function body(man) {
        var href = prefix() + "/narrator/" + man.person_id
            + (man.slug ? "/" + man.slug : "");
        var index = era(man);
        var tint = index == null ? "transparent"
            : "hsl(" + PIGMENT[index][0] + " " + PIGMENT[index][1] + "% " + PIGMENT[index][2] + "% / 0.10)";
        var chains = man.chains
            ? '<b>' + escaped(digits(Number(man.chains).toLocaleString(arabic() ? "ar" : "en"))) + "</b> "
                + escaped(t("narrators.preview.chains", arabic() ? "سند" : "chains"))
            : (man.book_count ? escaped(countPhrase(man.book_count, "narrators.books")) : "");
        // For a narrator the figure is a link into the search filtered to him, the same
        // number from the same query. An Imam's id is not one the filter takes. nofollow:
        // the filter is a tool for a reader, not a page for a crawler to walk.
        if (man.chains && /^n\d{6}$/.test(man.person_id || "")) {
            var figure = '<b>' + escaped(digits(Number(man.chains).toLocaleString(arabic() ? "ar" : "en"))) + "</b>";
            chains = '<a class="pv__chains" rel="nofollow" href="' + escaped(prefix() + "/?narrator=" + man.person_id) + '">'
                + t(pluralKey(Number(man.chains), "js.facets.chainsCount"),
                        t("js.facets.chainsCount", arabic() ? "{0} رواية" : "{0} narrations"))
                    .split("{0}").map(escaped).join(figure) + "</a>";
        }
        // The name sits beside the seal; the seal's colour is his generation and its ring
        // the weight of the corpus that runs through him.
        return '<div class="pv__head" style="--tint:' + tint + '">'
            + seal(man, 52)
            + "<div>"
            + '<p class="pv__ar" dir="rtl" lang="ar">' + escaped(man.display_ar) + "</p>"
            + (!arabic() && man.display_en
                ? '<p class="pv__en">' + escaped(man.display_en) + "</p>" : "")
            + '<p class="pv__life">' + lifeLine(man.life) + "</p>"
            + strip(man)
            + "</div></div>"
            + '<div class="pv__foot"><span>' + chains + "</span>"
            + '<a class="np__go" href="' + escaped(href) + '">'
            + escaped(t("js.preview.open", "Open his page")) + "</a></div>";
    }

    function idIn(name) {
        var tail = (name.getAttribute("href") || "").split("/narrator/")[1];
        return tail ? tail.split(/[/?#]/)[0] : "";
    }

    /* The same man in the printed chain and in the tree beside it, lit together: under the
       pointer or the keyboard, and while his card is open, which is all a phone has. */
    var LIT = "is-same-man";

    function light(name) {
        document.querySelectorAll("." + LIT).forEach(function (el) { el.classList.remove(LIT); });
        var id = name && idIn(name);
        var hadith = id && name.closest(".hadith-card");
        if (!hadith) {
            return;
        }
        hadith.querySelectorAll('a[href*="/narrator/' + id + '"]').forEach(function (el) {
            if (idIn(el) === id && el.closest(".hadith-chain, .hadith-english, .hadith-arabic, .rijal")) {
                el.classList.add(LIT);
            }
        });
    }

    /* «عدة من أصحابنا» is several men: pointing at the words, in the chain or over the tree's frame, lights the
       whole frame and the words together. */
    var GROUP_LIT = "is-same-group";
    function groupAt(target) {
        return target && target.closest
            ? target.closest(".chain-group, .rijal-supplied__phrase, .rijal-supplied--group > .rijal-supplied__title") : null;
    }
    function lightGroup(at) {
        document.querySelectorAll("." + GROUP_LIT).forEach(function (el) { el.classList.remove(GROUP_LIT); });
        var hadith = at && at.closest(".hadith-card");
        if (hadith) {
            hadith.querySelectorAll(".chain-group, .rijal-supplied--group").forEach(function (el) { el.classList.add(GROUP_LIT); });
        }
    }
    ["pointerover", "focusin"].forEach(function (kind) {
        document.addEventListener(kind, function (event) {
            if (event.pointerType !== "touch" && groupAt(event.target)) { lightGroup(groupAt(event.target)); }
        });
    });
    ["pointerout", "focusout"].forEach(function (kind) {
        document.addEventListener(kind, function (event) {
            if (groupAt(event.target) && !groupAt(event.relatedTarget)) { lightGroup(null); }
        });
    });

    /* The narrators the reader is filtering by, tinted wherever they stand in a chain. A style
       rule and not a class on each name: cards and trees drawn later are covered by it too.
       It goes by the narrator's page, so every spelling of the name is marked. */
    var chosenSheet = null;

    function markChosen(ids) {
        if (!chosenSheet) {
            chosenSheet = document.createElement("style");
            document.head.appendChild(chosenSheet);
        }
        var names = (ids || []).filter(function (id) { return /^n\d{6}$/.test(id); }).map(function (id) {
            return '.chain-name[href*="/narrator/' + id + '"]:not(.' + LIT + ")";
        });
        var under = function (scope) {
            return names.map(function (name) { return scope + name; }).join(",");
        };
        chosenSheet.textContent = !names.length ? ""
            : under(".hadith-card a") + "{background-color:var(--chosen-wash)!important;"
                + "box-shadow:0 0 0 2px var(--chosen-wash)!important;-webkit-text-stroke:.4px currentColor}"
            + under(".hadith-card .rijal a.rijal-node") + "{background-color:var(--chosen-node)!important;"
                + "border-color:var(--chosen-edge)!important;box-shadow:0 0 0 1px var(--chosen-edge)!important}";
    }
    // A page's own script may know the choice before this one has loaded.
    window.markChosenNarrators = markChosen;
    markChosen(window.chosenNarrators);

    function narratorAt(target) {
        return target && target.closest ? target.closest('.hadith-card a[href*="/narrator/"]') : null;
    }

    ["pointerover", "focusin"].forEach(function (kind) {
        document.addEventListener(kind, function (event) {
            if (event.pointerType === "touch") {
                return;
            }
            var name = narratorAt(event.target);
            if (name) {
                light(name);
            }
        });
    });
    ["pointerout", "focusout"].forEach(function (kind) {
        document.addEventListener(kind, function (event) {
            if (event.pointerType !== "touch" && narratorAt(event.target)
                    && narratorAt(event.target) !== narratorAt(event.relatedTarget)) {
                light(openedFrom);
            }
        });
    });

    function shut() {
        if (!card || !card.classList.contains("is-open")) {
            return;
        }
        card.classList.remove("is-open");
        if (openedFrom && typeof openedFrom.focus === "function") {
            openedFrom.focus();
        }
        openedFrom = null;
        light(null);
    }

    /* hadith.html, chapter.html and index.html build their own heads, so the card's
       stylesheet cannot be linked once for all of them. It is added here, after the page's
       own sheets, the first time a card is made. */
    function styled() {
        if (document.querySelector('link[href*="narrator-cards"]')) {
            return;
        }
        var link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = "/css/narrator-cards.css";
        document.head.appendChild(link);
    }

    function frame() {
        if (card) {
            return card;
        }
        styled();
        card = document.createElement("div");
        card.className = "narrator-preview pv";
        card.setAttribute("role", "dialog");
        card.setAttribute("aria-label", t("js.preview", "Preview"));
        card.innerHTML = '<button class="np__shut" type="button" aria-label="'
            + escaped(t("js.close", "Close")) + '">&times;</button>'
            + '<div class="np__body"></div>';
        document.body.appendChild(card);
        card.querySelector(".np__shut").addEventListener("click", shut);
        return card;
    }

    /** Beside the name on a wide screen; a sheet along the bottom on a narrow one. */
    function place(anchor) {
        if (window.matchMedia("(max-width: 640px)").matches) {
            card.classList.add("is-sheet");
            card.style.top = "";
            card.style.left = "";
            return;
        }
        card.classList.remove("is-sheet");
        var box = anchor.getBoundingClientRect();
        var width = card.offsetWidth || 300;
        var left = rtl() ? box.right - width : box.left;
        left = Math.max(12, Math.min(left, window.innerWidth - width - 12));
        var tall = card.offsetHeight;
        var below = box.bottom + window.scrollY + 10;
        var above = box.top + window.scrollY - tall - 10;
        var room = window.innerHeight - box.bottom;
        card.style.left = left + "px";
        card.style.top = (room < tall + 24 && above > window.scrollY ? above : below) + "px";
    }

    function show(anchor, man) {
        frame();
        card.querySelector(".np__body").innerHTML = body(man);
        card.classList.add("is-open");
        openedFrom = anchor;
        light(anchor);
        place(anchor);
        var go = card.querySelector(".np__go");
        if (go) {
            go.focus({preventScroll: true});
        }
    }

    function ask(anchor, id) {
        if (held[id]) {
            show(anchor, held[id]);
            return;
        }
        frame().classList.add("is-waiting");
        fetch("/v1/narrators/" + encodeURIComponent(id) + "/preview")
            .then(function (response) { return response.ok ? response.json() : null; })
            .then(function (payload) {
                card.classList.remove("is-waiting");
                if (!payload || !payload.narrator) {
                    return;
                }
                held[id] = payload.narrator;
                show(anchor, payload.narrator);
            })
            .catch(function () {
                // The link underneath still works; there is nothing to say here.
                card.classList.remove("is-waiting");
            });
    }

    function nameUnder(target) {
        if (!target || !target.closest) {
            return null;
        }
        var name = target.closest("a.chain-name");
        // The RIJĀL panel beside the chain is itself a preview: every step there opens in
        // place with the man, what the books say of him and when he lived. A card on top of
        // that repeats what the reader is already looking at and costs them a dismissal
        // before they can reach his page, so a name inside the panel is left alone and
        // behaves as the link it is. In running chain text, where there is no such panel,
        // the card still earns its place.
        if (name && name.closest(".rijal__chain")) {
            return null;
        }
        return name;
    }

    document.addEventListener("click", function (event) {
        var name = nameUnder(event.target);
        if (name) {
            // A reader who ctrl-clicked asked for a new tab, not for a card.
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
                return;
            }
            var id = idIn(name);
            if (!id) {
                return;
            }
            event.preventDefault();
            if (openedFrom === name && card && card.classList.contains("is-open")) {
                shut();
                return;
            }
            ask(name, id);
            return;
        }
        if (card && card.classList.contains("is-open")
                && !event.target.closest(".narrator-preview")) {
            shut();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            shut();
        }
    });

    // The search results count entries and books too, and count them the same way.
    window.narratorCountPhrase = countPhrase;
    // The marks' preview (narrator-gens.js) colours every era and counts in the page's digits,
    // and the ramp is not written down a third time.
    window.narratorPigment = pigment;
    window.narratorDigits = digits;

    window.addEventListener("resize", shut);
    window.addEventListener("hashchange", shut);
}());
