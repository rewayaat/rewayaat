/**
 * What the commentaries say about a narration and its verses: one explanation, its first
 * lines shown and the rest behind a button, with footnotes that open where they are cited.
 *
 * Shared by the search card (rewayaat.js) and the hadith page (hub-pages.js) so the two
 * cannot drift apart. Everything drawn here is escaped; the data carries no markup.
 */
window.TafsirExplanation = (function () {
    'use strict';

    var arabic = function () { return window.I18N_LOCALE === 'ar'; };

    function text(key, fallback) {
        var value = (window.I18N || {})[key];
        return (typeof value === 'string' && value.length) ? value : fallback;
    }

    function esc(value) {
        return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) {
            return '&#' + c.charCodeAt(0) + ';';
        });
    }

    function digits(value) {
        return arabic()
            ? String(value).replace(/[0-9]/g, function (d) { return String.fromCharCode(0x0660 + Number(d)); })
            : String(value);
    }

    function field(item, name) { return item[name + (arabic() ? '_ar' : '')] || ''; }
    function lang(item) { return item[arabic() ? 'ar' : 'en'] || ''; }
    function hadithHref(id) { return (arabic() ? '/ar' : '') + '/hadith/' + encodeURIComponent(id); }

    var MENTION = {direct: 'Direct mention', indirect: 'Indirect mention', title: 'Chapter title', none: 'Not mentioned'};
    var CITED = {verse: 'Quoted under this verse', elsewhere: 'Quoted elsewhere', similar: 'Similar hadith quoted', none: 'Not found quoted'};

    function mention(item) {
        return item && item.mention ? text('tafsir.mention.' + item.mention, MENTION[item.mention] || '') : '';
    }

    /** Two facts: does the hadith mention the verse, and do the commentaries quote the hadith. */
    function labels(item) {
        if (!item || !item.cited) { return ''; }
        return '<span class="tafsir-labels">'
            + (item.mention ? '<span class="tafsir-label">' + esc(mention(item)) + '</span>' : '')
            + '<span class="tafsir-label tafsir-label--cited">'
            + esc(text('tafsir.cited.' + item.cited, CITED[item.cited] || '')) + '</span></span>';
    }

    /** One paragraph: named reports become links, [n] becomes a footnote button. */
    function paragraph(raw, links) {
        var html = esc(raw);
        links.forEach(function (link) {
            var words = esc(lang(link));
            if (words && html.indexOf(words) !== -1) {
                html = html.replace(words, function () {
                    return '<a class="tafsir-explain__report" href="' + esc(hadithHref(link.id)) + '">' + words + '</a>';
                });
            }
        });
        // The number is kept on the line of the word it follows.
        html = html.replace(/([^\s<>]*)\s*\[(\d+)\]([.,،]?)/g, function (all, word, n, stop) {
            return '<span class="tafsir-fn-hold">' + word
                + '<button type="button" class="tafsir-fn" data-tafsir-fn="' + n + '" aria-expanded="false" aria-label="'
                + esc(text('tafsir.footnote', 'Footnote')) + ' ' + digits(n) + '">' + digits(n) + '</button>' + stop + '</span>';
        });
        return '<p class="tafsir-explain__p">' + html + '</p>';
    }

    function where(src) {
        var parts = [];
        if (src.verses && src.verses.length) {
            var last = src.verses[src.verses.length - 1];
            var first = src.verses[0];
            var range = first === last || first.split(':')[0] !== last.split(':')[0]
                ? src.verses.join(', ') : first + '-' + last.split(':')[1];
            parts.push(text('tafsir.onVerse', 'on') + ' <bdi>' + digits(esc(range)) + '</bdi>');
        }
        if (src.vol) { parts.push(text('tafsir.vol', 'vol.') + ' ' + digits(esc(src.vol))); }
        if (src.page) { parts.push(text('tafsir.page', 'p.') + ' ' + digits(esc(src.page))); }
        return parts.join(arabic() ? '، ' : ', ');
    }

    function note(n) {
        var own = n.same.map(function (h) { return ['tafsir.sameReport', 'Read this report on our site', h]; })
            .concat(n.near.map(function (h) { return ['tafsir.nearReport', 'A similar report on our site', h]; }));
        return (lang(n) ? '<p class="tafsir-note__lead">' + esc(lang(n)) + '</p>' : '')
            + n.sources.map(function (s) {
                var place = where(s);
                return '<div class="tafsir-note__source"><div class="tafsir-note__cite">'
                    + esc(field(s, 'by')) + (arabic() ? '، ' : ', ')
                    + '<cite>' + esc(field(s, 'book')) + '</cite>' + (place ? (arabic() ? '، ' : ', ') + place : '')
                    + (s.url ? ' <a href="' + esc(s.url) + '" target="_blank" rel="noopener">'
                        + esc(text('tafsir.openPage', 'Open the page')) + ' <i class="fa fa-external-link-alt fa-xs" aria-hidden="true"></i></a>' : '')
                    + '</div>' + (s.words ? '<q class="tafsir-note__words" lang="ar" dir="rtl">' + esc(s.words) + '</q>' : '') + '</div>';
            }).join('')
            + own.map(function (o) {
                return '<div class="tafsir-note__own">' + esc(text(o[0], o[1])) + ': <a href="' + esc(hadithHref(o[2].id)) + '">'
                    + digits(esc(lang(o[2]))) + '</a></div>';
            }).join('');
    }

    /** The whole block, or '' for a narration that has none. */
    function html(data) {
        if (!data || !data.sections || !data.sections.length) { return ''; }
        var links = data.links || [];
        var body = data.sections.map(function (s) {
            return '<h4 class="tafsir-explain__h">' + esc(arabic() ? s.heading_ar : s.heading_en) + '</h4>'
                + (arabic() ? s.text_ar : s.text_en).split(/\n+/).filter(function (p) { return p.trim(); })
                    .map(function (p) { return paragraph(p, links); }).join('');
        }).join('');
        return '<section class="tafsir-explain">'
            + '<div class="quran-insight__label">' + esc(text('tafsir.title', 'What the commentaries say'))
            + '<span class="tafsir-explain__chip">' + esc(text('tafsir.chip', 'AI Summary')) + '</span></div>'
            + '<div class="tafsir-explain__body">' + body + '</div>'
            + '<button type="button" class="quran-insight__more-btn tafsir-explain__more" data-tafsir-more aria-expanded="false">'
            + '<span class="tafsir-explain__open">' + esc(text('tafsir.readFull', 'Read full explanation')) + '</span>'
            + '<span class="tafsir-explain__close">' + esc(text('js.showLess', 'Show less')) + '</span></button>'
            + '<details class="tafsir-explain__list"><summary>' + esc(text('tafsir.footnotes', 'Footnotes')) + ' ('
            + digits(data.notes.length) + ')</summary><ol>'
            + data.notes.map(function (n) {
                return '<li data-tafsir-note="' + n.n + '"><span class="tafsir-note__n">' + digits(n.n) + '</span><div>' + note(n) + '</div></li>';
            }).join('') + '</ol></details>'
            + (data.also && data.also.length
                ? '<details class="tafsir-explain__list"><summary>' + esc(text('tafsir.also', 'Also quoted in')) + '</summary><p>'
                  + data.also.map(function (b) { return esc(lang(b)); }).join(arabic() ? '، ' : ', ') + '</p></details>' : '')
            + '</section>';
    }

    function openBody(root, open) {
        root.classList.toggle('is-open', open);
        root.querySelector('[data-tafsir-more]').setAttribute('aria-expanded', open ? 'true' : 'false');
    }

    function closeNote(root) {
        var box = root.querySelector('.tafsir-note-box');
        if (box) { box.remove(); }
        root.querySelectorAll('.tafsir-fn.is-active').forEach(function (b) {
            b.classList.remove('is-active');
            b.setAttribute('aria-expanded', 'false');
        });
    }

    document.addEventListener('click', function (event) {
        var more = event.target.closest('[data-tafsir-more]');
        if (more) {
            var section = more.closest('.tafsir-explain');
            var opening = !section.classList.contains('is-open');
            openBody(section, opening);
            if (!opening) {
                closeNote(section);
                section.scrollIntoView({block: 'nearest'});
            }
            return;
        }
        if (event.target.closest('[data-tafsir-close]')) {
            var from = event.target.closest('.tafsir-explain');
            var back = from.querySelector('.tafsir-fn.is-active');
            closeNote(from);
            if (back) { back.focus(); }
            return;
        }
        var mark = event.target.closest('[data-tafsir-fn]');
        if (!mark) { return; }
        var root = mark.closest('.tafsir-explain');
        var again = mark.classList.contains('is-active');
        closeNote(root);
        if (again) { return; }
        var source = root.querySelector('[data-tafsir-note="' + mark.getAttribute('data-tafsir-fn') + '"]');
        if (!source) { return; }
        // The note opens under the paragraph that cites it, so nobody loses their place.
        openBody(root, true);
        var box = document.createElement('div');
        box.className = 'tafsir-note-box';
        box.setAttribute('role', 'note');
        box.innerHTML = source.innerHTML + '<button type="button" class="tafsir-note-box__close" data-tafsir-close aria-label="'
            + esc(text('tafsir.closeNote', 'Close footnote')) + '">&times;</button>';
        mark.closest('.tafsir-explain__p').insertAdjacentElement('afterend', box);
        mark.classList.add('is-active');
        mark.setAttribute('aria-expanded', 'true');
        // Under a long paragraph on a phone the note would otherwise open off screen.
        box.scrollIntoView({block: 'nearest', behavior: 'smooth'});
    });

    /** Brings the chosen verse, and the summary under it, to the top of the screen. */
    function reveal(panel) {
        // On a phone it opens as a sheet, and there is nowhere to go (card-sheet.js).
        if (window.CardSheet && window.CardSheet.inUse()) { return; }
        var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        panel.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'});
    }

    return {html: html, labels: labels, mention: mention, reveal: reveal};
}());
