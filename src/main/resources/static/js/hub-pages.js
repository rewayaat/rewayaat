/** A UI string in the page's language. See rewayaat.js. */
function t(key, fallback) {
    var table = window.I18N || {};
    var value = table[key];
    return (typeof value === 'string' && value.length) ? value : fallback;
}

/** The current language's URL for an internal path. See rewayaat.js. */
/** The sign-in page, in the language of the page sending the reader there. */
function signInUrl() {
    return localeHref('/signin.html') + '?return='
        + encodeURIComponent(window.location.pathname);
}

/**
 * A number in the digits the page is set in.
 *
 * The twin of the one in rewayaat.js. The two files are separate bundles loaded by
 * different pages — hub pages take this one, the search app the other — which is why
 * t(), escapeHtml() and localeHref() are each written twice here as well.
 */
function localeDigits(value) {
    if (value === null || value === undefined) { return value; }
    if (window.I18N_LOCALE !== 'ar') { return value; }
    return String(value).replace(/[0-9]/g, function (digit) {
        return String.fromCharCode(0x0660 + Number(digit));
    });
}

/** A record's field in the reader's language, falling back to the English. */
function localeField(record, field) {
    if (!record) { return undefined; }
    if (window.I18N_LOCALE === 'ar') {
        var arabic = record[field + '_ar'];
        if (typeof arabic === 'string' && arabic.length) { return localeDigits(arabic); }
        return localeDigits(record[field]);
    }
    return record[field];
}

function localeHref(path) {
    var prefix = (window.I18N_LOCALE === 'ar') ? '/ar' : '';
    return prefix + (path.charAt(0) === '/' ? path : '/' + path);
}

/**
 * Auth and save-to-collection for the server-rendered pages (books, book, volume,
 * chapter, hadith).
 *
 * These pages deliberately do not load rewayaat.js. That bundle is 274KB and boots the
 * home page — it runs loadQuery() on ready, and expects Vue, tom-select, swal and the
 * search DOM to exist. Pulling it in here would cost the crawl budget these pages were
 * built to earn and would run a search app on a static document.
 *
 * So this talks to the same endpoints, reuses the same element ids and CSS classes as
 * the home page nav, and stays small: a reader signed in on the search page stays
 * signed in here, sees the same chip in the same place, and saves to the same
 * collections.
 */
(function () {
    'use strict';

    var authState = { authenticated: false, user: null };

    function apiJSON(url, options) {
        var opts = options || {};
        opts.credentials = 'same-origin';
        if (opts.body && !opts.headers) {
            opts.headers = { 'Content-Type': 'application/json' };
        }
        return fetch(url, opts).then(function (resp) {
            return resp.json()
                .catch(function () { return {}; })
                .then(function (data) { return { ok: resp.ok, status: resp.status, data: data }; });
        });
    }

    function el(id) { return document.getElementById(id); }

    /* ── Nav ────────────────────────────────────────────────────────────────── */

    function applyAuthState() {
        var authed = !!authState.authenticated;
        // my-notes.js is shared with the other card renderer and has no auth state of its own.
        window.RWY_AUTH = { authenticated: authed, email: (authState.user && authState.user.email) || '', known: !!authState.known };
        document.dispatchEvent(new CustomEvent('rewayaat:auth'));
        var signIn = el('authSignInBtn');
        var shell = el('authProfileShell');
        var name = el('authProfileName');
        var initial = el('authProfileInitial');

        if (signIn) { signIn.classList.toggle('d-none', authed); }
        // The phone menu's sign-in item reads this rather than authState, so it
        // cannot disagree with the chip about who is signed in.
        document.body.classList.toggle('is-authed', authed);
        if (shell) { shell.classList.toggle('d-none', !authed); }

        if (authed && authState.user) {
            // The payload from /v1/auth/me calls it displayName, the same field the
            // search app reads. Reading `name` here left every editor labelled by email.
            var label = authState.user.displayName || authState.user.email
                || t('nav.account', 'Account');
            if (name) { name.textContent = label; }
            if (initial) { initial.textContent = label.charAt(0).toUpperCase(); }
        }
        document.querySelectorAll('[data-requires-auth]').forEach(function (node) {
            node.classList.toggle('is-signed-out', !authed);
        });
        applyEditorState(authed && !!(authState.user && authState.user.canEditHadith));
    }

    /**
     * The edit pencil ships hidden and stays hidden for everyone the server does not
     * name as an editor. Revealing it also stamps the current page into returnTo, so
     * /edit sends the editor back to the chapter or narration they came from rather
     * than to the search page.
     */
    function applyEditorState(canEdit) {
        var here = window.location.pathname + window.location.search;
        document.querySelectorAll('[data-edit-hadith]').forEach(function (node) {
            node.classList.toggle('d-none', !canEdit);
            if (!canEdit) { return; }
            node.setAttribute('href', '/edit?id='
                + encodeURIComponent(node.getAttribute('data-edit-hadith'))
                + '&returnTo=' + encodeURIComponent(here));
        });
    }

    function bindNav() {
        var signIn = el('authSignInBtn');
        if (signIn) {
            signIn.addEventListener('click', function () {
                // Come back to the page the reader was actually on.
                window.location.href = signInUrl();
            });
        }

        var profileBtn = el('authProfileBtn');
        var menu = el('authProfileMenu');
        if (profileBtn && menu) {
            // Built as a string here rather than in the template, which is why these
            // two stayed English on the Arabic hub pages.
            menu.innerHTML =
                '<a class="profile-dropdown__item" href="' + localeHref('/#collections') + '">' +
                '<i class="fa fa-bookmark" aria-hidden="true"></i> ' +
                t('home.myCollections', 'My Collections') + '</a>' +
                '<button class="profile-dropdown__item" type="button" id="hubSignOut">' +
                '<i class="fa fa-right-from-bracket" aria-hidden="true"></i> ' +
                t('js.signOut', 'Sign Out') + '</button>';

            profileBtn.addEventListener('click', function (event) {
                event.stopPropagation();
                var open = menu.classList.toggle('d-none');
                profileBtn.setAttribute('aria-expanded', open ? 'false' : 'true');
                menu.setAttribute('aria-hidden', open ? 'true' : 'false');
            });
            document.addEventListener('click', function () {
                menu.classList.add('d-none');
                profileBtn.setAttribute('aria-expanded', 'false');
            });
            menu.addEventListener('click', function (event) { event.stopPropagation(); });
            menu.addEventListener('click', function (event) {
                if (event.target.closest('#hubSignOut')) {
                    apiJSON('/v1/auth/logout', { method: 'POST' }).then(function () {
                        window.location.reload();
                    });
                }
            });
        }
    }

    /* ── Save to collection ─────────────────────────────────────────────────── */

    function toast(message, tone) {
        var node = document.createElement('div');
        node.className = 'hub-toast' + (tone === 'error' ? ' hub-toast--error' : '');
        node.textContent = message;
        document.body.appendChild(node);
        requestAnimationFrame(function () { node.classList.add('is-visible'); });
        setTimeout(function () {
            node.classList.remove('is-visible');
            setTimeout(function () { node.remove(); }, 300);
        }, 2600);
    }

    function closeModal() {
        var existing = document.querySelector('.hub-modal-backdrop');
        if (existing) { existing.remove(); }
    }

    function openSaveModal(hadithId, label) {
        closeModal();
        var backdrop = document.createElement('div');
        backdrop.className = 'hub-modal-backdrop';
        backdrop.innerHTML =
            '<div class="hub-modal" role="dialog" aria-modal="true" aria-label="' + escapeHtml(t('js.saveHadith', 'Save Hadith')) + '">' +
            '<div class="hub-modal__head">' +
            '<span class="hub-modal__title">' + escapeHtml(t('js.saveHadith', 'Save Hadith')) + '</span>' +
            '<span class="hub-modal__sub"></span>' +
            '</div>' +
            '<div class="hub-modal__body">' +
            '<label class="hub-modal__label" for="hubCollectionSelect">' + escapeHtml(t('js.collection', 'Collection')) + '</label>' +
            '<select class="hub-modal__select" id="hubCollectionSelect"></select>' +
            '<input class="hub-modal__input d-none" id="hubCollectionNew" type="text" ' +
            'placeholder="' + escapeHtml(t('js.newCollectionName', 'New Collection Name')) + '" maxlength="80"/>' +
            '</div>' +
            '<div class="hub-modal__foot">' +
            '<button type="button" class="hub-modal__btn" id="hubSaveCancel">' + escapeHtml(t('collection.cancel', 'Cancel')) + '</button>' +
            '<button type="button" class="hub-modal__btn hub-modal__btn--primary" id="hubSaveConfirm">' + escapeHtml(t('collection.save', 'Save')) + '</button>' +
            '</div></div>';
        document.body.appendChild(backdrop);
        backdrop.querySelector('.hub-modal__sub').textContent = label || '';

        var select = el('hubCollectionSelect');
        var newInput = el('hubCollectionNew');
        var NEW_VALUE = '__new__';

        function syncNewInput() {
            newInput.classList.toggle('d-none', select.value !== NEW_VALUE);
            if (select.value === NEW_VALUE) { newInput.focus(); }
        }

        apiJSON('/v1/collections', { method: 'GET' }).then(function (resp) {
            var collections = (resp.data && resp.data.collections) || [];
            select.innerHTML = '';
            collections.forEach(function (collection) {
                var option = document.createElement('option');
                option.value = collection.name;
                option.textContent = collection.name;
                select.appendChild(option);
            });
            var newOption = document.createElement('option');
            newOption.value = NEW_VALUE;
            newOption.textContent = t('js.newCollection', '+ New Collection');
            select.appendChild(newOption);
            if (!collections.length) { select.value = NEW_VALUE; }
            syncNewInput();
        });

        select.addEventListener('change', syncNewInput);
        backdrop.addEventListener('click', function (event) {
            if (event.target === backdrop || event.target.closest('#hubSaveCancel')) { closeModal(); }
        });
        document.addEventListener('keydown', function onKey(event) {
            if (event.key === 'Escape') { closeModal(); document.removeEventListener('keydown', onKey); }
        });

        el('hubSaveConfirm').addEventListener('click', function () {
            var name = select.value === NEW_VALUE
                ? (newInput.value.trim() || t('js.newCollection', '+ New Collection').replace(/^\+\s*/, ''))
                : select.value;
            apiJSON('/v1/collections/quick-save', {
                method: 'POST',
                body: JSON.stringify({ hadithId: hadithId, collectionName: name })
            }).then(function (resp) {
                if (!resp.ok || !resp.data || !resp.data.ok) {
                    toast((resp.data && resp.data.message) || t('toast.saveFailed', 'Could not save the narration.'), 'error');
                    return;
                }
                closeModal();
                toast(t('toast.savedTo', 'Saved to {0}.').replace('{0}', name));
            });
        });
    }

    function bindSaveButtons() {
        document.addEventListener('click', function (event) {
            var trigger = event.target.closest('[data-save-hadith]');
            if (!trigger) { return; }
            event.preventDefault();
            if (!authState.authenticated) {
                window.rwySignInPrompt(t('toast.signInToSave', 'Sign in to save hadith to your collections.'),
                    { id: trigger.getAttribute('data-save-hadith'), what: 'save' }, trigger);
                return;
            }
            openSaveModal(trigger.getAttribute('data-save-hadith'), trigger.getAttribute('data-save-label'));
        });
    }

    /* ── Card menus, copy and share ─────────────────────────────────────────── */

    function closeMenus(except) {
        document.querySelectorAll('[data-hub-menu]').forEach(function (menu) {
            if (menu === except) { return; }
            menu.classList.remove('show');
            unpinMenu(menu);
            var trigger = menu.parentElement.querySelector('[data-hub-menu-trigger]');
            if (trigger) { trigger.setAttribute('aria-expanded', 'false'); }
        });
    }

    /*
     * The card's own scroll container (.hadith-card__main, overflow:auto) clips an
     * absolutely positioned menu, and every menu on every card is taller than the room
     * below its trigger — the share menu lost 66 of its 105 pixels. Switching the open
     * menu to position:fixed takes it out of that clipping box; nothing between the menu
     * and the viewport establishes a containing block, so fixed really does reach the
     * viewport here. The menu is measured after it is shown, because a hidden element
     * has no height to flip against.
     */
    var pinned = null;

    function pinMenu(menu, trigger) {
        var t = trigger.getBoundingClientRect();
        menu.style.position = 'fixed';
        menu.style.margin = '0';
        menu.style.zIndex = '1080';
        menu.style.left = 'auto';
        menu.style.right = 'auto';
        menu.style.bottom = 'auto';
        menu.style.top = '0';

        var m = menu.getBoundingClientRect();
        var gap = 4;
        var below = window.innerHeight - t.bottom - gap;
        var top = (m.height > below && t.top - gap > m.height)
            ? t.top - gap - m.height          // no room under the trigger: flip above it
            : t.bottom + gap;
        // dropdown-menu-end means right-aligned to the trigger; keep it on screen.
        var left = Math.min(
            Math.max(8, t.right - m.width),
            Math.max(8, document.documentElement.clientWidth - m.width - 8));

        // Neither side may fit on a short viewport; keep the whole menu on screen.
        top = Math.min(top, window.innerHeight - m.height - 8);
        menu.style.top = Math.round(Math.max(8, top)) + 'px';
        menu.style.left = Math.round(left) + 'px';
        pinned = { menu: menu, trigger: trigger };
    }

    function unpinMenu(menu) {
        if (pinned && pinned.menu === menu) { pinned = null; }
        menu.style.position = '';
        menu.style.margin = '';
        menu.style.zIndex = '';
        menu.style.top = '';
        menu.style.left = '';
        menu.style.right = '';
        menu.style.bottom = '';
    }

    function repinOpenMenu() {
        if (!pinned) { return; }
        // Scrolled far enough that the trigger has left the viewport: just close.
        var t = pinned.trigger.getBoundingClientRect();
        if (t.bottom < 0 || t.top > window.innerHeight) { closeMenus(); return; }
        pinMenu(pinned.menu, pinned.trigger);
    }

    function cardData(node) {
        var card = node.closest('.hadith-card');
        var script = card && card.querySelector('.hub-card-data');
        if (!script) { return {}; }
        try { return JSON.parse(script.textContent || '{}'); } catch (e) { return {}; }
    }

    /**
     * "X copied." — the noun is a key rather than a word, because a sentence assembled
     * from an English noun and a translated frame is still half English.
     */
    function copied(what) {
        var noun = t('toast.what.' + what, what);
        return t('toast.copied', '{0} copied.').replace('{0}', noun);
    }

    function copyText(text, label) {
        if (!text) { toast(t('toast.nothingToCopy', 'Nothing to copy.'), 'error'); return; }
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text)
                .then(function () { toast(copied(label)); })
                .catch(function () { toast(t('toast.copyFailed', 'Could not copy.'), 'error'); });
            return;
        }
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.style.cssText = 'position:fixed;left:-9999px';
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); toast(copied(label)); }
        catch (e) { toast(t('toast.copyFailed', 'Could not copy.'), 'error'); }
        document.body.removeChild(ta);
    }

    /**
     * Puts the generated share card on the clipboard as an image, not as a link.
     *
     * <p>The point is pasting straight into WhatsApp or the newsletter editor. ClipboardItem
     * is unevenly supported and the whole API throws outside a secure context or outside a
     * user gesture, so every failure falls back to opening the PNG in a tab — the reader can
     * still save or drag it, and the action never silently does nothing.
     */

    // The share dialog is shared with the search app and looks for this.
    window.hubToast = function (message, kind) { toast(message, kind); };

    function bindCardActions() {
        document.addEventListener('click', function (event) {
            // Bootstrap's JS is not loaded on these pages; two menus do not justify it.
            var trigger = event.target.closest('[data-hub-menu-trigger]');
            if (trigger) {
                event.preventDefault();
                var menu = trigger.parentElement.querySelector('[data-hub-menu]');
                var open = menu.classList.contains('show');
                closeMenus();
                menu.classList.toggle('show', !open);
                trigger.setAttribute('aria-expanded', open ? 'false' : 'true');
                if (!open) { pinMenu(menu, trigger); }
                return;
            }

            var copyField = event.target.closest('[data-copy-field]');
            if (copyField) {
                var field = copyField.getAttribute('data-copy-field');
                var data = cardData(copyField);
                copyText(data[field], field === 'arabic' ? 'arabic' : 'english');
                closeMenus();
                return;
            }

            var copyUrl = event.target.closest('[data-copy-url]');
            if (copyUrl) {
                copyText(copyUrl.getAttribute('data-copy-url'), 'link');
                closeMenus();
                return;
            }

            var shareCard = event.target.closest('[data-share-card]');
            if (shareCard && window.HadithShareCard) {
                closeMenus();
                window.HadithShareCard.open(shareCard.getAttribute('data-share-card'),
                    shareCard.getAttribute('data-share-card-label') || '');
                return;
            }

            closeMenus();
        });

        document.addEventListener('keydown', function (event) {
            if (event.key === 'Escape') { closeMenus(); }
        });

        window.addEventListener('resize', repinOpenMenu);
        // Capture phase, so the card's own scroll container is heard as well as the page.
        window.addEventListener('scroll', repinOpenMenu, true);
    }

    /* ── Related and Tafsir panels ──────────────────────────────────────────── */

    function escapeHtml(value) {
        return String(value == null ? '' : value)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    /**
     * Both panels emit the markup the Vue card emits — the same accordion, the same class
     * names, the same match-type chip and tafsir source tree. Anything less and a reader
     * can tell which renderer painted the page, which is the whole thing we are trying to
     * avoid.
     */
    function accordion(label, items, renderBody, itemClass) {
        if (!items.length) {
            return '<div class="text-muted py-2">' + label + '</div>';
        }
        var shown = items.slice(0, 10);
        var html = '<div class="hadith-sidecar__list hadith-sidecar__accordion" role="listbox">'
            + shown.map(function (item, idx) {
                return '<div class="hadith-sidecar__accordion-item' + (idx === 0 ? ' is-active' : '') + '"'
                    + ' data-hub-acc-item="' + idx + '">'
                    + '<button type="button" class="hadith-sidecar__list-item '
                    + 'hadith-sidecar__accordion-toggle hadith-sidecar__list-item--' + itemClass
                    + (idx === 0 ? ' is-active' : '') + '"'
                    + ' aria-expanded="' + (idx === 0) + '" data-hub-acc-toggle="' + idx + '">'
                    + item.line
                    + '</button>'
                    + (renderBody ? '<div class="hadith-sidecar__accordion-body hadith-sidecar__accordion-body--' + itemClass + '"'
                        + (idx === 0 ? '' : ' hidden') + '>' + renderBody(item.raw, idx) + '</div>' : '')
                    + '</div>';
            }).join('');
        if (items.length > 10) {
            html += '<button type="button" class="hadith-sidecar__show-more" data-hub-show-all>'
                + escapeHtml(t('js.showAllCount', 'Show all {0}').replace('{0}', localeDigits(items.length)))
                + ' <i class="fa fa-chevron-down" aria-hidden="true"></i></button>';
        }
        return html + '</div>';
    }

    function sep() {
        return '<span class="hadith-sidecar__list-separator" aria-hidden="true">\u2022</span>';
    }

    /**
     * Related narrations, as a plain list of links.
     *
     * <p>It used to be an accordion whose open panel held a "read this narration" link,
     * which is two clicks and a disclosure to reach a page the row already names. The row
     * is the link now.
     *
     * <p>Every part of it is named in the reader's language: the endpoint returns book_ar
     * and chapter_ar beside the English, and the match type has a key of its own. Only
     * the reason the pair was judged similar has no Arabic, and the Arabic card does not
     * show it.
     */
    /**
     * The Related list.
     *
     * <p>A row is a control, never a link. Clicking one renders that narration inline
     * below the primary hadith — which is the whole point of the panel, and what makes
     * it worth having over a search. It was briefly an <a href="/hadith/{id}">, which
     * navigated away from the narration the reader was reading: the one thing the panel
     * exists not to do.
     *
     * <p>Two shapes, one behaviour. English keeps the accordion, whose open row carries
     * why the pair was judged similar and a link to the narration's own page. Arabic has
     * neither — the reason was written in English by the model that judged the pair, and
     * an English paragraph is the one thing on an Arabic card a reader cannot skim past —
     * so there is nothing left to expand and the rows are a plain list. Both emit
     * data-hub-acc-toggle, so both go through bindAccordions to showInline.
     */
    function renderSimilar(body, data) {
        var items = (data && data.collection) || [];
        var empty = t('sidecar.noSimilar', 'No similar hadith were found for this narration.');
        if (!items.length) {
            body.innerHTML = '<div class="text-muted py-2">' + empty + '</div>';
            return;
        }
        var arabic = window.I18N_LOCALE === 'ar';

        var rows = items.map(function (item, idx) {
            var book = localeField(item, 'book') || '';
            var chapter = localeField(item, 'chapter') || '';
            // No hash in Arabic: it is a Latin convention, and in a right-to-left
            // line the browser puts it after the numeral, which reads as "1#".
            var num = item.number
                ? (arabic ? localeDigits(item.number) : '#' + item.number)
                : '';
            var type = item.matchType
                ? '<span class="hadith-sidecar__list-meta match-type-badge match-type--'
                  + escapeHtml(item.matchType) + '">'
                  + escapeHtml(t('match.' + item.matchType, item.matchType)) + '</span>'
                : '';
            var line = '<span class="hadith-sidecar__list-line">'
                + '<span class="hadith-sidecar__list-eyebrow">' + escapeHtml(book) + '</span>'
                + (num ? sep() + '<span class="hadith-sidecar__list-text">' + escapeHtml(num) + '</span>' : '')
                + (type ? sep() + type : '')
                + '</span>'
                + (chapter
                    ? '<span class="hadith-sidecar__list-sub">' + escapeHtml(chapter) + '</span>'
                    : '');
            return {line: line, raw: item};
        });

        if (!arabic) {
            body.innerHTML = accordion(empty, rows, function (item) {
                var id = item._id || item.id || '';
                return (item.matchReason
                        ? '<div class="similar-reason-text">'
                          + '<span class="similar-reason-label">'
                          + t('sidecar.whyMatched', 'Why this matched:') + '</span> '
                          + escapeHtml(item.matchReason) + '</div>'
                        : '')
                    + '<a class="quranic-verse-link" href="' + localeHref('/hadith/' + encodeURIComponent(id)) + '">'
                    + t('sidecar.readNarration', 'Read this narration')
                    + ' <i class="fa fa-external-link-alt fa-xs"></i></a>';
            }, 'similar');
            return;
        }

        var shown = rows.slice(0, 10);
        body.innerHTML = '<div class="hadith-sidecar__list hadith-sidecar__accordion" role="listbox">'
            + shown.map(function (row, idx) {
                return '<div class="hadith-sidecar__accordion-item' + (idx === 0 ? ' is-active' : '') + '"'
                    + ' data-hub-acc-item="' + idx + '">'
                    + '<button type="button" class="hadith-sidecar__list-item '
                    + 'hadith-sidecar__accordion-toggle hadith-sidecar__list-item--similar'
                    + (idx === 0 ? ' is-active' : '') + '"'
                    + ' aria-expanded="' + (idx === 0) + '" data-hub-acc-toggle="' + idx + '">'
                    + row.line
                    + '</button></div>';
            }).join('')
            + (rows.length > 10
                ? '<button type="button" class="hadith-sidecar__show-more" data-hub-show-all>'
                  + escapeHtml(t('js.showAllCount', 'Show all {0}').replace('{0}', localeDigits(rows.length)))
                  + ' <i class="fa fa-chevron-down" aria-hidden="true"></i></button>'
                : '')
            + '</div>';
    }

    function alIslamSurahSlug(item) {
        return String(item.surah_name_english || item.surahNameEnglish || '')
            .toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    }


    /**
     * Tafsir passage text as HTML. The index holds plain text with blank-line paragraphs
     * and, in the highlighted copy, <em> around the span chosen for this narration; it is
     * escaped first and only those tags are put back.
     */
    function tafsirHtml(text) {
        return escapeHtml(text || '')
            .replace(/&lt;(\/?)em&gt;/g, '<$1em>')
            .split(/\n\s*\n/)
            .map(function (para) { return '<p>' + para.replace(/\n/g, ' ') + '</p>'; })
            .join('');
    }

    /**
     * The passages a reader of this page can read: English on the English site, Arabic on
     * the Arabic site. An English passage that quotes Arabic is still English.
     */
    function localSnippets(item) {
        var lang = window.I18N_LOCALE === 'ar' ? 'ar' : 'en';
        return (item.tafsir_snippets || []).filter(function (sn) { return (sn.language || 'en') === lang; });
    }

    var TAFSIR_SHORT = {
        'enlightening-commentary': 'Enlightening Commentary',
        'al-mizan': 'al-Mīzān',
        'quranic-reflections': 'Quranic Reflections',
        'pooya-mir-ahmad-ali': 'Pooya',
        'imam-askari': 'Tafsīr al-ʿAskarī',
        'fatima-zahra': 'Fāṭima in the Qurʾān',
        'khomeini-hamd': 'Khomeini on al-Ḥamd',
        'al-bayan': 'al-Bayān',
        'divine-lights': 'Divine Lights',
        'ar-amthal': 'الأمثل',
        'ar-tafsir-al-qummi': 'تفسير القمي',
        'ar-kanz-al-daqaiq': 'كنز الدقائق'
    };

    /** Tab labels: a short source name, numbered when one source gives two passages. */
    function tafsirTabLabels(snippets) {
        var seen = {};
        return snippets.map(function (sn) {
            var base = TAFSIR_SHORT[sn.tafsir_slug] || sn.tafsir_name || sn.tafsir_slug || 'Tafsir';
            seen[base] = (seen[base] || 0) + 1;
            return seen[base] > 1 ? base + ' ' + localeDigits(seen[base]) : base;
        });
    }

    function renderQuran(body, data) {
        var items = (data && (data.insights || data.candidates || data.items)) || [];
        var rows = items.map(function (item, idx) {
            var ref = item.verse_key || item.reference || ('Verse ' + (idx + 1));
            var surah = (window.I18N_LOCALE === 'ar' && item.surah_name_arabic)
                || item.surah_name_english || t('js.quranicVerse', 'Quranic verse');
            var kind = TafsirExplanation.mention(item) || (item.kind ? t('quran.kind.' + item.kind, '') : '');
            var line = '<span class="hadith-sidecar__list-line quran-row-line">'
                + '<span class="hadith-sidecar__list-text">' + escapeHtml(surah) + '</span>'
                + sep()
                + '<span class="quran-row-ref">' + escapeHtml(localeDigits(ref)) + '</span>'
                + '</span>'
                + (kind ? '<span class="quran-row-kind quran-row-kind--' + escapeHtml(item.kind) + '">'
                          + escapeHtml(kind) + '</span>' : '');
            return {line: line, raw: item};
        });
        // The rows only choose a verse; the verse and its tafsir are read below the
        // narration, in the card's own panel.
        body.innerHTML = accordion(t('sidecar.noQuranicInsights',
                'No Quranic insights were found for this narration.'), rows,
            null, 'quran');
    }

    /**
     * Renders the chosen Related narration into the main column.
     *
     * <p>Localised throughout. This is the narration the reader asked to see, rendered
     * at full length, so English leaking into it on the Arabic site is not a stray label
     * — it is the body of what they clicked. The English column goes with it: a reader
     * who chose Arabic did not ask for a parallel translation, and the primary card two
     * inches above already hides it.
     */
    function inlineSimilar(item) {
        var arabic = window.I18N_LOCALE === 'ar';
        var book = localeField(item, 'book') || '';
        var number = item.number
            ? (arabic ? localeDigits(item.number) : '#' + item.number)
            : '';
        var title = [book, number].filter(Boolean).join(' ');
        // Book, volume and chapter each have a page; the URLs are filled in by
        // linkMetaSegments once the server has resolved them, so the slugs stay
        // server-side. Section has no page and stays plain text.
        var meta = [
            {level: 'book', text: book},
            {level: 'volume', text: item.volume
                ? t('book.volumeNumber', 'Volume {0}').replace('{0}', localeDigits(item.volume)) : ''},
            {level: 'section', text: item.section
                ? t('chapter.section', 'Section') + ' ' + localeDigits(item.section) : ''},
            {level: 'chapter', text: localeField(item, 'chapter') || ''}
        ].filter(function (seg) { return seg.text; });
        var id = item._id || item.id || '';

        var english = '<div class="col-12 col-lg-6">'
            + '<div class="hadith-inline-context__panel hadith-inline-context__panel--similar">'
            + '<div class="hadith-inline-context__body">'
            + (item.englishChain ? '<div class="hadith-chain">' + item.englishChain + '</div>' : '')
            + '<div class="similar-full-english">' + (item.englishContent || item.english || '') + '</div>'
            + '</div></div></div>';
        var arabicColumn = '<div class="' + (arabic ? 'col-12' : 'col-12 col-lg-6') + '">'
            + '<div class="hadith-inline-context__panel hadith-inline-context__panel--similar">'
            + '<div class="hadith-inline-context__body arabic-text">'
            + (item.arabicChain ? '<div class="hadith-chain hadith-chain--arabic">' + item.arabicChain + '</div>' : '')
            + '<div class="similar-full-arabic">' + (item.arabicContent || item.arabic || '') + '</div>'
            + '</div></div></div>';

        return '<div class="hadith-inline-context__meta-band hadith-inline-context__meta-band--compact">'
            + '<div class="hadith-inline-context__title-block">'
            + '<div class="hadith-inline-context__eyebrow">'
            + escapeHtml(t('sidecar.similarHadith', 'Similar Hadith')) + '</div>'
            + '<a class="hadith-inline-context__title-link" href="' + localeHref('/hadith/' + encodeURIComponent(id)) + '">'
            + escapeHtml(title || t('sidecar.similarHadith', 'Similar Hadith')) + '</a>'
            + (meta.length ? '<div class="hadith-inline-context__meta-line" data-hub-meta-line>'
                + meta.map(function (seg, i) {
                    return (i ? '<span class="hadith-inline-context__meta-separator" aria-hidden="true">\u2022</span>' : '')
                        + '<span class="hadith-inline-context__meta-inline-text" data-hub-seg="'
                        + seg.level + '">' + escapeHtml(seg.text) + '</span>';
                  }).join('') + '</div>' : '')
            + '</div></div>'
            + '<div class="hadith-inline-context__scroll">'
            + '<div class="row g-4 hadith-inline-context__row">'
            + (arabic ? '' : english)
            + arabicColumn
            + '</div></div>';
    }


    /** Renders the chosen verse and its tafsir snippets into the main column. */
    /** An ayah number in the reader's digits, for the end-of-verse marker. */
    function ayahMarker(n) {
        if (!n) { return ''; }
        var digits = String(n).replace(/[0-9]/g, function (d) { return String.fromCharCode(0x0660 + Number(d)); });
        return '<span class="quran-insight__ayah-no" aria-hidden="true">' + digits + '</span>';
    }

    /**
     * The verse a narration is linked to, read below the narration: the verse itself on its
     * own ground, then what the tafsir says. The sidecar only lists them. The summary says
     * how the hadith and the verse are linked; without one, the reason does.
     */
    function inlineQuran(item, summary) {
        var reason = summary ? '' : localeField(item, 'reason');
        var snippets = localSnippets(item);
        var surah = (window.I18N_LOCALE === 'ar' && item.surah_name_arabic) || item.surah_name_english || '';
        var kind = item.kind ? t('quran.kind.' + item.kind, '') : '';
        var alIslam = (item.surah_number && item.ayah_number)
            ? 'https://al-islam.org/quran/surah/' + encodeURIComponent(item.surah_number)
              + '/' + alIslamSurahSlug(item) + '/ayat/' + encodeURIComponent(item.ayah_number)
            : '';

        var head = '<div class="quran-insight__head">'
            + '<div class="quran-insight__title">'
            + '<span class="quran-insight__eyebrow">' + escapeHtml(t('sidecar.quranicInsight', 'Quranic Insight')) + '</span>'
            + '<span class="quran-insight__ref">' + escapeHtml(surah)
            + (surah ? ' &middot; ' : '') + escapeHtml(localeDigits(item.verse_key || '')) + '</span>'
            + '</div>'
            + (TafsirExplanation.labels(item)
                || (kind ? '<span class="quran-insight__kind quran-insight__kind--' + escapeHtml(item.kind) + '">'
                      + escapeHtml(kind) + '</span>' : ''))
            + '</div>';

        var verse = '<figure class="quran-insight__verse">'
            + (item.text_arabic
                ? '<p class="quran-insight__arabic" dir="rtl" lang="ar">'
                  + '<span class="quran-insight__bracket" aria-hidden="true">\uFD3F</span>'
                  + escapeHtml(item.text_arabic)
                  + '<span class="quran-insight__bracket" aria-hidden="true">\uFD3E</span>'
                  + ayahMarker(item.ayah_number) + '</p>'
                : '')
            + (item.text_english && window.I18N_LOCALE !== 'ar'
                ? '<figcaption class="quran-insight__english">' + escapeHtml(item.text_english) + '</figcaption>'
                : '')
            + (alIslam
                ? '<a class="quran-insight__source" target="_blank" rel="noopener" href="' + alIslam + '">'
                  + escapeHtml(t('sidecar.viewOnAlIslam', 'View on Al-Islam.org'))
                  + ' <i class="fa fa-external-link-alt fa-xs" aria-hidden="true"></i></a>'
                : '')
            + '</figure>';

        var labels = tafsirTabLabels(snippets);
        var tafsir = snippets.length
            ? '<div class="quran-insight__tafsir">'
              + '<div class="quran-insight__label">' + escapeHtml(t('quran.fromTafsir', 'From the tafsir')) + '</div>'
              + (snippets.length > 1
                  ? '<div class="quran-insight__tabs" role="tablist">'
                    + labels.map(function (label, i) {
                        return '<button type="button" role="tab" class="quran-insight__tab' + (i === 0 ? ' is-active' : '') + '"'
                            + ' aria-selected="' + (i === 0) + '" data-quran-tab="' + i + '">' + escapeHtml(label) + '</button>';
                      }).join('')
                    + '</div>'
                  : '')
              + snippets.map(function (sn, i) {
                  var name = sn.tafsir_name || sn.tafsir_slug || 'Tafsir';
                  return '<div class="quran-insight__passage" role="tabpanel" data-quran-pane="' + i + '"'
                      + (sn.language === 'ar' ? ' dir="rtl" lang="ar"' : '')
                      + (i === 0 ? '' : ' hidden') + '>'
                      + '<div class="quran-insight__passage-meta">'
                      + '<span class="quran-insight__passage-source">' + escapeHtml(name) + '</span>'
                      + (sn.section_title
                          ? '<span class="quran-insight__passage-section">' + escapeHtml(sn.section_title) + '</span>'
                          : '')
                      + '</div>'
                      + snippetBody(sn)
                      + (sn.source_url
                          ? '<a class="quran-insight__passage-link" target="_blank" rel="noopener" href="'
                            + escapeHtml(sn.source_url) + '">' + escapeHtml(t('quran.readFull', 'Read the full commentary'))
                            + ' <i class="fa fa-external-link-alt fa-xs" aria-hidden="true"></i></a>'
                          : '')
                      + '</div>';
                }).join('')
              + '</div>'
            : '';

        // Shown only where there is no summary to read: the summary says it better.
        var why = reason
            ? '<p class="quran-insight__why"><span class="similar-reason-label">'
              + escapeHtml(t('sidecar.whyMatched', 'Why this matched:')) + '</span> ' + escapeHtml(reason) + '</p>'
            : '';

        return '<div class="quran-insight">' + head + verse + why + tafsir + '</div>';
    }

    /**
     * A passage as its preview (the span chosen for this narration, or the opening
     * sentences) with the whole passage one click away. Passages from the old index have
     * no preview and show in full, as they did.
     */
    function snippetBody(sn) {
        var full = tafsirHtml(sn.commentary_text_highlighted || sn.commentary_text || '');
        var dir = sn.language === 'ar' ? ' dir="rtl" lang="ar"' : '';
        if (!sn.preview) {
            return '<div class="quranic-snippet__text"' + dir + '>' + full + '</div>';
        }
        return '<div class="quranic-snippet__text quranic-snippet__preview"' + dir + '>'
            + escapeHtml(sn.preview) + '</div>'
            + '<details class="quranic-snippet__more">'
            + '<summary>'
            + '<span class="quranic-snippet__more-label">' + escapeHtml(t('js.showMore', 'Show more')) + '</span>'
            + '<span class="quranic-snippet__less-label">' + escapeHtml(t('js.showLess', 'Show less')) + '</span>'
            + '</summary>'
            + '<div class="quranic-snippet__text"' + dir + '>' + full + '</div>'
            + '</details>';
    }

    var INLINE = {similar: inlineSimilar, quran: inlineQuran};

    /**
     * Turns the inline panel's meta-line into links, the way the search card's is.
     * One round trip: /v1/browse/page answers with every level that has a page, so
     * the slugs are never rebuilt here. Segments stay as text until it answers, and
     * stay as text if it fails, so nothing on screen is ever a dead link.
     */
    function linkMetaSegments(host, item) {
        var line = host.querySelector('[data-hub-meta-line]');
        if (!line || !item.book) { return; }
        var params = new URLSearchParams();
        ['book', 'volume', 'part', 'section', 'chapter'].forEach(function (key) {
            if (item[key]) { params.set(key, item[key]); }
        });
        apiJSON('/v1/browse/page?' + params.toString(), {method: 'GET'}).then(function (resp) {
            var d = resp.data || {};
            var urls = {book: d.bookUrl, volume: d.volumeUrl, chapter: d.chapterUrl};
            line.querySelectorAll('[data-hub-seg]').forEach(function (span) {
                var url = urls[span.getAttribute('data-hub-seg')];
                if (!url) { return; }
                var a = document.createElement('a');
                a.className = 'hadith-inline-context__meta-inline-link';
                a.setAttribute('href', localeHref(url));
                a.textContent = span.textContent;
                span.replaceWith(a);
            });
        }).catch(function () { /* leave them as text */ });
    }

    /** Remembers what each panel loaded, so selecting a row can render it inline. */
    var loaded = new WeakMap();

    function showInline(card, kind, index, chosen) {
        card.querySelectorAll('[data-hub-inline]').forEach(function (host) {
            host.classList.toggle('d-none', host.getAttribute('data-hub-inline') !== kind);
        });
        var host = card.querySelector('[data-hub-inline="' + kind + '"]');
        var store = loaded.get(card) || {};
        var items = store[kind] || [];
        if (!host || !items[index]) {
            if (host) { host.classList.add('d-none'); }
            return;
        }
        // The explanation covers every verse, so choosing another verse leaves it as the reader had it.
        var kept = kind === 'quran' ? host.querySelector('.tafsir-explain') : null;
        var summary = kind === 'quran' ? TafsirExplanation.html(store.explanation) : '';
        host.innerHTML = INLINE[kind](items[index], summary);
        if (summary) {
            var panel = host.querySelector('.quran-insight');
            if (kept) { panel.appendChild(kept); }
            else { panel.insertAdjacentHTML('beforeend', summary); }
        }
        // Opening the tab leaves a choice of verses on screen; choosing one, or having
        // only one, goes to the verse and its summary.
        if (kind === 'quran' && (chosen || items.length === 1)) { TafsirExplanation.reveal(host); }
        if (kind === 'similar') {
            // It opens under the narration, often off the screen: a reader who chose it is taken to it.
            if (chosen) { TafsirExplanation.reveal(host); }
            linkMetaSegments(host, items[index]);
        }
    }

    /** The accordion behaves the way the Vue one does: one open at a time. */
    function bindAccordions() {
        document.addEventListener('click', function (event) {
            var tab = event.target.closest('[data-quran-tab]');
            if (tab) {
                var panel = tab.closest('.quran-insight');
                var want = tab.getAttribute('data-quran-tab');
                panel.querySelectorAll('[data-quran-tab]').forEach(function (b) {
                    var on = b === tab;
                    b.classList.toggle('is-active', on);
                    b.setAttribute('aria-selected', on ? 'true' : 'false');
                });
                panel.querySelectorAll('[data-quran-pane]').forEach(function (pane) {
                    pane.hidden = pane.getAttribute('data-quran-pane') !== want;
                });
                return;
            }
            var showAll = event.target.closest('[data-hub-show-all]');
            if (showAll) {
                event.preventDefault();
                showAll.remove();
                return;
            }
            var toggle = event.target.closest('[data-hub-acc-toggle]');
            if (!toggle) { return; }
            event.preventDefault();
            var list = toggle.closest('.hadith-sidecar__accordion');
            var item = toggle.closest('.hadith-sidecar__accordion-item');
            var card = toggle.closest('.hadith-card');
            var body = toggle.closest('[data-hub-panel-body]');
            if (card && body) {
                showInline(card, body.getAttribute('data-hub-panel-body'),
                        parseInt(toggle.getAttribute('data-hub-acc-toggle'), 10), true);
            }
            list.querySelectorAll('.hadith-sidecar__accordion-item').forEach(function (node) {
                var active = node === item;
                node.classList.toggle('is-active', active);
                var itemToggle = node.querySelector('.hadith-sidecar__accordion-toggle');
                if (itemToggle) {
                    itemToggle.classList.toggle('is-active', active);
                    itemToggle.setAttribute('aria-expanded', active ? 'true' : 'false');
                }
                // The Arabic Related list has no body to open; its rows only select.
                var itemBody = node.querySelector('.hadith-sidecar__accordion-body');
                if (itemBody) {
                    itemBody.hidden = !active;
                }
            });
        });
    }

    var PANELS = {
        similar: {url: function (id) { return '/v1/narrations/similar?lang=' + (window.I18N_LOCALE || 'en') + '&id=' + encodeURIComponent(id) + '&per_page=10'; },
                  render: renderSimilar,
                  items: function (d) { return (d && d.collection) || []; }},
        quran:   {url: function (id) { return '/v1/narrations/quranic_insights?id=' + encodeURIComponent(id) + '&all=true'; },
                  render: renderQuran,
                  items: function (d) { return (d && (d.insights || d.candidates || d.items)) || []; }}
    };

    function currentIndex(card, kind) {
        var active = card.querySelector('[data-hub-panel-body="' + kind + '"] .hadith-sidecar__accordion-item.is-active');
        return active ? parseInt(active.getAttribute('data-hub-acc-item'), 10) : 0;
    }

    function bindSidecarPanels() {
        document.addEventListener('click', function (event) {
            var btn = event.target.closest('[data-hub-panel]');
            if (!btn) { return; }
            event.preventDefault();
            var card = btn.closest('.hadith-card');
            var wanted = btn.getAttribute('data-hub-panel');

            card.querySelectorAll('[data-hub-panel]').forEach(function (b) {
                var active = b === btn;
                b.classList.toggle('is-active', active);
                b.setAttribute('aria-selected', active ? 'true' : 'false');
            });
            card.querySelectorAll('[data-hub-panel-body]').forEach(function (body) {
                body.classList.toggle('d-none', body.getAttribute('data-hub-panel-body') !== wanted);
            });
            // The card's own class drives the sidecar's width and colouring.
            card.className = card.className.replace(/hadith-card--(metadata|rijal|similar|quran)/, 'hadith-card--' + wanted);
            // The sidecar panel's own class drives its layout per tab, as it does in Vue.
            var panel = card.querySelector('.hadith-sidecar__panel');
            if (panel) {
                panel.className = panel.className.replace(/is-(metadata|rijal|similar|quran)/, 'is-' + wanted);
            }
            if (wanted === 'metadata') {
                card.querySelectorAll('[data-hub-inline]').forEach(function (h) { h.classList.add('d-none'); });
            } else {
                showInline(card, wanted, currentIndex(card, wanted));
            }

            var spec = PANELS[wanted];
            if (!spec) { return; }
            var body = card.querySelector('[data-hub-panel-body="' + wanted + '"]');
            if (body.dataset.loaded) { return; }
            body.dataset.loaded = '1';
            body.innerHTML = '<div class="similar-loading-state py-2" role="status" aria-live="polite">'
                + '<div class="similar-tab-body similar-tab-body--loading mt-2">'
                + '<div class="hadith-loading-label">Fetching...</div>'
                + '<div class="hadith-loading-skeleton" style="margin-top: 12px;">'
                + '<div class="hadith-skeleton-bar hadith-skeleton-bar--short"></div>'
                + '<div class="hadith-skeleton-bar hadith-skeleton-bar--long"></div>'
                + '<div class="hadith-skeleton-bar hadith-skeleton-bar--medium"></div>'
                + '</div></div></div>';
            apiJSON(spec.url(card.getAttribute('data-hadith-id')), {method: 'GET'})
                .then(function (resp) {
                    spec.render(body, resp.data);
                    var store = loaded.get(card) || {};
                    store[wanted] = spec.items(resp.data);
                    if (wanted === 'quran') { store.explanation = resp.data && resp.data.explanation; }
                    loaded.set(card, store);
                    showInline(card, wanted, 0);
                })
                .catch(function () {
                    body.dataset.loaded = '';
                    body.innerHTML = '<div class="alert alert-warning py-2 my-2" role="alert">'
                        + escapeHtml(t('sidecar.loadFailed', 'Could not load this panel.')) + '</div>';
                });
        });
    }

    /* ── Tag overflow ───────────────────────────────────────────────────────── */

    /*
     * These three must equal MOBILE_VISIBLE_TAGS, the 768px breakpoint and the toggle
     * wording in rewayaat.js. The same card is rendered by Vue on the search page and by
     * Thymeleaf here, and a reader moving between them should not see the tag list change
     * shape. They drifted once - this collapsed after 4 tags at every width while the
     * search card collapsed after 2 and only on a phone, so a narration showed all its
     * tags in search results and a truncated list on its own page.
     * HadithCardParityTest pins them together.
     */
    var VISIBLE_TAGS = 2;
    var TAG_COLLAPSE_MAX_WIDTH = 768;
    var TAG_TOGGLE_MORE = t('js.showMore', 'Show more');
    var TAG_TOGGLE_LESS = t('js.showLess', 'Show less');

    /**
     * A narration with many tags pushed the card's footer into a wall of pills on a
     * phone. The search card collapses them behind a toggle; so does this, on the same
     * terms - which means not collapsing at all above the breakpoint, where there is room
     * for the full list.
     */
    function bindTagOverflow() {
        var collapse = window.innerWidth <= TAG_COLLAPSE_MAX_WIDTH;
        document.querySelectorAll('.hadith-card__tags').forEach(function (group) {
            var pills = Array.prototype.slice.call(group.querySelectorAll('.topic-pill'));
            var existing = group.querySelector('.hadith-tags-toggle');

            // Re-entrant: a resize past the breakpoint has to be able to undo this.
            if (!collapse || pills.length <= VISIBLE_TAGS) {
                group.classList.remove('is-expanded');
                pills.forEach(function (p) { p.classList.remove('topic-pill--overflow'); });
                if (existing) { existing.remove(); }
                delete group.dataset.bound;
                return;
            }
            if (group.dataset.bound) { return; }
            group.dataset.bound = '1';
            pills.slice(VISIBLE_TAGS).forEach(function (p) { p.classList.add('topic-pill--overflow'); });

            var toggle = document.createElement('button');
            toggle.type = 'button';
            toggle.className = 'hadith-tags-toggle';
            toggle.textContent = TAG_TOGGLE_MORE;
            toggle.addEventListener('click', function () {
                var open = group.classList.toggle('is-expanded');
                toggle.textContent = open ? TAG_TOGGLE_LESS : TAG_TOGGLE_MORE;
            });
            group.appendChild(toggle);
        });
    }

    /* ── Sidecar resize ─────────────────────────────────────────────────────── */

    var SIDECAR_MIN = 248, SIDECAR_MAX = 560;

    /**
     * The resizer is part of the card's grid, so it rendered here whether or not it did
     * anything — a handle that looks draggable and is not is worse than no handle.
     */
    function bindSidecarResize() {
        document.addEventListener('pointerdown', function (event) {
            var handle = event.target.closest('.hadith-card__resizer');
            if (!handle) { return; }
            var card = handle.closest('.hadith-card');
            var aside = card && card.querySelector('.hadith-sidecar');
            if (!aside) { return; }
            event.preventDefault();
            var startX = event.clientX;
            var startWidth = aside.getBoundingClientRect().width;
            handle.setPointerCapture(event.pointerId);
            card.classList.add('is-resizing');
            // A tree has a width of its own, so that dragging it wide does not leave the
            // Details tab wide as well. It may take most of the card, less a readable column.
            var tree = card.querySelector('.rijal--tree:not(.d-none)');
            var name = tree ? '--tree-width' : '--hadith-sidecar-width';
            var most = tree ? Math.max(SIDECAR_MAX, card.getBoundingClientRect().width - 340) : SIDECAR_MAX;
            // On the Arabic page the panel is on the right, and grows leftwards.
            var way = getComputedStyle(card).direction === 'rtl' ? -1 : 1;

            function move(e) {
                var next = Math.min(most, Math.max(SIDECAR_MIN, startWidth + way * (e.clientX - startX)));
                card.style.setProperty(name, next + 'px');
            }
            function stop() {
                card.classList.remove('is-resizing');
                handle.removeEventListener('pointermove', move);
                handle.removeEventListener('pointerup', stop);
                handle.removeEventListener('pointercancel', stop);
            }
            handle.addEventListener('pointermove', move);
            handle.addEventListener('pointerup', stop);
            handle.addEventListener('pointercancel', stop);
        });

        // Double-click resets, as it does on the search page.
        document.addEventListener('dblclick', function (event) {
            var handle = event.target.closest('.hadith-card__resizer');
            if (!handle) { return; }
            var card = handle.closest('.hadith-card');
            if (card) {
                card.style.removeProperty(card.querySelector('.rijal--tree:not(.d-none)')
                    ? '--tree-width' : '--hadith-sidecar-width');
            }
        });
    }

    /* ── Export ─────────────────────────────────────────────────────────────── */

    /**
     * Prints the narrations on the page, the way the search results export does: build
     * the document in a hidden iframe and let the browser produce the PDF. No library,
     * and it works off the text already rendered rather than re-fetching it.
     */
    function bindPrintExport() {
        document.addEventListener('click', function (event) {
            var trigger = event.target.closest('[data-hub-print]');
            if (!trigger) { return; }
            event.preventDefault();

            var title = trigger.getAttribute('data-print-title') || document.title;
            // What the reader sees: a narration the chapter's filters have hidden stays out.
            var cards = Array.prototype.filter.call(document.querySelectorAll('.hadith-card'),
                function (card) {
                    var entry = card.closest('.hadith-entry');
                    return !(entry && entry.hidden);
                });
            var rows = cards.map(
                function (card) {
                    var num = (card.querySelector('.hadith-card__result-num') || {}).textContent || '';
                    var en = (card.querySelector('.hadith-english') || {}).innerHTML || '';
                    var ar = (card.querySelector('.hadith-arabic') || {}).innerHTML || '';
                    var chain = (card.querySelector('.hadith-chain') || {}).innerHTML || '';
                    return '<article class="n">'
                        + '<div class="num">' + escapeHtml(num.trim()) + '</div>'
                        + (chain ? '<div class="chain">' + chain + '</div>' : '')
                        + '<div class="en">' + en + '</div>'
                        + '<div class="ar" dir="rtl">' + ar + '</div>'
                        + '</article>';
                }).join('');

            var frame = document.createElement('iframe');
            frame.setAttribute('aria-hidden', 'true');
            // An A4-sized frame out of sight, not a 0x0 one: a browser that prints a frame at
            // its own size laid the export out in no width, and right-to-left text overflowed
            // to the left, off the page. The search page's export had the same fault.
            frame.style.cssText = 'position:fixed;top:0;left:-10000px;width:794px;height:1123px;border:0';
            document.body.appendChild(frame);
            var doc = frame.contentWindow && frame.contentWindow.document;
            if (!doc) { frame.remove(); return; }

            // The printed document inherits the page's language. Without it an
            // Arabic export is a right-to-left page laid out left to right, and the
            // labels keep the Latin tracking that pulls Arabic letters apart.
            var arabic = window.I18N_LOCALE === 'ar';
            doc.open();
            doc.write('<!doctype html><html lang="' + (arabic ? 'ar' : 'en') + '" dir="'
                + (arabic ? 'rtl' : 'ltr') + '"><head><meta charset="utf-8"><title>'
                + escapeHtml(title) + '</title><style>'
                + 'body{font-family:Georgia,serif;line-height:1.6;margin:2rem;color:#1a1a2e}'
                + 'h1{font-size:1.4rem;margin-bottom:0.25rem}'
                + '.src{color:#666;font-size:0.85rem;margin-bottom:1.5rem}'
                + '.n{padding:1rem 0;border-bottom:1px solid #ddd;page-break-inside:avoid}'
                + '.num{font-size:0.75rem;letter-spacing:0.08em;text-transform:uppercase;color:#777}'
                + '.chain{font-size:0.85rem;color:#555;margin:0.35rem 0}'
                + '.en{margin:0.35rem 0}'
                + '.n,.chain,.en,.ar,.src,h1{overflow-wrap:anywhere}'
                + '.ar{font-family:"Scheherazade New",serif;font-size:1.25rem;line-height:2;margin-top:0.5rem}'
                + (arabic
                    ? '[dir="rtl"] .num{letter-spacing:normal;text-transform:none}'
                      + '[dir="rtl"] .ar{margin-top:0}'
                      + '[dir="rtl"] body{font-family:"Scheherazade New",Georgia,serif}'
                    : '')
                + '</style></head><body><h1>' + escapeHtml(title) + '</h1>'
                + '<div class="src">' + escapeHtml(window.location.href) + '</div>'
                + rows + '</body></html>');
            doc.close();

            frame.contentWindow.focus();
            setTimeout(function () {
                frame.contentWindow.print();
                setTimeout(function () { frame.remove(); }, 1000);
            }, 250);
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        bindNav();
        bindSaveButtons();
        bindCardActions();
        bindSidecarPanels();
        bindAccordions();
        bindTagOverflow();
        // The search card re-evaluates its tag list on resize; so must this, or a window
        // dragged past the breakpoint keeps whichever shape it had at load.
        var tagResizeTimer = null;
        window.addEventListener('resize', function () {
            clearTimeout(tagResizeTimer);
            tagResizeTimer = setTimeout(bindTagOverflow, 150);
        });
        bindSidecarResize();
        bindPrintExport();
        apiJSON('/v1/auth/me', { method: 'GET' })
            .then(function (resp) {
                var data = resp.data || {};
                authState.known = resp.ok;
                authState.authenticated = !!data.authenticated;
                authState.user = data.user || null;
            })
            .catch(function () { authState.authenticated = false; })
            .then(applyAuthState);
    });
}());
