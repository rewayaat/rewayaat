/**
 * What we changed in a publisher's text, shown in the text itself.
 *
 * A card is labelled «Edited» in its corner when the hadith is not word for word the
 * publisher's. Pointing at it marks the hadith: the words we took out come back in red, struck
 * through, and the words we put in are lit green, in the English or the Arabic, wherever the
 * change was made. Leaving takes the marks off; a click keeps them until the next click.
 *
 * Each edit holds the words around it as they now stand, and is found by them. White space,
 * colons and commas are ignored, because the page breaks the text into links and verse
 * highlights, and drops the colon where the chain ends. An edit that cannot be found in exactly one place is written out in the message
 * by the label rather than marked on a guess. Only the English site draws the label.
 */
(function () {
    'use strict';

    var FIELDS = {
        english: '.hadith-text-block--primary:not(.hadith-text-block--arabic)',
        arabic: '.hadith-text-block--primary.hadith-text-block--arabic'
    };
    var SKIPPED = /[\s:,\u060C]/;
    var shown = null;
    var timer = null;

    function say(key, fallback) {
        return (window.I18N || {})['js.publisherEdits.' + key] || fallback;
    }

    function el(tag, className, text) {
        var node = document.createElement(tag);
        if (className) { node.className = className; }
        if (text) { node.textContent = text; }
        return node;
    }

    function bare(text) {
        return String(text || '').replace(/[\s:,\u060C]+/g, '');
    }

    /** Every letter of the block, without white space, colons and commas, and the text node each one sits in. */
    function lettersOf(block) {
        var letters = {text: '', at: []};
        block.querySelectorAll('.hadith-chain, .hadith-english, .hadith-arabic').forEach(function (part) {
            var walker = document.createTreeWalker(part, NodeFilter.SHOW_TEXT);
            var node;
            while ((node = walker.nextNode())) {
                for (var i = 0; i < node.nodeValue.length; i++) {
                    if (!SKIPPED.test(node.nodeValue[i])) {
                        letters.text += node.nodeValue[i];
                        letters.at.push({node: node, offset: i});
                    }
                }
            }
        });
        return letters;
    }

    function find(letters, edit) {
        var before = bare(edit.before);
        var added = bare(edit.added);
        var words = before + added + bare(edit.after);
        var at = words ? letters.text.indexOf(words) : -1;
        if (at < 0 || letters.text.indexOf(words, at + 1) >= 0) { return null; }
        var start = at + before.length;
        return start < letters.at.length || added || edit.removed ? {start: start, end: start + added.length} : null;
    }

    function mark(letters, place, edit) {
        // From the last text node back to the first, so the places still to come stay true.
        for (var i = place.end; i > place.start;) {
            var last = letters.at[i - 1];
            var first = i - 1;
            while (first > place.start && letters.at[first - 1].node === last.node) { first--; }
            var words = last.node;
            if (last.offset + 1 < words.nodeValue.length) { words.splitText(last.offset + 1); }
            if (letters.at[first].offset > 0) { words = words.splitText(letters.at[first].offset); }
            var ins = el('ins', 'edit-in');
            words.parentNode.insertBefore(ins, words);
            ins.appendChild(words);
            i = first;
            if (first === place.start && edit.removed) { remove(ins, edit); }
        }
        if (place.end === place.start && edit.removed) {
            var here = letters.at[place.start];
            if (here) {
                remove(here.offset > 0 ? here.node.splitText(here.offset) : here.node, edit);
            } else {
                var end = letters.at[letters.at.length - 1];
                remove(end.offset + 1 < end.node.nodeValue.length ? end.node.splitText(end.offset + 1) : end.node.nextSibling, edit, end.node.parentNode);
            }
        }
    }

    // The non-joiners keep an Arabic word from running its last letter into the next word.
    function remove(next, edit, parent) {
        (parent || next.parentNode).insertBefore(el('del', 'edit-out', '\u200C' + edit.removed.trim() + '\u200C'), next);
    }

    function show(chip) {
        window.clearTimeout(timer);
        if (shown && shown.chip === chip) { return; }
        hide();
        var content = (chip.closest('.hadith-card') || document).querySelector('.hadith-content');
        var scroll = content && content.querySelector('.hadith-reading-scroll');
        var edits;
        try { edits = JSON.parse(chip.getAttribute('data-edits')); } catch (e) { return; }
        if (!scroll || !Array.isArray(edits)) { return; }

        var missed = [];
        Object.keys(FIELDS).forEach(function (field) {
            var block = content.querySelector(FIELDS[field]);
            var letters = block ? lettersOf(block) : {text: '', at: []};
            var found = [];
            edits.forEach(function (edit) {
                if ((edit.field || 'english') !== field) { return; }
                var place = find(letters, edit);
                if (place) { found.push({place: place, edit: edit}); } else { missed.push(edit); }
            });
            found.sort(function (a, b) { return b.place.start - a.place.start; });
            found.forEach(function (one) { mark(letters, one.place, one.edit); });
        });

        var note = el('div', 'edit-note');
        note.setAttribute('role', 'status');
        note.appendChild(el('p', 'edit-note__title', say('title', 'Edited by the Hadith Database team')));
        note.appendChild(el('p', '', say('note', 'We edited the publisher\u2019s text of this hadith. Our changes are marked in the text:')));
        var keys = el('div', 'edit-note__keys');
        [['del', 'edit-out', 'removed', 'Red', 'removedWords', 'words we removed'],
            ['ins', 'edit-in', 'added', 'Green', 'addedWords', 'words we added']].forEach(function (key) {
            if (!edits.some(function (edit) { return edit[key[2]]; })) { return; }
            var line = el('p', 'edit-note__key');
            line.appendChild(el(key[0], key[1], say(key[2], key[3])));
            line.appendChild(document.createTextNode(' ' + say(key[4], key[5])));
            keys.appendChild(line);
        });
        note.appendChild(keys);
        missed.forEach(function (edit) {
            var line = el('p', 'edit-note__line');
            if (edit.removed) { line.appendChild(el('del', 'edit-out', edit.removed)); }
            if (edit.added) { line.appendChild(el('ins', 'edit-in', edit.added)); }
            note.appendChild(line);
        });
        // Only once it is held open: by then the label may have scrolled away.
        var close = el('button', 'edit-note__close', '\u00D7');
        close.type = 'button';
        close.setAttribute('aria-label', say('close', 'Close'));
        close.addEventListener('click', hide);
        note.appendChild(close);
        document.body.appendChild(note);
        // A folded hadith is shown whole while it is marked, or the change could be out of sight.
        content.classList.add('shows-edits');
        chip.setAttribute('aria-expanded', 'true');
        shown = {chip: chip, content: content, note: note, pinned: false};
        place();
    }

    /**
     * The message sits by the label, above the card where there is room and under the label
     * where there is not, but never over a change, which is what the reader is being sent to
     * look at: failing both it goes over the details panel. On a phone the style sheet holds
     * it to the bottom of the screen, so it stays while he scrolls to the change.
     */
    function place() {
        if (!shown || shown.note.classList.contains('is-docked')) { return; }
        var note = shown.note;
        var at = shown.chip.getBoundingClientRect();
        var panel = shown.chip.closest('.hadith-card').getBoundingClientRect();
        note.style.width = Math.min(420, panel.width - 16) + 'px';
        var wide = note.offsetWidth;
        var tall = note.offsetHeight;
        var right = Math.max(8, at.right - wide);
        var spots = [[right, at.top - 8 - tall], [right, at.bottom + 8], [panel.left + 8, at.bottom + 8]];
        var nav = document.querySelector('.navbar, header');
        var ceiling = nav ? Math.max(0, nav.getBoundingClientRect().bottom) : 0;
        var changes = [];
        shown.content.querySelectorAll('.edit-out, .edit-in').forEach(function (change) {
            changes.push.apply(changes, change.getClientRects());
        });
        var spot = spots.filter(function (s) {
            return s[1] >= ceiling && !changes.some(function (c) {
                return c.left < s[0] + wide && c.right > s[0] && c.top < s[1] + tall && c.bottom > s[1];
            });
        })[0] || spots[2];
        note.style.left = spot[0] + window.scrollX + 'px';
        note.style.top = spot[1] + window.scrollY + 'px';
    }

    function hide() {
        window.clearTimeout(timer);
        if (!shown) { return; }
        var content = shown.content;
        shown.note.remove();
        content.querySelectorAll('.hadith-reading-scroll .edit-out').forEach(function (del) {
            var parent = del.parentNode;
            del.remove();
            parent.normalize();
        });
        content.querySelectorAll('.hadith-reading-scroll .edit-in').forEach(function (ins) {
            var parent = ins.parentNode;
            while (ins.firstChild) { parent.insertBefore(ins.firstChild, ins); }
            ins.remove();
            parent.normalize();
        });
        content.classList.remove('shows-edits');
        shown.chip.setAttribute('aria-expanded', 'false');
        shown = null;
    }

    function chipOf(event) {
        return event.target instanceof Element ? event.target.closest('.edit-chip') : null;
    }

    document.addEventListener('click', function (event) {
        var chip = chipOf(event);
        if (!chip) { return; }
        if (shown && shown.chip === chip && shown.pinned) { hide(); return; }
        show(chip);
        if (!shown) { return; }
        shown.pinned = true;
        shown.note.classList.add('is-held');
        var first = shown.content.querySelector('.hadith-reading-scroll .edit-out, .hadith-reading-scroll .edit-in') || shown.note;
        var box = first.getBoundingClientRect();
        if (box.top < 90 || box.bottom > window.innerHeight - 20) {
            // The page is about to leave the label behind, so the message comes along.
            shown.note.classList.add('is-docked');
            shown.note.style.top = '';
            shown.note.style.left = shown.chip.closest('.hadith-card').getBoundingClientRect().left + 8 + 'px';
            first.scrollIntoView({block: 'center', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
        }
    });
    document.addEventListener('mouseover', function (event) {
        var chip = chipOf(event);
        if (chip && window.matchMedia('(hover: hover)').matches && !(shown && shown.pinned)) { show(chip); }
    });
    document.addEventListener('mouseout', function (event) {
        if (chipOf(event) && shown && !shown.pinned) {
            window.clearTimeout(timer);
            timer = window.setTimeout(hide, 200);
        }
    });
    window.addEventListener('resize', place);
    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && shown) { hide(); }
    });
})();
