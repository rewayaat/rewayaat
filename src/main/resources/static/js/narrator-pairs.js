/*
 * Teachers & students: the narrations behind «N narrations» on a row, opened in place.
 *
 * The row's button carries the URL of /v1/narrators/{id}/with/{other}, which lists exactly
 * the narrations the count counted (the build records them per pair). They are fetched on
 * demand rather than linked, so the tab adds no crawlable URL per pair.
 */
(function () {
    'use strict';
    // Read at the click, not when the page loads: narrator-tabs.js swaps this tab in without a
    // page load, so a reader who opened the page on another tab has no strings here yet. Giving
    // up at that point left every count on the tab dead for them.
    var say = {};
    var arabic = false;
    var prefix = '';

    function readStrings() {
        var strings = document.getElementById('chains-strings');
        say = strings ? strings.dataset : {};
        arabic = say.arabic === 'true';
        prefix = say.prefix || '';
    }

    // The Arabic page writes numbers in Arabic-Indic digits, as the hadith page's own title
    // does («الكافي #١٨٧٦»).
    function digits(value) {
        var text = String(value);
        return arabic ? text.replace(/[0-9]/g, function (d) { return '٠١٢٣٤٥٦٧٨٩'[d]; }) : text;
    }

    // The citation the rest of the site uses: the book in the page's language, «#» and the
    // number, then the volume where the book has volumes.
    function cite(n) {
        var book = (arabic && n.book_ar) || n.book || '';
        var text = book + (n.number ? ' #' + digits(n.number) : '');
        if (n.volume) {
            text += ' · ' + (say.volume || '{0}').replace('{0}', digits(n.volume));
        }
        return text;
    }

    // The text with the two men of the row marked where the chain names them.
    function marked(p, text, marks) {
        var at = 0;
        (marks || []).forEach(function (m) {
            if (m[0] < at || m[1] > text.length) {
                return;
            }
            p.appendChild(document.createTextNode(text.slice(at, m[0])));
            var mark = document.createElement('mark');
            mark.className = 'chains__man';
            mark.textContent = text.slice(m[0], m[1]);
            p.appendChild(mark);
            at = m[1];
        });
        p.appendChild(document.createTextNode(text.slice(at)));
    }

    function item(n) {
        var li = document.createElement('li');
        li.className = 'chains__narration';
        var a = document.createElement('a');
        a.href = prefix + '/hadith/' + encodeURIComponent(n.id);
        a.className = 'chains__narration-ref';
        a.textContent = cite(n);
        li.appendChild(a);
        // Each page shows its own language, and the other only where a narration has no text
        // in its own.
        var useArabic = arabic ? !!n.arabic : !n.english;
        var text = useArabic ? n.arabic : n.english;
        if (text) {
            var p = document.createElement('p');
            p.className = 'chains__narration-text';
            if (useArabic) {
                p.dir = 'rtl';
                p.lang = 'ar';
            } else {
                p.dir = 'ltr';
                p.lang = 'en';
            }
            marked(p, text, useArabic ? n.marks : n.marks_en);
            li.appendChild(p);
        }
        return li;
    }

    function load(button, list, page) {
        var status = document.createElement('li');
        status.className = 'chains__narration-status';
        status.textContent = say.loading;
        if (page === 1) {
            list.textContent = '';
        }
        list.appendChild(status);
        fetch(button.dataset.pair + '?page=' + page, {headers: {'Accept': 'application/json'}})
            .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
            .then(function (data) {
                status.remove();
                (data.narrations || []).forEach(function (n) { list.appendChild(item(n)); });
                if (data.more) {
                    var li = document.createElement('li');
                    var more = document.createElement('button');
                    more.type = 'button';
                    more.className = 'chains__narration-more';
                    more.textContent = say.more;
                    more.addEventListener('click', function () {
                        li.remove();
                        load(button, list, page + 1);
                    });
                    li.appendChild(more);
                    list.appendChild(li);
                }
            })
            .catch(function () {
                status.textContent = say.failed;
                // Closing the row and opening it again tries again.
                if (page === 1) {
                    delete list.dataset.loaded;
                }
            });
    }

    document.addEventListener('click', function (event) {
        var button = event.target.closest('.chains__open');
        if (!button) {
            return;
        }
        readStrings();
        var list = button.closest('.chains__row').querySelector('.chains__narrations');
        var open = button.getAttribute('aria-expanded') === 'true';
        button.setAttribute('aria-expanded', open ? 'false' : 'true');
        list.hidden = open;
        if (!open && !list.dataset.loaded) {
            list.dataset.loaded = '1';
            load(button, list, 1);
        }
    });
})();
