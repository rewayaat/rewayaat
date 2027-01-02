/*
 * On a phone, a card's tabs open over the page instead of inside the card.
 *
 * A card is the narration first and its apparatus after. The chain, the related narrations,
 * the tafsir and the details each open as a sheet from the bottom of the screen, so the
 * reader never loses the line being read: choosing a related narration used to scroll the
 * page a thousand pixels to a box of its own. A list opens its choice in the same sheet,
 * with a way back to the list.
 *
 * Both cards are served: the one Vue draws (index.html) and the one the server draws
 * (fragments/hadith-card.html). Neither is rearranged. The panel each already has is the
 * sheet; phone.css lifts it out of the card while the card carries `data-sheet`, an
 * attribute Vue knows nothing of and so leaves alone. What fills the panel is still the
 * business of rewayaat.js and hub-pages.js.
 */
window.CardSheet = (function () {
    'use strict';

    var PHONE = window.matchMedia('(max-width: 768px)');
    // The one open sheet: {card, step, panel, opener}. `step` is 'list', 'detail' or 'more'.
    var open = null;
    var ignorePop = 0;
    var watcher = new MutationObserver(function () { if (open) { dress(); } });

    function t(key, fallback) { return (window.I18N || {})[key] || fallback; }

    function make(tag, className, text) {
        var node = document.createElement(tag);
        if (className) { node.className = className; }
        if (text) { node.textContent = text; }
        return node;
    }

    function icon(name) {
        var node = make('i', 'fa ' + name);
        node.setAttribute('aria-hidden', 'true');
        return node;
    }

    // ---- The parts every sheet has: what is behind it, and its head.

    var scrim = make('div', 'card-sheet__scrim');
    var head = make('div', 'card-sheet__head');
    var back = make('button', 'card-sheet__back');
    var title = make('h2', 'card-sheet__title');
    var shut = make('button', 'card-sheet__shut');
    var why = make('div', 'card-sheet__why');
    back.type = shut.type = 'button';
    title.id = 'card-sheet-title';
    title.tabIndex = -1;
    back.appendChild(icon('fa-angle-left'));
    back.appendChild(make('span'));
    shut.appendChild(icon('fa-xmark'));
    head.appendChild(back);
    head.appendChild(title);
    head.appendChild(shut);

    var WORDS = {
        rijal: ['sheet.rijal', 'Rijāl'],
        similar: ['sheet.related', 'Related'],
        quran: ['sheet.tafsir', 'Tafsir'],
        metadata: ['sheet.details', 'Details']
    };

    /** The tab a card is on, from the class both cards keep for it. */
    function tabOf(card) {
        var named = /hadith-card--(metadata|rijal|similar|quran)/.exec(card.className);
        return named ? named[1] : 'metadata';
    }

    function heading(card) {
        var tab = tabOf(card);
        var words = t(WORDS[tab][0], WORDS[tab][1]);
        var badge = card.querySelector('.hadith-sidecar__rail-btn.is-active .hadith-sidecar__rail-badge');
        var count = badge ? badge.textContent.trim() : '';
        return /^[\d٠-٩]+$/.test(count) ? words + ' · ' + count : words;
    }

    function panelFor(card, step) {
        return card.querySelector(step === 'detail'
            ? '.hadith-inline-context--' + tabOf(card) : '.hadith-sidecar__panel');
    }

    /** Puts the head on the sheet, and puts it back when the sheet's contents are redrawn. */
    function dress() {
        var panel = open.step === 'more' ? open.panel : panelFor(open.card, open.step);
        if (!panel) { return; }
        if (open.panel !== panel) {
            undress(open.panel);
            open.panel = panel;
        }
        var wording = open.step === 'more' ? open.wording : heading(open.card);
        if (title.textContent !== wording) { title.textContent = wording; }
        var first = panel.firstElementChild;
        if (first === head) { return; }
        watcher.disconnect();
        panel.insertBefore(head, panel.firstChild);
        if (open.step === 'detail' && why.textContent) { panel.insertBefore(why, head.nextSibling); }
        else { why.remove(); }
        panel.setAttribute('role', 'dialog');
        panel.setAttribute('aria-modal', 'true');
        panel.setAttribute('aria-labelledby', title.id);
        // The card's class and its badge are watched with the panel: the count can arrive later.
        watcher.observe(open.card, {childList: true, subtree: true, characterData: true});
    }

    function undress(panel) {
        if (!panel) { return; }
        ['role', 'aria-modal', 'aria-labelledby'].forEach(function (name) { panel.removeAttribute(name); });
    }

    // ---- Opening, going in, going back, closing.

    /* The phone's own Back closes what is open, so each step is an entry of the history. */
    function push(step) {
        window.history.scrollRestoration = 'manual';
        window.history.pushState(Object.assign({}, window.history.state, {cardSheet: step}), '');
    }

    function show(card, step, opener) {
        open = {card: card, step: step, panel: null, opener: opener, depth: 1};
        card.setAttribute('data-sheet', step);
        // A list's entries are layers of their own; this one has to let the sheet out over the page.
        if (card.parentElement) { card.parentElement.setAttribute('data-holds-sheet', ''); }
        document.body.appendChild(scrim);
        document.documentElement.classList.add('has-card-sheet');
        push(step);
    }

    function openTab(card, opener) {
        if (open) { return; }
        show(card, 'list', opener);
        back.hidden = true;
        why.textContent = '';
        settle();
    }

    /** Vue draws the panel after the click that asked for it, so the head waits for it. */
    function settle() {
        window.requestAnimationFrame(function () {
            if (!open) { return; }
            dress();
            if (!open.panel) { settle(); return; }
            open.panel.scrollTop = open.step === 'list' ? (open.listTop || 0) : 0;
            title.focus({preventScroll: true});
        });
    }

    function goIn(row) {
        open.listTop = open.panel ? open.panel.scrollTop : 0;
        open.row = row;
        open.step = 'detail';
        open.depth = 2;
        var item = row.closest('.hadith-sidecar__accordion-item') || row;
        var reason = item.querySelector('.similar-reason-text, .hadith-sidecar__list-why');
        why.textContent = '';
        if (reason) {
            why.appendChild(make('strong', '', t('sidecar.whyMatched', 'Why this matched:')));
            why.appendChild(document.createTextNode(' ' + reason.textContent.trim()
                .replace(t('sidecar.whyMatched', 'Why this matched:'), '').trim()));
        }
        back.lastChild.textContent = heading(open.card);
        back.setAttribute('aria-label', t('sheet.back', 'Back to the list') + ': ' + heading(open.card));
        back.hidden = false;
        open.card.setAttribute('data-sheet', 'detail');
        push('detail');
        settle();
    }

    function goBack() {
        open.step = 'list';
        open.depth = 1;
        back.hidden = true;
        open.card.setAttribute('data-sheet', 'list');
        var row = open.row;
        dress();
        open.panel.scrollTop = open.listTop || 0;
        if (row && row.isConnected) { row.focus({preventScroll: true}); }
    }

    function close() {
        var was = open;
        open = null;
        watcher.disconnect();
        undress(was.panel);
        head.remove();
        why.remove();
        scrim.remove();
        was.card.removeAttribute('data-sheet');
        if (was.card.parentElement) { was.card.parentElement.removeAttribute('data-holds-sheet'); }
        if (was.step === 'more') { was.panel.remove(); }
        document.documentElement.classList.remove('has-card-sheet');
        if (was.opener && was.opener.isConnected) { was.opener.focus({preventScroll: true}); }
        return was;
    }

    /** Closed from the page rather than by Back: the entries opening it made are used up. */
    function dismiss() {
        var was = close();
        ignorePop += 1;
        window.history.go(-was.depth);
    }

    // A link followed out of a sheet, and Back from it, lands on the sheet's own entry with
    // the sheet long shut: step over it, or the next Back would seem to do nothing.
    var stale = window.history.state && window.history.state.cardSheet;
    if (stale) {
        ignorePop += 1;
        window.history.go(stale === 'detail' ? -2 : -1);
    }

    // The page's own listeners run too; for them this is no change of view.
    window.addEventListener('popstate', function (event) {
        if (!ignorePop && !open) { return; }
        event.stopImmediatePropagation();
        if (ignorePop) {
            ignorePop -= 1;
        } else if (open.step === 'detail') {
            goBack();
            return;
        } else {
            close();
        }
        window.history.scrollRestoration = 'auto';
    }, true);

    // ---- The rest of a card's actions.

    /** A list of actions; each does what its button in the card does, by pressing it. */
    function openActions(card, opener, wording, actions) {
        var panel = make('div', 'card-sheet__more');
        actions.forEach(function (action) {
            var row = make('button', 'card-sheet__action');
            row.type = 'button';
            row.appendChild(icon(action.glyph));
            row.appendChild(make('span', '', action.button.textContent.trim() || action.button.getAttribute('aria-label')));
            row.addEventListener('click', function () { dismiss(); action.button.click(); });
            panel.appendChild(row);
        });
        document.body.appendChild(panel);
        show(card, 'more', opener);
        open.panel = panel;
        open.wording = wording;
        back.hidden = true;
        dress();
        title.focus({preventScroll: true});
    }

    function found(card, selector, glyph) {
        return Array.prototype.map.call(card.querySelectorAll(selector), function (button, i) {
            return {button: button, glyph: glyph ? glyph[i] : button.querySelector('i').className.replace(/^fa /, '')};
        });
    }

    /** Everything the row does not show by name. */
    function openMore(card, opener) {
        openActions(card, opener, t('card.moreTitle', 'More actions'),
            found(card, '.hadith-copy-dropdown .dropdown-item', ['fa-copy', 'fa-copy']).concat(
                found(card, '.icon-action--edit:not(.d-none), .icon-action--remove, .icon-action--report')));
    }

    function openShare(card, opener) {
        openActions(card, opener, t('card.share', 'Share hadith'),
            found(card, '.hadith-share-dropdown .dropdown-item', ['fa-link', 'fa-image']));
    }

    // Before the menu's own script, Bootstrap's or hub-pages.js's, sees the press and drops it
    // down inside the card. On the window, because Bootstrap listens on the document the same way.
    window.addEventListener('click', function (event) {
        var share = PHONE.matches && !open && event.target.closest('.hadith-card .hadith-share-trigger');
        if (!share) { return; }
        event.preventDefault();
        event.stopPropagation();
        openShare(share.closest('.hadith-card'), share);
    }, true);

    // ---- What a tap does. The cards' own handlers have run by now, or run beside this one.

    document.addEventListener('click', function (event) {
        if (open) {
            if (event.target === scrim || event.target.closest('.card-sheet__shut')) {
                dismiss();
                return;
            }
            if (event.target.closest('.card-sheet__back')) {
                window.history.back();
                return;
            }
            var row = open.step === 'list' && event.target.closest('.hadith-sidecar__list-item');
            if (row) { goIn(row); }
            return;
        }
        if (!PHONE.matches) { return; }
        var card = event.target.closest('.hadith-card');
        if (!card) { return; }
        var tab = event.target.closest('.hadith-sidecar__rail-btn');
        var more = event.target.closest('[data-card-more]');
        if (tab && !tab.disabled) { openTab(card, tab); }
        else if (more) { openMore(card, more); }
    });

    function explaining() {
        try { return !!document.querySelector('[popover]:popover-open'); }
        catch (e) { return false; }   // a browser without popovers does not know the selector
    }

    document.addEventListener('keydown', function (event) {
        // A narrator's card or a chain's explanation can be open over the sheet, and answers first.
        if (!open || document.querySelector('.narrator-preview.is-open') || explaining()) { return; }
        if (event.key === 'Escape') {
            if (open.step === 'detail') { window.history.back(); } else { dismiss(); }
        } else if (event.key === 'Tab' && open.panel) {
            var stops = Array.prototype.filter.call(
                open.panel.querySelectorAll('a[href], button:not([disabled]), summary, [tabindex="0"]'),
                function (node) { return node.offsetParent !== null; });
            var edge = event.shiftKey ? stops[0] : stops[stops.length - 1];
            if (stops.length && (document.activeElement === edge || !open.panel.contains(document.activeElement))) {
                event.preventDefault();
                (event.shiftKey ? stops[stops.length - 1] : stops[0]).focus();
            }
        }
    });

    // Turned on its side or widened past a phone, the card is whole again and needs no sheet.
    PHONE.addEventListener('change', function () { if (!PHONE.matches && open) { dismiss(); } });

    return {
        /** Whether the cards open their tabs as sheets, in which case nothing scrolls to them. */
        inUse: function () { return PHONE.matches; }
    };
}());
