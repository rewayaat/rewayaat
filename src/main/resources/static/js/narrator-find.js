/*
 * Teachers & students: the lists narrowed to a name, by any name the person is known by.
 *
 * The matching is the server's (/v1/narrators/{id}/find), the same reading of a name the main
 * search uses, so a spelling that works there works here. It says which rows to keep; the rows
 * themselves stay where the page put them. Listeners sit on the document because
 * narrator-tabs.js swaps this tab in without a page load.
 */
(function () {
    'use strict';

    var WAIT = 200;
    var timer = null;
    var asking = null;

    function t(key, fallback) {
        var value = (window.I18N || {})[key];
        return typeof value === 'string' && value.length ? value : fallback;
    }

    function arabic() {
        return window.I18N_LOCALE === 'ar';
    }

    function digits(value) {
        return arabic() ? String(value).replace(/[0-9]/g, function (d) { return '٠١٢٣٤٥٦٧٨٩'[d]; })
            : String(value);
    }

    // Arabic counts in four forms, as the server's Counts does.
    function narrations(n) {
        var form = n === 1 ? 'One' : n === 2 ? 'Two' : n % 100 >= 3 && n % 100 <= 10 ? 'Few' : '';
        return t('js.finder.narrations' + form, '{0} narrations').replace('{0}', digits(n));
    }

    function el(tag, className, text) {
        var node = document.createElement(tag);
        if (className) {
            node.className = className;
        }
        if (text) {
            node.textContent = text;
        }
        return node;
    }

    function shown(man) {
        return (arabic() ? man.display_ar || man.display_en : man.display_en || man.display_ar) || '';
    }

    function link(man) {
        var a = el('a', '', shown(man));
        a.href = (arabic() ? '/ar' : '') + '/narrator/' + encodeURIComponent(man.person_id)
            + (man.slug ? '/' + encodeURIComponent(man.slug) : '');
        return a;
    }

    // His name, the name that was asked for if it is another, and when and where he lived:
    // what tells two men called Abu Basir apart.
    function who(man, brief) {
        var name = el('div', 'chains__name finder__who');
        name.appendChild(link(man));
        var by = window.rewayaatMatchedName(man);
        if (by) {
            name.appendChild(el('span', 'finder__matched', by));
        }
        var life = man.life || {};
        var facts = ((arabic() ? life.imams_ar : life.imams) || []).slice(0, 3);
        var city = arabic() ? life.city_ar : life.city;
        if (city) {
            facts = facts.concat(city);
        }
        if (facts.length && !brief) {
            name.appendChild(el('span', 'finder__life', facts.join(' · ')));
        }
        return name;
    }

    // A link only the other man's page records, as a row of the lists it is missing from.
    function linkedRow(id, man) {
        var li = el('li', 'chains__row finder__added');
        li.appendChild(who(man, true));
        var books = el('span', 'chains__books');
        if (man.doubt) {
            books.appendChild(el('span', 'finder__doubt', t('js.finder.doubt', 'Uncertain')));
        }
        if (man.narrations) {
            var open = el('button', 'chains__here chains__open', narrations(man.narrations));
            open.type = 'button';
            open.dataset.pair = '/v1/narrators/' + encodeURIComponent(id) + '/with/'
                + encodeURIComponent(man.person_id);
            open.setAttribute('aria-expanded', 'false');
            books.appendChild(open);
        } else {
            var held = (arabic() && man.books_ar && man.books_ar.length ? man.books_ar : man.books) || [];
            books.appendChild(el('span', '', held.join(' · ')));
        }
        li.appendChild(books);
        var list = el('ol', 'chains__narrations');
        list.hidden = true;
        li.appendChild(list);
        return li;
    }

    function through(between) {
        var line = el('span', 'finder__through');
        var men = between.men || [];
        var more = between.total - men.length;
        var parts = t(more > 0 ? 'js.finder.throughMore' : 'js.finder.through',
            more > 0 ? 'Possible links through {0} and {1} more' : 'Possible links through {0}')
            .replace('{1}', digits(more)).split('{0}');
        line.appendChild(document.createTextNode(parts[0]));
        men.forEach(function (man, i) {
            if (i) {
                line.appendChild(document.createTextNode(arabic() ? '، ' : ', '));
            }
            line.appendChild(link(man));
        });
        line.appendChild(document.createTextNode(parts[1] || ''));
        return line;
    }

    function otherRow(man) {
        var li = el('li', 'chains__row');
        var name = who(man);
        name.appendChild(el('span', 'finder__none',
            t('js.finder.noLink', 'No direct link recorded in these books')));
        if (man.between) {
            name.appendChild(through(man.between));
        }
        li.appendChild(name);
        return li;
    }

    // A word as NameMatch compares it: no vowel marks, no article, one form for «ibn» and «Abu».
    function canonical(word) {
        var w = word.normalize('NFKD').replace(/[\p{M}\u0640'’‘`ʿʾʼ]/gu, '').toLowerCase()
            .replace(/ٱ/g, 'ا').replace(/[ىی]/g, 'ي').replace(/ة/g, 'ه').replace(/ک/g, 'ك');
        if (/^(al|el|ال)$/.test(w)) {
            return '';
        }
        if (/^(b|bin|ibn|bn|ben|ابن|بن)$/.test(w)) {
            return 'ibn';
        }
        if (/^(abi|aba|abu|ابا|ابي|ابو)$/.test(w)) {
            return 'abu';
        }
        return w.length > 4 && w !== 'الله' ? w.replace(/^ال/, '') : w;
    }

    function skeleton(word) {
        return word.charAt(0) + word.slice(1).replace(/[aeiouyw]|h$/g, '');
    }

    // The words of a text, each with where it stands; «Abd Allah» is one word, as «Abdullah» is.
    function words(text) {
        var out = [];
        var word = /[\p{L}\p{M}\p{Nd}'’‘`ʿʾʼ]+/gu;
        var m;
        while ((m = word.exec(text))) {
            var said = canonical(m[0]);
            var last = out[out.length - 1];
            if (said && last && /^(abd|عبد)$/.test(last.said)) {
                last.said += said;
                last.end = m.index + m[0].length;
            } else if (said) {
                out.push({said: said, at: m.index, end: m.index + m[0].length});
            }
        }
        return out;
    }

    function answers(asked, held) {
        return asked === held || asked.length > 1 && held.indexOf(asked) === 0
            || /^[a-z]{4,}$/.test(asked) && skeleton(asked).length > 2 && skeleton(asked) === skeleton(held);
    }

    function said(text) {
        return words(text).map(function (w) { return w.said; });
    }

    function notIbn(word) {
        return word !== 'ibn';
    }

    // Whether a printed name has every word asked.
    function holds(text, query) {
        var held = said(text);
        return said(query).filter(notIbn).every(function (a) {
            return held.some(function (h) { return answers(a, h); });
        });
    }

    // Why a row is here, where the name it prints does not say: the name that answered, or the
    // one the person is headed by, since the lists print some under a book's own form.
    function why(man, printed, query) {
        if (holds(printed, query)) {
            return '';
        }
        var other = window.rewayaatMatchedName(man);
        if (other || said(shown(man)).join(' ') === said(printed).join(' ')) {
            return other;
        }
        return window.rewayaatMatchedName({matched: {ar: man.display_ar, en: man.display_en, kind: 'name'}});
    }

    // The words that answered, marked. «ibn» alone is in every name, so it is marked only
    // between two words that are.
    function mark(node, query) {
        var text = node.textContent;
        var asked = said(query);
        var real = asked.filter(notIbn);
        var held = words(text);
        if (!holds(text, query)) {
            // Asked in the other script, or respelt: the name quoted answered as a whole.
            var from = text.indexOf('\u2068');
            held = from < 0 ? [] : [{said: real[0], at: from + 1, end: text.indexOf('\u2069')}];
        }
        var hits = [];
        held.forEach(function (w, i) {
            if (!real.some(function (a) { return answers(a, w.said); })) {
                return;
            }
            var last = hits[hits.length - 1];
            var joined = last && (last.word === i - 1
                || last.word === i - 2 && held[i - 1].said === 'ibn' && asked.indexOf('ibn') >= 0);
            if (joined) {
                last.end = w.end;
                last.word = i;
            } else {
                hits.push({at: w.at, end: w.end, word: i});
            }
        });
        if (!hits.length) {
            return;
        }
        var at = 0;
        node.textContent = '';
        hits.forEach(function (hit) {
            node.appendChild(document.createTextNode(text.slice(at, hit.at)));
            node.appendChild(el('mark', 'finder__hit', text.slice(hit.at, hit.end)));
            at = hit.end;
        });
        node.appendChild(document.createTextNode(text.slice(at)));
    }

    function markIn(row, query) {
        mark(row.querySelector('.finder__matched') || row.querySelector('.chains__name a'), query);
    }

    function each(root, selector, act) {
        Array.prototype.forEach.call(root.querySelectorAll(selector), act);
    }

    // The lists as the page printed them.
    function restore(view) {
        view.classList.remove('is-filtered');
        each(view, '.finder__added, .finder__empty, .chains .finder__matched, .chains__imams .finder__matched',
            function (node) { node.remove(); });
        each(view, 'mark.finder__hit', function (hit) {
            var parent = hit.parentNode;
            hit.replaceWith(document.createTextNode(hit.textContent));
            parent.normalize();
        });
        each(view, '.chains, .chains__imams, .chains__unknown, .chains__list, .chains__row',
            function (node) { node.hidden = false; });
        each(view, '[data-finder-count]', function (node) {
            node.textContent = node.dataset.finderCount;
            delete node.dataset.finderCount;
        });
        each(view, '.chains__unknown[data-finder-shut]', function (fold) {
            fold.open = false;
            delete fold.dataset.finderShut;
        });
    }

    function idOf(row) {
        var a = row.querySelector('.chains__name a');
        var m = a && /\/narrator\/([^/?#]+)/.exec(a.getAttribute('href'));
        return m && decodeURIComponent(m[1]);
    }

    function shownIn(root) {
        return root.querySelectorAll('.chains__row:not([hidden])').length;
    }

    // «23 more named…» becomes «2 of 23 more named…»; Arabic's «two men» has no figure to replace.
    function outOf(node, shown, all) {
        var text = node.dataset.finderCount = node.textContent;
        var count = t('js.finder.of', '{0} of {1}').replace('{0}', digits(shown)).replace('{1}', digits(all));
        var figure = /^\s*[\d\u0660-\u0669][\d\u0660-\u0669,٬]*/;
        node.textContent = figure.test(text) ? text.replace(figure, count) : count + ' · ' + text;
    }

    function side(part) {
        var all = part.querySelectorAll('.chains__row:not(.finder__added)').length;
        var folded = 0;
        each(part, '.chains__unknown', function (fold) {
            var rows = fold.querySelectorAll('.chains__row').length;
            var kept = shownIn(fold);
            all -= rows;
            folded += kept;
            fold.hidden = !kept;
            if (kept) {
                outOf(fold.querySelector('summary'), kept, rows);
                if (!fold.open) {
                    fold.open = true;
                    fold.dataset.finderShut = '';
                }
            }
        });
        var kept = shownIn(part);
        var count = part.querySelector('.hub-group__note');
        if (count) {
            outOf(count, kept - folded, Math.max(all, kept - folded));
        }
        if (!kept) {
            part.appendChild(el('p', 'finder__empty', t('js.finder.noneSide', 'No match here')));
        }
    }

    function show(box, id, found, query) {
        var view = box.closest('.finder').parentElement;
        restore(view);
        box.textContent = '';
        var by = {};
        found.matches.forEach(function (man) { by[man.person_id] = man; });
        var unknown = found.unidentified;
        each(view, '.chains__row', function (row) {
            var id = idOf(row);
            var name = row.querySelector('.chains__name');
            row.hidden = id ? !by[id] : unknown.indexOf(name.textContent.trim()) < 0;
            if (row.hidden) {
                return;
            }
            // Marked in the name that answered: the heading, or the one said under it.
            var other = id && why(by[id], name.textContent, query);
            if (other) {
                var line = el('span', 'finder__matched', other);
                name.appendChild(line);
                mark(line, query);
            } else {
                mark(name.querySelector('a, span') || name, query);
            }
        });
        found.linked.forEach(function (man) {
            ['from', 'to'].forEach(function (way) {
                var list = man[way] && view.querySelector('[data-side="' + way + '"] > .chains__list:not(.chains__list--family)');
                if (list) {
                    var row = linkedRow(id, man);
                    list.appendChild(row);
                    markIn(row, query);
                }
            });
        });
        view.classList.add('is-filtered');
        var lists = view.querySelector('.chains');
        var kept = shownIn(view);
        each(view, '.chains__side', side);
        each(view, '.chains__list', function (list) { list.hidden = !shownIn(list); });
        each(view, '.chains__imams', function (part) { part.hidden = !shownIn(part); });
        lists.hidden = !shownIn(lists);
        if (kept) {
            say(box, t('js.finder.matches', 'Matches: {0}').replace('{0}', digits(kept)));
            return;
        }
        // Nobody listed: where the lists stood, who the name belongs to and how far off he is.
        say(box, found.others.length ? t('js.finder.nobodyHere', 'Nobody in these lists goes by this name.')
            : t('js.finder.nobody', 'Nobody by this name was found. Try another name or spelling.'));
        if (found.others.length) {
            var others = el('ul', 'chains__list');
            found.others.forEach(function (man) {
                var row = otherRow(man);
                others.appendChild(row);
                markIn(row, query);
            });
            box.appendChild(others);
        }
    }

    function say(box, text) {
        box.textContent = '';
        box.appendChild(el('p', 'finder__say', text));
    }

    function ask(form) {
        clearTimeout(timer);
        if (asking) {
            asking.abort();
            asking = null;
        }
        var box = form.querySelector('.finder__results');
        var text = form.querySelector('.finder__input').value.trim();
        if (text.length < 2) {
            box.textContent = '';
            restore(form.parentElement);
            return;
        }
        var mine = asking = new AbortController();
        if (!box.firstChild) {
            say(box, t('js.finder.searching', 'Searching…'));
        }
        fetch('/v1/narrators/' + encodeURIComponent(form.dataset.finder) + '/find?q=' + encodeURIComponent(text),
            {signal: mine.signal, headers: {'Accept': 'application/json'}})
            .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
            .then(function (found) {
                if (asking === mine && form.isConnected) {
                    show(box, form.dataset.finder, found, text);
                }
            })
            .catch(function () {
                if (asking === mine) {
                    restore(form.parentElement);
                    say(box, t('js.finder.failed', 'The search did not go through. Try again.'));
                }
            });
    }

    function reveal() {
        document.querySelectorAll('.finder[hidden]').forEach(function (form) { form.hidden = false; });
    }

    document.addEventListener('input', function (event) {
        var form = event.target.closest && event.target.closest('.finder');
        if (form) {
            clearTimeout(timer);
            timer = setTimeout(function () { ask(form); }, WAIT);
        }
    });
    document.addEventListener('submit', function (event) {
        if (event.target.matches('.finder')) {
            event.preventDefault();
            ask(event.target);
        }
    });
    document.addEventListener('rewayaat:view-swapped', reveal);
    reveal();
})();
