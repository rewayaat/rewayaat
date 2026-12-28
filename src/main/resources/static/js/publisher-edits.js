/**
 * What we changed in a publisher's text, shown in the text itself.
 *
 * A publisher's name on a card carries an asterisk when the hadith under it is not word for
 * word theirs. Pointing at it marks the hadith: the words we took out come back in red, struck
 * through, and the words we put in are lit green, in the English or the Arabic, wherever the
 * change was made. Leaving takes the marks off; a click keeps them until the next click.
 *
 * Each edit holds the words around it as they now stand, and is found by them. White space,
 * colons and commas are ignored, because the page breaks the text into links and verse
 * highlights, and drops the colon where the chain ends. An edit that cannot be found in exactly one place is written out in the message above
 * the text rather than marked on a guess. Only the English site draws the asterisk.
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

    function show(asterisk) {
        window.clearTimeout(timer);
        if (shown && shown.asterisk === asterisk) { return; }
        hide();
        var content = (asterisk.closest('.hadith-card') || document).querySelector('.hadith-content');
        var scroll = content && content.querySelector('.hadith-reading-scroll');
        var edits;
        try { edits = JSON.parse(asterisk.getAttribute('data-edits')); } catch (e) { return; }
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
        note.appendChild(el('span', 'edit-note__words', say('title', 'Changed by the Hadith Database team')));
        note.appendChild(el('del', 'edit-out', say('removed', 'Removed')));
        note.appendChild(el('ins', 'edit-in', say('added', 'Added')));
        missed.forEach(function (edit) {
            var line = el('div', 'edit-note__line');
            if (edit.removed) { line.appendChild(el('del', 'edit-out', edit.removed)); }
            if (edit.added) { line.appendChild(el('ins', 'edit-in', edit.added)); }
            note.appendChild(line);
        });
        scroll.parentNode.insertBefore(note, scroll);
        // A folded hadith is shown whole while it is marked, or the change could be out of sight.
        content.classList.add('shows-edits');
        asterisk.setAttribute('aria-expanded', 'true');
        shown = {asterisk: asterisk, content: content, note: note, pinned: false};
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
        shown.asterisk.setAttribute('aria-expanded', 'false');
        shown = null;
    }

    function asteriskOf(event) {
        return event.target instanceof Element ? event.target.closest('.edit-mark') : null;
    }

    document.addEventListener('click', function (event) {
        var asterisk = asteriskOf(event);
        if (!asterisk) { return; }
        if (shown && shown.asterisk === asterisk && shown.pinned) { hide(); return; }
        show(asterisk);
        if (!shown) { return; }
        shown.pinned = true;
        var first = shown.content.querySelector('.hadith-reading-scroll .edit-out, .hadith-reading-scroll .edit-in') || shown.note;
        var box = first.getBoundingClientRect();
        if (box.top < 90 || box.bottom > window.innerHeight - 20) {
            first.scrollIntoView({block: 'center', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
        }
    });
    document.addEventListener('mouseover', function (event) {
        var asterisk = asteriskOf(event);
        if (asterisk && window.matchMedia('(hover: hover)').matches && !(shown && shown.pinned)) { show(asterisk); }
    });
    document.addEventListener('mouseout', function (event) {
        if (asteriskOf(event) && shown && !shown.pinned) {
            window.clearTimeout(timer);
            timer = window.setTimeout(hide, 200);
        }
    });
    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && shown) { hide(); }
    });
})();
