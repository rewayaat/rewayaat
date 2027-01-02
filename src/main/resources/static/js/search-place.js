/*
 * Where a reader was in a list of search results, kept for when they come Back to it.
 *
 * Browsers put a page back where it was scrolled to, but the results are fetched after the
 * page loads and only the first few are drawn, so Back landed near the top of a short page.
 * The narration at the top of the screen is remembered by its id, with how far down the
 * screen it stood; rewayaat.js fetches and draws the results as far as it, and it is put
 * back in the same place. For this tab only, and only for Back and Forward: the same search
 * made afresh starts at the top.
 */
window.SearchPlace = (function () {
    'use strict';

    var KEY = 'rewayaat.searchPlace';
    var HEADER = 70;
    var place = null;

    function read() {
        try { return JSON.parse(window.sessionStorage.getItem(KEY)) || {}; } catch (e) { return {}; }
    }

    function here() { return window.location.pathname + window.location.search; }

    function remember() {
        // Left again before the results were back: what was kept still holds.
        if (place) { return; }
        var places = read();
        delete places[here()];
        var entries = document.querySelectorAll('.hadith-entry[data-result-ordinal]');
        for (var i = 0; window.scrollY > 200 && i < entries.length; i++) {
            var box = entries[i].getBoundingClientRect();
            if (box.bottom > HEADER) {
                places[here()] = {
                    id: entries[i].querySelector('.hadith-card').getAttribute('data-hadith-id'),
                    ordinal: Number(entries[i].getAttribute('data-result-ordinal')) || i + 1,
                    top: Math.round(box.top)
                };
                break;
            }
        }
        // A handful of searches is all a reader goes back through.
        Object.keys(places).slice(0, -12).forEach(function (old) { delete places[old]; });
        try { window.sessionStorage.setItem(KEY, JSON.stringify(places)); } catch (e) { /* private mode */ }
    }

    var entry = window.performance && window.performance.getEntriesByType
        && window.performance.getEntriesByType('navigation')[0];
    if (entry && entry.type === 'back_forward') {
        place = read()[here()] || null;
        if (place) { window.history.scrollRestoration = 'manual'; }
    }
    window.addEventListener('pagehide', remember);

    return {
        /** The place still to be gone back to, or null. */
        pending: function () { return place; },

        forget: function () {
            place = null;
            window.history.scrollRestoration = 'auto';
        },

        /** Called once its card is drawn. Counts and the narrators' strip arrive after it and
         *  move it, so it is held in place for a moment, unless the reader moves first. */
        restore: function () {
            var wanted = place;
            var moved = false;
            this.forget();
            function stop() { moved = true; }
            ['touchstart', 'wheel', 'keydown', 'pointerdown'].forEach(function (name) {
                window.addEventListener(name, stop, {once: true, passive: true});
            });
            function settle() {
                var card = document.querySelector('[data-hadith-id="' + CSS.escape(wanted.id) + '"]');
                if (moved || !card) { return; }
                var off = card.closest('.hadith-entry').getBoundingClientRect().top - wanted.top;
                if (Math.abs(off) > 1) { window.scrollBy({top: off, behavior: 'instant'}); }
            }
            settle();
            [150, 400, 900, 1600, 2500].forEach(function (ms) { window.setTimeout(settle, ms); });
        }
    };
}());
