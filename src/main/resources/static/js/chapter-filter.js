/*
 * The chapter page's filters (issue #170): the search page's panel, by topic and by narrator,
 * over the narrations already on the page. Nothing here asks the server anything and no pick
 * makes a URL: every option is a button, so a crawler finds nothing new to walk.
 *
 * A narration stays in view when it carries every topic picked and its chain names every
 * narrator picked - the search page's rule. The counts are the narrations still in view, so
 * an option that would empty the page is not offered; a picked one always is.
 *
 * Wide screens: two tiles side by side, closed, one open at a time. Phones (<= 768px, the
 * search page's mobileViewport): a Filter button and a bottom sheet.
 */
(function() {
    'use strict';

    var root = document.querySelector('[data-chapter-filter]');
    if (!root) {
        return;
    }

    var PHONE_MAX = 768;
    var PREVIEW_SIZE = 3;
    var VISIBLE_OPTIONS = 15;
    var VISIBLE_OPTIONS_PHONE = 5;
    var KINDS = ['topic', 'narrator'];
    var arabic = (document.documentElement.getAttribute('lang') || '').indexOf('ar') === 0;

    function copy(name) {
        return root.getAttribute('data-t-' + name) || '';
    }

    function fill(pattern, value) {
        return pattern.replace('{0}', value);
    }

    function digits(value) {
        var text = String(value);
        if (!arabic) {
            return text;
        }
        return text.replace(/[0-9]/g, function(d) {
            return String.fromCharCode(0x0660 + Number(d));
        });
    }

    /** Lower case, without diacritics or harakat, alif forms folded: for the narrator search. */
    function fold(text) {
        return String(text || '').normalize('NFD')
            .replace(/[̀-ًͯ-ٰٟـ]/g, '')
            .replace(/[آأإٱ]/g, 'ا')
            .replace(/ى/g, 'ي')
            .replace(/[ʿʾ‘’'`]/g, '')
            .toLowerCase();
    }

    function words(value) {
        return (value || '').split(/\s+/).filter(Boolean);
    }

    var entries = Array.prototype.map.call(document.querySelectorAll('.hadith-entry'), function(el) {
        return { el: el, topic: words(el.getAttribute('data-tags')),
            narrator: words(el.getAttribute('data-narrators')) };
    });
    var total = entries.length;

    var sections = {};
    KINDS.forEach(function(kind) {
        var el = root.querySelector('[data-cf-section="' + kind + '"]');
        if (!el) {
            return;
        }
        sections[kind] = {
            el: el,
            toggle: el.querySelector('[data-cf-toggle]'),
            body: el.querySelector('[data-cf-body]'),
            preview: el.querySelector('[data-cf-preview]'),
            available: el.querySelector('[data-cf-available]'),
            summary: el.querySelector('[data-cf-summary]'),
            badge: el.querySelector('[data-cf-badge]'),
            chevron: el.querySelector('[data-cf-chevron]'),
            more: el.querySelector('[data-cf-more]'),
            find: el.querySelector('[data-cf-find]'),
            options: Array.prototype.map.call(el.querySelectorAll('[data-cf-option]'), function(button) {
                var label = button.querySelector('bdi');
                return { key: button.getAttribute('data-cf-option'), button: button,
                    label: label ? label.textContent.trim() : '',
                    count: button.querySelector('[data-cf-count]'),
                    tick: button.querySelector('[data-cf-tick]') };
            })
        };
    });

    var state = {
        pins: { topic: [], narrator: [] },
        open: { topic: false, narrator: false },
        expanded: { topic: false, narrator: false },
        sheetOpen: false,
        phone: false,
        touched: false
    };

    var panel = root.querySelector('[data-cf-panel]');
    var bar = root.querySelector('[data-cf-bar]');
    var openButton = root.querySelector('[data-cf-open]');
    var backdrop = root.querySelector('[data-cf-backdrop]');
    var shown = document.querySelector('[data-cf-shown]');
    var none = document.querySelector('[data-cf-none]');

    /** Every way this chapter's chains spell each narrator, so the box finds any of them. */
    var spellings = {};
    if (sections.narrator) {
        document.querySelectorAll('.hadith-entry .chain-name[href*="/narrator/n"]').forEach(function(name) {
            var id = (/\/narrator\/(n\d+)/.exec(name.getAttribute('href')) || [])[1];
            var said = fold(name.textContent.trim());
            spellings[id] = spellings[id] || [];
            if (said && spellings[id].indexOf(said) < 0) {
                spellings[id].push(said);
            }
        });
    }

    function answersTo(option, query) {
        return [fold(option.label)].concat(spellings[option.key] || []).some(function(name) {
            return name.indexOf(query) >= 0;
        });
    }

    function labelOf(kind, key) {
        var section = sections[kind];
        if (!section) {
            return key;
        }
        for (var i = 0; i < section.options.length; i++) {
            if (section.options[i].key === key) {
                return section.options[i].label;
            }
        }
        return key;
    }

    function matches(entry) {
        return KINDS.every(function(kind) {
            return state.pins[kind].every(function(key) {
                return entry[kind].indexOf(key) >= 0;
            });
        });
    }

    function pinCount() {
        return state.pins.topic.length + state.pins.narrator.length;
    }

    function setHidden(el, hidden) {
        if (el) {
            el.hidden = !!hidden;
        }
    }

    function render() {
        var visible = entries.filter(function(entry) {
            return matches(entry);
        });
        entries.forEach(function(entry) {
            entry.el.hidden = visible.indexOf(entry) < 0;
        });

        window.chosenNarrators = state.pins.narrator.slice();
        if (window.markChosenNarrators) {
            window.markChosenNarrators(window.chosenNarrators);
        }

        var counts = { topic: {}, narrator: {} };
        visible.forEach(function(entry) {
            KINDS.forEach(function(kind) {
                entry[kind].forEach(function(key) {
                    counts[kind][key] = (counts[kind][key] || 0) + 1;
                });
            });
        });

        var limit = state.phone ? VISIBLE_OPTIONS_PHONE : VISIBLE_OPTIONS;
        Object.keys(sections).forEach(function(kind) {
            renderSection(kind, sections[kind], counts[kind], limit);
        });

        var pins = pinCount();
        setHidden(shown, pins === 0);
        if (shown) {
            shown.textContent = copy('shown').replace('{0}', digits(visible.length)).replace('{1}', digits(total));
        }
        setHidden(none, visible.length > 0);
        renderChips(pins);

        var show = root.querySelector('[data-cf-show]');
        if (show) {
            show.textContent = visible.length === 1 ? copy('show-one') : fill(copy('show-many'), digits(visible.length));
        }
        root.querySelectorAll('[data-cf-clear]').forEach(function(button) {
            setHidden(button, pins === 0);
        });
        if (none) {
            none.querySelectorAll('[data-cf-clear]').forEach(function(button) {
                button.hidden = false;
            });
        }
        var pinBadge = root.querySelector('[data-cf-pin-count]');
        setHidden(pinBadge, pins === 0);
        if (pinBadge) {
            pinBadge.textContent = digits(pins);
        }
    }

    function renderSection(kind, section, counts, limit) {
        var pins = state.pins[kind];
        var query = section.find ? fold(section.find.value.trim()) : '';
        var offered = section.options.filter(function(option) {
            return (counts[option.key] || 0) > 0 || pins.indexOf(option.key) >= 0;
        });
        var settled = offered.length <= 1 && pins.length === 0;
        var open = state.open[kind] && !settled;

        var shownCount = 0;
        section.options.forEach(function(option) {
            var pinned = pins.indexOf(option.key) >= 0;
            var count = counts[option.key] || 0;
            var isOffered = offered.indexOf(option) >= 0;
            var visible = isOffered && (query
                ? answersTo(option, query)
                : pinned || state.expanded[kind] || shownCount < limit);
            if (visible && !pinned && !query) {
                shownCount++;
            }
            option.button.hidden = !visible;
            option.button.setAttribute('aria-pressed', pinned ? 'true' : 'false');
            option.button.classList.toggle(kind === 'topic' ? 'topic-pill--active' : 'is-pinned', pinned);
            if (option.count) {
                option.count.textContent = digits(count);
            }
            setHidden(option.tick, !pinned);
        });
        var unpinnedOffered = offered.filter(function(option) {
            return pins.indexOf(option.key) < 0;
        }).length;
        if (section.more) {
            section.more.hidden = !!query || unpinnedOffered <= limit;
            section.more.textContent = state.expanded[kind] ? copy('show-fewer') : copy('show-more');
        }

        section.el.classList.toggle('is-open', open);
        section.el.classList.toggle('is-settled', settled);
        section.toggle.disabled = settled;
        section.toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        setHidden(section.chevron, settled);
        section.body.hidden = !open;

        var n = offered.length;
        section.available.textContent = n === 0 ? ''
            : n === 1 ? copy(kind === 'topic' ? 'topics-one' : 'narrators-one')
            : fill(copy(kind === 'topic' ? 'topics-many' : 'narrators-many'), digits(n));

        var summary;
        if (pins.length) {
            summary = labelOf(kind, pins[0])
                + (pins.length > 1 ? ' ' + fill(copy('and-more'), digits(pins.length - 1)) : '');
        } else if (settled) {
            summary = n === 1 ? fill(copy('only-one'), offered[0].label) : copy('none-here');
        } else {
            summary = copy(kind === 'topic' ? 'any-topic' : 'any-narrator');
        }
        section.summary.innerHTML = '';
        var bdi = document.createElement('bdi');
        bdi.textContent = summary;
        section.summary.appendChild(bdi);
        section.summary.classList.toggle('is-set', pins.length > 0);
        section.badge.hidden = pins.length === 0;
        section.badge.textContent = digits(pins.length);

        // A taste of a closed tile: its first few options, live. Wide screens only.
        var preview = section.preview;
        preview.innerHTML = '';
        var previewRows = state.phone || open || settled ? [] : offered.slice(0, PREVIEW_SIZE);
        previewRows.forEach(function(option) {
            var pinned = pins.indexOf(option.key) >= 0;
            var button = document.createElement('button');
            button.type = 'button';
            button.className = 'search-mini' + (pinned ? ' is-pinned' : '');
            button.setAttribute('aria-pressed', pinned ? 'true' : 'false');
            button.title = option.label;
            if (pinned) {
                var tick = document.createElement('i');
                tick.className = 'fa fa-check search-mini__tick';
                tick.setAttribute('aria-hidden', 'true');
                button.appendChild(tick);
            }
            var label = document.createElement('span');
            label.className = 'search-mini__label';
            var inner = document.createElement('bdi');
            inner.textContent = option.label;
            label.appendChild(inner);
            button.appendChild(label);
            var count = document.createElement('span');
            count.className = 'search-mini__count';
            count.textContent = digits(counts[option.key] || 0);
            button.appendChild(count);
            button.addEventListener('click', function() {
                toggle(kind, option.key);
            });
            preview.appendChild(button);
        });
        if (previewRows.length && offered.length > PREVIEW_SIZE) {
            var more = document.createElement('button');
            more.type = 'button';
            more.className = 'search-facet__preview-more';
            more.textContent = fill(copy('more-count'), digits(offered.length - PREVIEW_SIZE));
            more.addEventListener('click', function() {
                openSection(kind);
            });
            preview.appendChild(more);
        }
        preview.hidden = previewRows.length === 0;
    }

    function chip(kind, key, compact) {
        var label = labelOf(kind, key);
        var el = document.createElement('span');
        el.className = 'search-chip search-chip--' + kind + (compact ? ' search-chip--compact' : '');
        el.title = copy(kind) + ': ' + label;
        var svgNs = 'http://www.w3.org/2000/svg';
        var icon = document.createElementNS(svgNs, 'svg');
        icon.setAttribute('class', 'search-chip__icon');
        icon.setAttribute('aria-hidden', 'true');
        var use = document.createElementNS(svgNs, 'use');
        use.setAttribute('href', '#ico-' + kind);
        icon.appendChild(use);
        el.appendChild(icon);
        if (!compact) {
            var type = document.createElement('span');
            type.className = 'search-chip__type';
            type.textContent = copy(kind);
            el.appendChild(type);
        }
        var name = document.createElement('span');
        name.className = 'search-chip__name';
        var bdi = document.createElement('bdi');
        bdi.textContent = label;
        name.appendChild(bdi);
        el.appendChild(name);
        var remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'search-chip__remove';
        remove.setAttribute('aria-label', fill(copy('remove'), label));
        remove.innerHTML = '<span aria-hidden="true">&times;</span>';
        remove.addEventListener('click', function() {
            toggle(kind, key);
        });
        el.appendChild(remove);
        return el;
    }

    function renderChips(pins) {
        var active = root.querySelector('[data-cf-active]');
        var holder = root.querySelector('[data-cf-chips]');
        var barChips = root.querySelector('[data-cf-bar-chips]');
        var barHint = root.querySelector('[data-cf-bar-hint]');
        holder.innerHTML = '';
        barChips.innerHTML = '';
        KINDS.forEach(function(kind) {
            state.pins[kind].forEach(function(key) {
                holder.appendChild(chip(kind, key, false));
                barChips.appendChild(chip(kind, key, true));
            });
        });
        active.hidden = state.phone || pins === 0;
        barChips.hidden = pins === 0;
        barHint.hidden = pins > 0;
    }

    function toggle(kind, key) {
        var pins = state.pins[kind];
        var at = pins.indexOf(key);
        if (at >= 0) {
            pins.splice(at, 1);
        } else {
            pins.push(key);
        }
        forgetTagUrl();
        render();
    }

    function clearAll() {
        state.pins.topic = [];
        state.pins.narrator = [];
        forgetTagUrl();
        render();
    }

    /** The topic a URL's fragment asks for (#tag=prayer), or null. */
    function topicIn(hash) {
        var asked = /^#tag=(.+)$/.exec(hash || '');
        if (!asked) {
            return null;
        }
        var slug;
        try {
            slug = decodeURIComponent(asked[1].replace(/\+/g, ' '));
        } catch (e) {
            return null;
        }
        return sections.topic && sections.topic.options.some(function(option) { return option.key === slug; })
            ? slug : null;
    }

    /** A page reached by #tag= drops it once the reader changes the picks: the URL is not the view. */
    function forgetTagUrl() {
        if (state.touched) {
            return;
        }
        state.touched = true;
        if (/^#tag=/.test(window.location.hash) && window.history && window.history.replaceState) {
            window.history.replaceState(null, '', window.location.pathname + window.location.search);
        }
    }

    /** Wide screens keep one tile open, its options spread beneath the row; the sheet any number. */
    function setOpen(kind, open) {
        if (open && !state.phone) {
            KINDS.forEach(function(other) {
                state.open[other] = false;
            });
        }
        state.open[kind] = open;
    }

    function openSection(kind) {
        setOpen(kind, true);
        render();
        var section = sections[kind];
        if (section && section.find && !state.phone) {
            section.find.focus();
        }
    }

    Object.keys(sections).forEach(function(kind) {
        var section = sections[kind];
        section.toggle.addEventListener('click', function() {
            setOpen(kind, !state.open[kind]);
            render();
        });
        section.options.forEach(function(option) {
            option.button.addEventListener('click', function() {
                toggle(kind, option.key);
            });
        });
        if (section.more) {
            section.more.addEventListener('click', function() {
                state.expanded[kind] = !state.expanded[kind];
                render();
            });
        }
        if (section.find) {
            section.find.addEventListener('input', render);
        }
    });

    root.querySelectorAll('[data-cf-clear]').forEach(function(button) {
        button.addEventListener('click', clearAll);
    });
    if (none) {
        none.querySelectorAll('[data-cf-clear]').forEach(function(button) {
            button.addEventListener('click', clearAll);
        });
    }

    // A topic pill on a card links to this chapter with #tag=. Here it picks the topic instead.
    document.addEventListener('click', function(event) {
        var pill = event.target.closest && event.target.closest('.hadith-entry a.topic-pill');
        if (!pill || event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) {
            return;
        }
        var url;
        try {
            url = new URL(pill.href, window.location.href);
        } catch (e) {
            return;
        }
        var slug = topicIn(url.hash);
        if (!slug || url.pathname !== window.location.pathname) {
            return;
        }
        event.preventDefault();
        if (state.pins.topic.indexOf(slug) < 0) {
            toggle('topic', slug);
        }
        var target = state.phone ? bar : root;
        if (target && target.scrollIntoView) {
            target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    });

    // --- the phone's sheet -------------------------------------------------------------

    function focusables() {
        return Array.prototype.filter.call(panel.querySelectorAll(
            'button, input, [href], [tabindex]:not([tabindex="-1"])'), function(el) {
            return !el.disabled && el.offsetParent !== null;
        });
    }

    function openSheet() {
        state.sheetOpen = true;
        panel.classList.add('is-open');
        backdrop.hidden = false;
        document.body.classList.add('search-sheet-open');
        openButton.setAttribute('aria-expanded', 'true');
        var close = root.querySelector('[data-cf-close]');
        if (close) {
            close.focus();
        }
    }

    function closeSheet() {
        if (!state.sheetOpen) {
            return;
        }
        state.sheetOpen = false;
        panel.classList.remove('is-open');
        backdrop.hidden = true;
        document.body.classList.remove('search-sheet-open');
        openButton.setAttribute('aria-expanded', 'false');
        openButton.focus();
    }

    openButton.addEventListener('click', openSheet);
    backdrop.addEventListener('click', closeSheet);
    root.querySelectorAll('[data-cf-close], [data-cf-show]').forEach(function(button) {
        button.addEventListener('click', closeSheet);
    });
    panel.addEventListener('keydown', function(event) {
        if (!state.phone || !state.sheetOpen) {
            return;
        }
        if (event.key === 'Escape') {
            event.preventDefault();
            closeSheet();
            return;
        }
        if (event.key === 'Tab') {
            var list = focusables();
            if (!list.length) {
                return;
            }
            var first = list[0];
            var last = list[list.length - 1];
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
            }
        }
    });

    function layout() {
        var phone = window.innerWidth <= PHONE_MAX;
        if (phone === state.phone && root.hasAttribute('data-cf-ready')) {
            return;
        }
        state.phone = phone;
        if (!phone) {
            closeSheet();
            var first = KINDS.filter(function(kind) { return state.open[kind]; })[0];
            KINDS.forEach(function(kind) {
                state.open[kind] = kind === first;
            });
        }
        bar.hidden = !phone;
        panel.classList.toggle('search-filters--sheet', phone);
        if (phone) {
            panel.setAttribute('role', 'dialog');
            panel.setAttribute('aria-modal', 'true');
            panel.setAttribute('aria-labelledby', 'chapter-filters-title');
        } else {
            panel.removeAttribute('role');
            panel.removeAttribute('aria-modal');
            panel.removeAttribute('aria-labelledby');
        }
        root.querySelectorAll('[data-cf-sheet-only]').forEach(function(el) {
            el.hidden = !phone;
        });
        root.querySelectorAll('[data-cf-wide-only]').forEach(function(el) {
            el.hidden = phone;
        });
        root.setAttribute('data-cf-ready', '');
        render();
    }

    var initialTag = topicIn(window.location.hash);
    if (initialTag) {
        state.pins.topic.push(initialTag);
    }
    root.hidden = false;
    layout();
    window.addEventListener('resize', layout);
})();
