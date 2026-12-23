/*
 * A signed-in reader's private note on each narration.
 *
 * One file for both card renderers, like share-card-modal.js. Each card has a
 * [data-note-tab] button in its side panel and an empty [data-my-note] under the narration;
 * everything inside the latter is drawn here. On a phone the editor is a sheet over the page instead, because a box inside a card
 * is too small to write in once the keyboard is up. Whoever knows about sign-in (rewayaat.js or hub-pages.js) says so through
 * window.RWY_AUTH and the rewayaat:auth event, so signed-out readers cost no request.
 *
 * What the reader is typing is mirrored to localStorage until it is saved. Signing in on
 * one device signs out the others, so a save can meet an ended session at any time.
 */
(function () {
    'use strict';

    var MAX = 20000;
    var DRAFTS = 'rewayaat_note_draft:';
    var auth = { authenticated: false, email: '' };
    var notes = {};      // hadith id -> note, or null once we know there is none
    var editing = {};    // hadith id -> {text, version, preview, status, error, conflict, signedOut, busy}
    var pending = {};
    var failed = false;
    var scanTimer = null;
    var openWhenKnown = null;   // tab clicked before we knew whether there is a note
    var focusWanted = null;     // editor to focus once Vue has drawn its panel
    var sheet = null;
    var phone = window.matchMedia('(max-width: 768px), (pointer: coarse) and (max-height: 500px)');

    function t(key, fallback) {
        var value = (window.I18N || {})[key];
        return (typeof value === 'string' && value.length) ? value : fallback;
    }

    function api(method, path, body) {
        return fetch('/v1/notes' + path, {
            method: method,
            credentials: 'same-origin',
            headers: body ? { 'Content-Type': 'application/json' } : {},
            body: body ? JSON.stringify(body) : undefined
        }).then(function (resp) {
            return resp.json().catch(function () { return {}; }).then(function (data) {
                return { ok: resp.ok, status: resp.status, data: data };
            });
        }).catch(function () { return { ok: false, status: 0, data: {} }; });
    }

    /* ── Drafts ─────────────────────────────────────────────────────────── */

    function draftKey(id) { return DRAFTS + auth.email + ':' + id; }

    function readDraft(id) {
        try { return JSON.parse(localStorage.getItem(draftKey(id))); } catch (e) { return null; }
    }

    function writeDraft(id, text, version) {
        try { localStorage.setItem(draftKey(id), JSON.stringify({ text: text, version: version })); } catch (e) { /* full or blocked */ }
    }

    function clearDraft(id) {
        try { localStorage.removeItem(draftKey(id)); } catch (e) { /* blocked */ }
    }

    /* ── Drawing ────────────────────────────────────────────────────────── */

    function make(tag, className, text) {
        var node = document.createElement(tag);
        if (className) { node.className = className; }
        if (text) { node.textContent = text; }
        return node;
    }

    function button(label, className, onClick) {
        var node = make('button', 'my-note__btn' + (className ? ' ' + className : ''), label);
        node.type = 'button';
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
            if (!auth.authenticated) { return; }
            if (editing[hadithId] && !phone.matches) {
                drawEditor(mount, hadithId);
                if (focusWanted === hadithId) { focusWanted = null; focus(mount); }
            } else if (notes[hadithId]) {
                drawNote(mount, hadithId);
            } else if (hadithId in notes) {
                drawPrompt(mount, t('note.empty', 'Nothing written yet. A note here is private to you.'),
                    t('note.start', 'Write a note'), function () { open(hadithId); });
            } else if (failed) {
                mount.appendChild(make('p', 'my-note__lede', t('note.loadFailed', 'Could not load your notes. Reload the page to try again.')));
            }
        });
        each('data-note-tab', id, function (tab, hadithId) {
            var has = auth.authenticated && !!notes[hadithId];
            // An attribute, not a class: Vue rewrites this button's class list.
            tab.toggleAttribute('data-has-note', has);
            tab.setAttribute('aria-label', has ? t('note.has', 'My note (written)') : t('note.mine', 'My note'));
        });
        renderSheet();
    }

    function drawPrompt(mount, text, label, onClick) {
        mount.appendChild(make('p', 'my-note__lede', text));
        mount.appendChild(button(label, 'my-note__btn--primary', onClick));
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
            details.appendChild(make('summary', '', t('note.showHadith', 'Show the hadith')));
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
        each('data-note-tab', id, function (node) { tab = tab || node; });
        var card = tab && tab.closest('.hadith-card');
        if (!card) { return null; }
        var texts = Array.prototype.map.call(card.querySelectorAll('.hadith-english, .hadith-arabic'),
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
        }
        sheet.id = id;
        fitSheet();
    }

    function closeSheet() {
        sheet.node.remove();
        sheet = null;
        document.body.classList.remove('has-note-sheet');
    }

    /** The part of the screen the keyboard has left, which only visualViewport knows. */
    function fitSheet() {
        if (!sheet || !window.visualViewport) { return; }
        sheet.node.style.top = window.visualViewport.offsetTop + 'px';
        sheet.node.style.height = window.visualViewport.height + 'px';
    }

    function head(mount) {
        var row = make('div', 'my-note__head');
        row.appendChild(make('span', 'my-note__label', t('note.mine', 'My note')));
        row.appendChild(make('span', 'my-note__private', t('note.private', 'Only you can see this')));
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
    }

    function drawNote(mount, id) {
        head(mount);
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
        var foot = make('div', 'my-note__foot');
        foot.appendChild(button(t('note.edit', 'Edit'), '', function () { open(id); }));
        foot.appendChild(button(t('note.delete', 'Delete'), 'my-note__btn--danger', function () { remove(id); }));
        mount.appendChild(foot);
    }

    var TOOLS = [
        ['bold', 'fa-bold', 'Bold', function (s) { return wrap(s, '**'); }],
        ['italic', 'fa-italic', 'Italic', function (s) { return wrap(s, '*'); }],
        ['heading', 'fa-heading', 'Heading', function (s) { return prefix(s, '## '); }],
        ['list', 'fa-list-ul', 'List', function (s) { return prefix(s, '- '); }],
        ['quote', 'fa-quote-left', 'Quote', function (s) { return prefix(s, '> '); }],
        ['link', 'fa-link', 'Link', link]
    ];

    function drawEditor(mount, id) {
        var edit = editing[id];
        var row = head(mount);
        var tabs = make('span', 'my-note__tabs');
        var write = button(t('note.write', 'Write'), '', function () { edit.preview = null; render(id); focusEditor(id); });
        var preview = button(t('note.preview', 'Preview'), '', function () { showPreview(id); });
        write.setAttribute('aria-pressed', edit.preview === null ? 'true' : 'false');
        preview.setAttribute('aria-pressed', edit.preview === null ? 'false' : 'true');
        tabs.appendChild(write);
        tabs.appendChild(preview);
        row.appendChild(tabs);

        if (edit.preview !== null) {
            var shown = make('div', 'my-note__preview');
            if (edit.preview) { setHtml(shown, edit.preview); } else { shown.textContent = t('note.previewEmpty', 'Nothing to preview yet.'); }
            mount.appendChild(shown);
        } else {
            var input = make('textarea', 'my-note__input');
            var tools = make('div', 'my-note__tools');
            TOOLS.forEach(function (tool) {
                var label = t('note.tool.' + tool[0], tool[2]);
                var node = make('button', 'my-note__tool');
                node.type = 'button';
                node.title = label;
                node.setAttribute('aria-label', label);
                node.innerHTML = '<i class="fa ' + tool[1] + '" aria-hidden="true"></i>';
                // Or the box loses focus and a phone puts its keyboard away.
                node.addEventListener('mousedown', function (event) { event.preventDefault(); });
                node.addEventListener('click', function () { apply(input, tool[3]); });
                tools.appendChild(node);
            });
            input.value = edit.text;
            input.setAttribute('dir', 'auto');
            input.setAttribute('aria-label', t('note.mine', 'My note'));
            input.placeholder = t('note.placeholder', 'Write your note…');
            input.addEventListener('input', function () {
                edit.text = input.value;
                writeDraft(id, edit.text, edit.version);
            });
            input.addEventListener('beforeinput', function (event) { continueList(event, input); });
            input.addEventListener('keydown', function (event) {
                if (!(event.ctrlKey || event.metaKey) || event.altKey) { return; }
                var key = event.key.toLowerCase();
                if (key === 'b') { event.preventDefault(); apply(input, TOOLS[0][3]); }
                if (key === 'i') { event.preventDefault(); apply(input, TOOLS[1][3]); }
                if (key === 'enter') { event.preventDefault(); save(id); }
            });
            mount.appendChild(tools);
            mount.appendChild(input);
        }

        var foot = make('div', 'my-note__foot');
        var status = make('span', 'my-note__status' + (edit.error ? ' is-error' : ''), edit.status);
        status.setAttribute('role', 'status');
        foot.appendChild(status);
        if (edit.signedOut) {
            foot.appendChild(button(t('note.signIn', 'Sign in'), 'my-note__btn--primary', signIn));
        } else if (edit.conflict !== undefined) {
            foot.appendChild(button(t('note.useOther', 'Use the other version'), '', function () { settle(id, false); }));
            foot.appendChild(button(t('note.keepMine', 'Keep mine'), 'my-note__btn--primary', function () { settle(id, true); }));
        } else {
            foot.appendChild(button(t('note.cancel', 'Cancel'), '', function () { cancel(id); }));
            foot.appendChild(button(t('note.save', 'Save'), 'my-note__btn--primary', function () { save(id); }));
        }
        foot.querySelectorAll('button').forEach(function (node) { node.disabled = !!edit.busy; });
        mount.appendChild(foot);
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
        focusWanted = id;
        each('data-my-note', id, function (mount) {
            if (mount.querySelector('.my-note__input')) { focusWanted = null; focus(mount); reveal(mount); }
        });
    }

    function reveal(mount) {
        // 'nearest' does nothing when it is already in view, so the page is never yanked.
        if (mount.offsetParent) { mount.scrollIntoView({ block: 'nearest' }); }
    }

    /** With nothing written there is nothing to show under the tab, so go back to Details. */
    function leaveTab(id) {
        if (notes[id]) { return; }
        each('data-note-tab', id, function (tab) {
            var first = tab.classList.contains('is-active') && tab.parentElement.querySelector('.hadith-sidecar__rail-btn');
            if (first) { first.click(); }
        });
    }

    /* ── Toolbar: each takes {text, start, end} and returns the same ────── */

    function wrap(s, mark) {
        var picked = s.text.slice(s.start, s.end);
        return {
            text: s.text.slice(0, s.start) + mark + picked + mark + s.text.slice(s.end),
            start: s.start + mark.length, end: s.end + mark.length
        };
    }

    function prefix(s, mark) {
        var from = s.text.lastIndexOf('\n', s.start - 1) + 1;
        var lines = s.text.slice(from, s.end).split('\n').map(function (line) { return mark + line; }).join('\n');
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
                return { text: s.text.slice(0, from) + s.text.slice(at), start: from, end: from };
            }
            var next = '\n' + line[1] + (line[3] ? (Number(line[3]) + 1) + '.' : line[2]) + ' ';
            return { text: s.text.slice(0, at) + next + s.text.slice(at), start: at + next.length, end: at + next.length };
        });
    }

    /* ── Actions ────────────────────────────────────────────────────────── */

    function open(id) {
        if (!(id in notes)) { return; }
        if (!editing[id]) {
            var note = notes[id];
            var draft = readDraft(id);
            var restored = !!draft && typeof draft.text === 'string' && draft.text !== (note ? note.body : '');
            editing[id] = {
                text: restored ? draft.text : (note ? note.body : ''),
                // The version the draft began from, so an older draft meets the conflict
                // question instead of quietly replacing something newer.
                version: restored ? (draft.version || '') : (note ? note.version : ''),
                preview: null,
                status: restored ? t('note.draftRestored', 'Your unsaved draft was restored.') : ''
            };
        }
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
        });
    }

    function save(id) {
        var edit = editing[id];
        if (!edit || edit.busy) { return; }
        if (!edit.text.trim()) { say(id, t('api.note.empty', 'Write something before saving.'), true); return; }
        if (edit.text.length > MAX) {
            say(id, t('note.tooLong', 'This note is too long. The limit is {0} characters.')
                .replace('{0}', MAX.toLocaleString(window.I18N_LOCALE || 'en')), true);
            return;
        }
        var sent = edit.text;
        writeDraft(id, sent, edit.version);
        edit.busy = true;
        edit.preview = null;
        say(id, t('note.saving', 'Saving…'), false);
        api('PUT', '', { hadithId: id, body: sent, version: edit.version }).then(function (resp) {
            edit.busy = false;
            if (editing[id] !== edit) { return; }
            if (resp.ok) {
                notes[id] = resp.data.note;
                if (edit.text === sent) {
                    delete editing[id];
                    clearDraft(id);
                    render(id);
                } else {
                    // Typed on while it was saving: keep going from the saved version.
                    edit.version = resp.data.note.version;
                    writeDraft(id, edit.text, edit.version);
                    say(id, '', false);
                    focusEditor(id);
                }
                return;
            }
            if (resp.status === 401) { lostSession(id); return; }
            if (resp.status === 409) { edit.conflict = resp.data.current || null; }
            say(id, resp.data.message || t('note.saveFailed', 'Could not save. Your text is kept in this browser.'), true);
        });
    }

    function settle(id, keepMine) {
        var edit = editing[id];
        notes[id] = edit.conflict;
        edit.version = edit.conflict ? edit.conflict.version : '';
        delete edit.conflict;
        if (keepMine) { save(id); return; }
        delete editing[id];
        clearDraft(id);
        render(id);
    }

    function cancel(id) {
        var saved = notes[id] ? notes[id].body : '';
        if (editing[id].text !== saved
            && !window.confirm(t('note.discardConfirm', 'Discard your unsaved changes?'))) { return; }
        delete editing[id];
        clearDraft(id);
        render(id);
        leaveTab(id);
    }

    function remove(id) {
        if (!window.confirm(t('note.deleteConfirm', 'Delete this note? This cannot be undone.'))) { return; }
        api('DELETE', '?hadith_id=' + encodeURIComponent(id)).then(function (resp) {
            if (!resp.ok) {
                window.alert(resp.data.message || t('note.deleteFailed', 'Could not delete the note.'));
                return;
            }
            notes[id] = null;
            clearDraft(id);
            render(id);
            leaveTab(id);
        });
    }

    function signIn() {
        var here = window.location.pathname + window.location.search;
        window.location.href = (window.I18N_LOCALE === 'ar' ? '/ar' : '') + '/signin.html?return=' + encodeURIComponent(here);
    }

    /* ── Keeping up with the page ───────────────────────────────────────── */

    function scan() {
        scanTimer = null;
        each('data-my-note', null, function (mount, id) {
            if (id && auth.authenticated && (mount.getAttribute('data-drawn') !== id || !mount.firstChild)
                && (id in notes || editing[id] || failed)) { render(id); }
        });
        if (!auth.authenticated || failed) { return; }
        var wanted = [];
        // The tabs, not the panels: the search page draws a panel only once it is opened.
        each('data-note-tab', null, function (tab, id) {
            if (!id) { return; }
            if (id in notes) {
                if (!!notes[id] !== tab.hasAttribute('data-has-note')) { render(id); }
            } else if (!pending[id]) {
                pending[id] = true;
                wanted.push(id);
            }
        });
        for (var i = 0; i < wanted.length; i += 500) { load(wanted.slice(i, i + 500)); }
    }

    function load(ids) {
        var reader = auth.email;
        api('POST', '/lookup', { hadithIds: ids }).then(function (resp) {
            ids.forEach(function (id) { delete pending[id]; });
            if (reader !== auth.email) { return; }
            if (!resp.ok) { failed = true; render(null); return; }
            ids.forEach(function (id) { notes[id] = null; });
            resp.data.notes.forEach(function (note) { notes[note.hadithId] = note; });
            ids.forEach(function (id) { render(id); });
            if (openWhenKnown && notes[openWhenKnown] === null) { open(openWhenKnown); }
            openWhenKnown = null;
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
            pending = {};
            failed = false;
            auth = next;
            render(null);
        }
        schedule();
    }

    // The card switches to the tab by itself. This only saves the reader a second click
    // when there is nothing to read yet and the one thing to do is write.
    document.addEventListener('click', function (event) {
        var tab = event.target.closest('[data-note-tab]');
        if (!tab || !auth.authenticated || failed) { return; }
        var id = tab.getAttribute('data-note-tab');
        if (!(id in notes)) { openWhenKnown = id; return; }
        if (notes[id] && !editing[id]) {
            setTimeout(function () { each('data-my-note', id, reveal); }, 0);
            return;
        }
        // A phone only raises its keyboard for a focus made during the tap itself. In the
        // panel it has to wait: this can run before the card has shown the tab.
        if (phone.matches) { open(id); } else { setTimeout(function () { open(id); }, 0); }
    });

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
    onAuth();
    // The search page adds cards as it goes, and Vue may reuse one for another narration.
    new MutationObserver(schedule).observe(document.body, {
        childList: true, subtree: true, attributes: true, attributeFilter: ['data-my-note', 'data-note-tab']
    });
}());
