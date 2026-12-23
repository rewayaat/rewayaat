/*
 * Where a narration quotes the Qur'an, the words are a way to the verse.
 *
 * A narration recites a verse, cites it by number, names its surah, or uses its words without
 * saying so. The span pass marked each of those places once, in the Arabic and the English;
 * this draws them as words a reader can tap, and opens the verse in place: the verse itself,
 * its translation on the English site, why the narration is linked to it when it is, and a
 * way out to read it in its surah. A quote is underlined; an echo, words used without saying
 * they are the Qur'an's, is dotted, because the narration does not claim it.
 *
 * The page draws the text its own way (the chain apart from the body, markup around a word
 * the search matched, a narrator's name as a link), so a place is found by its words, not by
 * an offset into the stored string: the stored occurrence says which of several to take. A
 * place that cannot be found, or that runs into a narrator's name, is left as plain text.
 *
 * One request per page of cards. It works the same on a hadith page, a chapter, a narrator's
 * narrations and the search results the client renders itself, which arrive after this runs
 * and are re-drawn when the reader moves on, so cards are looked for whenever the page changes.
 */
(function () {
    "use strict";

    var held = {};      // hadith id -> {quotes, verses, surahs}, or null when it has none
    var asking = {};    // hadith id -> true while its request is out
    var card = null;
    var openedFrom = null;
    var CHUNK = 50;

    var ECHO = {echo: true, story: true, paraphrase: true};

    function arabic() {
        return (window.I18N_LOCALE || "en") === "ar";
    }

    function rtl() {
        return (window.I18N_DIR || "ltr") === "rtl";
    }

    function t(key, fallback) {
        var value = (window.I18N || {})[key];
        return (typeof value === "string" && value.length) ? value : fallback;
    }

    function escaped(text) {
        var out = document.createElement("span");
        out.textContent = text == null ? "" : String(text);
        return out.innerHTML;
    }

    function reducedMotion() {
        return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    }

    function digits(value) {
        var text = String(value == null ? "" : value);
        return arabic()
            ? text.replace(/[0-9]/g, function (d) { return String.fromCharCode(0x0660 + Number(d)); })
            : text;
    }

    /* "21:52-58" -> ["21:52" … "21:58"], at most twelve; a surah -> []. */
    function expand(target) {
        var m = /^(\d+):(\d+)(?:-(\d+))?$/.exec(target || "");
        if (!m) {
            return [];
        }
        var from = Number(m[2]);
        var to = Math.min(m[3] ? Number(m[3]) : from, from + 11);
        var keys = [];
        for (var a = from; a <= to; a++) {
            keys.push(m[1] + ":" + a);
        }
        return keys;
    }

    // ── Finding the words in the page ────────────────────────────────────────

    /* The card's own text, per language: the chain the page draws apart, then the body. The
       panels a card opens below itself (a similar narration, a verse) are other text. */
    function fields(article) {
        var blocks = article.querySelectorAll(".hadith-text-block--primary");
        var english = null;
        var arabicBlock = null;
        blocks.forEach(function (block) {
            if (block.classList.contains("hadith-text-block--arabic")) {
                arabicBlock = arabicBlock || block;
            } else {
                english = english || block;
            }
        });
        var out = {};
        if (english) {
            out.english = [english.querySelector(".hadith-chain"), english.querySelector(".hadith-english")];
        }
        if (arabicBlock) {
            out.arabic = [arabicBlock.querySelector(".hadith-chain"), arabicBlock.querySelector(".hadith-arabic")];
        }
        return out;
    }

    /* Direction marks, joiners and the like: a stored quote may carry one the page drops
       («يَرْضى‏» with a right-to-left mark), and they are never what a reader sees. */
    var INVISIBLE = /[\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/;

    function isSpace(ch) {
        return ch === " " || ch === "\n" || ch === "\t" || ch === "\r" || ch === "\u00a0";
    }

    /* The visible text of some elements with runs of space made one, and for each character
       the text node and offset it came from. */
    function indexText(roots) {
        var chars = [];
        var where = [];
        var space = true;
        roots.forEach(function (root) {
            if (!root) {
                return;
            }
            var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
            var node;
            while ((node = walker.nextNode())) {
                var value = node.nodeValue;
                for (var i = 0; i < value.length; i++) {
                    var ch = value.charAt(i);
                    if (INVISIBLE.test(ch)) {
                        continue;
                    }
                    if (isSpace(ch)) {
                        if (space) {
                            continue;
                        }
                        ch = " ";
                        space = true;
                    } else {
                        space = false;
                    }
                    chars.push(ch);
                    where.push([node, i]);
                }
            }
            if (!space) {
                chars.push(" ");
                where.push(null);
                space = true;
            }
        });
        return {text: chars.join(""), where: where};
    }

    function squeeze(text) {
        var out = "";
        var space = true;
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (INVISIBLE.test(ch)) {
                continue;
            }
            if (isSpace(ch)) {
                if (!space) {
                    out += " ";
                }
                space = true;
            } else {
                out += ch;
                space = false;
            }
        }
        return out.replace(/ $/, "");
    }

    /* The same text with its spaces taken out, and where each character came from. */
    function tightIndex(index) {
        if (!index.tight) {
            var chars = [];
            var from = [];
            for (var i = 0; i < index.text.length; i++) {
                if (index.text.charAt(i) !== " ") {
                    chars.push(index.text.charAt(i));
                    from.push(i);
                }
            }
            index.tight = {text: chars.join(""), from: from};
        }
        return index.tight;
    }

    function findAll(haystack, needle) {
        var found = [];
        var i = -1;
        while ((i = haystack.indexOf(needle, i + 1)) !== -1) {
            found.push(i);
        }
        return found;
    }

    /* The text-node pieces a range covers, or null when any of it sits in a link (a
       narrator's name is his own link) or in a place already marked. */
    function pieces(index, from, to) {
        var out = [];
        for (var i = from; i < to; i++) {
            var at = index.where[i];
            if (!at) {
                continue;
            }
            var last = out[out.length - 1];
            if (last && last.node === at[0] && last.end === at[1]) {
                last.end = at[1] + 1;
            } else {
                out.push({node: at[0], start: at[1], end: at[1] + 1});
            }
        }
        for (var k = 0; k < out.length; k++) {
            var parent = out[k].node.parentNode;
            if (!parent || (parent.closest && parent.closest("a, .verse-ref, script, style"))) {
                return null;
            }
        }
        return out.length ? out : null;
    }

    function style(kind) {
        return ECHO[kind] ? "echo" : "quote";
    }

    function label(quote, entry) {
        var target = quote.target || quote.verse_key || "";
        if (target.indexOf("surah:") === 0) {
            var surah = (entry.surahs || {})[target.slice(6)] || {};
            var name = arabic() ? surah.surah_name_arabic : surah.surah_name_english;
            return name || t("verse.surah", "Surah") + " " + digits(target.slice(6));
        }
        var first = (entry.verses || {})[expand(target)[0]] || {};
        var surahName = arabic() ? first.surah_name_arabic : first.surah_name_english;
        return (surahName ? surahName + " " : "") + digits(target);
    }

    function decorate(article, entry) {
        var byField = fields(article);
        var cuts = [];
        Object.keys(byField).forEach(function (field) {
            var quotes = entry.quotes.filter(function (q) { return q.field === field; });
            // A language already marked is left alone; one the client re-drew is marked again.
            var marked = byField[field].some(function (el) { return el && el.querySelector(".verse-ref"); });
            if (!quotes.length || marked) {
                return;
            }
            var index = indexText(byField[field]);
            var taken = [];
            quotes.forEach(function (quote) {
                var words = squeeze(quote.text || "");
                if (!words) {
                    return;
                }
                var hits = findAll(index.text, words);
                var at, end;
                if (hits.length) {
                    at = hits[Math.min(quote.occurrence || 1, hits.length) - 1];
                    end = at + words.length;
                } else {
                    // A space the text gained or lost since the pass read it («ليلةقال» mended
                    // to «ليلة قال») should not cost the link: look again without spaces.
                    var bare = words.replace(/ /g, "");
                    var tight = tightIndex(index);
                    var loose = findAll(tight.text, bare);
                    if (!loose.length) {
                        return;
                    }
                    var k = loose[Math.min(quote.occurrence || 1, loose.length) - 1];
                    at = tight.from[k];
                    end = tight.from[k + bare.length - 1] + 1;
                }
                for (var j = 0; j < taken.length; j++) {
                    if (at < taken[j][1] && taken[j][0] < end) {
                        return;
                    }
                }
                var parts = pieces(index, at, end);
                if (!parts) {
                    return;
                }
                taken.push([at, end]);
                var number = entry.quotes.indexOf(quote);
                parts.forEach(function (part, n) {
                    cuts.push({node: part.node, start: part.start, end: part.end,
                               quote: quote, number: number, lead: n === 0});
                });
            });
        });
        // Cut each text node from its end backwards, so the offsets still to come stay true.
        cuts.sort(function (a, b) {
            if (a.node !== b.node) {
                return a.node.compareDocumentPosition(b.node) & Node.DOCUMENT_POSITION_FOLLOWING ? 1 : -1;
            }
            return b.start - a.start;
        });
        cuts.forEach(function (cut) {
            var node = cut.node;
            if (cut.end < node.nodeValue.length) {
                node.splitText(cut.end);
            }
            var middle = cut.start > 0 ? node.splitText(cut.start) : node;
            var mark = document.createElement("span");
            mark.className = "verse-ref verse-ref--" + style(cut.quote.kind);
            mark.setAttribute("data-verse-quote", String(cut.number));
            mark.setAttribute("title", label(cut.quote, entry));
            if (cut.lead) {
                mark.setAttribute("role", "button");
                mark.setAttribute("tabindex", "0");
            }
            middle.parentNode.insertBefore(mark, middle);
            mark.appendChild(middle);
        });
        article.__verseQuotes = entry;
    }

    /* What a card's text looks like now; a client re-render shows up as a change in it. */
    function fingerprint(article) {
        var byField = fields(article);
        return Object.keys(byField).map(function (f) {
            return byField[f].map(function (el) { return el ? el.textContent.length + ":" + el.childNodes.length : ""; }).join("/");
        }).join("|");
    }

    function visit() {
        var wanted = [];
        document.querySelectorAll(".hadith-card[data-hadith-id]").forEach(function (article) {
            var id = article.getAttribute("data-hadith-id");
            if (!id) {
                return;
            }
            if (!Object.prototype.hasOwnProperty.call(held, id)) {
                if (!asking[id]) {
                    asking[id] = true;
                    wanted.push(id);
                }
                return;
            }
            var entry = held[id];
            if (!entry || article.__verseSeen === fingerprint(article)) {
                return;
            }
            decorate(article, entry);
            article.__verseSeen = fingerprint(article);
        });
        for (var i = 0; i < wanted.length; i += CHUNK) {
            ask(wanted.slice(i, i + CHUNK));
        }
    }

    function ask(ids) {
        fetch("/v1/narrations/verse_quotes?ids=" + encodeURIComponent(ids.join(",")))
            .then(function (response) { return response.ok ? response.json() : null; })
            .then(function (payload) {
                var narrations = (payload && payload.narrations) || {};
                ids.forEach(function (id) {
                    held[id] = narrations[id] || null;
                    delete asking[id];
                });
                visit();
            })
            .catch(function () {
                // The text reads as it did before; only the links are missing.
                ids.forEach(function (id) { held[id] = null; delete asking[id]; });
            });
    }

    // ── The verse card ───────────────────────────────────────────────────────

    function alIslam(surahNumber, surahName, ayah) {
        if (!surahNumber) {
            return "";
        }
        var slug = String(surahName || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
        return "https://al-islam.org/quran/surah/" + encodeURIComponent(surahNumber)
            + (slug ? "/" + slug : "") + (ayah ? "/ayat/" + encodeURIComponent(ayah) : "");
    }

    function kindLabel(kind, surah) {
        if (surah) {
            return t("verse.kind.surah", "Names a surah");
        }
        switch (kind) {
            case "echo": return t("verse.kind.echo", "Echoes the Qur'an");
            case "story": return t("verse.kind.story", "Recalls a Qur'anic story");
            case "paraphrase": return t("verse.kind.paraphrase", "Paraphrases a verse");
            case "number": return t("verse.kind.number", "Cites a verse");
            case "named_verse": return t("verse.kind.named", "Names a verse");
            default: return t("verse.kind.quote", "Quotes the Qur'an");
        }
    }

    function ayahMark(n) {
        return n ? '<span class="vp__ayah" aria-hidden="true">' + escaped(digits(n)) + "</span>" : "";
    }

    function verseHtml(key, verse) {
        if (!verse) {
            return '<div class="vp__verse vp__verse--bare">' + escaped(digits(key)) + "</div>";
        }
        var english = !arabic() && verse.text_english
            ? '<p class="vp__english">' + escaped(verse.text_english) + "</p>" : "";
        return '<div class="vp__verse">'
            + '<p class="vp__arabic" lang="ar" dir="rtl">' + escaped(verse.text_arabic) + ayahMark(verse.ayah_number) + "</p>"
            + english + "</div>";
    }

    function body(quote, entry) {
        var target = quote.target || quote.verse_key || "";
        var head = '<div class="vp__head"><span class="vp__eyebrow">'
            + escaped(kindLabel(quote.kind, target.indexOf("surah:") === 0)) + "</span>"
            + '<span class="vp__ref">' + escaped(label(quote, entry)) + "</span></div>";

        if (target.indexOf("surah:") === 0) {
            var s = (entry.surahs || {})[target.slice(6)] || {};
            var count = s.ayah_count
                ? '<p class="vp__note">' + escaped(t("verse.ayahCount", "{0} verses").replace("{0}", digits(s.ayah_count))) + "</p>"
                : "";
            var opening = s.opening_arabic
                ? '<div class="vp__verse"><p class="vp__arabic" lang="ar" dir="rtl">' + escaped(s.opening_arabic) + ayahMark(1) + "</p>"
                  + (!arabic() && s.opening_english ? '<p class="vp__english">' + escaped(s.opening_english) + "</p>" : "")
                  + "</div>"
                : "";
            var surahLink = alIslam(s.surah_number || target.slice(6), s.surah_name_english, 0);
            return head + '<div class="vp__rest">' + count + opening
                + '<a class="vp__go" href="' + escaped(surahLink) + '" target="_blank" rel="noopener">'
                + escaped(t("verse.readSurah", "Read the surah on al-Islam.org")) + "</a></div>";
        }

        var keys = expand(target);
        var shown = keys.slice(0, 6);
        var verses = shown.map(function (key) { return verseHtml(key, (entry.verses || {})[key]); }).join("");
        var more = keys.length > shown.length
            ? '<p class="vp__note">' + escaped(t("verse.more", "and {0} more").replace("{0}", digits(keys.length - shown.length))) + "</p>"
            : "";
        var linked = null;
        keys.forEach(function (key) {
            var v = (entry.verses || {})[key];
            if (!linked && v && v.linked && (arabic() ? v.reason_ar : v.reason)) {
                linked = v;
            }
        });
        var why = linked
            ? '<p class="vp__why"><span class="vp__why-label">' + escaped(t("verse.why", "Why it is linked:")) + "</span> "
              + escaped(arabic() ? linked.reason_ar : linked.reason) + "</p>"
            : "";
        var also = (quote.also || []).filter(function (a) { return a && a !== target; });
        var alsoLine = also.length
            ? '<p class="vp__note">' + escaped(t("verse.also", "The same words are also in {0}").replace("{0}",
                also.map(digits).join(arabic() ? "، " : ", "))) + "</p>"
            : "";
        var first = (entry.verses || {})[keys[0]] || {};
        var link = alIslam(first.surah_number, first.surah_name_english, first.ayah_number);
        return head + '<div class="vp__rest">' + verses + more + why + alsoLine
            + (link ? '<a class="vp__go" href="' + escaped(link) + '" target="_blank" rel="noopener">'
                      + escaped(t("verse.read", "Read it in its surah on al-Islam.org")) + "</a>" : "")
            + "</div>";
    }

    function styled() {
        if (document.querySelector('link[href*="verse-links.css"]')) {
            return;
        }
        var link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = "/css/verse-links.css";
        document.head.appendChild(link);
    }

    function frame() {
        if (card) {
            return card;
        }
        card = document.createElement("div");
        card.className = "verse-preview";
        card.setAttribute("role", "dialog");
        card.setAttribute("aria-label", t("verse.dialog", "Qur'anic verse"));
        card.innerHTML = '<button class="vp__shut" type="button" aria-label="'
            + escaped(t("js.close", "Close")) + '">&times;</button><div class="vp__body"></div>';
        document.body.appendChild(card);
        card.querySelector(".vp__shut").addEventListener("click", shut);
        return card;
    }

    function shut() {
        if (!card || !card.classList.contains("is-open")) {
            return;
        }
        card.classList.remove("is-open");
        if (openedFrom) {
            openedFrom.classList.remove("is-active");
            if (typeof openedFrom.focus === "function") {
                openedFrom.focus({preventScroll: true});
            }
        }
        openedFrom = null;
    }

    /* Beside the words on a wide screen; a sheet along the bottom on a narrow one. */
    function place(anchor) {
        if (window.matchMedia("(max-width: 640px)").matches) {
            card.classList.add("is-sheet");
            card.style.top = "";
            card.style.left = "";
            card.style.maxHeight = "";
            // The sheet rises over the lower part of the screen; words it would cover are
            // brought up above it, so the reader sees what they tapped beside its verse.
            var sheetTop = window.innerHeight - card.offsetHeight;
            var words = anchor.getBoundingClientRect();
            if (words.bottom > sheetTop - 12) {
                window.scrollBy({top: words.bottom - sheetTop + 24, behavior: reducedMotion() ? "auto" : "smooth"});
            }
            return;
        }
        card.classList.remove("is-sheet");
        card.style.maxHeight = "";
        var box = anchor.getBoundingClientRect();
        var width = card.offsetWidth || 360;
        var left = rtl() ? box.right - width : box.left;
        left = Math.max(12, Math.min(left + window.scrollX, window.scrollX + window.innerWidth - width - 12));
        var tall = card.offsetHeight;
        var roomBelow = window.innerHeight - box.bottom - 16;
        var roomAbove = box.top - 80;   // the site bar is fixed over the top of the page
        card.style.left = left + "px";
        // Below the words when it fits; else on whichever side has more room, no taller
        // than that room: a long passage scrolls inside the card, not off the screen.
        if (tall <= roomBelow || roomBelow >= roomAbove) {
            card.style.maxHeight = Math.max(220, roomBelow) + "px";
            card.style.top = (box.bottom + window.scrollY + 8) + "px";
        } else {
            card.style.maxHeight = roomAbove + "px";
            card.style.top = (box.top + window.scrollY - Math.min(tall, roomAbove) - 8) + "px";
        }
    }

    /* Every piece of one place lights together: a quote broken by a highlighted word is
       still one quote. */
    function siblingsOf(mark) {
        var article = mark.closest(".hadith-card");
        var number = mark.getAttribute("data-verse-quote");
        return article ? article.querySelectorAll('.verse-ref[data-verse-quote="' + number + '"]') : [mark];
    }

    function open(mark) {
        var article = mark.closest(".hadith-card");
        var entry = article && article.__verseQuotes;
        var quote = entry && entry.quotes[Number(mark.getAttribute("data-verse-quote"))];
        if (!quote) {
            return;
        }
        styled();
        frame();
        if (openedFrom) {
            siblingsOf(openedFrom).forEach(function (m) { m.classList.remove("is-active"); });
        }
        card.querySelector(".vp__body").innerHTML = body(quote, entry);
        card.classList.add("is-open");
        openedFrom = mark;
        siblingsOf(mark).forEach(function (m) { m.classList.add("is-active"); });
        place(mark);
    }

    function markUnder(target) {
        return target && target.closest ? target.closest(".verse-ref") : null;
    }

    document.addEventListener("click", function (event) {
        var mark = markUnder(event.target);
        if (mark) {
            // Selecting text to copy it is not a tap on the verse.
            var selection = window.getSelection && window.getSelection();
            if (selection && String(selection).length > 0) {
                return;
            }
            var lead = siblingsOf(mark)[0] || mark;
            if (openedFrom === lead && card && card.classList.contains("is-open")) {
                shut();
                return;
            }
            open(lead);
            return;
        }
        if (card && card.classList.contains("is-open") && !event.target.closest(".verse-preview")) {
            shut();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            shut();
            return;
        }
        var mark = markUnder(event.target);
        if (mark && (event.key === "Enter" || event.key === " ")) {
            event.preventDefault();
            open(mark);
        }
    });

    window.addEventListener("resize", shut);

    // Cards arrive after this runs on the search page and are re-drawn as the reader moves
    // on; a short wait gathers a burst of changes into one look.
    var pendingVisit = null;
    function soon() {
        if (pendingVisit) {
            return;
        }
        pendingVisit = setTimeout(function () {
            pendingVisit = null;
            visit();
        }, 120);
    }

    function start() {
        styled();
        visit();
        if (window.MutationObserver) {
            new MutationObserver(function (records) {
                for (var i = 0; i < records.length; i++) {
                    var node = records[i].target;
                    // Our own marks are not news.
                    if (node && node.closest && node.closest(".verse-ref, .verse-preview")) {
                        continue;
                    }
                    soon();
                    return;
                }
            }).observe(document.body, {childList: true, subtree: true});
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
}());
