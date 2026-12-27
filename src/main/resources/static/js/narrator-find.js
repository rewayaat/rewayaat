/*
 * Teachers & students: «is this man among them?», asked by any name he is known by.
 *
 * The matching is the server's (/v1/narrators/{id}/find), the same reading of a name the main
 * search uses, so a spelling that works there works here. Listeners sit on the document
 * because narrator-tabs.js swaps this tab in without a page load.
 */
(function () {
    'use strict';

    var WAIT = 350;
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
    function who(man) {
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
        if (facts.length) {
            name.appendChild(el('span', 'finder__life', facts.join(' · ')));
        }
        return name;
    }

    // The markup of a row in the lists below, so narrator-pairs.js opens its narrations.
    function linkedRow(id, man) {
        var li = el('li', 'chains__row');
        li.appendChild(who(man));
        var books = el('span', 'chains__books');
        var sides = [];
        if (man.from) {
            sides.push(t('js.finder.from', 'Narrates from'));
        }
        if (man.to) {
            sides.push(t('js.finder.to', 'Narrated to'));
        }
        books.appendChild(el('span', 'finder__side', sides.join(' · ')));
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

    function otherRow(man, alone) {
        var li = el('li', 'chains__row');
        var name = who(man);
        if (alone) {
            name.appendChild(el('span', 'finder__none',
                t('js.finder.noLink', 'No direct link recorded in these books')));
        }
        if (man.between) {
            name.appendChild(through(man.between));
        }
        li.appendChild(name);
        return li;
    }

    function unknownRow(row) {
        var li = el('li', 'chains__row');
        var name = el('bdi', 'chains__name', arabic() ? row.name_ar || row.name : row.name);
        li.appendChild(name);
        var side = row.side === 'from' ? t('js.finder.from', 'Narrates from') : t('js.finder.to', 'Narrated to');
        var held = (arabic() && row.books_ar && row.books_ar.length ? row.books_ar : row.books) || [];
        li.appendChild(el('span', 'chains__books', [side].concat(held).join(' · ')));
        return li;
    }

    function section(box, label, rows, draw) {
        if (!rows.length) {
            return;
        }
        if (label) {
            box.appendChild(el('p', 'finder__heading', label));
        }
        var list = el('ul', 'chains__list');
        rows.forEach(function (row) { list.appendChild(draw(row)); });
        box.appendChild(list);
    }

    function show(box, id, found) {
        box.textContent = '';
        var linked = found.linked || [];
        var others = found.others || [];
        var unknown = found.unidentified || [];
        section(box, linked.length > 1 ? t('js.finder.several', 'Several people linked here answer to this name') : '', linked, function (man) { return linkedRow(id, man); });
        if (found.more) {
            box.appendChild(el('p', 'finder__say', t('js.finder.more',
                'More people here match. Add another part of the name to narrow it down.')));
        }
        section(box, linked.length ? t('js.finder.others', 'By the same name, with no direct link recorded') : '',
            others, function (man) { return otherRow(man, !linked.length); });
        section(box, t('js.finder.unidentified', 'Names in these lists we have not identified'),
            unknown, unknownRow);
        if (!linked.length && !others.length && !unknown.length) {
            say(box, t('js.finder.nobody', 'Nobody by this name was found. Try another name or spelling.'));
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
                if (asking === mine) {
                    show(box, form.dataset.finder, found);
                }
            })
            .catch(function () {
                if (asking === mine) {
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
