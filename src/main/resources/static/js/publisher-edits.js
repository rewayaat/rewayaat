/**
 * What we changed in a publisher's translation.
 *
 * A publisher's name on a card carries an asterisk when the English under it is not word for
 * word theirs. Pointing at it, or tapping it, opens a small card with each change: the words
 * taken out in red and struck through, the words put in in green. One listener on the document
 * serves the cards the server draws and the ones search adds later.
 */
(function () {
    'use strict';

    var box = null;
    var mark = null;
    var pinned = false;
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

    function changed(tag, className, label, text) {
        var node = el(tag, className);
        node.appendChild(el('span', 'sr-only', label + ': '));
        node.appendChild(document.createTextNode(text));
        return node;
    }

    function fill(edits) {
        box.textContent = '';
        box.appendChild(el('p', 'edit-card__title', say('title', 'Changed by the Hadith Database team')));
        box.appendChild(el('p', 'edit-card__note', say('note', 'We corrected the publisher\u2019s translation here.')));
        var key = el('p', 'edit-card__key');
        key.appendChild(el('del', '', say('removed', 'Removed')));
        key.appendChild(el('ins', '', say('added', 'Added')));
        box.appendChild(key);
        var list = el('ul', 'edit-card__list');
        edits.forEach(function (edit) {
            var item = el('li');
            if (edit.before) { item.appendChild(document.createTextNode('\u2026' + edit.before + ' ')); }
            if (edit.removed) { item.appendChild(changed('del', '', say('removed', 'Removed'), edit.removed)); }
            if (edit.removed && edit.added) { item.appendChild(document.createTextNode(' ')); }
            if (edit.added) { item.appendChild(changed('ins', '', say('added', 'Added'), edit.added)); }
            if (edit.after) { item.appendChild(document.createTextNode((/^[\s.,;:!?)\u2019\u201d"']/.test(edit.after) ? '' : ' ') + edit.after + '\u2026')); }
            list.appendChild(item);
        });
        box.appendChild(list);
    }

    // Fixed to the window, because the panel the mark sits in scrolls and clips.
    function place() {
        var at = mark.getBoundingClientRect();
        var gap = 8;
        var left = Math.min(Math.max(gap, at.left - 24), window.innerWidth - box.offsetWidth - gap);
        var below = at.bottom + gap;
        var top = below + box.offsetHeight <= window.innerHeight - gap ? below : Math.max(gap, at.top - gap - box.offsetHeight);
        box.style.left = left + 'px';
        box.style.top = top + 'px';
    }

    function open(target) {
        window.clearTimeout(timer);
        if (mark === target) { return; }
        shut();
        var edits;
        try { edits = JSON.parse(target.getAttribute('data-edits')); } catch (e) { return; }
        if (!Array.isArray(edits) || !edits.length) { return; }
        if (!box) {
            box = el('div', 'edit-card');
            box.setAttribute('role', 'dialog');
            box.setAttribute('aria-label', say('title', 'Changed by the Hadith Database team'));
            box.addEventListener('mouseenter', function () { window.clearTimeout(timer); });
            box.addEventListener('mouseleave', leave);
            document.body.appendChild(box);
        }
        mark = target;
        fill(edits);
        box.classList.add('is-open');
        mark.setAttribute('aria-expanded', 'true');
        place();
    }

    function shut() {
        window.clearTimeout(timer);
        if (mark) { mark.setAttribute('aria-expanded', 'false'); }
        if (box) { box.classList.remove('is-open'); }
        mark = null;
        pinned = false;
    }

    function leave() {
        if (pinned) { return; }
        window.clearTimeout(timer);
        timer = window.setTimeout(shut, 200);
    }

    function markOf(event) {
        return event.target instanceof Element ? event.target.closest('.edit-mark') : null;
    }

    document.addEventListener('click', function (event) {
        var target = markOf(event);
        if (target) {
            var again = mark === target && pinned;
            if (again) { shut(); return; }
            open(target);
            pinned = true;
        } else if (box && !box.contains(event.target)) {
            shut();
        }
    });
    document.addEventListener('mouseover', function (event) {
        var target = markOf(event);
        if (target && window.matchMedia('(hover: hover)').matches) { open(target); }
    });
    document.addEventListener('mouseout', function (event) {
        if (markOf(event)) { leave(); }
    });
    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && mark) { var back = mark; shut(); back.focus(); }
    });
    window.addEventListener('scroll', function (event) {
        if (mark && !(box && box.contains(event.target))) { shut(); }
    }, true);
    window.addEventListener('resize', shut);
})();
