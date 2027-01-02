/*
 * A signed-in reader's private note on each narration, and the words of it they highlight.
 *
 * One file for both card renderers, like share-card-modal.js. Each card has a
 * [data-note-toggle] button in its row of actions and an empty [data-my-note] under the narration;
 * everything inside the latter is drawn here. On a phone the editor is a sheet over the page
 * instead, because a box inside a card is too small to write in once the keyboard is up.
 * Whoever knows about sign-in (rewayaat.js or hub-pages.js) says so through window.RWY_AUTH
 * and the rewayaat:auth event, so signed-out readers cost no request.
 *
 * What the reader is typing is mirrored to localStorage until it is saved. Signing in on
 * one device signs out the others, so a save can meet an ended session at any time.
 */
(function () {
    'use strict';

    var MAX = 20000;
    var DRAFTS = 'rewayaat_note_draft:';
    var READER = 'rewayaat_reader';   // whose browser this is now, for tabs opened before that changed
    var auth = { authenticated: false, email: '' };
    var notes = {};      // hadith id -> note, or null once we know there is none
    var editing = {};    // hadith id -> {text, base, version, preview, status, error, conflict, signedOut, busy}
    var pending = {};
    var drafted = {};    // hadith id -> the draft as this tab last wrote or read it
    var turns = {};      // hadith id -> the last change sent, so answers come back in order
    var expanded = {};   // hadith id -> a long note is shown whole
    var failed = false;
    var scanTimer = null;
    var shown = {};             // hadith id -> its note is open on the card
    var openWhenKnown = null;   // pressed before we knew whether there is a note
    var pressedEarly = null;    // or even whether they are signed in
    var resume = null;          // what they were after when they went to sign in
    var NEW_UNTIL = Date.UTC(2027, 3, 1);   // the "New" chip goes on 1 April 2027
    var USED = 'rewayaat_notes_used';
    var sheet = null;
    var closing = false;        // the Back we are about to see is our own
    var leaving = false;
    var phone = window.matchMedia('(max-width: 768px), (pointer: coarse) and (max-height: 500px)');

    function t(key, fallback) {
        var value = (window.I18N || {})[key];
        return (typeof value === 'string' && value.length) ? value : fallback;
    }

    function api(method, path, body) {
        var reader = auth.email;
        // The cookie belongs to every tab; this says which reader this page was opened for.
        var headers = { 'X-Notes-Reader': encodeURIComponent(reader) };
        if (body) { headers['Content-Type'] = 'application/json'; }
        return fetch('/v1/notes' + path, {
            method: method,
            credentials: 'same-origin',
            headers: headers,
            body: body ? JSON.stringify(body) : undefined
        }).then(function (resp) {
            return resp.json().catch(function () { return {}; }).then(function (data) {
                return { ok: resp.ok, status: resp.status, data: data };
            });
        }).catch(function () { return { ok: false, status: 0, data: {} }; }).then(function (resp) {
            if (reader !== auth.email) { return new Promise(function () {}); }   // no longer theirs to see
            if (resp.status === 403) {
                if (path !== '/lookup') { window.alert(resp.data.message); }
                startOver();
                return new Promise(function () {});
            }
            return resp;
        });
    }

    /** One change to a narration's record at a time, or a late answer would undo a newer one. */
    function change(id, method, path, body) {
        turns[id] = (turns[id] || Promise.resolve()).then(function () { return api(method, path, body); });
        return turns[id];
    }

    /** Somebody else has this browser now: take the notes down at once, then load the page as theirs. */
    function startOver() {
        leaving = true;
        window.RWY_AUTH = { authenticated: false, email: '', known: false };
        onAuth();
        window.location.reload();
    }

    function checkReader() {
        var now = null;
        try { now = localStorage.getItem(READER); } catch (e) { /* blocked */ }
        if (auth.authenticated && now !== null && now !== auth.email) { startOver(); }
    }

    /* ── Drafts ─────────────────────────────────────────────────────────── */

    function draftKey(id) { return DRAFTS + auth.email + ':' + id; }

    function readDraft(id) {
        try {
            drafted[id] = localStorage.getItem(draftKey(id));
            return JSON.parse(drafted[id]);
        } catch (e) { return null; }
    }

    function writeDraft(id) {
        var edit = editing[id];
        drafted[id] = JSON.stringify({ text: edit.text, base: edit.base, version: edit.version });
        try { localStorage.setItem(draftKey(id), drafted[id]); } catch (e) { /* full or blocked */ }
    }

    function clearDraft(id) {
        // Another tab may be writing about the same narration; what it has typed is not ours to drop.
        try {
            if (localStorage.getItem(draftKey(id)) === drafted[id]) { localStorage.removeItem(draftKey(id)); }
        } catch (e) { /* blocked */ }
    }

    /** Whether something typed here was never saved, whichever tab it was typed in. */
    function unsaved(id) {
        try {
            var draft = !editing[id] && JSON.parse(localStorage.getItem(draftKey(id)));
            return !!draft && typeof draft.text === 'string' && draft.text !== written(id);
        } catch (e) { return false; }
    }

    /** What the reader has on a narration may be highlights alone. */
    function written(id) { return notes[id] ? notes[id].body : ''; }

    /* ── Icons ──────────────────────────────────────────────────────────── */

    // Lucide (ISC licence), one line weight throughout. Drawn here because the site's icon
    // font only has solid shapes, which are heavy at the size of a toolbar.
    var ICONS = {
        lock: 'M5 11h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2ZM7 11V7a5 5 0 0 1 10 0v4',
        bold: 'M6 12h9a4 4 0 0 1 0 8H7a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h7a4 4 0 0 1 0 8',
        italic: 'M19 4h-9M14 20H5M15 4 9 20',
        heading: 'M6 12h12M6 20V4M18 20V4',
        highlight: 'm9 11-6 6v3h9l3-3M22 12l-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4',
        list: 'M3 5h.01M3 12h.01M3 19h.01M8 5h13M8 12h13M8 19h13',
        numbers: 'M11 5h10M11 12h10M11 19h10M4 4h1v5M4 9h2M6.5 20H3.4c0-1 2.6-1.925 2.6-3.5a1.5 1.5 0 0 0-2.6-1.02',
        quote: 'M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2ZM5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2Z',
        link: 'M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71',
        edit: 'M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497ZM15 5l4 4',
        trash: 'M10 11v6M14 11v6M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2',
        eye: 'M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
        down: 'm6 9 6 6 6-6',
        close: 'M18 6 6 18M6 6l12 12',
        check: 'M20 6 9 17l-5-5',
        signIn: 'M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4M10 17l5-5-5-5M15 12H3',
        undo: 'M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8M3 3v5h5',
        eraser: 'M21 21H8a2 2 0 0 1-1.42-.587l-3.994-3.999a2 2 0 0 1 0-2.828l10-10a2 2 0 0 1 2.829 0l5.999 6a2 2 0 0 1 0 2.828L12.834 21M5.082 11.09l8.828 8.828'
    };

    function svg(name) {
        return '<svg class="note-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="' + ICONS[name] + '"/></svg>';
    }

    /* ── Drawing ────────────────────────────────────────────────────────── */

    function make(tag, className, text) {
        var node = document.createElement(tag);
        if (className) { node.className = className; }
        if (text) { node.textContent = text; }
        return node;
    }

    function button(name, label, className, onClick) {
        var node = make('button', 'my-note__btn' + (className ? ' ' + className : ''));
        node.type = 'button';
        node.innerHTML = svg(name);
        node.appendChild(make('span', '', label));
        node.addEventListener('click', onClick);
        return node;
    }

    function each(attribute, id, fn) {
        document.querySelectorAll('[' + attribute + ']').forEach(function (node) {
            if (id === null || node.getAttribute(attribute) === id) { fn(node, node.getAttribute(attribute)); }
        });
    }

    function render(id) {
        each('data-my-note', id, function (mount, hadithId) {
            mount.textContent = '';
            mount.setAttribute('data-drawn', hadithId);
            mount.toggleAttribute('data-open', auth.authenticated && !!shown[hadithId]);
            if (!auth.authenticated) { return; }
            if (editing[hadithId] && !phone.matches) {
                drawEditor(mount, hadithId);
            } else if (written(hadithId)) {
                drawNote(mount, hadithId);
            } else if (hadithId in notes) {
                drawPrompt(mount, t('note.empty', 'Nothing written yet. A note here is private to you.'),
                    t('note.start', 'Write a note'), function () { open(hadithId); });
            } else if (failed) {
                mount.appendChild(make('p', 'my-note__lede', t('note.loadFailed', 'Could not load your notes. Reload the page to try again.')));
            }
        });
        each('data-note-toggle', id, function (tab, hadithId) {
            var has = auth.authenticated && (!!written(hadithId) || unsaved(hadithId));
            // An attribute, not a class: Vue rewrites this button's class list.
            tab.toggleAttribute('data-has-note', has);
            tab.setAttribute('aria-expanded', auth.authenticated && shown[hadithId] ? 'true' : 'false');
            tab.setAttribute('aria-label', has ? t('note.has', 'My note (written)') : t('note.mine', 'My note'));
        });
        renderSheet();
    }

    function drawPrompt(mount, text, label, onClick) {
        drawUnplaced(mount, mount.getAttribute('data-my-note'));
        mount.appendChild(make('p', 'my-note__lede', text));
        mount.appendChild(button('edit', label, 'my-note__btn--primary', onClick));
    }

    /* ── The phone's editor ─────────────────────────────────────────────── */

    function renderSheet() {
        var id = sheet && sheet.id;
        if (!id) { return; }
        if (!editing[id] || !phone.matches) { closeSheet(); return; }
        sheet.node.textContent = '';
        var reading = readingText(id);
        if (reading) {
            var details = make('details', 'my-note__hadith');
            details.open = sheet.showHadith;
            // Its first lines, so there is something to write about; a tap shows the rest.
            var summary = make('summary');
            var lines = make('span', 'my-note__lines', reading[0]);
            lines.setAttribute('dir', 'auto');
            summary.title = t('note.showHadith', 'Show the hadith');
            summary.appendChild(lines);
            summary.appendChild(make('span', 'my-note__close', t('js.showLess', 'Show less')));
            summary.insertAdjacentHTML('beforeend', svg('down'));
            details.appendChild(summary);
            reading.forEach(function (text) {
                var block = make('p', '', text);
                block.setAttribute('dir', 'auto');
                details.appendChild(block);
            });
            details.addEventListener('toggle', function () { sheet.showHadith = details.open; });
        }
        drawEditor(sheet.node, id);
        if (reading) { sheet.node.insertBefore(details, sheet.node.children[1]); }
    }

    function readingText(id) {
        var tab = null;
        each('data-note-toggle', id, function (node) { tab = tab || node; });
        var card = tab && tab.closest('.hadith-card');
        if (!card) { return null; }
        // The language of the site first.
        var order = window.I18N_LOCALE === 'ar' ? ['.hadith-arabic', '.hadith-english'] : ['.hadith-english', '.hadith-arabic'];
        var texts = order.map(function (one) { return card.querySelector(one); }).filter(Boolean).map(
            function (node) { return node.textContent.trim(); }).filter(Boolean);
        return texts.length ? texts : null;
    }

    function openSheet(id) {
        if (!sheet) {
            var node = make('div', 'my-note my-note--sheet');
            node.setAttribute('role', 'dialog');
            node.setAttribute('aria-modal', 'true');
            node.setAttribute('aria-label', t('note.mine', 'My note'));
            document.body.appendChild(node);
            document.body.classList.add('has-note-sheet');
            sheet = { node: node, showHadith: false };
            // It covers the page, so Back has to close it, not leave the narration.
            window.history.scrollRestoration = 'manual';
            window.history.pushState(Object.assign({}, window.history.state, { noteSheet: true }), '');
        }
        sheet.id = id;
        fitSheet();
    }

    function closeSheet() {
        sheet.node.remove();
        sheet = null;
        document.body.classList.remove('has-note-sheet');
        if (!leaving && window.history.state && window.history.state.noteSheet) {
            closing = true;
            window.history.back();
        }
    }

    // The page's own listeners run too, some of them first; for them this is no change of view.
    window.addEventListener('popstate', function (event) {
        if (!closing && !sheet) { return; }
        event.stopImmediatePropagation();
        window.history.scrollRestoration = 'auto';
        if (!closing) {
            // What was typed stays as a draft, and the note says so.
            var id = sheet.id;
            delete editing[id];
            render(id);
            shutIfEmpty(id);
        }
        closing = false;
    }, true);

    /** The part of the screen the keyboard has left, which only visualViewport knows. */
    function fitSheet() {
        if (!sheet || !window.visualViewport) { return; }
        sheet.node.style.top = window.visualViewport.offsetTop + 'px';
        sheet.node.style.height = window.visualViewport.height + 'px';
    }

    function head(mount) {
        var row = make('div', 'my-note__head');
        [['my-note__label', 'note', t('note.mine', 'My note')],
            ['my-note__private', 'lock', phone.matches
                ? t('note.privateShort', 'Private') : t('note.private', 'Only you can see this')]].forEach(function (part) {
            var node = make('span', part[0]);
            // The quill of the button that opens it.
            node.innerHTML = part[1] === 'note' ? '<i class="fa fa-feather-pointed" aria-hidden="true"></i>' : svg(part[1]);
            node.appendChild(make('span', '', part[2]));
            row.appendChild(node);
        });
        row.appendChild(make('span', 'my-note__spacer'));
        mount.appendChild(row);
        return row;
    }

    /** Server-rendered and sanitised HTML; each block takes the direction of its own text. */
    function setHtml(node, html) {
        node.innerHTML = html;
        // Outermost blocks only: dir=auto ignores text inside a child that has its own dir,
        // so marking the paragraph in a quote left the quote itself, and its rule, LTR.
        Array.prototype.forEach.call(node.children, function (block) {
            block.setAttribute('dir', 'auto');
        });
        // The Arabic face is drawn much smaller than the English one at the same size. A whole
        // Arabic paragraph is enlarged by CSS; a few words inside an English one need marking.
        var walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
        var texts = [];
        while (walker.nextNode()) { texts.push(walker.currentNode); }
        texts.forEach(function (text) {
            var parts = text.nodeValue.split(/(\p{Script=Arabic}[\p{Script=Arabic}\p{M}\s،؛؟]*)/u);
            if (parts.length < 2) { return; }
            text.replaceWith.apply(text, parts.map(function (part, i) {
                return i % 2 ? make('span', 'my-note__ar', part) : part;
            }));
        });
    }

    function drawNote(mount, id) {
        var row = head(mount);
        row.appendChild(icon('edit', t('note.edit', 'Edit'), function () { open(id); }));
        row.appendChild(icon('trash', t('note.delete', 'Delete'), function () { remove(id); }));
        // The button that opened it can be below the window by now.
        row.appendChild(icon('close', t('prompt.close', 'Close'), function () { shut(id); focusNote(id); }));
        var body = make('div', 'my-note__body');
        setHtml(body, notes[id].html);
        // The text itself is the obvious thing to click. Not when following a link in it, or
        // when selecting some to copy; the Edit button is there for the keyboard.
        body.title = t('note.edit', 'Edit');
        body.addEventListener('click', function (event) {
            if (event.target.closest('a') || String(window.getSelection())) { return; }
            open(id);
        });
        mount.appendChild(body);
        drawMore(mount, body, id);
        drawUnplaced(mount, id);
    }

    /** A long note is cut short, as a long narration is, with a button to see the rest. */
    function drawMore(mount, body, id) {
        var more = make('button', 'my-note__more');
        more.type = 'button';
        function show() {
            body.classList.toggle('is-whole', !!expanded[id]);
            more.textContent = expanded[id] ? t('js.showLess', 'Show less') : t('js.showMore', 'Show more');
            more.setAttribute('aria-expanded', expanded[id] ? 'true' : 'false');
        }
        more.addEventListener('click', function () {
            expanded[id] = !expanded[id];
            show();
            if (!expanded[id]) { reveal(mount); }
        });
        show();
        mount.appendChild(more);
        // Its height is only known once the tab is open, and changes with the width.
        new ResizeObserver(function () {
            if (!expanded[id] && body.clientHeight) {
                body.classList.toggle('is-long', body.scrollHeight > body.clientHeight + 2);
            }
        }).observe(body);
    }

    function icon(name, label, onClick) {
        var node = make('button', 'my-note__tool');
        node.type = 'button';
        node.title = label;
        node.setAttribute('aria-label', label);
        node.innerHTML = svg(name);
        node.addEventListener('click', onClick);
        return node;
    }

    var TOOLS = [
        ['bold', 'Bold', function (s) { return wrap(s, '**'); }],
        ['italic', 'Italic', function (s) { return wrap(s, '*'); }],
        ['highlight', 'Highlight', function (s) { return wrap(s, '=='); }],
        ['link', 'Link', link],
        ['heading', 'Heading', function (s) { return prefix(s, function () { return '## '; }); }],
        ['list', 'Bulleted list', function (s) { return prefix(s, function () { return '- '; }); }],
        ['numbers', 'Numbered list', function (s) { return prefix(s, function (i) { return (i + 1) + '. '; }); }],
        ['quote', 'Quote', function (s) { return prefix(s, function () { return '> '; }); }]
    ];

    function hint() { return t('note.hint', 'Markdown supported · Select hadith text to highlight or quote it'); }

    function drawEditor(mount, id) {
        var edit = editing[id];
        var row = head(mount);
        var asking = edit.signedOut || edit.conflict !== undefined;
        var flip = edit.preview === null
            ? button('eye', t('note.preview', 'Preview'), '', function () { showPreview(id); })
            : button('edit', t('note.edit', 'Edit'), '', function () { edit.preview = null; render(id); focusEditor(id); });

        if (edit.preview !== null) {
            var shown = make('div', 'my-note__preview');
            if (edit.preview) { setHtml(shown, edit.preview); } else { shown.textContent = t('note.previewEmpty', 'Nothing to preview yet.'); }
            mount.appendChild(shown);
        } else {
            var input = make('textarea', 'my-note__input');
            var tools = make('div', 'my-note__tools');
            TOOLS.forEach(function (tool, i) {
                // Marks on words, then shapes of a paragraph.
                if (i === 4) { tools.appendChild(make('span', 'my-note__divider')); }
                var node = icon(tool[0], t('note.tool.' + tool[0], tool[1]), function () { apply(input, tool[2]); });
                // Or the box loses focus and a phone puts its keyboard away.
                node.addEventListener('mousedown', function (event) { event.preventDefault(); });
                tools.appendChild(node);
            });
            input.value = edit.text;
            // An empty box takes the page's direction; 'auto' would make its prompt LTR.
            input.dir = edit.text ? 'auto' : '';
            input.setAttribute('aria-label', t('note.mine', 'My note'));
            input.placeholder = t('note.placeholder', 'Write your note…\nUse the buttons, or type Markdown: **bold**, - list, > quote\nThe symbols turn into formatting when you save.')
                + (mount.classList.contains('my-note--sheet')
                    ? '\n\n' + t('note.hintPhone', 'Only you can see this. To highlight, press and hold words of the hadith.') : '');
            input.addEventListener('input', function () {
                edit.text = input.value;
                if (edit.error && !asking) {
                    edit.error = false;
                    edit.status = '';
                    var told = mount.querySelector('.my-note__status');
                    told.className = 'my-note__status';
                    told.textContent = hint();
                }
                input.dir = edit.text ? 'auto' : '';
                showBoth(mount);   // it grows as it is written in
                writeDraft(id);
            });
            input.addEventListener('beforeinput', function (event) { continueList(event, input); });
            input.addEventListener('keydown', function (event) {
                if (!(event.ctrlKey || event.metaKey) || event.altKey) { return; }
                var key = event.key.toLowerCase();
                if (key === 'b') { event.preventDefault(); apply(input, TOOLS[0][2]); }
                if (key === 'i') { event.preventDefault(); apply(input, TOOLS[1][2]); }
                if (key === 'enter') { event.preventDefault(); save(id); }
            });
            // In the title row where there is width for it, above the keyboard on a phone.
            if (mount.classList.contains('my-note--sheet')) { mount.appendChild(tools); } else { row.appendChild(tools); }
            mount.appendChild(input);
        }

        var foot = make('div', 'my-note__foot');
        var status = make('span', 'my-note__status' + (edit.error ? ' is-error' : '') + (edit.status ? ' is-told' : ''),
            edit.status || hint());
        status.setAttribute('role', 'status');
        foot.appendChild(status);
        if (edit.signedOut) {
            foot.appendChild(button('signIn', t('note.signIn', 'Sign in'), 'my-note__btn--primary', signIn));
        } else if (edit.conflict !== undefined) {
            foot.appendChild(button('undo', t('note.useOther', 'Use the other version'), '', function () { settle(id, false); }));
            foot.appendChild(button('check', t('note.keepMine', 'Keep mine'), 'my-note__btn--primary', function () { settle(id, true); }));
        } else {
            // A phone's title row has the room for these; a row of their own would come out of
            // the little the keyboard has left.
            var actions = mount.classList.contains('my-note--sheet') ? row : foot;
            actions.appendChild(button('close', t('note.cancel', 'Cancel'), '', function () { cancel(id); }));
            actions.appendChild(flip);
            actions.appendChild(button('check', t('note.save', 'Save'), 'my-note__btn--primary', function () { save(id); }));
            actions.querySelectorAll('.my-note__btn').forEach(function (node) { node.disabled = !!edit.busy; });
        }
        if (asking) { row.appendChild(flip); }
        foot.querySelectorAll('button').forEach(function (node) { node.disabled = !!edit.busy; });
        mount.appendChild(foot);
        if (!mount.classList.contains('my-note--sheet')) { drawUnplaced(mount, id); }
    }

    function focus(mount) {
        var input = mount.querySelector('.my-note__input');
        if (input) {
            input.focus({ preventScroll: true });
            input.setSelectionRange(input.value.length, input.value.length);
        }
    }

    function focusEditor(id) {
        if (sheet) { focus(sheet.node); return; }
        each('data-my-note', id, function (mount) {
            if (mount.querySelector('.my-note__input')) { focus(mount); showBoth(mount); }
        });
    }

    /** After the editor closes, to the note's Edit button, or to the tab when there is no note. */
    function focusNote(id) {
        var target = null;
        each('data-my-note', id, function (mount) {
            if (written(id) && mount.offsetParent) { target = target || mount.querySelector('.my-note__head .my-note__tool'); }
        });
        each('data-note-toggle', id, function (tab) { target = target || tab; });
        if (target) { target.focus({ preventScroll: true }); }
    }

    function reveal(mount) {
        // 'nearest' does nothing when it is already in view, so the page is never yanked. Instant,
        // because the site scrolls smoothly and each key typed would cut the last scroll short.
        if (mount.offsetParent) { mount.scrollIntoView({ block: 'nearest', behavior: 'instant' }); }
    }

    /**
     * The note waits at the foot of the window over the narration, which stays where it was. Low on
     * the page that would cover the very words it is about, so there the page moves up just enough.
     * Opened from the foot of a long narration, most of it has gone by, so the page moves back.
     */
    function showBoth(mount) {
        reveal(mount);
        var card = mount.offsetParent && mount.closest('.hadith-card');
        var reading = card && card.querySelector('.hadith-reading-scroll');
        if (!reading || window.getComputedStyle(mount).position !== 'sticky') { return; }
        var top = 90;   // clear of the site's bar
        var text = reading.getBoundingClientRect();
        var note = mount.getBoundingClientRect();
        var seen = note.top - 12 - Math.max(text.top, top);
        // All of a short narration; of a long one, enough lines to know where one is.
        var wanted = window.innerHeight * 0.2;
        if (text.height < window.innerHeight * 0.4) { wanted = text.height; }
        var by = Math.min(text.top - top, wanted - seen);
        if (by > 0) { window.scrollBy({ top: by, behavior: 'instant' }); }
        if (text.top < top) {
            var back = Math.min(Math.min(text.height, window.innerHeight * 0.4) - (Math.min(text.bottom, note.top) - top),
                top - text.top, window.innerHeight - 16 - note.bottom);
            if (back > 0) { window.scrollBy({ top: -back, behavior: 'instant' }); }
        }
    }

    /** With nothing written there is nothing to keep open. */
    function shutIfEmpty(id) {
        if (!written(id)) { shut(id); }
    }

    function shut(id) {
        // What was typed stays as a draft, and is there again when it is opened.
        delete editing[id];
        delete shown[id];
        render(id);
    }

    /* ── Toolbar: each takes {text, start, end} and returns the same ────── */

    /** Puts the mark round the selection, or takes it off again. With nothing selected it opens the mark, then steps out of it. */
    function wrap(s, mark) {
        var text = s.text;
        var start = s.start;
        var end = s.end;
        var n = mark.length;
        // One asterisk is italic, two bold, three both.
        function has(run) { return n === 1 ? run % 2 === 1 : run >= 2; }
        function runBefore(where, at) { var k = 0; while (at - k > 0 && where[at - k - 1] === mark[0]) { k++; } return k; }
        function runAfter(where, at) { var k = 0; while (where[at + k] === mark[0]) { k++; } return k; }

        // A mark beside a space is not read as one, and a double click often takes the space too.
        while (start < end && /\s/.test(text[start])) { start++; }
        while (end > start && /\s/.test(text[end - 1])) { end--; }
        var picked = text.slice(start, end);
        var around = has(runBefore(text, start)) && has(runAfter(text, end));
        if (around) {
            return { text: text.slice(0, start - n) + picked + text.slice(end + n), start: start - n, end: end - n };
        }
        if (picked.length > 2 * n && has(runAfter(picked, 0)) && has(runBefore(picked, picked.length))) {
            return { text: text.slice(0, start) + picked.slice(n, -n) + text.slice(end), start: start, end: end - 2 * n };
        }
        if (!picked && has(runAfter(text, start))) {
            var line = text.slice(text.lastIndexOf('\n', start - 1) + 1, start);
            var opened = (line.match(new RegExp('\\' + mark[0] + '+', 'g')) || []).filter(function (run) { return has(run.length); }).length;
            if (opened % 2) {
                var words = text.slice(0, start).replace(/[ \t]+$/, '');
                var gap = text.slice(words.length, start);
                var at = start + n;
                return { text: words + mark + gap + text.slice(at), start: at, end: at };
            }
        }
        return {
            text: text.slice(0, start) + mark + picked + mark + text.slice(end),
            start: start + n, end: end + n
        };
    }

    function prefix(s, mark) {
        var from = s.text.lastIndexOf('\n', s.start - 1) + 1;
        var lines = s.text.slice(from, s.end).split('\n').map(function (line, i) { return mark(i) + line; }).join('\n');
        var end = from + lines.length;
        return { text: s.text.slice(0, from) + lines + s.text.slice(s.end), start: end, end: end };
    }

    function link(s) {
        var label = s.text.slice(s.start, s.end) || t('note.tool.linkText', 'link text');
        var url = s.start + label.length + 3;
        return {
            text: s.text.slice(0, s.start) + '[' + label + '](https://)' + s.text.slice(s.end),
            start: url, end: url + 8
        };
    }

    function apply(input, change) {
        var before = input.value;
        var next = change({ text: before, start: input.selectionStart, end: input.selectionEnd });
        input.focus({ preventScroll: true });
        // Replace only what differs, as typing would, so the browser's own undo still works.
        var from = 0;
        var tail = 0;
        while (from < before.length && from < next.text.length && before[from] === next.text[from]) { from++; }
        while (tail < before.length - from && tail < next.text.length - from
            && before[before.length - 1 - tail] === next.text[next.text.length - 1 - tail]) { tail++; }
        var middle = next.text.slice(from, next.text.length - tail);
        input.setSelectionRange(from, before.length - tail);
        document.execCommand(middle ? 'insertText' : 'delete', false, middle);
        if (input.value !== next.text) {
            input.value = next.text;
            input.dispatchEvent(new Event('input'));
        }
        input.setSelectionRange(next.start, next.end);
    }

    /** Enter inside a list or quote starts the next line of it; on an empty one, it ends it. */
    function continueList(event, input) {
        if (event.inputType !== 'insertLineBreak' || input.selectionStart !== input.selectionEnd) { return; }
        var at = input.selectionStart;
        var from = input.value.lastIndexOf('\n', at - 1) + 1;
        var line = /^(\s*)([-*]|>|(\d{1,3})\.) (.*)$/.exec(input.value.slice(from, at));
        if (!line) { return; }
        event.preventDefault();
        apply(input, function (s) {
            if (!line[4].trim()) {
                // A blank line, or Markdown takes what comes next as more of the quote or list.
                var gap = from ? '\n' : '';
                return { text: s.text.slice(0, from) + gap + s.text.slice(at), start: from + gap.length, end: from + gap.length };
            }
            var next = '\n' + line[1] + (line[3] ? (Number(line[3]) + 1) + '.' : line[2]) + ' ';
            return { text: s.text.slice(0, at) + next + s.text.slice(at), start: at + next.length, end: at + next.length };
        });
    }

    /* ── Actions ────────────────────────────────────────────────────────── */

    function begin(id) {
        if (!editing[id]) {
            var note = notes[id];
            var draft = readDraft(id);
            var restored = !!draft && typeof draft.text === 'string' && draft.text !== written(id);
            editing[id] = {
                text: restored ? draft.text : written(id),
                base: restored ? draft.base : written(id),
                // The version the draft began from, so an older draft meets the conflict
                // question instead of quietly replacing something newer.
                version: restored ? (draft.version || '') : (note ? note.version : ''),
                preview: null,
                status: restored ? t('note.draftRestored', 'Your unsaved draft was restored.') : ''
            };
        }
    }

    function open(id) {
        if (!(id in notes)) { return; }
        shown[id] = true;
        begin(id);
        if (phone.matches) { openSheet(id); }
        render(id);
        focusEditor(id);
    }

    function say(id, message, isError) {
        editing[id].status = message;
        editing[id].error = !!isError;
        render(id);
    }

    function lostSession(id) {
        editing[id].signedOut = true;
        say(id, t('note.signedOut', 'You have been signed out. Your text is kept in this browser.'), true);
    }

    function showPreview(id) {
        var edit = editing[id];
        if (!edit.text.trim()) { edit.preview = ''; render(id); return; }
        api('POST', '/preview', { body: edit.text }).then(function (resp) {
            if (editing[id] !== edit) { return; }
            if (resp.status === 401) { lostSession(id); return; }
            if (!resp.ok) { say(id, resp.data.message || t('sidecar.loadFailed', 'Could not load this panel.'), true); return; }
            edit.preview = resp.data.html;
            render(id);
            each('data-my-note', id, reveal);
        });
    }

    function save(id) {
        var edit = editing[id];
        if (!edit || edit.busy) { return; }
        if (!edit.text.trim()) { say(id, t('api.note.empty', 'Write something before saving.'), true); focusEditor(id); return; }
        if (edit.text.length > MAX) {
            say(id, t('note.tooLong', 'This note is too long. The limit is {0} characters.')
                .replace('{0}', MAX.toLocaleString(window.I18N_LOCALE || 'en')), true);
            focusEditor(id);
            return;
        }
        var sent = edit.text;
        writeDraft(id);
        edit.busy = true;
        edit.preview = null;
        say(id, t('note.saving', 'Saving…'), false);
        change(id, 'PUT', '', { hadithId: id, body: sent, version: edit.version }).then(function (resp) {
            edit.busy = false;
            if (editing[id] !== edit) { return; }
            if (resp.ok) {
                notes[id] = resp.data.note;
                if (edit.text === sent) {
                    delete editing[id];
                    clearDraft(id);
                    render(id);
                    each('data-my-note', id, reveal);
                    focusNote(id);
                } else {
                    // Typed on while it was saving: keep going from the saved version.
                    edit.version = resp.data.note.version;
                    edit.base = sent;
                    writeDraft(id);
                    say(id, '', false);
                    focusEditor(id);
                }
                return;
            }
            if (resp.status === 401) { lostSession(id); return; }
            var current = resp.data.current;
            if (resp.status === 409 && edit.base === (current ? current.body : '')) {
                // Only the highlights moved on; the words this was written over are the same.
                notes[id] = current || null;
                edit.version = current ? current.version : '';
                save(id);
                return;
            }
            if (resp.status === 409) { edit.conflict = resp.data.current || null; }
            say(id, resp.data.message || t('note.saveFailed', 'Could not save. Your text is kept in this browser.'), true);
            focusEditor(id);
        });
    }

    function settle(id, keepMine) {
        var edit = editing[id];
        notes[id] = edit.conflict;
        edit.version = edit.conflict ? edit.conflict.version : '';
        edit.base = written(id);
        delete edit.conflict;
        if (keepMine) { save(id); return; }
        delete editing[id];
        clearDraft(id);
        render(id);
    }

    function cancel(id) {
        if (editing[id].text !== written(id)
            && !window.confirm(t('note.discardConfirm', 'Discard your unsaved changes?'))) { return; }
        delete editing[id];
        clearDraft(id);
        render(id);
        shutIfEmpty(id);
        focusNote(id);
    }

    function remove(id) {
        if (!window.confirm(t('note.deleteConfirm', 'Delete this note? This cannot be undone.'))) { return; }
        erase(id);
    }

    function erase(id) {
        var seen = notes[id];
        change(id, 'DELETE', '?hadith_id=' + encodeURIComponent(id) + '&version=' + encodeURIComponent(seen.version)).then(function (resp) {
            if (resp.status === 409) {
                notes[id] = resp.data.current || null;
                // Only the highlights moved on: it is still the note they meant.
                if (written(id) === seen.body) { erase(id); return; }
                render(id);
                window.alert(t('note.deleteChanged', 'This note was changed somewhere else since you opened it, so it was not deleted. The newer version is shown now.'));
                return;
            }
            if (!resp.ok) {
                window.alert(resp.data.message || t('note.deleteFailed', 'Could not delete the note.'));
                return;
            }
            notes[id] = resp.data.note;   // whatever is highlighted stays
            clearDraft(id);
            render(id);
            shutIfEmpty(id);
            focusNote(id);
        });
    }

    function signIn() {
        var here = window.location.pathname + window.location.search;
        window.location.href = (window.I18N_LOCALE === 'ar' ? '/ar' : '') + '/signin.html?return=' + encodeURIComponent(here);
    }

    /* ── Highlighted words of the narration ─────────────────────────────── */

    // Painted over the text by the browser, not wrapped in tags: the search page's text is
    // Vue's to redraw, and names in a chain are links that must keep working.
    var ink = (window.CSS && CSS.highlights && window.Highlight) ? new window.Highlight() : null;
    if (ink) { CSS.highlights.set('my-highlight', ink); }
    var placed = [];      // {id, highlight, column, from, to, range}
    var unplaced = {};    // hadith id -> highlights that are not painted
    var pop = null;       // the small menu over a selection or a highlight
    var dragging = false;
    var popTimer = null;

    /** Spacing, vowel marks and tatweel are what a corrected text changes, so matching ignores them. */
    var IGNORED = /[\s\u0640\p{M}]/u;

    function letters(text) {
        return Array.prototype.filter.call(text || '', function (c) { return !IGNORED.test(c); }).join('');
    }

    /** One language's text: its letters, and where on the page each of them stands. */
    function readColumn(column) {
        var walker = document.createTreeWalker(column, NodeFilter.SHOW_TEXT);
        var read = { column: column, key: '', at: [] };
        for (var node = walker.nextNode(); node; node = walker.nextNode()) {
            var text = node.nodeValue;
            for (var i = 0; i < text.length; i++) {
                if (!IGNORED.test(text[i])) { read.key += text[i]; read.at.push([node, i]); }
            }
        }
        return read;
    }

    function rangeOf(read, from, to) {
        var first = read.at[from];
        var last = read.at[to - 1];
        var end = last[1] + 1;
        while (end < last[0].nodeValue.length && /[\u0640\p{M}]/u.test(last[0].nodeValue[end])) { end++; }
        var range = document.createRange();
        range.setStart(first[0], first[1]);
        range.setEnd(last[0], end);
        return range;
    }

    function alike(a, b) {
        var n = 0;
        while (n < a.length && n < b.length && a[n] === b[n]) { n++; }
        return n;
    }

    function reversed(text) { return text.split('').reverse().join(''); }

    var CONTEXT = 32;     // letters kept from either side of a highlight
    var EDGE = '\u0000';  // stands for the beginning or end of the text, which is context too

    /**
     * Whether words found in the text are the ones highlighted, not the same words elsewhere.
     * A correction may have touched a letter right beside them, so a run of either side found
     * nearby will do.
     */
    function belongs(read, spot, before, after) {
        if (spot.score >= Math.min(8, before.length + after.length)) { return true; }
        function near(side, text) {
            for (var i = 0; i + 8 <= side.length; i++) {
                if (text.indexOf(side.slice(i, i + 8)) >= 0) { return true; }
            }
            return false;
        }
        return near(before, reversed(read.key.slice(Math.max(0, spot.from - CONTEXT - 8), spot.from)))
            || near(after, read.key.slice(spot.to, spot.to + CONTEXT + 8));
    }

    /** Where the words are now, or null. If they occur more than once, the surroundings say which. */
    function locate(columns, highlight) {
        var words = letters(highlight.quote);
        var before = reversed(letters(highlight.prefix));
        var after = letters(highlight.suffix);
        if (before || after) {
            if (before.length < CONTEXT) { before += EDGE; }
            if (after.length < CONTEXT) { after += EDGE; }
        }
        var best = null;
        columns.forEach(function (read) {
            for (var i = words ? read.key.indexOf(words) : -1; i >= 0; i = read.key.indexOf(words, i + 1)) {
                var end = i + words.length;
                var spot = { read: read, from: i, to: end };
                spot.score = alike(reversed(read.key.slice(Math.max(0, i - CONTEXT), i)) + EDGE, before)
                    + alike(read.key.slice(end, end + CONTEXT) + EDGE, after);
                if ((!best || spot.score > best.score) && belongs(read, spot, before, after)) { best = spot; }
            }
        });
        return best;
    }

    function columnsOf(card) {
        return Array.prototype.slice.call(card.querySelectorAll('.hadith-reading-scroll .hadith-text-block'));
    }

    function paint() {
        if (ink) { ink.clear(); }
        placed = [];
        var missing = {};
        each('data-note-toggle', null, function (tab, id) {
            var mine = auth.authenticated && notes[id] ? notes[id].highlights : [];
            var card = mine.length ? tab.closest('.hadith-card') : null;
            if (!card) { return; }
            var columns = columnsOf(card).map(readColumn);
            missing[id] = mine.filter(function (highlight) {
                var spot = ink && locate(columns, highlight);
                if (!spot) { return true; }
                var range = rangeOf(spot.read, spot.from, spot.to);
                ink.add(range);
                placed.push({ id: id, highlight: highlight, column: spot.read.column, from: spot.from, to: spot.to, range: range });
                return false;
            });
        });
        var changed = Object.keys(Object.assign({}, missing, unplaced)).filter(function (id) {
            return (missing[id] || []).length !== (unplaced[id] || []).length;
        });
        unplaced = missing;
        changed.forEach(function (id) { if (!editing[id]) { render(id); } });
    }

    /** Words the text no longer has, or that this browser cannot paint. Never lost silently. */
    function drawUnplaced(mount, id) {
        var list = unplaced[id] || [];
        if (!list.length) { return; }
        var box = make('div', 'my-note__unplaced');
        box.appendChild(make('span', 'my-note__label', t('note.highlights', 'Highlighted')));
        list.forEach(function (highlight) {
            var row = make('div', 'my-note__quote');
            var words = make('span', '', highlight.quote);
            words.setAttribute('dir', 'auto');
            row.appendChild(words);
            row.appendChild(icon('close', t('note.unhighlight', 'Remove highlight'), function () { unhighlight(id, highlight.id); }));
            box.appendChild(row);
        });
        mount.appendChild(box);
    }

    /** The selected words, kept to the language the reader began in. */
    function picked() {
        var selection = window.getSelection();
        if (!auth.authenticated || !selection.rangeCount || selection.isCollapsed || !selection.anchorNode) { return null; }
        var anchor = selection.anchorNode;
        var column = (anchor.nodeType === 1 ? anchor : anchor.parentElement).closest('.hadith-reading-scroll .hadith-text-block');
        var card = column && column.closest('.hadith-card');
        var tab = card && card.querySelector('[data-note-toggle]');
        var id = tab && tab.getAttribute('data-note-toggle');
        if (!id || !(id in notes)) { return null; }
        var chosen = selection.getRangeAt(0);
        var read = readColumn(column);
        var from = -1;
        var to = -1;
        read.at.forEach(function (spot, i) {
            if (chosen.comparePoint(spot[0], spot[1]) >= 0 && chosen.comparePoint(spot[0], spot[1] + 1) <= 0
                && chosen.isPointInRange(spot[0], spot[1])) {
                if (from < 0) { from = i; }
                to = i + 1;
            }
        });
        if (from < 0) { return null; }
        var touching = placed.filter(function (one) { return one.column === column && one.from < to && one.to > from; });
        var around = touching.filter(function (one) { return one.from <= from && one.to >= to; })[0];
        if (!around) {
            touching.forEach(function (one) { from = Math.min(from, one.from); to = Math.max(to, one.to); });
        }
        return {
            id: id, existing: around && around.highlight, range: rangeOf(read, from, to), selected: true,
            prefix: read.key.slice(Math.max(0, from - CONTEXT), from), suffix: read.key.slice(to, to + CONTEXT),
            replaces: touching.map(function (one) { return one.highlight.id; })
        };
    }

    function wordsOf(range) {
        var copy = range.cloneContents();
        // The chain and the text are separate blocks with nothing between them.
        copy.querySelectorAll('.hadith-chain, p, div, br').forEach(function (node) { node.after(' '); });
        return copy.textContent.replace(/\s+/g, ' ').trim();
    }

    function showPop(target) {
        hidePop();
        var node = make('div', 'note-pop');
        node.setAttribute('role', 'toolbar');
        node.setAttribute('aria-label', t('note.highlights', 'Highlighted'));
        // Or pressing a button would drop the selection it is about.
        node.addEventListener('mousedown', function (event) { event.preventDefault(); });
        function item(name, label, act) {
            var choice = make('button', 'note-pop__btn');
            choice.type = 'button';
            choice.innerHTML = svg(name);
            choice.appendChild(make('span', '', label));
            choice.addEventListener('click', act);
            node.appendChild(choice);
        }
        if (target.existing) {
            item('eraser', t('note.unhighlight', 'Remove highlight'), function () { unhighlight(target.id, target.existing.id); });
        } else {
            item('highlight', t('note.tool.highlight', 'Highlight'), function () { highlight(target); });
        }
        item('quote', t('note.quote', 'Quote in note'), function () { quoteInNote(target); });
        document.body.appendChild(node);
        pop = { node: node, target: target };
        placePop();
    }

    function hidePop() {
        if (pop) { pop.node.remove(); pop = null; }
    }

    function placePop() {
        // On touch screens CSS keeps it at the bottom, clear of the phone's own copy menu.
        if (!pop || window.matchMedia('(pointer: coarse)').matches) { return; }
        var words = pop.target.range.getBoundingClientRect();
        var size = pop.node.getBoundingClientRect();
        var above = words.top - size.height - 8;
        pop.node.style.top = (above > 72 ? above : Math.min(words.bottom + 8, window.innerHeight - size.height - 8)) + 'px';
        pop.node.style.left = Math.max(8, Math.min(words.left + (words.width - size.width) / 2, window.innerWidth - size.width - 8)) + 'px';
    }

    function settleHighlight(id, resp) {
        if (!resp.ok) {
            window.alert(resp.data.message || t('note.highlightFailed', 'Could not save the highlight.'));
            return;
        }
        notes[id] = resp.data.note;
        paint();
    }

    function highlight(target) {
        var quote = wordsOf(target.range);
        hidePop();
        window.getSelection().removeAllRanges();
        change(target.id, 'POST', '/highlights', {
            hadithId: target.id, quote: quote, prefix: target.prefix, suffix: target.suffix, replaces: target.replaces
        }).then(function (resp) { settleHighlight(target.id, resp); });
    }

    function unhighlight(id, highlightId) {
        hidePop();
        window.getSelection().removeAllRanges();
        change(id, 'DELETE', '/highlights?hadith_id=' + encodeURIComponent(id) + '&id=' + encodeURIComponent(highlightId))
            .then(function (resp) { settleHighlight(id, resp); });
    }

    function quoteInNote(target) {
        var id = target.id;
        // Escaped, or a hadith that starts with its number would become a list.
        var quote = wordsOf(target.range).replace(/[\\`*_<=]/g, '\\$&').replace(/^(\d+)([.)])/, '$1\\$2').replace(/^[-+#>]/, '\\$&');
        hidePop();
        window.getSelection().removeAllRanges();
        begin(id);
        var edit = editing[id];
        edit.preview = null;
        edit.text = (edit.text.trim() ? edit.text.trimEnd() + '\n\n' : '') + '> ' + quote + '\n\n';
        writeDraft(id);
        open(id);
    }

    function onSelection() {
        clearTimeout(popTimer);
        popTimer = setTimeout(function () {
            if (dragging) { return; }
            var target = picked();
            if (target) { showPop(target); } else if (pop && pop.target.selected) { hidePop(); }
        }, 200);
    }

    document.addEventListener('selectionchange', onSelection);
    document.addEventListener('pointerdown', function (event) {
        if (pop && pop.node.contains(event.target)) { return; }
        dragging = event.pointerType === 'mouse';
        if (pop && !pop.target.selected) { hidePop(); }
    });
    ['pointerup', 'pointercancel'].forEach(function (name) {
        document.addEventListener(name, function () { if (dragging) { dragging = false; onSelection(); } });
    });
    document.addEventListener('click', function (event) {
        if (!placed.length || !window.getSelection().isCollapsed || event.target.closest('a, button, .verse-ref')) { return; }
        var hit = placed.filter(function (one) {
            return Array.prototype.some.call(one.range.getClientRects(), function (box) {
                return event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom;
            }) && one.column.contains(event.target);
        })[0];
        if (hit) { showPop({ id: hit.id, existing: hit.highlight, range: hit.range }); }
    });
    document.addEventListener('keydown', function (event) { if (event.key === 'Escape') { hidePop(); } });
    window.addEventListener('scroll', placePop, { passive: true, capture: true });
    window.addEventListener('resize', placePop);

    /* ── Keeping up with the page ───────────────────────────────────────── */

    function scan() {
        scanTimer = null;
        paint();
        each('data-my-note', null, function (mount, id) {
            if (id && auth.authenticated && (mount.getAttribute('data-drawn') !== id || !mount.firstChild)
                && (id in notes || editing[id] || failed)) { render(id); }
        });
        if (!auth.authenticated || failed) { return; }
        var wanted = [];
        // The tabs, not the panels: the search page draws a panel only once it is opened.
        each('data-note-toggle', null, function (tab, id) {
            if (!id) { return; }
            if (id in notes) {
                if ((!!written(id) || unsaved(id)) !== tab.hasAttribute('data-has-note')) { render(id); }
            } else if (!pending[id]) {
                pending[id] = true;
                wanted.push(id);
            }
        });
        for (var i = 0; i < wanted.length; i += 500) { load(wanted.slice(i, i + 500)); }
    }

    function load(ids) {
        api('POST', '/lookup', { hadithIds: ids }).then(function (resp) {
            ids.forEach(function (id) { delete pending[id]; });
            if (!resp.ok) { failed = true; render(null); return; }
            ids.forEach(function (id) { notes[id] = null; });
            resp.data.notes.forEach(function (note) { notes[note.hadithId] = note; });
            paint();
            ids.forEach(function (id) { render(id); });
            var asked = openWhenKnown;
            openWhenKnown = null;
            if (asked) { show(asked); }
            carryOn();
        });
    }

    function schedule() {
        if (!scanTimer) { scanTimer = setTimeout(scan, 60); }
    }

    function onAuth() {
        var next = window.RWY_AUTH || { authenticated: false, email: '' };
        if (next.email !== auth.email || next.authenticated !== auth.authenticated) {
            notes = {};
            editing = {};
            shown = {};
            pending = {};
            drafted = {};
            turns = {};
            expanded = {};
            failed = false;
            auth = next;
            hidePop();
            paint();
            render(null);
            if (auth.authenticated) { resume = window.rwySignInResume(); }
        }
        if (window.RWY_AUTH && pressedEarly) {
            var early = pressedEarly;
            pressedEarly = null;
            press(early);
        }
        if (next.known) { try { localStorage.setItem(READER, next.email); } catch (e) { /* blocked */ } }
        schedule();
    }

    /** The written note, or straight to writing when there is none or some of it was never saved. */
    function show(id, byKey) {
        if (failed) { shown[id] = true; render(id); each('data-my-note', id, reveal); return; }
        if (!(id in notes)) { openWhenKnown = id; return; }
        try { localStorage.setItem(USED, '1'); } catch (e) { /* blocked */ }
        showChip();
        if (!written(id) || unsaved(id)) { open(id); return; }
        shown[id] = true;
        render(id);
        each('data-my-note', id, showBoth);
        // The keyboard would otherwise be left behind on the button.
        if (byKey) { focusNote(id); }
    }

    function press(id, button, byKey) {
        if (!window.RWY_AUTH) { pressedEarly = id; return; }
        if (!auth.authenticated) {
            window.rwySignInPrompt(t('note.signInFirst', 'Sign in to write notes on hadith and see the ones you have written. Only you can see them.'),
                { id: id, what: 'note' }, button);
            return;
        }
        if (shown[id]) { shut(id); } else { show(id, byKey); }
    }

    document.addEventListener('click', function (event) {
        var button = event.target.closest('[data-note-toggle]');
        if (button) { press(button.getAttribute('data-note-toggle'), button, event.detail === 0); }
    });

    /** Until the date above, or until this reader has opened a note. */
    function showChip() {
        var used = false;
        try { used = !!localStorage.getItem(USED); } catch (e) { /* blocked */ }
        document.documentElement.classList.toggle('notes-are-new', !used && Date.now() < NEW_UNTIL);
    }
    showChip();

    /** Back from signing in: to the narration they were on, with what they asked for open. */
    function carryOn() {
        if (!resume || !auth.authenticated || !(resume.id in notes)) { return; }
        var wanted = resume;
        var button = document.querySelector('[data-note-toggle="' + CSS.escape(wanted.id) + '"]');
        var card = button && button.closest('.hadith-card');
        if (!card) { return; }
        resume = null;
        window.scrollBy({ top: card.getBoundingClientRect().top - 90, behavior: 'instant' });
        if (wanted.what === 'note') { show(wanted.id); return; }
        var save = card.querySelector('.icon-action--save');
        if (save) { save.click(); }
    }

    phone.addEventListener('change', function () {
        Object.keys(editing).forEach(function (id, index) {
            if (phone.matches && index === 0) { openSheet(id); }
        });
        render(null);
    });
    if (window.visualViewport) {
        window.visualViewport.addEventListener('resize', fitSheet);
        window.visualViewport.addEventListener('scroll', fitSheet);
    }

    document.addEventListener('rewayaat:auth', onAuth);
    window.addEventListener('storage', function (event) { if (event.key === READER) { checkReader(); } });
    window.addEventListener('pageshow', function (event) { if (event.persisted) { checkReader(); } });
    document.addEventListener('visibilitychange', checkReader);
    onAuth();
    // The search page adds cards as it goes, and Vue may reuse one for another narration.
    new MutationObserver(schedule).observe(document.body, {
        childList: true, subtree: true, attributes: true, attributeFilter: ['data-my-note', 'data-note-toggle']
    });
}());
