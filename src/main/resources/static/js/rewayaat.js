/**
 * A UI string in the page's language.
 *
 * The English text stays at the call site as the fallback, so a key that has not been
 * added to the bundle yet renders English rather than an empty element, and the file
 * stays readable without cross-referencing a properties file.
 *
 * Interactive chrome only: anything a crawler must read is rendered by the server.
 */
function t(key, fallback) {
    var table = window.I18N || {};
    var value = table[key];
    return (typeof value === 'string' && value.length) ? value : fallback;
}

/**
 * The dismiss button on every modal.
 *
 * sweetalert ships "OK", and every swal() here uses the shorthand — a title, a body and
 * an icon — which is the one form that takes no button option. So the button stayed
 * English on an otherwise translated dialog.
 *
 * swal.setDefaults({button}) does not fix it: the shorthand builds its own button list
 * after the defaults are merged and overwrites them. Wrapping the shorthand does, and it
 * is one place rather than fifteen call sites that would each have to remember. The
 * object form is passed through untouched unless it named no buttons of its own.
 */
(function localiseModalButton(attempt) {
    var original = window.swal;
    if (typeof original !== 'function') {
        // The library is loaded with defer from a CDN. Normally it is here by
        // DOMContentLoaded; if it is not, give it a moment rather than give up.
        if ((attempt || 0) < 20) {
            setTimeout(function () { localiseModalButton((attempt || 0) + 1); }, 150);
        }
        return;
    }
    if (original.__buttonLocalised) {
        return;
    }
    var wrapped = function (first, text, icon) {
        var label = t('js.modalOk', 'OK');
        if (first && typeof first === 'object') {
            if (first.button === undefined && first.buttons === undefined) {
                first.button = label;
            }
            return original.call(this, first);
        }
        return original.call(this, {title: first, text: text, icon: icon, button: label});
    };
    Object.keys(original).forEach(function (key) { wrapped[key] = original[key]; });
    wrapped.__buttonLocalised = true;
    window.swal = wrapped;
}());

/**
 * The current language's URL for an internal path.
 *
 * The Arabic site is the same pages under /ar. Every link the server renders carries that
 * prefix through arPrefix; links built here did not, so following one - a book card, a
 * narration, the announcement bar - dropped the reader back onto the English site without
 * anything appearing to go wrong.
 */
/**
 * A recent-update field in the reader's language.
 *
 * The home page lists these from /recent_updates.json, the same file the updates page
 * reads, so the Arabic travels with the data under an _ar suffix rather than through the
 * message bundle. Falls back per field, so a half-translated entry still shows what it has.
 */
function entryText(entry, field) {
    if (!entry) { return ''; }
    if (window.I18N_LOCALE === 'ar') {
        var arabic = entry[field + '_ar'];
        if (typeof arabic === 'string' && arabic.length) { return arabic; }
        if (Array.isArray(arabic) && arabic.length) { return arabic; }
    }
    return entry[field];
}


function localeHref(path) {
    var prefix = (window.I18N_LOCALE === 'ar') ? '/ar' : '';
    if (!path) { return prefix + '/'; }
    return prefix + (path.charAt(0) === '/' ? path : '/' + path);
}

/**
 * A narration's field in the reader's language.
 *
 * The index carries book_ar, chapter_ar, section_ar and part_ar beside the English ones
 * and the API returns them, so metadata on a card can read in Arabic rather than being
 * labelled in Arabic and filled in English. Coverage is partial by design - chapter_ar
 * reaches 88% - so each field falls back on its own.
 */
/**
 * A number in the digits the page is set in.
 *
 * The server formats its numbers through the locale, so a page could show ١٨٩ in its
 * heading and 189 in a card rendered here. Applied to the value rather than the whole
 * string, so "al-qism 10" keeps its words and converts only the 10.
 */
function localeDigits(value) {
    if (value === null || value === undefined) { return value; }
    if (window.I18N_LOCALE !== 'ar') { return value; }
    return String(value).replace(/[0-9]/g, function(digit) {
        return String.fromCharCode(0x0660 + Number(digit));
    });
}

function localeField(narration, field) {
    if (!narration) { return undefined; }
    if (window.I18N_LOCALE === 'ar') {
        var arabic = narration[field + '_ar'];
        if (typeof arabic === 'string' && arabic.length) { return localeDigits(arabic); }
        var extra = narration.additionalProperties;
        if (extra && typeof extra[field + '_ar'] === 'string' && extra[field + '_ar'].length) {
            return localeDigits(extra[field + '_ar']);
        }
        // Reached when the row has no Arabic reading. The English is still worth
        // showing, and a number in it is still worth writing in Arabic digits.
        return localeDigits(narration[field]);
    }
    return narration[field];
}

var vueApp;
var currentQueryText = '';
var bookBlurbs;
var readingFacetData = {};
var heroFacetConfig = [
    { key: 'volume', selectId: 'heroVolumeSelect', fieldAttr: 'data-hero-facet' },
    { key: 'part', selectId: 'heroPartSelect', fieldAttr: 'data-hero-facet' },
    { key: 'section', selectId: 'heroSectionSelect', fieldAttr: 'data-hero-facet' },
    { key: 'chapter', selectId: 'heroChapterSelect', fieldAttr: 'data-hero-facet' }
];
var browseFacetConfig = [
    { key: 'volume', selectId: 'browseVolumeSelect', fieldAttr: 'data-browse-facet' },
    { key: 'part', selectId: 'browsePartSelect', fieldAttr: 'data-browse-facet' },
    { key: 'section', selectId: 'browseSectionSelect', fieldAttr: 'data-browse-facet' },
    { key: 'chapter', selectId: 'browseChapterSelect', fieldAttr: 'data-browse-facet' }
];
var readingFacetConfig = [
    { key: 'volume', selectId: 'readingVolumeSelect', fieldAttr: 'data-reading-facet' },
    { key: 'part', selectId: 'readingPartSelect', fieldAttr: 'data-reading-facet' },
    { key: 'section', selectId: 'readingSectionSelect', fieldAttr: 'data-reading-facet' },
    { key: 'chapter', selectId: 'readingChapterSelect', fieldAttr: 'data-reading-facet' }
];
var facetKeys = ['volume', 'part', 'section', 'chapter'];
var readingNavOrder = ['chapter', 'section', 'part', 'volume'];
var optionalFiltersHint = '';
var searchMatchMode = 'flexible';
var suppressSearchGlow = false;
var suppressKeyboardSearchSubmitUntil = 0;
var searchSuggestionNavigationArmed = false;
var welcomeContentLoading = false;
var welcomeContentInitialized = false;
var SEARCH_PLACEHOLDER_DEFAULT = '';
// The examples type themselves out in the search box, so they are the first thing a
// visitor reads. On the Arabic site they lead in Arabic; both lists keep one example
// from the other language, because the corpus is searchable in both either way.
var SEARCH_PLACEHOLDER_EXAMPLES = (window.I18N_LOCALE === 'ar')
    ? ['اهل البيت', '"الصلاة"', 'anger']
    : ['anger', '"Household of the Prophet"', 'اهل البيت'];
var searchPlaceholderAnimation = {
    timer: null,
    control: null,
    exampleIndex: 0,
    charIndex: 0,
    deleting: false
};
var SEARCH_PAGE_SIZE = 100;
var INITIAL_VISIBLE_NARRATIONS = 16;
var REVEAL_BATCH_SIZE = 12;
var INITIAL_VISIBLE_TAG_FILTERS = 15;
/** Pins the search takes, mirrored from SearchFacets on the server, which is what enforces them. */
var FACET_MAX_BOOKS = 5;
var FACET_MAX_NARRATORS = 3;
var FACET_MAX_VERSES = 3;
/** Elasticsearch refuses from + size past index.max_result_window; checked on the served index. */
var SEARCH_WINDOW_CAP = 10000;
var NARRATOR_ID_PATTERN = /^n\d{6}$/;
var NOTES_COLLAPSE_THRESHOLD = 600;
var NARRATION_COLLAPSE_THRESHOLD = 700;
var MOBILE_VISIBLE_TAGS = 2;
var similarLoadingMinDurationMs = 550;
var scopeFieldKeys = ['book', 'volume', 'part', 'section', 'chapter'];
var SIDECAR_WIDTH_STORAGE_KEY = 'rewayaat_sidecar_width';
var pendingSearchUpdateToast = null;
var pendingArabicSuggestionToast = null;
var authState = {
    authenticated: false,
    user: null
};
var userCollectionsCache = [];
var SIMILAR_ARABIC_DIACRITIC_PATTERN = /[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g;
var SIMILAR_NON_ARABIC_PATTERN = /[^\u0621-\u064A\u0660-\u0669\u06F0-\u06F90-9\s]/g;
var SIMILAR_MULTI_SPACE_PATTERN = /\s+/g;
var SIMILAR_ARABIC_TOKEN_PATTERN = /[\u0621-\u064A\u0660-\u0669\u06F0-\u06F90-9\u064B-\u065F\u0670\u06D6-\u06ED\u0640]+/g;

/** A query carrying a hierarchy scope and no search terms: browsing, not searching. */
function isPureScopeQuery(query) {
    var state = extractQueryState(query);
    return state.hasScope && state.keywordTerms.length === 0;
}

/**
 * Sends a pure-scope query to the page that already exists for it.
 *
 * <p>Calls onFallback instead of navigating whenever the scope cannot be honoured exactly,
 * because /v1/browse/page degrades rather than failing: ask it for book + chapter without
 * the volume and part between them and it answers with the book's URL, having quietly
 * dropped the chapter. Redirecting on that would throw away the reader's filter and land
 * them on 14,242 narrations when they asked for seven. So the resolved URL is only used
 * when it reaches the deepest level the query actually named.
 *
 * <p>A section is never deep enough on its own. It has no page - it is the chapter's
 * number - so a scope that names one without a chapter falls back to a search that can
 * still honour it.
 */
function resolveScopedBrowsePage(query, onFallback) {
    var filters = extractQueryState(query).scopeFilters;
    if (!filters.book || (filters.section && !filters.chapter)) {
        onFallback();
        return;
    }
    var deepest = filters.chapter ? 'chapterUrl'
            : filters.part ? 'partUrl'
            : filters.volume ? 'volumeUrl'
            : 'bookUrl';

    var params = new URLSearchParams();
    ['book', 'volume', 'part', 'section', 'chapter'].forEach(function(key) {
        if (filters[key]) {
            params.set(key, filters[key]);
        }
    });

    fetch('/v1/browse/page?' + params.toString(), { credentials: 'same-origin' })
        .then(function(resp) { return resp.ok ? resp.json() : null; })
        .then(function(data) {
            var url = data && data.ok ? data[deepest] : null;
            if (url) {
                // replace, not assign: the scoped URL is a staging post, and leaving it in
                // history means Back returns here and redirects forward again.
                // The API names the English page; the reader stays in the language they are reading.
                window.location.replace(localeHref(url));
                return;
            }
            onFallback();
        })
        .catch(onFallback);
}

/**
 * Main entry point to the website. If does not exist, display default welcome
 * content. If there is a valid query, setup a Vue.js instance to display it.s
 */
function loadQuery(query, page = 1, sortFields, skipBrowseRedirect) {
    query = resolveInitialQueryInput(query);
    // A query that is nothing but a scope - book:"Al-Kāfi", or that plus a volume - is a
    // request to browse, not to search. Those pages exist and are server-rendered, so send
    // the reader to the real URL instead of rendering a scoped result set here.
    // A pin beside the scope means the reader asked for a search, and the browse page has
    // nowhere to put a narrator: redirecting would silently lose it.
    if (!skipBrowseRedirect && query && !isCollectionMode() && !hasFacetParams()
            && isPureScopeQuery(query)) {
        resolveScopedBrowsePage(query, function() {
            loadQuery(query, page, sortFields, true);
        });
        return;
    }
    if (isCollectionMode()) {
        $.getJSON("/book_blurbs.json", function(book_blurbs) {
            bookBlurbs = book_blurbs;
            setupVue(query || '', page, sortFields);
            syncChromeForQuery(query || '', sortFields);
        });
        return;
    }
    if (query) {
        // validate query
        if (validQuery(query)) {
            // track search event
            if (typeof gtag === 'function') {
                gtag('event', 'search', { search_term: query });
            }
            // display query in search bar
            displayQuery(query);
            // load book blurbs
            $.getJSON("/book_blurbs.json", function(book_blurbs) {
                bookBlurbs = book_blurbs
                // load the query
                setupVue(query, page, sortFields);
                syncChromeForQuery(query, sortFields);
            });
            // Update latest new bar
            //setLatestNewsBarHTML();
        } else {
            swal(
                t('js.invalidQueryTitle', 'Invalid Query'),
                t('js.invalidQueryBody',
                  'Please ensure the entered query is greater than three characters long!'),
                "error");
            displayWelcomeContent();
        }
    } else if (hasFacetParams()) {
        // A filter with no words: /?narrator=n000394 lists a narrator's narrations. The
        // query is empty on purpose and skips validQuery, which wants two characters; the
        // welcome page stays out of it.
        $.getJSON("/book_blurbs.json", function(book_blurbs) {
            bookBlurbs = book_blurbs;
            setupVue('', 1, sortFields);
            syncChromeForQuery('', sortFields, true);
        });
    } else {
        //setLatestNewsBarHTML('Our team has recently added <b><a target="_blank" style="color: black;text-decoration: underline;" href="' + window.location.href + '?q=book:%22al-amali%22">Al-Amali</a></b>, <b><a target="_blank" style="color: black;text-decoration: underline;" href="' + window.location.href + '?q=book%3A%22Khisal%22">Al Khisal</a></b> and <b><a target="_blank" style="color: black;text-decoration: underline;" href="' + window.location.href + '?q=book%3A%22Uyun%22">Uyun Akhbar Al-Rida</a></b> to our Collection!');
        // show default mark-down welcome page
        displayWelcomeContent();
        // load book blurbs
        $.getJSON("/book_blurbs.json", function(book_blurbs) {
            bookBlurbs = book_blurbs
        });
    }
}

function resolveInitialQueryInput(fallbackQuery) {
    var urlQuery = '';
    try {
        var params = new URLSearchParams(window.location.search || '');
        urlQuery = params.get('q') || '';
    } catch (e) {
        urlQuery = '';
    }
    if (urlQuery && String(urlQuery).trim().length > 0) {
        return String(urlQuery);
    }
    return fallbackQuery == null ? '' : String(fallbackQuery);
}

function resolveCollectionIdParam() {
    try {
        return String(new URLSearchParams(window.location.search || '').get('collection_id') || '').trim();
    } catch (e) {
        return '';
    }
}

function isCollectionMode() {
    return !!resolveCollectionIdParam();
}

/** The values of a repeatable URL param, trimmed, with the empty ones dropped. */
function getInitialParamValues(name) {
    try {
        return new URLSearchParams(window.location.search || '').getAll(name).map(function(value) {
            return String(value || '').trim();
        }).filter(function(value) {
            return !!value;
        });
    } catch (e) {
        return [];
    }
}

/**
 * The book and narrator pins in the address. Not validated here: the server normalises them
 * (case, duplicates, caps, merged narrators) and answers with the pins it applied, which
 * the page then adopts and writes back to the address bar.
 */
function getInitialFacetParams() {
    if (isCollectionMode()) {
        // The collections endpoint filters by tags only.
        return { books: [], narrators: [], verses: [] };
    }
    return {
        books: getInitialParamValues('book'),
        narrators: getInitialParamValues('narrator'),
        verses: getInitialParamValues('verse')
    };
}

function hasFacetParams() {
    var facets = getInitialFacetParams();
    return getInitialTopicTags().length > 0 || facets.books.length > 0 || facets.narrators.length > 0
        || facets.verses.length > 0;
}

/**
 * The one writer of a search URL's query string, so that two views of the same filter state
 * always have the same address: q, match_mode, topic_tags, book, narrator, then the rest.
 * Returns '' or a string starting with '?'.
 */
function buildSearchUrl(state) {
    var parts = [];
    var add = function(key, value) {
        parts.push(encodeURIComponent(key) + '=' + encodeURIComponent(value));
    };
    if (state.q) {
        add('q', state.q);
    }
    if (state.matchMode) {
        add('match_mode', state.matchMode);
    }
    (state.topicTags || []).forEach(function(tag) { add('topic_tags', tag); });
    (state.books || []).forEach(function(slug) { add('book', slug); });
    (state.narrators || []).forEach(function(id) { add('narrator', id); });
    (state.verses || []).forEach(function(key) { add('verse', key); });
    (state.extra || []).forEach(function(pair) {
        if (pair[1] !== '' && pair[1] !== null && pair[1] !== undefined) {
            add(pair[0], pair[1]);
        }
    });
    return parts.length ? '?' + parts.join('&') : '';
}

function sameList(left, right) {
    return left.length === right.length && left.every(function(value, index) {
        return value === right[index];
    });
}

/** gtag 'filter' event for every pin and unpin (issue #170, section 8.10). */
function trackFilter(type, value, action) {
    if (typeof gtag === 'function') {
        gtag('event', 'filter', { filter_type: type, filter_value: value, action: action });
    }
}

function visibleFilterCount(mobile) {
    return mobile ? 5 : INITIAL_VISIBLE_TAG_FILTERS;
}

function collapseOptions(options, expanded, mobile) {
    return expanded ? options : options.slice(0, visibleFilterCount(mobile));
}

/** Pinned first, then by count (an uncounted pin is not worse than a counted one), then by name. */
function pinnedFirstByCount(left, right) {
    if (left.pinned !== right.pinned) {
        return left.pinned ? -1 : 1;
    }
    var l = left.count === null ? -1 : left.count;
    var r = right.count === null ? -1 : right.count;
    if (r !== l) {
        return r - l;
    }
    return left.label.localeCompare(right.label);
}

/**
 * Which of the three filter sections start open: none. The results come first; the pins
 * are on show in the «Filtered by» row and in each closed section's summary line.
 */
function initialFacetOpen() {
    return { topic: false, book: false, narrator: false, verse: false };
}

function getInitialTopicTags() {
    try {
        var params = new URLSearchParams(window.location.search || '');
        return params.getAll('topic_tags').map(function(tag) {
            return String(tag || '').trim();
        }).filter(function(tag) {
            return !!tag;
        });
    } catch (e) {
        return [];
    }
}

function setLatestNewsBarHTML(htmlCode) {
    document.getElementById("latest-news-bar").innerHTML = htmlCode;
}

function matchStart(params, data) {
    params.term = params.term || '';
    if (data.text.toUpperCase().indexOf(params.term.toUpperCase()) == 0) {
        return data;
    }
    return false;
}

$(document).ready(function() {
    // handle resize
    $(window).resize(changeCardWidth);
    changeCardWidth();
    // configure raven
    Raven.config('https://b0e8263fd0ca4b88b2c51043a51df738@sentry.io/289790').install()
    setupGlobalSearchSubmit();
    setupSearchHelpHint();
    initAuthUI();
    handleAuthQueryActions();
    refreshAuthState();
});

var searchSelectControl = null;

/**
 * The suggestion list, on the side the reader is typing on.
 *
 * Tom Select appends the dropdown to <body> — dropdownParent: 'body' — and positions it
 * with an inline `left` taken from the field's left edge, stretched to the field's full
 * width. Our CSS narrows it to its content (width: auto, min 180px), and with only
 * `left` set it collapses against that left edge. In English that is under the caret and
 * right. In Arabic the caret is at the other end of the field, so the list opened a
 * clear 700px away from the word being typed and read as belonging to something else.
 *
 * This cannot be done in CSS. The dropdown is not a descendant of the field, so nothing
 * scoped under .search-entry-shell matches it, and the `left` it would have to beat is
 * an inline style rewritten every time the list opens. So mirror the inset in script,
 * and only for Arabic: English is already correct and is left alone.
 */
function alignSuggestionDropdown(control) {
    if (!control || !control.dropdown || window.I18N_LOCALE !== 'ar') {
        return;
    }
    var shell = document.querySelector('.search-entry-shell');
    if (!shell) {
        return;
    }
    var apply = function() {
        var dropdown = control.dropdown;
        if (!dropdown || dropdown.style.display === 'none') {
            return;
        }
        var width = dropdown.getBoundingClientRect().width;
        if (!width) {
            return;
        }
        // 13px is the inset English gets on its side: the shell's 1px border plus the
        // wrapper's 12px of horizontal padding. Mirrored, the two sites match.
        var edge = shell.getBoundingClientRect().right + window.scrollX;
        dropdown.style.setProperty('left', Math.round(edge - width - 13) + 'px', 'important');
    };
    // Twice: once on the next frame, and once after Tom Select's own positioning pass,
    // which runs on a timeout of its own and would otherwise put `left` back.
    requestAnimationFrame(apply);
    setTimeout(apply, 0);
}

function resetSearchSuggestionDropdown(control) {
    if (!control) {
        return;
    }
    if (typeof control.clearOptions === 'function') {
        control.clearOptions();
    }
    if (typeof control.clearActiveOption === 'function') {
        control.clearActiveOption();
    }
    if (typeof control.refreshOptions === 'function') {
        control.refreshOptions(false);
    }
    if (typeof control.close === 'function') {
        control.close();
    }
}

function updateSearchPlaceholder(control) {
    if (!control || !control.control_input) {
        return;
    }
    var hasItems = Array.isArray(control.items) && control.items.length > 0;
    if (hasItems) {
        stopSearchPlaceholderAnimation(control, '');
        return;
    }
    syncSearchPlaceholderAnimation(control);
}

function isHomeSearchPlaceholderContext(control) {
    var queryBar = document.getElementById('queryBar');
    if (!control || !control.control_input || !queryBar) {
        return false;
    }
    return queryBar.classList.contains('home-search') && queryBar.contains(control.control_input);
}

function getSearchGhostElement(control) {
    var queryBar = document.getElementById('queryBar');
    if (!control || !queryBar || !queryBar.querySelector) {
        return null;
    }
    return queryBar.querySelector('#searchGhostText');
}

function canAnimateSearchPlaceholder(control) {
    if (!isHomeSearchPlaceholderContext(control) || !control || !control.control_input) {
        return false;
    }
    if (Array.isArray(control.items) && control.items.length > 0) {
        return false;
    }
    if ((control.control_input.value || '').trim()) {
        return false;
    }
    return true;
}

function stopSearchPlaceholderAnimation(control, placeholderText) {
    if (searchPlaceholderAnimation.timer) {
        clearTimeout(searchPlaceholderAnimation.timer);
        searchPlaceholderAnimation.timer = null;
    }
    var ghost = getSearchGhostElement(control);
    if (ghost) {
        ghost.textContent = '';
        ghost.classList.remove('is-visible');
    }
    if (control && control.control_input) {
        control.control_input.placeholder = placeholderText == null ? '' : placeholderText;
        if (typeof control.inputState === 'function') {
            control.inputState();
        }
    }
    if (!control || searchPlaceholderAnimation.control === control) {
        searchPlaceholderAnimation.control = control || null;
        searchPlaceholderAnimation.charIndex = 0;
        searchPlaceholderAnimation.deleting = false;
    }
}

function scheduleSearchPlaceholderAnimation(control, delay) {
    if (searchPlaceholderAnimation.timer) {
        clearTimeout(searchPlaceholderAnimation.timer);
    }
    searchPlaceholderAnimation.timer = setTimeout(function() {
        tickSearchPlaceholderAnimation(control);
    }, delay);
}

function startSearchPlaceholderAnimation(control) {
    if (!control || !control.control_input) {
        return;
    }
    if (searchPlaceholderAnimation.control !== control) {
        searchPlaceholderAnimation.control = control;
        searchPlaceholderAnimation.exampleIndex = 0;
        searchPlaceholderAnimation.charIndex = 0;
        searchPlaceholderAnimation.deleting = false;
    }
    scheduleSearchPlaceholderAnimation(control, 240);
}

function tickSearchPlaceholderAnimation(control) {
    if (!control || !control.control_input) {
        return;
    }
    if (!canAnimateSearchPlaceholder(control)) {
        stopSearchPlaceholderAnimation(control, '');
        return;
    }
    var ghost = getSearchGhostElement(control);
    if (!ghost) {
        stopSearchPlaceholderAnimation(control, '');
        return;
    }
    ghost.classList.add('is-visible');
    var example = SEARCH_PLACEHOLDER_EXAMPLES[searchPlaceholderAnimation.exampleIndex % SEARCH_PLACEHOLDER_EXAMPLES.length] || '';
    if (!searchPlaceholderAnimation.deleting) {
        searchPlaceholderAnimation.charIndex = Math.min(example.length, searchPlaceholderAnimation.charIndex + 1);
        ghost.textContent = example.slice(0, searchPlaceholderAnimation.charIndex);
        if (searchPlaceholderAnimation.charIndex >= example.length) {
            searchPlaceholderAnimation.deleting = true;
            scheduleSearchPlaceholderAnimation(control, 1300);
            return;
        }
        scheduleSearchPlaceholderAnimation(control, 84);
        return;
    }
    searchPlaceholderAnimation.charIndex = Math.max(0, searchPlaceholderAnimation.charIndex - 1);
    ghost.textContent = example.slice(0, searchPlaceholderAnimation.charIndex);
    if (searchPlaceholderAnimation.charIndex <= 0) {
        searchPlaceholderAnimation.deleting = false;
        searchPlaceholderAnimation.exampleIndex = (searchPlaceholderAnimation.exampleIndex + 1) % SEARCH_PLACEHOLDER_EXAMPLES.length;
        scheduleSearchPlaceholderAnimation(control, 260);
        return;
    }
    scheduleSearchPlaceholderAnimation(control, 56);
}

function syncSearchPlaceholderAnimation(control) {
    if (!control || !control.control_input) {
        return;
    }
    if (canAnimateSearchPlaceholder(control)) {
        control.control_input.placeholder = '';
        if (typeof control.inputState === 'function') {
            control.inputState();
        }
        startSearchPlaceholderAnimation(control);
        return;
    }
    stopSearchPlaceholderAnimation(control, SEARCH_PLACEHOLDER_DEFAULT);
}

/** Whether the row Tom Select has highlighted is the first one the list shows. */
function firstSuggestionIsHighlighted(control) {
    if (!control || !control.isOpen || !control.activeOption || !control.dropdown_content) {
        return false;
    }
    return control.dropdown_content.querySelector('.option[data-selectable]') === control.activeOption;
}

function setupSelect2EnterKeyListener(select2_id) {
    if (!searchSelectControl || !searchSelectControl.control_input) {
        return;
    }
    var input = searchSelectControl.control_input;
    if (input.dataset.boundSearchInput === 'true') {
        return;
    }
    input.dataset.boundSearchInput = 'true';
    // Tom Select highlights the first row as the list opens, so the first ↓ went to the
    // second — and choosing a man now opens his page, so «زرارة بن أع», ↓, Enter opened
    // ʿUbayd b. Zurāra. The first ↓ takes the first row. Capturing, so it runs before Tom
    // Select's own key handler on this input moves the highlight.
    input.addEventListener('keydown', function(e) {
        if (e.key === 'ArrowDown' && !searchSuggestionNavigationArmed
                && firstSuggestionIsHighlighted(searchSelectControl)) {
            searchSuggestionNavigationArmed = true;
            e.preventDefault();
            e.stopImmediatePropagation();
        }
    }, true);
    input.addEventListener('keydown', function(e) {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            searchSuggestionNavigationArmed = true;
            return;
        }
        if (e.key === 'Escape') {
            searchSuggestionNavigationArmed = false;
            return;
        }
        if (e.key === 'Enter') {
            if (searchSuggestionNavigationArmed && hasActiveSearchSuggestionSelection()) {
                searchSuggestionNavigationArmed = false;
                return;
            }
            e.preventDefault();
            e.stopPropagation();
            e.stopImmediatePropagation();
            // Enter searches. It used to only turn the typed word into a term and
            // wait for a second Enter, which is a reasonable way to build a
            // multi-term query and an unreasonable thing to do to someone who has
            // typed a word into a search box and pressed Enter: nothing they can see
            // happens, so the box reads as broken.
            //
            // Committing and submitting keeps the multi-term flow anyway. The term
            // just typed becomes a chip and stays in the box on the results page, so
            // typing a second word and pressing Enter again searches for both — one
            // key per term either way, with results in between instead of silence.
            var pendingForEnter = (input.value || '').trim();
            if (pendingForEnter) {
                markKeyboardSearchTermCommit();
                commitPendingSearchTermsToControl([pendingForEnter]);
                indicatePendingSearchTerms();
            }
            submitSearchQuery();
            return;
        }
        if (e.key === 'Tab' && !e.shiftKey) {
            var pending = (input.value || '').trim();
            if (!pending) {
                return;
            }
            e.preventDefault();
            e.stopPropagation();
            markKeyboardSearchTermCommit();
            autocompletePendingSearchTerm(pending);
        }
    }, true);
    input.addEventListener('input', function() {
        searchSuggestionNavigationArmed = false;
        if ((input.value || '').trim()) {
            indicatePendingSearchTerms();
        }
        updateSearchPlaceholder(searchSelectControl);
    });
    input.addEventListener('focus', function() {
        searchSuggestionNavigationArmed = false;
        updateSearchPlaceholder(searchSelectControl);
    });
    input.addEventListener('blur', function() {
        searchSuggestionNavigationArmed = false;
        setTimeout(function() {
            updateSearchPlaceholder(searchSelectControl);
        }, 40);
    });
}

function hasActiveSearchSuggestionSelection() {
    if (!searchSelectControl) {
        return false;
    }
    if (searchSelectControl.activeOption && searchSelectControl.activeOption.getAttribute && searchSelectControl.activeOption.getAttribute('data-selectable') !== null) {
        return true;
    }
    var dropdown = searchSelectControl.dropdown_content;
    if (!dropdown || !dropdown.querySelector) {
        return false;
    }
    return !!dropdown.querySelector('.active[data-selectable]');
}

function autocompletePendingSearchTerm(pendingText) {
    var pending = (pendingText || '').trim();
    if (!pending) {
        return;
    }
    resolveFirstSearchSuggestion(pending).then(function(suggested) {
        var token = (suggested || '').trim();
        if (!token) {
            token = pending;
        }
        commitPendingSearchTermsToControl([token]);
        indicatePendingSearchTerms();
        if (searchSelectControl && searchSelectControl.control_input) {
            searchSelectControl.control_input.focus();
        }
    });
}

function sanitizeAutocompleteSuggestionValue(value) {
    var token = (value || '').trim();
    if (!token) {
        return '';
    }
    if (token === '$create') {
        return '';
    }
    if (/^add\s+["'`]?/i.test(token)) {
        return '';
    }
    return token;
}

function resolveFirstSearchSuggestion(pending) {
    var fallback = Promise.resolve('');
    if (!searchSelectControl) {
        return fallback;
    }
    if (typeof searchSelectControl.refreshOptions === 'function') {
        searchSelectControl.refreshOptions(true);
    }
    var loaded = firstLoadedSearchSuggestion(searchSelectControl);
    if (loaded) {
        return Promise.resolve(loaded);
    }
    var trimmed = (pending || '').trim();
    if (trimmed.length < 2 || trimmed.indexOf(' ') >= 0) {
        return fallback;
    }
    var url = '/v1/terms/top?size=1&term=' + encodeURIComponent(trimmed.replace(/["']/g, ""));
    return fetch(url)
        .then(function(response) { return response.json(); })
        .then(function(data) {
            if (!Array.isArray(data) || !data.length) {
                return '';
            }
            return sanitizeAutocompleteSuggestionValue(String(data[0] || ''));
        })
        .catch(function() {
            return '';
        });
}

function firstLoadedSearchSuggestion(control) {
    if (!control) {
        return '';
    }
    if (control.currentResults && Array.isArray(control.currentResults.items) && control.currentResults.items.length) {
        for (var idx = 0; idx < control.currentResults.items.length; idx++) {
            var first = control.currentResults.items[idx];
            if (!first) {
                continue;
            }
            if (typeof first.id !== 'undefined' && first.id !== null) {
                var currentResultId = sanitizeAutocompleteSuggestionValue(String(first.id));
                if (currentResultId) {
                    return currentResultId;
                }
            }
            if (typeof first.value !== 'undefined' && first.value !== null) {
                var currentResultValue = sanitizeAutocompleteSuggestionValue(String(first.value));
                if (currentResultValue) {
                    return currentResultValue;
                }
            }
        }
    }
    var dropdown = control.dropdown_content;
    if (dropdown && dropdown.querySelector) {
        var optionNodes = dropdown.querySelectorAll('[data-selectable]');
        for (var i = 0; i < optionNodes.length; i++) {
            var optionNode = optionNodes[i];
            if (optionNode.classList && optionNode.classList.contains('create')) {
                continue;
            }
            var nodeValue = optionNode.getAttribute('data-value');
            if (nodeValue && nodeValue.trim()) {
                var dropdownValue = sanitizeAutocompleteSuggestionValue(nodeValue);
                if (dropdownValue) {
                    return dropdownValue;
                }
            }
        }
    }
    return '';
}

function isSearchBarFocused() {
    var active = document.activeElement;
    if (!active) {
        return false;
    }
    if (active.id === 'searchTerms') {
        return true;
    }
    if (active.closest && active.closest('#queryBar')) {
        return true;
    }
    return false;
}

function markKeyboardSearchTermCommit() {
    suppressKeyboardSearchSubmitUntil = Date.now() + 400;
}

function shouldTriggerSearchOnEnter(pendingTerms, suppressUntil, now) {
    if (Array.isArray(pendingTerms) && pendingTerms.length) {
        return false;
    }
    return Number(now || Date.now()) >= Number(suppressUntil || 0);
}

function setupGlobalSearchSubmit() {
    document.addEventListener('keydown', function(e) {
        if (e.key !== 'Enter') {
            return;
        }
        if (isSearchBarFocused()) {
            return;
        }
        // Enter on a control activates that control. This listener used to treat every Enter
        // on the page as a request to search, which made a focused filter pill unusable by
        // keyboard: it re-ran the search and reloaded the page instead of toggling the pin.
        var target = e.target && e.target.closest ? e.target : null;
        if (target && target.closest('button, a[href], select, textarea, .search-facet, .search-active-filters')) {
            return;
        }
        if (!shouldTriggerSearchOnEnter(getPendingSearchTerms(), suppressKeyboardSearchSubmitUntil, Date.now())) {
            e.preventDefault();
            return;
        }
        submitSearchQuery();
    });
}

function setupSearchHelpHint() {
    var btn = document.getElementById('searchModeHelpBtn');
    if (!btn || btn.dataset.bound === 'true') {
        return;
    }
    btn.addEventListener('click', function(e) {
        e.preventDefault();
        var msg = t('js.searchModesBody',
            "Precise: exact words and exact phrases.\n\nFlexible: tolerates spelling variants and partial matches.");
        if (typeof swal === 'function') {
            swal(t('js.searchModesTitle', 'Search Modes'), msg, 'info');
        } else {
            alert(msg);
        }
    });
    btn.dataset.bound = 'true';
}

function removeArabicText(text) {
    return text.replace(/[^\x00-\x7F]/g, "").trim();
}

function getSelectedSearchTerms() {
    if (searchSelectControl && Array.isArray(searchSelectControl.items)) {
        return searchSelectControl.items.slice();
    }
    var queryBar = document.getElementById("searchTerms");
    if (!queryBar) {
        return [];
    }
    var terms = [];
    for (var i = 0, len = queryBar.options.length; i < len; i++) {
        var opt = queryBar.options[i]
        if (opt.selected === true) {
            terms.push(opt.value);
        }
    }
    return terms;
}

function getPendingSearchTerms() {
    if (!searchSelectControl || !searchSelectControl.control_input) {
        return [];
    }
    var pending = (searchSelectControl.control_input.value || '').trim();
    if (!pending) {
        return [];
    }
    return splitQuery(pending)
        .map(function(term) { return (term || '').trim(); })
        .filter(function(term) { return term.length > 0; });
}

function mergeSearchTerms(selectedTerms, pendingTerms) {
    var merged = [];
    var seen = {};
    function addTerm(raw) {
        var term = (raw || '').trim();
        if (!term) {
            return;
        }
        var key = normalizeTermForCompare(term);
        if (seen[key]) {
            return;
        }
        seen[key] = true;
        merged.push(term);
    }
    (Array.isArray(selectedTerms) ? selectedTerms : []).forEach(addTerm);
    (Array.isArray(pendingTerms) ? pendingTerms : []).forEach(addTerm);
    return merged;
}

function commitPendingSearchTermsToControl(terms) {
    if (!searchSelectControl || !Array.isArray(terms) || !terms.length) {
        return;
    }
    terms.forEach(function(term) {
        if (!searchSelectControl.options[term]) {
            searchSelectControl.addOption({ value: term, text: term });
        }
        if (searchSelectControl.items.indexOf(term) === -1) {
            searchSelectControl.addItem(term, true);
        }
    });
    if (typeof searchSelectControl.clearTextbox === 'function') {
        searchSelectControl.clearTextbox();
    } else if (typeof searchSelectControl.setTextboxValue === 'function') {
        searchSelectControl.setTextboxValue('');
    }
    updateSearchPlaceholder(searchSelectControl);
    resetSearchSuggestionDropdown(searchSelectControl);
}

function apiJSON(url, options) {
    var opts = options || {};
    opts.credentials = 'same-origin';
    if (opts.body && (!opts.headers || !opts.headers['Content-Type'])) {
        opts.headers = opts.headers || {};
        opts.headers['Content-Type'] = 'application/json';
    }
    return fetch(url, opts).then(function(resp) {
        return resp.json().catch(function() { return {}; }).then(function(data) {
            return { ok: resp.ok, status: resp.status, data: data };
        });
    });
}

function showToast(message, type) {
    if (typeof Noty === 'undefined') {
        return;
    }
    new Noty({
        text: message,
        theme: 'mint',
        type: type || 'information',
        layout: 'topRight',
        timeout: type === 'success' ? 6000 : 2600,
        progressBar: false,
        closeWith: ['click', 'button']
    }).show();
}

function showSearchUpdateToast() {
    if (typeof Noty === 'undefined') {
        return;
    }
    if (pendingSearchUpdateToast && typeof pendingSearchUpdateToast.close === 'function') {
        pendingSearchUpdateToast.close();
    }
    pendingSearchUpdateToast = new Noty({
        text: '<div class="search-update-toast"><span class="search-update-toast__label">Search updated</span><span class="search-update-toast__cta">Click Search to update your results</span></div>',
        theme: 'mint',
        type: 'information',
        layout: 'topRight',
        timeout: 7000,
        progressBar: false,
        closeWith: ['click', 'button'],
        callbacks: {
            onShow: function() {
                if (this.barDom) {
                    this.barDom.style.cursor = 'pointer';
                }
            },
            onClick: function() {
                submitSearchQuery();
            },
            onClose: function() {
                pendingSearchUpdateToast = null;
            }
        }
    }).show();
}

function closeArabicSuggestionToast() {
    if (pendingArabicSuggestionToast && typeof pendingArabicSuggestionToast.close === 'function') {
        pendingArabicSuggestionToast.close();
    }
    pendingArabicSuggestionToast = null;
}

function showArabicSuggestionToast(terms) {
    if (typeof Noty === 'undefined' || !Array.isArray(terms) || !terms.length) {
        return;
    }
    closeArabicSuggestionToast();
    var safeTerms = terms.slice(0, 3).map(function(term) {
        return String(term || '').trim();
    }).filter(function(term) {
        return !!term;
    });
    if (!safeTerms.length) {
        return;
    }
    var buttonsMarkup = safeTerms.map(function(term) {
        return '<button type="button" class="arabic-suggestion-toast__term" data-suggestion-term="' +
            escapeHtml(term) + '">' + escapeHtml(term) + '</button>';
    }).join('');
    pendingArabicSuggestionToast = new Noty({
        text: '<div class="arabic-suggestion-toast">' +
            '<span class="arabic-suggestion-toast__label">Suggested Arabic Terms</span>' +
            '<span class="arabic-suggestion-toast__hint">Add one to refine this search.</span>' +
            '<div class="arabic-suggestion-toast__terms">' + buttonsMarkup + '</div>' +
            '</div>',
        theme: 'mint',
        type: 'information',
        layout: 'topRight',
        timeout: 15000,
        progressBar: false,
        closeWith: ['click', 'button'],
        callbacks: {
            onShow: function() {
                if (!this.barDom) {
                    return;
                }
                Array.prototype.forEach.call(
                    this.barDom.querySelectorAll('[data-suggestion-term]'),
                    function(button) {
                        button.addEventListener('click', function(event) {
                            event.preventDefault();
                            event.stopPropagation();
                            if (vueApp && typeof vueApp.addArabicSuggestionToSearchBar === 'function') {
                                vueApp.addArabicSuggestionToSearchBar(button.getAttribute('data-suggestion-term'));
                            }
                            closeArabicSuggestionToast();
                        });
                    }
                );
            },
            onClose: function() {
                pendingArabicSuggestionToast = null;
            }
        }
    }).show();
}

function ensureTextValueNode(container, className) {
    if (!container) {
        return null;
    }
    var valueNode = container.querySelector('.' + className);
    if (valueNode) {
        return valueNode;
    }
    valueNode = document.createElement('span');
    valueNode.className = className;
    container.appendChild(valueNode);
    return valueNode;
}

function setContainerValueText(container, className, text) {
    if (!container) {
        return;
    }
    var valueNode = ensureTextValueNode(container, className);
    if (!valueNode) {
        return;
    }
    var nextText = text || '';
    valueNode.textContent = nextText;
    if (nextText) {
        container.setAttribute('title', nextText);
    } else {
        container.removeAttribute('title');
    }
}

function buildAuthPageUrl(mode, extraParams, options) {
    // The sign-in page has an Arabic twin now, so the language is the URL here too.
    var url = new URL(localeHref('/signin.html'), window.location.origin);
    if (mode) {
        url.searchParams.set('mode', mode);
    }
    var opts = options || {};
    if (!opts.skipReturn) {
        var returnPath = window.location.pathname + window.location.search + window.location.hash;
        if (returnPath && returnPath !== '/signin.html') {
            url.searchParams.set('return', returnPath);
        }
    }
    if (extraParams && typeof extraParams === 'object') {
        Object.keys(extraParams).forEach(function(key) {
            var value = extraParams[key];
            if (value !== null && typeof value !== 'undefined' && String(value).trim() !== '') {
                url.searchParams.set(key, value);
            }
        });
    }
    return url.toString();
}

function redirectToAuthPage(mode, extraParams, options) {
    window.location.href = buildAuthPageUrl(mode, extraParams, options);
}

function initAuthUI() {
    var signInBtn = document.getElementById('authSignInBtn');
    var profileBtn = document.getElementById('authProfileBtn');
    var profileShell = document.getElementById('authProfileShell');
    var createCollectionBtn = document.getElementById('createCollectionBtn');
    var collectionsToggleBtn = document.getElementById('collectionsToggleBtn');

    if (signInBtn && !signInBtn.dataset.bound) {
        signInBtn.addEventListener('click', function() {
            redirectToAuthPage('login');
        });
        signInBtn.dataset.bound = 'true';
    }

    var mobileToggle = document.getElementById('authMobileToggle');
    if (mobileToggle && !mobileToggle.dataset.bound) {
        mobileToggle.addEventListener('click', function(e) {
            e.stopPropagation();
            var dropdown = document.getElementById('authMobileDropdown');
            if (dropdown) {
                var isOpen = dropdown.classList.contains('is-open');
                dropdown.classList.toggle('is-open');
                dropdown.setAttribute('aria-hidden', isOpen ? 'true' : 'false');
                mobileToggle.setAttribute('aria-expanded', isOpen ? 'false' : 'true');
            }
        });
        mobileToggle.dataset.bound = 'true';
    }

    // Close mobile dropdown on outside click
    document.addEventListener('click', function(e) {
        var dropdown = document.getElementById('authMobileDropdown');
        var toggle = document.getElementById('authMobileToggle');
        if (dropdown && dropdown.classList.contains('is-open') && !dropdown.contains(e.target) && e.target !== toggle) {
            dropdown.classList.remove('is-open');
            dropdown.setAttribute('aria-hidden', 'true');
            if (toggle) toggle.setAttribute('aria-expanded', 'false');
        }
    });
    if (profileBtn && !profileBtn.dataset.bound) {
        profileBtn.addEventListener('click', function(event) {
            event.preventDefault();
            event.stopPropagation();
            toggleUserProfileMenu();
        });
        profileBtn.dataset.bound = 'true';
    }
    if (collectionsToggleBtn && !collectionsToggleBtn.dataset.bound) {
        collectionsToggleBtn.addEventListener('click', function() {
            var sidebar = document.getElementById('collectionSidebar');
            if (sidebar) {
                sidebar.classList.toggle('d-none');
                collectionsToggleBtn.classList.toggle('is-active');
            }
        });
        collectionsToggleBtn.dataset.bound = 'true';
    }
    if (profileShell && !profileShell.dataset.bound) {
        document.addEventListener('click', function(event) {
            if (!profileShell.contains(event.target)) {
                closeUserProfileMenu();
            }
        });
        document.addEventListener('keydown', function(event) {
            if (event.key === 'Escape') {
                closeUserProfileMenu();
            }
        });
        window.addEventListener('resize', positionUserProfileMenu);
        window.addEventListener('scroll', positionUserProfileMenu, true);
        profileShell.dataset.bound = 'true';
    }
    if (createCollectionBtn && !createCollectionBtn.dataset.bound) {
        createCollectionBtn.addEventListener('click', openCreateCollectionModal);
        createCollectionBtn.dataset.bound = 'true';
    }
}

// Partially persistent header. On phones the nav is two rows (~116px) so the
// search field has room for filter pills, but it is sticky, so that height is
// spent on every screen of reading. Stow it on scroll down, return it on scroll
// up, at the top, and at the bottom of the page.
function initStowingNav() {
    var nav = document.querySelector('.site-nav');
    if (!nav || !window.matchMedia || !window.requestAnimationFrame) {
        return;
    }
    var mobile = window.matchMedia('(max-width: 768px)');
    var lastY = Math.max(0, window.pageYOffset || 0);
    var queued = false;
    // Leave the header alone until the reader is clear of it, and ignore
    // sub-pixel jitter and iOS rubber-banding.
    var STOW_BELOW = 140;
    var MIN_DELTA = 6;

    function show() {
        nav.classList.remove('site-nav--stowed');
    }

    function update() {
        queued = false;
        var y = Math.max(0, window.pageYOffset || 0);
        var delta = y - lastY;
        lastY = y;
        // Desktop, or the reader is typing in the bar we would be hiding.
        if (!mobile.matches || nav.contains(document.activeElement)) {
            show();
            return;
        }
        if (Math.abs(delta) < MIN_DELTA) {
            return;
        }
        var doc = document.documentElement;
        var atBottom = (y + window.innerHeight) >= (doc.scrollHeight - 4);
        if (y <= STOW_BELOW || delta < 0 || atBottom) {
            show();
        } else {
            nav.classList.add('site-nav--stowed');
        }
    }

    window.addEventListener('scroll', function() {
        if (!queued) {
            queued = true;
            window.requestAnimationFrame(update);
        }
    }, { passive: true });
    // Focusing the search must always bring the bar back, even without a scroll.
    nav.addEventListener('focusin', show);
    if (mobile.addEventListener) {
        mobile.addEventListener('change', show);
    } else if (mobile.addListener) {
        mobile.addListener(show);
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initStowingNav);
} else {
    initStowingNav();
}

function refreshAuthState() {
    return apiJSON('/v1/auth/me', { method: 'GET' })
        .then(function(resp) {
            if (!resp.ok) { throw new Error('Sign-in check failed'); }
            var data = resp.data || {};
            authState.known = true;
            authState.authenticated = !!data.authenticated;
            authState.user = data.user || null;
            applyAuthState();
            if (authState.authenticated) {
                loadAndRenderCollections(false);
            } else {
                userCollectionsCache = [];
                renderCollectionsSection([]);
            }
            return authState;
        })
        .catch(function() {
            // Not an answer that they are signed out, and saying so would close an open note.
            if (authState.authenticated) { return authState; }
            authState.user = null;
            userCollectionsCache = [];
            applyAuthState();
            renderCollectionsSection([]);
            return authState;
        });
}

function applyAuthState() {
    var isAuthed = !!authState.authenticated;
    // my-notes.js is shared with the other card renderer and has no auth state of its own.
    window.RWY_AUTH = { authenticated: isAuthed, email: (authState.user && authState.user.email) || '', known: !!authState.known };
    document.dispatchEvent(new CustomEvent('rewayaat:auth'));
    // The phone menu's sign-in item reads this rather than authState, so it cannot
    // disagree with the chip at the other end of the row about who is signed in.
    document.body.classList.toggle('is-authed', isAuthed);
    var signInBtn = document.getElementById('authSignInBtn');
    var profileShell = document.getElementById('authProfileShell');
    var profileBtn = document.getElementById('authProfileBtn');
    var profileName = document.getElementById('authProfileName');
    var profileInitial = document.getElementById('authProfileInitial');
    if (signInBtn) {
        signInBtn.classList.toggle('d-none', isAuthed);
        // The server already rendered this label in the page's language; rebuilding the
        // button here threw that away and put English back on the Arabic page. It threw
        // the label's own element away too, so the word could not be hidden where the bar
        // is crowded — on the pages this file runs on, and on no others, the sign-in
        // button stayed full width between 768px and 992px and squeezed the search field.
        // Rebuilt as elements rather than as a string, so the span survives and the
        // translated word needs no escaping.
        var signInIcon = document.createElement('i');
        signInIcon.className = 'fa fa-right-to-bracket';
        signInIcon.setAttribute('aria-hidden', 'true');
        var signInLabel = document.createElement('span');
        signInLabel.className = 'auth-action__label';
        signInLabel.textContent = t('nav.signin', 'Sign In');
        signInBtn.replaceChildren(signInIcon, signInLabel);
    }
    var mobileToggle = document.getElementById('authMobileToggle');
    if (mobileToggle) {
        mobileToggle.classList.toggle('is-hidden', isAuthed);
    }
    if (profileShell) {
        profileShell.classList.toggle('d-none', !isAuthed);
    }

    // Show/hide collections toggle button
    var collectionsToggleBtn = document.getElementById('collectionsToggleBtn');
    if (collectionsToggleBtn) {
        collectionsToggleBtn.classList.toggle('d-none', !isAuthed);
    }

    if (profileBtn) {
        profileBtn.setAttribute('aria-expanded', 'false');
    }
    if (profileName) {
        // The template renders this through the bundle; rewriting it here with a
        // literal put English back on the Arabic page as soon as auth state settled.
        profileName.textContent = isAuthed
            ? ((authState.user && authState.user.displayName) || t('nav.account', 'Account'))
            : t('nav.account', 'Account');
    }
    if (profileInitial) {
        var source = isAuthed
            ? ((authState.user && (authState.user.displayName || authState.user.email)) || 'R')
            : 'R';
        profileInitial.textContent = String(source).charAt(0).toUpperCase();
    }

    // Update Vue app with collections - use proper reactivity
    if (window.vueApp) {
        window.vueApp.collections = userCollectionsCache || [];
        // Update authStateProxy reactively by copying properties
        if (window.vueApp.authStateProxy) {
            window.vueApp.authStateProxy.authenticated = authState.authenticated;
            window.vueApp.authStateProxy.user = authState.user;
        } else {
            window.vueApp.authStateProxy = authState;
        }
    }

    if (isAuthed) {
        // Pre-build profile menu for instant display
        ensureCollectionsLoaded().then(function(collections) {
            renderUserProfileMenu(Array.isArray(collections) ? collections : []);
        });
    } else {
        closeUserProfileMenu();
    }
    ensurePublicHomeVisible();
}

function closeUserProfileMenu() {
    var profileBtn = document.getElementById('authProfileBtn');
    var profileMenu = document.getElementById('authProfileMenu');
    if (profileBtn) {
        profileBtn.classList.remove('is-open');
        profileBtn.setAttribute('aria-expanded', 'false');
    }
    if (profileMenu) {
        profileMenu.classList.add('d-none');
        profileMenu.classList.remove('profile-dropdown--above');
        profileMenu.setAttribute('aria-hidden', 'true');
        profileMenu.style.maxHeight = '';
        // Cleared too, because a page loaded before this was fixed can still be
        // holding the inline left/top/width that put the panel off the page.
        profileMenu.style.top = '';
        profileMenu.style.left = '';
        profileMenu.style.width = '';
    }
}

/**
 * Keeps the profile menu inside the window vertically. Horizontally it is the
 * stylesheet's job, and this used to fight it.
 *
 * The panel is `position: absolute` under `.profile-menu`, anchored with
 * `inset-inline-end: 0` so it hangs from the chip that opens it and mirrors
 * itself on the Arabic site for free. This function still computed a `left` in
 * viewport coordinates, from when the panel was `position: fixed`, and wrote it
 * inline — where the browser resolved it against `.profile-menu` instead of the
 * window. On the English site the chip sits about 1100px in, so a `left` of 956
 * put the panel at 2063 on a 1385px page: off the right edge, with a horizontal
 * scrollbar under the whole site. Arabic escaped it only because the chip is on
 * the left there and the clamp bottomed out at 12px.
 *
 * So: no left, no top, no width. Only the height is clamped, and a class flips
 * the panel above the chip when there is no room below it.
 */
function positionUserProfileMenu() {
    var profileBtn = document.getElementById('authProfileBtn');
    var profileMenu = document.getElementById('authProfileMenu');
    if (!profileBtn || !profileMenu || profileMenu.classList.contains('d-none')) {
        return;
    }
    var rect = profileBtn.getBoundingClientRect();
    var viewportHeight = window.innerHeight || document.documentElement.clientHeight || 0;
    var gap = 10;
    var below = viewportHeight - rect.bottom - gap - 12;
    var above = rect.top - gap - 12;
    var flip = below < 220 && above > below;
    profileMenu.classList.toggle('profile-dropdown--above', flip);
    profileMenu.style.maxHeight = Math.max(180, flip ? above : below) + 'px';
}

function renderUserProfileMenu(collections) {
    var profileMenu = document.getElementById('authProfileMenu');
    if (!profileMenu) {
        return;
    }
    profileMenu.innerHTML = '';

    var panel = document.createElement('div');
    panel.className = 'profile-dropdown__panel';

    var header = document.createElement('div');
    header.className = 'profile-dropdown__header';
    header.innerHTML =
        '<div class="profile-dropdown__eyebrow">' + escapeHtml(t('js.signedIn', 'Signed in')) + '</div>' +
        '<div class="profile-dropdown__title">' + escapeHtml((authState.user && (authState.user.displayName || authState.user.email)) || t('nav.account', 'Account')) + '</div>' +
        '<div class="profile-dropdown__subtitle">' + escapeHtml((authState.user && authState.user.email) || '') + '</div>';
    panel.appendChild(header);

    var totalSaved = collections.reduce(function(total, item) {
        return total + (Array.isArray(item.hadith_ids) ? item.hadith_ids.length : 0);
    }, 0);
    var stats = document.createElement('div');
    stats.className = 'profile-dropdown__stats';
    stats.innerHTML =
        '<div class="profile-dropdown__stat"><span class="profile-dropdown__stat-inline">'
            + escapeHtml(t('js.collectionsCount', '{0} Collections').replace('{0}', localeDigits(collections.length)))
            + '</span></div>' +
        '<div class="profile-dropdown__stat"><span class="profile-dropdown__stat-inline">'
            + escapeHtml(t('js.savedCount', '{0} Saved hadith').replace('{0}', localeDigits(totalSaved)))
            + '</span></div>';
    panel.appendChild(stats);

    var list = document.createElement('div');
    list.className = 'profile-dropdown__collections';
    if (!collections.length) {
        var empty = document.createElement('div');
        empty.className = 'profile-dropdown__empty';
        empty.textContent = t('js.noCollections',
            'No collections yet. Save a hadith to start building your reading lists.');
        list.appendChild(empty);
    } else {
        // Create "View Collections" dropdown item for mobile
        var collectionsDropdown = document.createElement('div');
        collectionsDropdown.className = 'profile-dropdown__nested';

        var collectionsToggle = document.createElement('div');
        collectionsToggle.className = 'profile-dropdown__toggle';
        collectionsToggle.innerHTML = '<span>' + escapeHtml(t('js.viewCollections', 'View Collections'))
            + '</span><i class="fa fa-angle-down"></i>';

        var collectionsSubmenu = document.createElement('div');
        collectionsSubmenu.className = 'profile-dropdown__submenu';

        collections.forEach(function(collection) {
            var item = document.createElement('div');
            item.className = 'profile-dropdown__submenu-item';
            var count = Array.isArray(collection.hadith_ids) ? collection.hadith_ids.length : 0;
            item.innerHTML =
                '<span class="profile-dropdown__collection-name">' + escapeHtml(collection.name || t('js.collection', 'Collection')) + '</span>' +
                '<span class="profile-dropdown__collection-meta">' + count + ' hadith</span>' +
                '<button class="profile-dropdown__delete-btn" type="button" aria-label="Delete collection"><i class="fa fa-trash-can"></i></button>';

            // Click on the item opens the collection
            item.addEventListener('click', function(event) {
                if (event.target.closest('.profile-dropdown__delete-btn')) return;
                event.preventDefault();
                closeUserProfileMenu();
                openCollectionPage(collection.id, 1, []);
            });

            // Delete button
            var deleteBtn = item.querySelector('.profile-dropdown__delete-btn');
            deleteBtn.addEventListener('click', function(event) {
                event.preventDefault();
                event.stopPropagation();
                if (confirm(t('js.confirmDeleteCollection', 'Delete "{0}"? This cannot be undone.')
                        .replace('{0}', collection.name || t('js.collection', 'Collection')))) {
                    apiJSON('/v1/collections/' + collection.id, { method: 'DELETE' }).then(function(resp) {
                        if (resp.ok && resp.data.ok) {
                            loadAndRenderCollections(false);
                            showToast(t('toast.collectionDeleted', 'Collection deleted.'), 'success');
                        } else {
                            showToast(t('toast.collectionDeleteFailed', 'Could not delete collection.'), 'error');
                        }
                    });
                }
            });

            collectionsSubmenu.appendChild(item);
        });

        // Toggle submenu on click
        var isOpen = false;
        collectionsToggle.addEventListener('click', function(event) {
            event.preventDefault();
            isOpen = !isOpen;
            collectionsSubmenu.classList.toggle('is-open', isOpen);
            collectionsToggle.classList.toggle('is-open', isOpen);
        });

        collectionsDropdown.appendChild(collectionsToggle);
        collectionsDropdown.appendChild(collectionsSubmenu);
        list.appendChild(collectionsDropdown);
    }

    panel.appendChild(list);

    var footer = document.createElement('div');
    footer.className = 'profile-dropdown__footer';

    var createBtn = document.createElement('button');
    createBtn.type = 'button';
    createBtn.className = 'btn btn-link btn-sm px-0';
    createBtn.innerHTML = '<i class="fa fa-plus"></i> ' + t('home.createCollection', 'Create collection');
    createBtn.addEventListener('click', function(event) {
        event.preventDefault();
        closeUserProfileMenu();
        openCreateCollectionModal();
    });
    footer.appendChild(createBtn);

    var signOutBtn = document.createElement('button');
    signOutBtn.type = 'button';
    signOutBtn.className = 'btn btn-primary btn-sm collection-picker-modal__submit';
    signOutBtn.textContent = t('js.signOut', 'Sign Out');
    signOutBtn.addEventListener('click', function(event) {
        event.preventDefault();
        apiJSON('/v1/auth/logout', { method: 'POST' }).then(function() {
            closeUserProfileMenu();
            authState.known = true;
            authState.authenticated = false;
            authState.user = null;
            applyAuthState();
            refreshAuthState();
            showToast(t('toast.signedOut', 'You have been signed out.'), 'information');
        });
    });
    footer.appendChild(signOutBtn);

    panel.appendChild(footer);
    profileMenu.appendChild(panel);
}

function toggleUserProfileMenu() {
    var profileMenu = document.getElementById('authProfileMenu');
    var profileBtn = document.getElementById('authProfileBtn');

    // If menu is already open, close it
    if (profileMenu && !profileMenu.classList.contains('d-none')) {
        closeUserProfileMenu();
        return;
    }

    // If not authenticated, show login
    if (!authState.authenticated) {
        openLoginModal();
        return;
    }

    // Show pre-built menu instantly
    if (profileBtn) {
        profileBtn.classList.add('is-open');
        profileBtn.setAttribute('aria-expanded', 'true');
    }
    if (profileMenu) {
        profileMenu.classList.remove('d-none');
        profileMenu.setAttribute('aria-hidden', 'false');
    }
    positionUserProfileMenu();
}

function ensurePublicHomeVisible() {
    // A filter alone (/?narrator=...) is a search too: the welcome page must not replace it.
    if ((getQueryStringValue('q') || '').trim() || isCollectionMode() || hasFacetParams()) {
        return;
    }
    if (welcomeContentLoading) {
        return;
    }
    var welcome = document.getElementById('welcome');
    if (!welcome) {
        return;
    }
    // Previously this bailed whenever the section had any markup in it. Now the server
    // renders that markup, so "has content" no longer means "has been bound" — only the
    // initialised flag does.
    if (welcomeContentInitialized) {
        return;
    }
    displayWelcomeContent();
}

function openFormModal(title, fields, submitLabel, onSubmit, secondaryAction) {
    var wrapper = document.createElement('div');
    wrapper.className = 'auth-modal';

    var closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'auth-modal-close';
    closeBtn.setAttribute('aria-label', t('js.close', 'Close'));
    closeBtn.innerHTML = '&times;';
    closeBtn.addEventListener('click', function() {
        swal.close();
    });
    wrapper.appendChild(closeBtn);

    fields.forEach(function(field) {
        var label = document.createElement('label');
        label.className = 'auth-modal-label';
        label.textContent = field.label;
        var input = document.createElement('input');
        input.className = 'form-control form-control-sm auth-modal-input';
        input.type = field.type || 'text';
        input.placeholder = field.placeholder || '';
        input.value = field.value || '';
        input.id = field.id;
        wrapper.appendChild(label);
        wrapper.appendChild(input);
    });

    var actionRow = document.createElement('div');
    actionRow.className = 'auth-modal-actions';

    var secondaryActions = [];
    if (secondaryAction) {
        secondaryActions = Array.isArray(secondaryAction) ? secondaryAction : [secondaryAction];
    }
    secondaryActions.forEach(function(action) {
        if (!action || typeof action.onClick !== 'function') {
            return;
        }
        var secondaryBtn = document.createElement('button');
        secondaryBtn.type = 'button';
        secondaryBtn.className = 'btn btn-link btn-sm px-0';
        secondaryBtn.textContent = action.label || t('js.more', 'More');
        secondaryBtn.addEventListener('click', function() {
            swal.close();
            action.onClick();
        });
        actionRow.appendChild(secondaryBtn);
    });

    var submitBtn = document.createElement('button');
    submitBtn.type = 'button';
    submitBtn.className = 'btn btn-primary btn-sm';
    submitBtn.textContent = submitLabel;
    submitBtn.addEventListener('click', function() {
        var values = {};
        fields.forEach(function(field) {
            var input = document.getElementById(field.id);
            values[field.key] = input ? input.value.trim() : '';
        });
        onSubmit(values);
    });
    actionRow.appendChild(submitBtn);
    wrapper.appendChild(actionRow);

    swal({
        title: title,
        content: wrapper,
        buttons: false,
        closeOnClickOutside: false,
        closeOnEsc: false,
        className: 'auth-swal-modal'
    });
}

function openRegisterModal() {
    redirectToAuthPage('register');
}

function openLoginModal() {
    redirectToAuthPage('login');
}

function openResetRequestModal() {
    redirectToAuthPage('reset-request');
}

function openResetConfirmModal(rawToken) {
    if (rawToken) {
        redirectToAuthPage('reset-confirm', { reset_token: rawToken });
    }
}

function handleAuthQueryActions() {
    var verifyToken = getQueryStringValue('verify_token');
    var resetToken = getQueryStringValue('reset_token');
    if (verifyToken || resetToken) {
        var params = {};
        if (verifyToken) {
            params.verify_token = verifyToken;
        }
        if (resetToken) {
            params.reset_token = resetToken;
        }
        var mode = resetToken ? 'reset-confirm' : 'login';
        redirectToAuthPage(mode, params, { skipReturn: true });
    }
}

function removeQueryParam(param) {
    var url = new URL(window.location.href);
    if (!url.searchParams.has(param)) {
        return;
    }
    url.searchParams.delete(param);
    window.history.replaceState({}, '', url.toString());
}

function ensureCollectionsLoaded() {
    if (!authState.authenticated) {
        return Promise.resolve([]);
    }
    return apiJSON('/v1/collections', { method: 'GET' })
        .then(function(resp) {
            userCollectionsCache = (resp.data && resp.data.collections) ? resp.data.collections : [];
            renderCollectionsSection(userCollectionsCache);
            return userCollectionsCache;
        })
        .catch(function() {
            userCollectionsCache = [];
            renderCollectionsSection([]);
            return [];
        });
}

function createCollectionModalShell(title, subtitle) {
    var wrapper = document.createElement('div');
    wrapper.className = 'collection-picker-modal';

    var closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'auth-modal-close';
    closeBtn.setAttribute('aria-label', t('js.close', 'Close'));
    closeBtn.innerHTML = '&times;';
    closeBtn.addEventListener('click', function() {
        swal.close();
    });
    wrapper.appendChild(closeBtn);

    var titleNode = document.createElement('div');
    titleNode.className = 'collection-picker-modal__title';
    titleNode.textContent = title;
    wrapper.appendChild(titleNode);

    if (subtitle) {
        var subtitleNode = document.createElement('div');
        subtitleNode.className = 'collection-picker-modal__subtitle';
        subtitleNode.textContent = subtitle;
        wrapper.appendChild(subtitleNode);
    }

    return wrapper;
}

function openCollectionNameModal(options) {
    var opts = options || {};
    var wrapper = createCollectionModalShell(opts.title || t('js.createCollection', 'Create Collection'), opts.subtitle || '');
    var input = document.createElement('input');
    input.className = 'form-control auth-modal-input collection-picker-modal__input';
    input.type = 'text';
    input.placeholder = opts.placeholder || t('js.collectionName', 'Collection name');
    input.value = opts.defaultValue || '';
    input.id = 'collectionModalNameInput';
    wrapper.appendChild(input);

    var actions = document.createElement('div');
    actions.className = 'collection-picker-modal__actions';

    var submitBtn = document.createElement('button');
    submitBtn.type = 'button';
    submitBtn.className = 'btn btn-primary btn-sm collection-picker-modal__submit';
    submitBtn.textContent = opts.submitLabel || t('js.save', 'Save');
    submitBtn.addEventListener('click', function() {
        opts.onSubmit((input.value || '').trim());
    });
    actions.appendChild(submitBtn);
    wrapper.appendChild(actions);

    swal({
        content: wrapper,
        buttons: false,
        closeOnClickOutside: false,
        closeOnEsc: true,
        className: 'auth-swal-modal'
    });
}

function openCollectionPickerModal(hadithId, collections) {
    var wrapper = createCollectionModalShell(
        t('js.saveHadith', 'Save Hadith'),
        t('js.chooseCollection', 'Choose an existing collection or create a new one.')
    );

    var label = document.createElement('label');
    label.className = 'auth-modal-label';
    label.textContent = t('js.collection', 'Collection');
    wrapper.appendChild(label);

    // Create a select dropdown for existing collections
    var select = document.createElement('select');
    select.className = 'form-control auth-modal-input collection-picker-modal__select';
    select.id = 'collectionPickerSelect';
    select.style.marginBottom = '0.75rem';

    // Add placeholder option
    var placeholderOption = document.createElement('option');
    placeholderOption.value = '';
    placeholderOption.textContent = t('js.selectCollection', 'Select a collection\u2026');
    placeholderOption.disabled = true;
    placeholderOption.selected = true;
    select.appendChild(placeholderOption);

    // Add existing collections first
    var collectionsArray = Array.isArray(collections) ? collections : [];
    collectionsArray.forEach(function(collection) {
        var option = document.createElement('option');
        option.value = collection.name || 'Collection';
        var count = Array.isArray(collection.hadith_ids) ? collection.hadith_ids.length : 0;
        option.textContent = (collection.name || t('js.collection', 'Collection')) + ' (' + formatHadithCount(count) + ')';
        select.appendChild(option);
    });

    // Add "New Collection" option LAST
    var newOption = document.createElement('option');
    newOption.value = '';
    newOption.textContent = t('js.newCollection', '+ New Collection');
    select.appendChild(newOption);

    wrapper.appendChild(select);

    // Container for new collection name input (hidden by default)
    var newCollectionContainer = document.createElement('div');
    newCollectionContainer.id = 'newCollectionContainer';
    newCollectionContainer.style.display = 'none';
    newCollectionContainer.style.marginBottom = '0.75rem';

    var newLabel = document.createElement('label');
    newLabel.className = 'auth-modal-label';
    newLabel.textContent = t('js.newCollectionName', 'New Collection Name');
    newLabel.style.fontSize = '0.85rem';
    newCollectionContainer.appendChild(newLabel);

    var newInput = document.createElement('input');
    newInput.className = 'form-control auth-modal-input collection-picker-modal__input';
    newInput.type = 'text';
    newInput.placeholder = t('js.newCollection', '+ New Collection').replace(/^\+\s*/, '');
    newInput.id = 'newCollectionInput';
    newCollectionContainer.appendChild(newInput);
    wrapper.appendChild(newCollectionContainer);

    var footer = document.createElement('div');
    footer.className = 'collection-picker-modal__actions';

    var manageBtn = document.createElement('button');
    manageBtn.type = 'button';
    manageBtn.className = 'btn btn-link btn-sm px-0';
    manageBtn.textContent = t('js.manageCollections', 'Manage collections');
    manageBtn.addEventListener('click', function() {
        swal.close();
        openUserProfileModal();
    });
    footer.appendChild(manageBtn);

    var submitBtn = document.createElement('button');
    submitBtn.type = 'button';
    submitBtn.className = 'btn btn-primary btn-sm collection-picker-modal__submit';
    submitBtn.textContent = t('js.saveHadith', 'Save Hadith');
    submitBtn.addEventListener('click', function() {
        var selectedValue = select.value;
        var selectedIndex = select.selectedIndex;
        var newCollectionName = (newInput.value || '').trim();

        var collectionName;
        if (selectedIndex > 0 && selectedIndex < select.options.length - 1) {
            // User selected an existing collection
            collectionName = selectedValue;
        } else if (selectedIndex === select.options.length - 1) {
            // User selected "+ New Collection"
            collectionName = newCollectionName || 'New Collection';
        } else {
            // No selection made
            collectionName = newCollectionName || 'New Collection';
        }

        apiJSON('/v1/collections/quick-save', {
            method: 'POST',
            body: JSON.stringify({ hadithId: hadithId, collectionName: collectionName })
        }).then(function(resp) {
            if (!resp.ok || !resp.data.ok) {
                swal(t('js.saveFailedTitle', 'Save failed'), (resp.data && resp.data.message) || t('js.saveFailedBody', 'Could not save hadith.'), 'error');
                return;
            }
            swal.close();
            loadAndRenderCollections(false);
            refreshAuthState();
            showToast('<i class="fa fa-circle-check" style="margin-right:6px;"></i>'
                + t('toast.savedTo', 'Saved to {0}.').replace('{0}',
                    (resp.data.collection && resp.data.collection.name) || collectionName),
                'success');
        });
    });
    footer.appendChild(submitBtn);
    wrapper.appendChild(footer);

    // Show/hide new collection input based on dropdown selection
    select.addEventListener('change', function() {
        if (select.selectedIndex === select.options.length - 1) {
            // "+ New Collection" selected (last option)
            newCollectionContainer.style.display = 'block';
            newInput.focus();
        } else {
            newCollectionContainer.style.display = 'none';
        }
    });

    swal({
        content: wrapper,
        buttons: false,
        closeOnClickOutside: false,
        closeOnEsc: true,
        className: 'auth-swal-modal'
    });
}

function openUserProfileModal() {
    if (!authState.authenticated) {
        openLoginModal();
        return;
    }
    ensureCollectionsLoaded().then(function(collections) {
        var profileBtn = document.getElementById('authProfileBtn');
        var profileMenu = document.getElementById('authProfileMenu');
        renderUserProfileMenu(Array.isArray(collections) ? collections : []);
        if (profileBtn) {
            profileBtn.classList.add('is-open');
            profileBtn.setAttribute('aria-expanded', 'true');
        }
        if (profileMenu) {
            profileMenu.classList.remove('d-none');
            profileMenu.setAttribute('aria-hidden', 'false');
        }
        positionUserProfileMenu();
    });
}

function openCreateCollectionModal() {
    if (!authState.authenticated) {
        rwySignInPrompt(t('toast.signInToCollections', 'Sign in to make collections and see them.'), null, document.activeElement);
        return;
    }
    openCollectionNameModal({
        title: t('home.createCollection', 'Create Collection'),
        subtitle: t('js.createCollectionSubtitle',
            'Create a reading list you can revisit from your profile or the home page.'),
        placeholder: t('js.collectionPlaceholder', 'e.g. Purification Narrations'),
        submitLabel: t('js.create', 'Create'),
        onSubmit: function(name) {
            // Check for duplicate name
            var existing = userCollectionsCache || [];
            var duplicate = existing.some(function(c) {
                return c.name && c.name.trim().toLowerCase() === name.trim().toLowerCase();
            });
            if (duplicate) {
                swal(t('js.duplicateNameTitle', 'Duplicate name'),
                    t('js.duplicateNameBody',
                      'You already have a collection named "{0}". Please choose a different name.')
                        .replace('{0}', escapeHtml(name.trim())), 'warning');
                return;
            }
            apiJSON('/v1/collections', {
                method: 'POST',
                body: JSON.stringify({ name: name })
            }).then(function(resp) {
                if (!resp.ok || !resp.data.ok) {
                    swal(t('js.createFailedTitle', 'Unable to create'),
                        (resp.data && resp.data.message)
                            || t('js.createFailedBody', 'Could not create collection.'), 'error');
                    return;
                }
                swal.close();
                loadAndRenderCollections(false);
                refreshAuthState();
                showToast('<i class="fa fa-circle-check" style="margin-right:6px;"></i>'
                    + t('toast.collectionCreated',
                        'Collection created! You can now save hadith to it using the bookmark button on any narration.'),
                    'success');
            });
        }
    });
}

function openSaveHadithModal(hadithId) {
    if (!authState.authenticated) {
        rwySignInPrompt(t('toast.signInToSave', 'Sign in to save hadith to your collections.'),
            { id: hadithId, what: 'save' }, document.activeElement);
        return;
    }
    ensureCollectionsLoaded().then(function(collections) {
        openCollectionPickerModal(hadithId, collections);
    }).catch(function() {
        swal(t('js.saveUnavailableTitle', 'Save unavailable'),
            t('js.collectionsLoadFailed', 'Unable to load your collections right now.'), 'error');
    });
}

function openCollectionManageModal() {
    if (!authState.authenticated) {
        rwySignInPrompt(t('toast.signInToCollections', 'Sign in to make collections and see them.'), null, document.activeElement);
        return;
    }
    ensureCollectionsLoaded().then(function(collections) {
        if (!collections || !collections.length) {
            openCreateCollectionModal();
            return;
        }
        // Open the full collections modal
        openUserProfileModal();
    }).catch(function() {
        swal(t('js.collectionsUnavailableTitle', 'Collections unavailable'),
            t('js.collectionsLoadFailed', 'Unable to load your collections right now.'), 'error');
    });
}

var hadithEditorScalarFields = [
    { key: 'book', label: t('filter.book', 'Book') },
    { key: 'number', label: t('js.number', 'Number') },
    { key: 'edition', label: t('js.edition', 'Edition') },
    { key: 'source', label: t('js.source', 'Source') },
    { key: 'publisher', label: t('js.publisher', 'Publisher') },
    { key: 'cited_from', label: t('js.citedFrom', 'Cited from') },
    { key: 'volume', label: t('filter.volume', 'Volume') },
    { key: 'part', label: t('filter.part', 'Part') },
    { key: 'section', label: t('filter.section', 'Section') },
    { key: 'chapter', label: t('filter.chapter', 'Chapter') }
];
var hadithEditorKnownKeys = [
    '_id',
    'book',
    'number',
    'edition',
    'source',
    'publisher',
    'cited_from',
    'volume',
    'part',
    'section',
    'chapter',
    'english',
    'arabic',
    'notes',
    'tags',
    'topic_tags',
    'gradings',
    'related',
    'history'
];

function currentUserCanEditHadith() {
    return !!(authState.authenticated && authState.user && authState.user.canEditHadith);
}

function uniqueArray(values) {
    return (Array.isArray(values) ? values : []).filter(function(value, index, items) {
        return items.indexOf(value) === index;
    });
}

function fetchTaxonomyMap() {
    return fetch('/taxonomy.json')
        .then(function(resp) { return resp.json(); })
        .then(function(data) {
            var map = {};
            (Array.isArray(data) ? data : []).forEach(function(item) {
                if (!item || !item.slug) {
                    return;
                }
                map[item.slug] = item;
            });
            return map;
        });
}

function createHadithEditorRowEditor(title, subtitle, fields, items) {
    var section = document.createElement('section');
    section.className = 'hadith-editor-modal__group';

    var head = document.createElement('div');
    head.className = 'hadith-editor-modal__repeatable-head';
    head.innerHTML =
        '<div>' +
            '<div class="hadith-editor-modal__section-title">' + escapeHtml(title) + '</div>' +
            (subtitle ? ('<div class="hadith-editor-modal__section-copy">' + escapeHtml(subtitle) + '</div>') : '') +
        '</div>';

    var addBtn = document.createElement('button');
    addBtn.type = 'button';
    addBtn.className = 'btn btn-outline-dark btn-sm';
    addBtn.textContent = 'Add';
    head.appendChild(addBtn);
    section.appendChild(head);

    var list = document.createElement('div');
    list.className = 'hadith-editor-modal__repeatable-list';
    section.appendChild(list);

    function appendRow(item) {
        var row = document.createElement('div');
        row.className = 'hadith-editor-modal__repeatable-row';
        fields.forEach(function(field) {
            var wrap = document.createElement('label');
            wrap.className = 'hadith-editor-modal__field';
            wrap.innerHTML = '<span class="hadith-editor-modal__label">' + escapeHtml(field.label) + '</span>';
            var input = document.createElement(field.multiline ? 'textarea' : 'input');
            input.className = 'form-control hadith-editor-modal__input';
            if (!field.multiline) {
                input.type = 'text';
            } else {
                input.rows = field.rows || 2;
            }
            input.dataset.editorField = field.key;
            input.value = (item && item[field.key]) ? String(item[field.key]) : '';
            wrap.appendChild(input);
            row.appendChild(wrap);
        });
        var actions = document.createElement('div');
        actions.className = 'hadith-editor-modal__row-actions';
        var removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'btn btn-outline-danger btn-sm';
        removeBtn.textContent = t('js.remove', 'Remove');
        removeBtn.addEventListener('click', function() {
            row.remove();
        });
        actions.appendChild(removeBtn);
        row.appendChild(actions);
        list.appendChild(row);
    }

    addBtn.addEventListener('click', function() {
        appendRow({});
    });

    if (Array.isArray(items) && items.length) {
        items.forEach(function(item) {
            appendRow(item || {});
        });
    } else {
        appendRow({});
    }

    return {
        element: section,
        value: function() {
            return Array.prototype.slice.call(list.querySelectorAll('.hadith-editor-modal__repeatable-row'))
                .map(function(row) {
                    var entry = {};
                    Array.prototype.slice.call(row.querySelectorAll('[data-editor-field]')).forEach(function(input) {
                        var key = input.dataset.editorField;
                        var value = (input.value || '').trim();
                        if (value) {
                            entry[key] = value;
                        }
                    });
                    return entry;
                })
                .filter(function(entry) {
                    return Object.keys(entry).length > 0;
                });
        }
    };
}

function normalizeHadithEditorTags(rawTags) {
    return (Array.isArray(rawTags) ? rawTags : []).map(function(tag) {
        if (tag == null) {
            return '';
        }
        if (typeof tag === 'string') {
            return tag.trim();
        }
        try {
            return JSON.stringify(tag);
        } catch (e) {
            return String(tag).trim();
        }
    }).filter(function(tag) {
        return !!tag;
    });
}

function parseHadithEditorTags(values) {
    var tags = [];
    (Array.isArray(values) ? values : []).forEach(function(raw) {
        var value = (raw || '').trim();
        if (!value) {
            return;
        }
        if ((value.charAt(0) === '{' && value.charAt(value.length - 1) === '}')
                || (value.charAt(0) === '[' && value.charAt(value.length - 1) === ']')) {
            try {
                tags.push(JSON.parse(value));
                return;
            } catch (e) {
                // fall through to plain string
            }
        }
        tags.push(value);
    });
    return tags;
}

function openHadithEditorModal(options) {
    var opts = options || {};
    var narration = opts.narration || {};
    var taxonomy = opts.taxonomy || {};
    var wrapper = createCollectionModalShell(
        t('js.editHadith', 'Edit Hadith'),
        t('js.editHadithSubtitle',
            'Update the narration fields below. Saving replaces the stored document immediately.')
    );
    wrapper.classList.add('hadith-editor-modal');

    var meta = document.createElement('div');
    meta.className = 'hadith-editor-modal__meta';
    meta.innerHTML =
        '<span class="hadith-editor-modal__meta-id">ID ' + escapeHtml((narration._id || '').toString()) + '</span>' +
        '<span>' + escapeHtml(((localeField(narration, 'book') || t('js.narration', 'Narration'))
            + (narration.number ? (' #' + narration.number) : '')).trim()) + '</span>';
    wrapper.appendChild(meta);

    var grid = document.createElement('div');
    grid.className = 'hadith-editor-modal__grid';
    var scalarInputs = {};
    hadithEditorScalarFields.forEach(function(field) {
        var label = document.createElement('label');
        label.className = 'hadith-editor-modal__field';
        label.innerHTML = '<span class="hadith-editor-modal__label">' + escapeHtml(field.label) + '</span>';
        var input = document.createElement('input');
        input.type = 'text';
        input.className = 'form-control hadith-editor-modal__input';
        input.value = narration[field.key] ? String(narration[field.key]) : '';
        label.appendChild(input);
        grid.appendChild(label);
        scalarInputs[field.key] = input;
    });
    wrapper.appendChild(grid);

    function appendTextareaField(labelText, key, rows) {
        var label = document.createElement('label');
        label.className = 'hadith-editor-modal__field hadith-editor-modal__field--full';
        label.innerHTML = '<span class="hadith-editor-modal__label">' + escapeHtml(labelText) + '</span>';
        var input = document.createElement('textarea');
        input.className = 'form-control hadith-editor-modal__input hadith-editor-modal__textarea';
        input.rows = rows;
        input.value = narration[key] ? String(narration[key]) : '';
        label.appendChild(input);
        wrapper.appendChild(label);
        scalarInputs[key] = input;
    }

    var tagsField = document.createElement('label');
    tagsField.className = 'hadith-editor-modal__field hadith-editor-modal__field--full';
    tagsField.innerHTML = '<span class="hadith-editor-modal__label">Tags</span><span class="hadith-editor-modal__help">Free-form tags. Paste a JSON object as one tag only if you need a legacy structured value.</span>';
    var tagsSelect = document.createElement('select');
    tagsSelect.multiple = true;
    normalizeHadithEditorTags(narration.tags).forEach(function(tag) {
        var option = document.createElement('option');
        option.value = tag;
        option.textContent = tag;
        option.selected = true;
        tagsSelect.appendChild(option);
    });
    tagsField.appendChild(tagsSelect);
    wrapper.appendChild(tagsField);

    var topicField = document.createElement('label');
    topicField.className = 'hadith-editor-modal__field hadith-editor-modal__field--full';
    topicField.innerHTML = '<span class="hadith-editor-modal__label">Topic Tags</span><span class="hadith-editor-modal__help">Controlled tags loaded from taxonomy.json.</span>';
    var topicSelect = document.createElement('select');
    topicSelect.multiple = true;
    var taxonomyEntries = Object.keys(taxonomy).map(function(slug) {
        return taxonomy[slug];
    }).sort(function(left, right) {
        var leftCategory = (left && left.category) ? left.category : 'other';
        var rightCategory = (right && right.category) ? right.category : 'other';
        if (leftCategory !== rightCategory) {
            return leftCategory.localeCompare(rightCategory);
        }
        return ((left && left.en) || left.slug).localeCompare(((right && right.en) || right.slug));
    });
    var groups = {};
    taxonomyEntries.forEach(function(entry) {
        var category = (entry && entry.category) ? entry.category : 'other';
        if (!groups[category]) {
            var optgroup = document.createElement('optgroup');
            optgroup.label = category;
            groups[category] = optgroup;
            topicSelect.appendChild(optgroup);
        }
        var option = document.createElement('option');
        option.value = entry.slug;
        option.textContent = entry.en ? (entry.en + ' (' + entry.slug + ')') : entry.slug;
        option.selected = (Array.isArray(narration.topic_tags) ? narration.topic_tags : []).indexOf(entry.slug) >= 0;
        groups[category].appendChild(option);
    });
    (Array.isArray(narration.topic_tags) ? narration.topic_tags : []).forEach(function(slug) {
        if (!slug || taxonomy[slug]) {
            return;
        }
        var option = document.createElement('option');
        option.value = slug;
        option.textContent = slug;
        option.selected = true;
        topicSelect.appendChild(option);
    });
    topicField.appendChild(topicSelect);
    wrapper.appendChild(topicField);

    appendTextareaField('English', 'english', 7);
    appendTextareaField('Arabic', 'arabic', 7);
    appendTextareaField('Notes', 'notes', 4);

    var historyField = document.createElement('label');
    historyField.className = 'hadith-editor-modal__field hadith-editor-modal__field--full';
    historyField.innerHTML = '<span class="hadith-editor-modal__label">History</span><span class="hadith-editor-modal__help">One line per entry.</span>';
    var historyInput = document.createElement('textarea');
    historyInput.className = 'form-control hadith-editor-modal__input hadith-editor-modal__textarea';
    historyInput.rows = 4;
    historyInput.value = (Array.isArray(narration.history) ? narration.history : []).join('\n');
    historyField.appendChild(historyInput);
    wrapper.appendChild(historyField);

    var gradingEditor = createHadithEditorRowEditor(
        'Gradings',
        'Use one row per grading.',
        [
            { key: 'grader', label: t('js.grader', 'Grader') },
            { key: 'grading', label: t('js.grading', 'Grading') },
            { key: 'rationale', label: t('js.rationale', 'Rationale'), multiline: true, rows: 2 }
        ],
        narration.gradings
    );
    wrapper.appendChild(gradingEditor.element);

    var extraField = document.createElement('label');
    extraField.className = 'hadith-editor-modal__field hadith-editor-modal__field--full';
    extraField.innerHTML = '<span class="hadith-editor-modal__label">Additional JSON Properties</span><span class="hadith-editor-modal__help">Only for non-standard fields not covered above.</span>';
    var extraInput = document.createElement('textarea');
    extraInput.className = 'form-control hadith-editor-modal__input hadith-editor-modal__textarea hadith-editor-modal__code';
    extraInput.rows = 8;
    var extraProps = {};
    Object.keys(narration || {}).forEach(function(key) {
        if (hadithEditorKnownKeys.indexOf(key) >= 0) {
            return;
        }
        extraProps[key] = narration[key];
    });
    extraInput.value = Object.keys(extraProps).length ? JSON.stringify(extraProps, null, 2) : '{}';
    extraField.appendChild(extraInput);
    wrapper.appendChild(extraField);

    var status = document.createElement('div');
    status.className = 'hadith-editor-modal__status';
    wrapper.appendChild(status);

    var actions = document.createElement('div');
    actions.className = 'collection-picker-modal__actions hadith-editor-modal__actions';
    var cancelBtn = document.createElement('button');
    cancelBtn.type = 'button';
    cancelBtn.className = 'btn btn-link btn-sm px-0';
    cancelBtn.textContent = t('js.cancel', 'Cancel');
    cancelBtn.addEventListener('click', function() {
        if (!saveBtn.disabled) {
            swal.close();
        }
    });
    actions.appendChild(cancelBtn);

    var saveBtn = document.createElement('button');
    saveBtn.type = 'button';
    saveBtn.className = 'btn btn-primary btn-sm collection-picker-modal__submit';
    saveBtn.textContent = t('js.saveChanges', 'Save Changes');
    actions.appendChild(saveBtn);
    wrapper.appendChild(actions);

    swal({
        content: wrapper,
        buttons: false,
        closeOnClickOutside: false,
        closeOnEsc: true,
        className: 'auth-swal-modal'
    });

    var tagsControl = null;
    var topicControl = null;
    if (typeof TomSelect !== 'undefined') {
        tagsControl = new TomSelect(tagsSelect, {
            plugins: { remove_button: { title: t('js.remove', 'Remove') } },
            persist: false,
            create: true,
            hideSelected: true,
            maxOptions: 200
        });
        topicControl = new TomSelect(topicSelect, {
            plugins: { remove_button: { title: t('js.remove', 'Remove') } },
            persist: true,
            create: false,
            hideSelected: true,
            maxOptions: 400,
            searchField: ['text', 'value', 'ar']
        });
    }

    saveBtn.addEventListener('click', function() {
        if (saveBtn.disabled || typeof opts.onSave !== 'function') {
            return;
        }
        var extraPropsPayload = {};
        status.textContent = '';
        status.classList.remove('is-error');
        try {
            extraPropsPayload = JSON.parse((extraInput.value || '{}').trim() || '{}');
        } catch (err) {
            status.textContent = 'Additional JSON must be valid JSON.';
            status.classList.add('is-error');
            return;
        }
        if (!extraPropsPayload || Array.isArray(extraPropsPayload) || typeof extraPropsPayload !== 'object') {
            status.textContent = 'Additional JSON must be an object.';
            status.classList.add('is-error');
            return;
        }
        hadithEditorKnownKeys.forEach(function(key) {
            delete extraPropsPayload[key];
        });
        delete extraPropsPayload.id;

        var payload = {};
        hadithEditorScalarFields.forEach(function(field) {
            var value = (scalarInputs[field.key].value || '').trim();
            payload[field.key] = value || null;
        });
        payload.english = (scalarInputs.english.value || '').trim() || null;
        payload.arabic = (scalarInputs.arabic.value || '').trim() || null;
        payload.notes = (scalarInputs.notes.value || '').trim() || null;
        payload.tags = parseHadithEditorTags(tagsControl ? tagsControl.items.slice() : Array.prototype.slice.call(tagsSelect.options).filter(function(option) {
            return option.selected;
        }).map(function(option) {
            return option.value;
        }));
        payload.topic_tags = uniqueArray((topicControl ? topicControl.items.slice() : Array.prototype.slice.call(topicSelect.options).filter(function(option) {
            return option.selected;
        }).map(function(option) {
            return option.value;
        })).map(function(tag) {
            return (tag || '').trim();
        }).filter(function(tag) {
            return !!tag;
        }));
        payload.history = (historyInput.value || '').split(/\r?\n/).map(function(line) {
            return line.trim();
        }).filter(function(line) {
            return !!line;
        });
        payload.gradings = gradingEditor.value();
        Object.keys(extraPropsPayload).forEach(function(key) {
            payload[key] = extraPropsPayload[key];
        });

        saveBtn.disabled = true;
        cancelBtn.disabled = true;
        status.textContent = 'Saving changes...';
        Promise.resolve(opts.onSave(payload))
            .then(function() {
                swal.close();
            })
            .catch(function(err) {
                status.textContent = err && err.message ? err.message : 'Unable to save this narration.';
                status.classList.add('is-error');
                saveBtn.disabled = false;
                cancelBtn.disabled = false;
            });
    });
}

function loadAndRenderCollections(forceModal) {
    if (!authState.authenticated) {
        userCollectionsCache = [];
        renderCollectionsSection([]);
        return Promise.resolve([]);
    }
    return ensureCollectionsLoaded().then(function(collections) {
        if (forceModal) {
            openUserProfileModal();
        }
        return collections;
    });
}

function renderCollectionsSection(collections) {
    var section = document.getElementById('userCollectionsSection');
    var list = document.getElementById('collectionsList');
    var empty = document.getElementById('collectionsEmpty');
    if (!section || !list || !empty) {
        return;
    }
    if (!authState.authenticated) {
        section.classList.add('d-none');
        list.innerHTML = '';
        empty.classList.remove('d-none');
        return;
    }
    section.classList.remove('d-none');
    list.innerHTML = '';
    if (!collections || !collections.length) {
        empty.classList.remove('d-none');
        return;
    }
    empty.classList.add('d-none');
    collections.forEach(function(collection) {
        var card = document.createElement('article');
        card.className = 'collection-card';
        var count = (collection.hadith_ids && collection.hadith_ids.length) ? collection.hadith_ids.length : 0;
        var updatedText = collection.updatedAt ? new Date(collection.updatedAt).toLocaleDateString() : '';
        card.innerHTML =
            '<div class="collection-title">' + escapeHtml(collection.name || t('js.collection', 'Collection')) + '</div>' +
            '<div class="collection-meta">' + count + ' hadith · updated ' + escapeHtml(updatedText) + '</div>';

        var actions = document.createElement('div');
        actions.className = 'collection-actions';

        var viewBtn = document.createElement('button');
        viewBtn.type = 'button';
        viewBtn.className = 'btn btn-outline-dark btn-sm';
        viewBtn.textContent = t('js.open', 'Open');
        viewBtn.addEventListener('click', function() {
            openCollectionPage(collection.id, 1, []);
        });
        actions.appendChild(viewBtn);

        var deleteBtn = document.createElement('button');
        deleteBtn.type = 'button';
        deleteBtn.className = 'btn btn-outline-danger btn-sm';
        deleteBtn.textContent = t('js.delete', 'Delete');
        deleteBtn.addEventListener('click', function() {
            deleteCollection(collection.id);
        });
        actions.appendChild(deleteBtn);

        card.appendChild(actions);
        list.appendChild(card);
    });
}

function deleteCollection(collectionId, onSuccess) {
    if (!collectionId) {
        return;
    }
    apiJSON('/v1/collections/' + encodeURIComponent(collectionId), { method: 'DELETE' })
        .then(function(resp) {
            if (!resp.ok || !resp.data.ok) {
                swal(t('js.deleteFailedTitle', 'Delete failed'),
                    (resp.data && resp.data.message)
                        || t('js.deleteFailedBody', 'Unable to delete collection.'), 'error');
                return;
            }
            loadAndRenderCollections(false);
            if (typeof onSuccess === 'function') {
                onSuccess();
            }
        });
}

function initSelect2(select2_id) {
    var selectEl = document.getElementById(select2_id);
    if (!selectEl) {
        return null;
    }
    if (selectEl.tomselect) {
        selectEl.tomselect.destroy();
    }
    searchSelectControl = new TomSelect(selectEl, {
        plugins: {
            remove_button: {
                title: t('js.remove', 'Remove')
            }
        },
        persist: false,
        create: true,
        createOnBlur: false,
        hideSelected: true,
        closeAfterSelect: true,
        dropdownParent: 'body',
        hidePlaceholder: true,
        // Tom Select writes both of these itself, in English. They are the only two
        // strings in the suggestion list that are not the reader's own search terms.
        render: {
            option: window.rewayaatSuggestion,
            option_create: function(data, escape) {
                return '<div class="create">'
                    + t('js.addTerm', 'Search for {0}').replace('{0}', '<strong>' + escape(data.input) + '</strong>')
                    + '</div>';
            },
            no_results: function() {
                return '<div class="no-results">'
                    + escapeHtml(t('js.noSuggestions', 'No results found')) + '</div>';
            }
        },
        maxItems: null,
        placeholder: SEARCH_PLACEHOLDER_DEFAULT,
        // Two kinds of suggestion, kept apart so the reader can see which is which: the men
        // the rijāl books head, and the words the corpus actually uses. A name typed into
        // this box used to offer only words, and the one thing a reader searching «zurara»
        // most likely wants is the man.
        optgroups: [
            {value: 'narrators', label: t('js.suggest.narrators', 'Narrators')},
            {value: 'terms', label: t('js.suggest.terms', 'Terms in the narrations')}
        ],
        optgroupField: 'group',
        lockOptgroupOrder: true,
        // Every suggestion is the server's, already matched — a man through his aliases or
        // across a hamza, a word across its harakat — and Tom Select's own filtering against
        // the typed text only threw good answers out («الصَّلَاة» typed, «الصلاة» offered). Each
        // answer replaces the options before it (below), so one score for every option left
        // shows exactly the latest answer in the server's order. Kept instead of replaced,
        // the men for «زرارة» stayed in the list under «صفوان».
        score: function() {
            return function() { return 1; };
        },
        loadThrottle: 250,
        load: function(query, callback) {
            var control = this;
            var fresh = function() {
                control.clearOptions();
                control.loadedSearches = {};
            };
            var term = (query || '').trim();
            if (term.length < 2) {
                fresh();
                return callback();
            }
            var clean = term.replace(/["']/g, "");
            // A name is several words, and turning the list off at the first space hid
            // every man whose name has more than one. The word completions are of one
            // word, so a phrase asks for men alone. Asked for together, so the list does
            // not jump as a second answer lands. Either side may fail on its own without
            // costing the reader the other.
            var terms = clean.indexOf(' ') >= 0 ? Promise.resolve([]) :
                fetch('/v1/terms/top?term=' + encodeURIComponent(clean))
                .then(function(response) { return response.json(); })
                .catch(function() { return []; });
            var men = fetch('/v1/narrators?per_page=4&q=' + encodeURIComponent(clean))
                .then(function(response) { return response.ok ? response.json() : null; })
                .then(function(payload) {
                    // A name three thousand men share names nobody — the same floor the
                    // narrator strip uses, for the same reason.
                    if (!payload || !payload.narrators || !namesSomebody(payload)) {
                        return [];
                    }
                    return payload.narrators.filter(function(man) {
                        return man && man.entry_count > 0;
                    });
                })
                .catch(function() { return []; });
            Promise.all([men, terms]).then(function(both) {
                var results = both[0].map(function(man) {
                    // The value is what gets searched, and the row shows the name and
                    // nothing else. Arabic first on the Arabic site: this preferred the
                    // transliteration in both languages, so «زرارة» typed into the
                    // Arabic box answered «Zurarah ibn A'yan» and then searched the
                    // corpus for that. The other spelling stays matchable through
                    // `searchField`, which carries `ar` for this reason.
                    var arabicPage = (window.I18N_LOCALE === 'ar');
                    var ar = man.display_ar || '';
                    var en = man.display_en || '';
                    var label = arabicPage ? (ar || en) : (en || ar);
                    // Keyed by the man: choosing the row opens his page (onItemAdd), and two
                    // men printed alike are two rows.
                    return {
                        value: 'narrator:' + man.person_id,
                        text: label,
                        ar: arabicPage ? en : ar,
                        pid: man.person_id,
                        slug: man.slug || '',
                        matched: window.rewayaatMatchedName(man),
                        group: 'narrators'
                    };
                });
                var seen = {};
                results.forEach(function(row) { seen[row.text.toLowerCase()] = true; });
                (Array.isArray(both[1]) ? both[1] : []).forEach(function(item) {
                    if (!seen[String(item).toLowerCase()]) {
                        results.push({value: item, text: item, group: 'terms'});
                    }
                });
                fresh();
                callback(results);
            }).catch(function() { callback(); });
        },
        onItemAdd: function(value) {
            // A man chosen from the suggestions is the man wanted: his page, not a search
            // of the narrations for his name.
            var chosen = this.options[value];
            if (chosen && chosen.group === 'narrators' && chosen.pid) {
                this.removeItem(value, true);
                window.location.href = ((window.I18N_LOCALE === 'ar') ? '/ar' : '') + '/narrator/'
                    + chosen.pid + (chosen.slug ? '/' + chosen.slug : '');
                return;
            }
            if (!suppressSearchGlow) {
                indicatePendingSearchTerms();
            }
            if (this && this.clearTextbox) {
                this.clearTextbox();
            } else if (this && this.setTextboxValue) {
                this.setTextboxValue('');
            }
            updateSearchPlaceholder(this);
            resetSearchSuggestionDropdown(this);
        },
        onItemRemove: function() {
            indicatePendingSearchTerms();
            updateSearchPlaceholder(this);
        },
        onBlur: function() {
            var pending = (this.control_input && this.control_input.value || '').trim();
            if (pending) {
                commitPendingSearchTermsToControl([pending]);
                this.control_input.value = '';
                indicatePendingSearchTerms();
                updateSearchPlaceholder(this);
            }
        },
        onDropdownOpen: function() {
            alignSuggestionDropdown(this);
        },
        onType: function() {
            // The list is rebuilt as the reader types, and its width changes with the
            // longest suggestion in it, so the offset has to be recomputed.
            alignSuggestionDropdown(this);
        },
        onInitialize: function() {
            updateSearchPlaceholder(this);
            if (this.dropdown) {
                this.dropdown.style.setProperty('z-index', '1030', 'important');
            }
            var self = this;
            setTimeout(function() {
                updateSearchPlaceholder(self);
            }, 180);
            window.addEventListener('resize', function() {
                alignSuggestionDropdown(self);
            });
        }
    });
    return searchSelectControl;
}

function isArabic(text) {
    var pattern = /[\u0600-\u06FF\u0750-\u077F]/;
    result = pattern.test(text);
    return result;
}

/**
 * Whether the query names somebody rather than being a common word. The server says so
 * (`named`); an older server only gave the total, and past 150 men a query is a word.
 */
function namesSomebody(payload) {
    if (!payload) {
        return false;
    }
    if (typeof payload.named === 'boolean') {
        return payload.named;
    }
    return !(payload.total > 150);
}

function strip(html) {
    var tmp = document.createElement("DIV");
    tmp.innerHTML = html;
    return tmp.textContent || tmp.innerText || "";
}

function isNumeric(obj) {
    return !isNaN(obj - parseFloat(obj));
}

function getQueryStringValue(key) {
    try {
        var params = new URLSearchParams(window.location.search || '');
        return params.get(key) || '';
    } catch (e) {
        return '';
    }
}

function splitQuery(query) {
    var text = String(query || '').trim();
    if (!text) {
        return [];
    }
    var termsArr = [];
    var current = '';
    var inQuote = false;
    for (var i = 0; i < text.length; i++) {
        var ch = text.charAt(i);
        if (ch === '"') {
            inQuote = !inQuote;
            current += ch;
            continue;
        }
        if (!inQuote && /\s/.test(ch)) {
            if (current.trim()) {
                termsArr.push(current.trim());
                current = '';
            }
            continue;
        }
        current += ch;
    }
    if (current.trim()) {
        termsArr.push(current.trim());
    }
    return termsArr;
}

function isCharacterKeyPress(evt) {
    if (typeof evt.which == "undefined") {
        // This is IE, which only fires keypress events for printable keys
        return true;
    } else if (typeof evt.which == "number" && evt.which > 0) {
        // In other browsers except old versions of WebKit, evt.which is
        // only greater than zero if the keypress is a printable key.
        // We need to filter out backspace and ctrl/alt/meta key combinations
        return !evt.ctrlKey && !evt.metaKey && !evt.altKey && evt.which != 8;
    }
    return false;
}

function isArabic(text) {
    var pattern = /[\u0600-\u06FF\u0750-\u077F]/;
    result = pattern.test(text);
    return result;
}

function strip(html) {
    var tmp = document.createElement("DIV");
    tmp.innerHTML = html;
    return tmp.textContent || tmp.innerText || "";
}

function isNumeric(obj) {
    return !isNaN(obj - parseFloat(obj));
}

String.prototype.replaceAll = function(search, replacement) {
    var target = this;
    return target.replace(new RegExp(search, 'g'), replacement);
};

function getQueryStringValue(key) {
    try {
        var params = new URLSearchParams(window.location.search || '');
        return params.get(key) || '';
    } catch (e) {
        return '';
    }
}

function hasScopeSelections(filters) {
    return !!(filters && (filters.book || filters.volume || filters.part || filters.section || filters.chapter || filters.source));
}

/* A term with a space in it, quoted, unless it is already a phrase or a field:value
   filter, which carry their own syntax. */
function asOneTerm(term) {
    var text = String(term || '').trim();
    if (!/\s/.test(text) || /^".*"$/.test(text) || /^[A-Za-z_]+:/.test(text)) {
        return text;
    }
    return '"' + text.replace(/"/g, '') + '"';
}

function buildSearchSubmissionState(scopeOverride, options) {
    var ignoreSearchTerms = !!(options && options.ignoreSearchTerms);
    var selectedTerms = ignoreSearchTerms ? [] : getSelectedSearchTerms();
    var pendingTerms = ignoreSearchTerms ? [] : getPendingSearchTerms();
    if (!ignoreSearchTerms && pendingTerms.length) {
        commitPendingSearchTermsToControl(pendingTerms);
    }
    var mergedTerms = ignoreSearchTerms
        ? []
        : mergeSearchTerms(selectedTerms, pendingTerms.length ? pendingTerms : getSelectedSearchTerms());
    // A chip is one term even when it holds spaces: a narrator picked from the
    // suggestions is «Sahl ibn Ziyad», and joined bare it came back on the results page
    // as three chips, searched as three loose words. Quoted, the query carries it as the
    // phrase it is, and splitQuery hands it back as one chip.
    var termQueryState = extractQueryState(mergedTerms.map(asOneTerm).join(' '));
    var terms = termQueryState.keywordTerms;
    var queryState = extractQueryState(getQueryStringValue('q') || '');
    var scopeFilters = cloneFacetSelections(termQueryState.scopeFilters);
    var hasUserTerms = mergedTerms.length > 0;
    if (!hasScopeSelections(scopeFilters) && !hasUserTerms) {
        scopeFilters = cloneFacetSelections(queryState.scopeFilters);
    }
    if (scopeOverride && hasScopeSelections(scopeOverride)) {
        scopeFilters = cloneFacetSelections(scopeOverride);
    } else {
        var heroSelections = cloneFacetSelections(getHeroSelections());
        if (hasScopeSelections(heroSelections)) {
            scopeFilters = heroSelections;
        } else {
            var browseSelections = cloneFacetSelections(getBrowseSelections());
            if (hasScopeSelections(browseSelections)) {
                scopeFilters = browseSelections;
            }
        }
    }
    return {
        terms: terms,
        scopeFilters: scopeFilters,
        hasScope: hasScopeSelections(scopeFilters),
        queryState: termQueryState,
        query: buildScopedQuery(terms, scopeFilters)
    };
}

function isHomeHeroSearchContext() {
    return !!document.getElementById('hero-search-slot');
}

function executeSearchSubmission(scopeOverride, options) {
    clearPendingSearchTermsIndicator();
    var submission = buildSearchSubmissionState(scopeOverride, options);
    if (!submission.terms.length && !submission.hasScope) {
        return;
    }
    if (!submission.query) {
        return;
    }
    var forceSearchMode = !!(options && options.forceSearchMode);
    var submissionMatchMode = normalizeSearchMatchMode((options && options.matchMode) || searchMatchMode);
    var hasTerms = submission.terms.length > 0;
    var browseOnly = submission.hasScope && !hasTerms && !forceSearchMode;
    var nextEntry = (forceSearchMode || hasTerms)
        ? 'search'
        : (submission.hasScope ? 'browse' : resolveEntryContextParam());
    redirectToSearchResult(
        submission.query,
        browseOnly ? 1 : '',
        browseOnly ? buildSortFields(submission.scopeFilters) : '',
        '',
        submissionMatchMode,
        nextEntry
    );
}


// processes the user's query by redirecting with query parameter.
function submitSearchQuery(modeOverride) {
    executeSearchSubmission(null, {
        forceSearchMode: isHomeHeroSearchContext(),
        matchMode: modeOverride || searchMatchMode
    });
}

function redirectToSearchResult(query, page, sortFields, focusId, matchMode, entryContext) {
    var matchValue = normalizeSearchMatchMode(typeof matchMode === 'string' ? matchMode : resolveSearchMatchModeParam());
    var extra = [];
    if (sortFields) {
        extra.push(['sort_fields', sortFields.trim()]);
    }
    if (page) {
        extra.push(['page', page]);
    }
    var entryValue = (entryContext || resolveEntryContextParam() || '').toLowerCase();
    if (entryValue === 'browse') {
        extra.push(['entry', 'browse']);
    }
    if (focusId) {
        extra.push(['focus_id', String(focusId).trim()]);
    }
    // New words keep where the reader is looking (book and narrator) and drop what was
    // counted from the old words (topic tags). Issue #170, decision D8.
    var pins = getInitialFacetParams();
    window.location.href = window.location.protocol + "//" +
        window.location.host + window.location.pathname + buildSearchUrl({
            q: query.trim(),
            matchMode: matchValue,
            books: pins.books,
            narrators: pins.narrators,
            extra: extra
        });
}

function buildCollectionViewUrl(collectionId, page, topicTags) {
    if (!collectionId) {
        return window.location.protocol + "//" + window.location.host + window.location.pathname;
    }
    var url = new URL(window.location.pathname, window.location.origin);
    url.searchParams.set('collection_id', String(collectionId).trim());
    if (page && Number(page) > 1) {
        url.searchParams.set('page', String(page));
    }
    (Array.isArray(topicTags) ? topicTags : []).forEach(function(tag) {
        if (tag) {
            url.searchParams.append('topic_tags', String(tag).trim());
        }
    });
    return url.toString();
}

function openCollectionPage(collectionId, page, topicTags) {
    window.location.href = buildCollectionViewUrl(collectionId, page, topicTags);
}

function domSafeHadithId(id) {
    if (!id) {
        return '';
    }
    return String(id).replace(/[^a-zA-Z0-9_-]/g, '-');
}

function showBookBlurb(bookName) {
    for (blurb in bookBlurbs) {
        if (strip(bookName).toUpperCase().includes(bookBlurbs[blurb].book.toUpperCase())) {
            var wrapper = document.createElement("div");
            wrapper.innerHTML = bookBlurbs[blurb].blurb;
            swal({
                content: wrapper
            });
        }
    }
}

/**
 * The home page body as the server rendered it.
 *
 * The body used to be fetched from /welcome.html over XHR, which meant the served page
 * carried no content and no links for any crawler that does not run scripts. It is now
 * part of the document, and this holds a copy so that returning from a search can put
 * it back without a round trip.
 */
var welcomeInitialMarkup = null;

function captureWelcomeMarkup() {
    if (welcomeInitialMarkup !== null) {
        return;
    }
    var welcome = document.getElementById('welcome');
    if (welcome && welcome.innerHTML.trim().length > 0) {
        welcomeInitialMarkup = welcome.innerHTML;
    }
}

function displayWelcomeContent() {
    if (isCollectionMode()) {
        return;
    }
    if (welcomeContentLoading) {
        return;
    }
    captureWelcomeMarkup();
    welcomeContentLoading = true;
    var queryBar = document.getElementById('queryBar');
    if (queryBar) {
        queryBar.classList.remove('is-hidden');
        queryBar.classList.add('is-visible');
        queryBar.classList.remove('home-search');
    }
    document.getElementById('hadithView').innerHTML = '';
    vueApp = new Vue({
        el: '#hadithView'
    });

    var welcome = document.getElementById('welcome');
    if (welcome && welcome.innerHTML.trim().length === 0 && welcomeInitialMarkup !== null) {
        // Coming back from a search, which empties the section.
        welcome.innerHTML = welcomeInitialMarkup;
    }
    welcomeContentLoading = false;
    welcomeContentInitialized = !!(welcome && welcome.innerHTML.trim().length > 0);
    initWelcomeContent();
}

/**
 * Binds the home page body. Runs whether the markup came from the server on first paint
 * or was restored after a search, so the two paths cannot drift apart.
 */
function initWelcomeContent() {
    var queryBar = document.getElementById('queryBar');
    var heroSlot = document.getElementById('hero-search-slot');
    if (queryBar) {
        if (heroSlot) {
            heroSlot.appendChild(queryBar);
            queryBar.classList.add('home-search');
        } else {
            queryBar.classList.remove('home-search');
        }
        queryBar.classList.remove('is-hidden');
        queryBar.classList.add('is-visible');
    }
    if (!welcomeContentInitialized) {
        return;
    }
    // initialize search bar
    initSelect2('searchTerms');
    // setup select handler
    select2SelectHandler('searchTerms');
    // setup enter key listener
    setupSelect2EnterKeyListener('searchTerms');
    // auto-focus search input on home page
    if (searchSelectControl && searchSelectControl.control_input) {
        searchSelectControl.control_input.focus();
    }
    // refresh auth bindings for dynamically loaded welcome content
    initAuthUI();
    if (authState.authenticated) {
        loadAndRenderCollections(false);
    }
    // load recent updates
    loadRecentUpdates();
    // load browse data
    loadBrowseBooks();
}

function indicatePendingSearchTerms() {
    toggleSearchBarPendingState(true);
    $("[id^=searchBtn]").addClass("button-glow");
}

function clearPendingSearchTermsIndicator() {
    toggleSearchBarPendingState(false);
    $("[id^=searchBtn]").removeClass("button-glow");
}

function indicateActionButtonPending(buttonId) {
    if (!buttonId) {
        return;
    }
    var button = document.getElementById(buttonId);
    if (!button || button.disabled) {
        return;
    }
    button.classList.add("needs-update");
    button.classList.remove("button-glow");
    if (typeof Noty !== 'undefined') {
        var actionLabel = (button.textContent || '')
            .replace(/\s+/g, ' ')
            .trim() || 'Update Results';
        new Noty({
            text: 'Click <b>' + actionLabel + '</b> to apply your changes',
            type: 'info',
            timeout: 3500,
            theme: 'mint',
            layout: 'topRight',
            killer: true
        }).show();
    }
}

function clearActionButtonPending(buttonId) {
    if (!buttonId) {
        return;
    }
    var button = document.getElementById(buttonId);
    if (!button) {
        return;
    }
    button.classList.remove("needs-update");
    button.classList.remove("button-glow");
}
function showBookBlurb(bookName) {
    for (blurb in bookBlurbs) {
        if (strip(bookName).toUpperCase().includes(bookBlurbs[blurb].book.toUpperCase())) {
            var wrapper = document.createElement("div");
            wrapper.innerHTML = bookBlurbs[blurb].blurb;
            swal({
                content: wrapper
            });
        }
    }
}

function indicatePendingSearchTerms() {
    toggleSearchBarPendingState(true);
    $("[id^=searchBtn]").addClass("button-glow");
}

function toggleSearchBarPendingState(isPending) {
    var queryBar = document.getElementById('queryBar');
    if (queryBar) {
        queryBar.classList.toggle('search-bar-glow', !!isPending);
    }
    var searchShell = queryBar ? queryBar.querySelector('.navbar-search__input') : null;
    if (searchShell) {
        searchShell.classList.toggle('search-bar-glow', !!isPending);
    }
    if (searchSelectControl && searchSelectControl.wrapper) {
        searchSelectControl.wrapper.classList.toggle('search-bar-glow', !!isPending);
    }
}


function select2SelectHandler(select2_id) {
    return;
}

function displayQuery(query) {
    var searchTermsArray = splitQuery(query).filter(function(term) {
        var cleaned = (term || '').trim();
        return cleaned && cleaned !== '*:*';
    });
    // 2 --> populate search bar with options
    var selectSearchTerms = document.getElementById("searchTerms");
    selectSearchTerms.innerHTML = '';
    for (var term = 0; term < searchTermsArray.length; term++) {
        var option = document.createElement("option");
        option.text = searchTermsArray[term];
        option.value = searchTermsArray[term];
        option.selected = true;
        selectSearchTerms.add(option);
    }
    // initialize select2
    initSelect2('searchTerms');
    if (searchSelectControl) {
        suppressSearchGlow = true;
        if (typeof searchSelectControl.clear === 'function') {
            searchSelectControl.clear(true);
        }
        searchTermsArray.forEach(function(term) {
            if (!searchSelectControl.options[term]) {
                searchSelectControl.addOption({ value: term, text: term });
            }
            if (searchSelectControl.items.indexOf(term) === -1) {
                searchSelectControl.addItem(term, true);
            }
        });
        suppressSearchGlow = false;
        updateSearchPlaceholder(searchSelectControl);
    }
    // setup select2 select handler
    select2SelectHandler('searchTerms');
    // display search bar
    var queryBar = document.getElementById("queryBar");
    queryBar.classList.add('is-visible');
    queryBar.classList.remove('is-hidden');
    // setup enter key listener
    setupSelect2EnterKeyListener('searchTerms');
}

function normalizeSearchMatchMode(mode) {
    var normalized = String(mode || '').trim().toLowerCase();
    if (normalized === 'precise' || normalized === 'strict' || normalized === 'exact') {
        return 'precise';
    }
    return 'flexible';
}

function resolveSearchMatchModeValue(requestedMode, fallbackMode) {
    if (requestedMode && String(requestedMode).trim()) {
        return normalizeSearchMatchMode(requestedMode);
    }
    return normalizeSearchMatchMode(fallbackMode);
}

function resolveSearchMatchModeParam() {
    return resolveSearchMatchModeValue(getQueryStringValue('match_mode'), searchMatchMode);
}

function getSearchModeLabel(mode) {
    return normalizeSearchMatchMode(mode) === 'flexible' ? 'Flexible' : 'Precise';
}

function updateSearchModeDropdownDisplay() {
    var control = document.getElementById('searchModeDropdown');
    var searchBtn = document.getElementById('searchBtn1');
    if (!control) {
        return;
    }
    control.setAttribute('data-current-mode', searchMatchMode);
    Array.prototype.forEach.call(control.querySelectorAll('.search-mode-option'), function(choice) {
        var active = choice.dataset.mode === searchMatchMode;
        choice.classList.toggle('is-active', active);
        choice.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    if (searchBtn) {
        searchBtn.setAttribute('data-current-mode', searchMatchMode);
    }
}


function resolveEntryContextParam() {
    if (isCollectionMode()) {
        return 'collection';
    }
    var value = (getQueryStringValue('entry') || '').trim().toLowerCase();
    return value === 'browse' ? 'browse' : 'search';
}

function isScopeFieldName(name) {
    return scopeFieldKeys.indexOf((name || '').toLowerCase()) !== -1;
}

function isScopeTerm(term) {
    if (!term) {
        return false;
    }
    var idx = term.indexOf(':');
    if (idx === -1) {
        return false;
    }
    var field = term.substring(0, idx).trim().toLowerCase();
    return isScopeFieldName(field);
}

function extractQueryState(query) {
    var state = {
        scopeFilters: {
            book: '',
            volume: '',
            part: '',
            section: '',
            chapter: ''
        },
        keywordTerms: [],
        keywordQuery: '',
        hasScope: false
    };
    if (!query) {
        return state;
    }
    var filters = parseQueryFilters(query);
    var terms = splitQuery(query);
    terms.forEach(function(term) {
        var cleaned = (term || '').trim();
        if (!cleaned) {
            return;
        }
        if (isScopeTerm(cleaned)) {
            return;
        }
        if (cleaned === '*:*') {
            return;
        }
        state.keywordTerms.push(cleaned);
    });
    state.scopeFilters = filters;
    state.hasScope = !!(filters.book || filters.volume || filters.part || filters.section || filters.chapter);
    state.keywordQuery = state.keywordTerms.join(' ').trim();
    return state;
}

function buildScopedQuery(keywordTerms, scopeFilters) {
    var safeScope = scopeFilters || {};
    var scopeQuery = buildQueryFromFilters(safeScope);
    if (!scopeQuery || !scopeQuery.trim()) {
        // No scope filters, return keyword query only
        var terms = Array.isArray(keywordTerms) ? keywordTerms.filter(function(term) {
            return term && String(term).trim().length > 0;
        }) : [];
        return terms.join(' ').trim();
    }
    // Has scope filters - build combined query
    var terms = Array.isArray(keywordTerms) ? keywordTerms.filter(function(term) {
        return term && String(term).trim().length > 0;
    }) : [];
    var keywordQuery = terms.join(' ').trim();
    // Only add keyword query if it's not empty (don't add '*' placeholder)
    if (keywordQuery) {
        return keywordQuery + ' ' + scopeQuery;
    }
    return scopeQuery;
}

function stripWrappingQuotes(value) {
    return String(value || '').trim().replace(/^"+|"+$/g, '');
}

function normalizeTermForCompare(value) {
    return stripWrappingQuotes(value).toLowerCase();
}

function extractEnglishKeywordTerms(query) {
    var state = extractQueryState(query || '');
    var seen = {};
    return state.keywordTerms.map(function(term) {
        return String(term || '').trim();
    }).filter(function(term) {
        if (!term) {
            return false;
        }
        var normalized = normalizeTermForCompare(term);
        if (!normalized || normalized.length < 2) {
            return false;
        }
        if (seen[normalized]) {
            return false;
        }
        seen[normalized] = true;
        return !isArabic(normalized);
    });
}

function getSelectValue(id) {
    var select = document.getElementById(id);
    if (!select) {
        return '';
    }
    return (select.value || '').trim();
}

function formatFacetDisplay(key, value) {
    if (!value) {
        return '';
    }
    var label = String(value);
    if (key === 'volume' && label.toLowerCase().indexOf('volume') === -1) {
        return t('book.volumeNumber', 'Volume {0}').replace('{0}', label);
    }
    return label;
}

function formatHadithCount(count) {
    var num = Number(count) || 0;
    return localeDigits(num) + ' ' + t('common.hadith', 'hadith');
}

function buildQueryFromFilters(filters) {
    var parts = [];
    if (filters.book) {
        parts.push('book:\"' + sanitizeQueryValue(filters.book) + '\"');
    }
    if (filters.volume) {
        parts.push('volume:\"' + sanitizeQueryValue(filters.volume) + '\"');
    }
    if (filters.part) {
        parts.push('part:\"' + sanitizeQueryValue(filters.part) + '\"');
    }
    if (filters.section) {
        parts.push('section:\"' + sanitizeQueryValue(filters.section) + '\"');
    }
    if (filters.chapter) {
        parts.push('chapter:\"' + sanitizeQueryValue(filters.chapter) + '\"');
    }
    if (filters.source) {
        parts.push('source:\"' + sanitizeQueryValue(filters.source) + '\"');
    }
    return parts.join(' ');
}

function buildSortFields(filters) {
    var sortParts = [];
    if (filters.volume) {
        sortParts.push('volume:asc');
    }
    if (filters.part) {
        sortParts.push('part:asc');
    }
    if (filters.section) {
        sortParts.push('section:asc');
    }
    if (filters.chapter) {
        sortParts.push('chapter:asc');
    }
    if (sortParts.length === 0) {
        sortParts = ['volume:asc', 'part:asc', 'section:asc', 'chapter:asc'];
    }
    sortParts.push('number:asc');
    return sortParts.join(',');
}

function parseQueryFilters(query) {
    var filters = {
        book: '',
        volume: '',
        part: '',
        section: '',
        chapter: ''
    };
    if (!query) {
        return filters;
    }
    var terms = splitQuery(query);
    terms.forEach(function(term) {
        var idx = term.indexOf(':');
        if (idx === -1) {
            return;
        }
        var key = term.substring(0, idx).trim().toLowerCase();
        var value = term.substring(idx + 1).trim();
        if (!filters.hasOwnProperty(key)) {
            return;
        }
        value = value.replace(/^\"|\"$/g, '');
        filters[key] = value;
    });
    return filters;
}

function buildFacetsUrl(filters) {
    var queryParamString = '/v1/browse/facets?book=' + encodeURIComponent(filters.book);
    browseFacetConfig.forEach(function(config) {
        var value = filters[config.key];
        if (value) {
            queryParamString += '&' + config.key + '=' + encodeURIComponent(value);
        }
    });
    return queryParamString;
}

function getBrowseFacetPlaceholder(key) {
    // The template renders these four from the catalogue on first paint; this is the
    // same four, for when the panel is repopulated after a book is chosen. They were
    // English literals, so choosing a book turned the Arabic labels back to English.
    var placeholders = {
        volume: t('filter.allVolumes', 'All Volumes'),
        part: t('filter.allParts', 'All Parts'),
        section: t('filter.allSections', 'All Sections'),
        chapter: t('filter.allChapters', 'All Chapters')
    };
    return placeholders[key] || ('All ' + humanizeFacetLabel(key) + 's');
}

function normalizeFacetItemValue(item) {
    if (!item) {
        return '';
    }
    var raw = item.name || item.key || '';
    return String(raw).trim();
}

function cloneFacetSelections(source) {
    var cloned = {
        book: source && source.book ? source.book : '',
        volume: '',
        part: '',
        section: '',
        chapter: ''
    };
    facetKeys.forEach(function(key) {
        cloned[key] = (source && source[key]) ? String(source[key]).trim() : '';
    });
    return cloned;
}

function facetSelectionsChanged(before, after) {
    if (!before || !after) {
        return false;
    }
    for (var i = 0; i < facetKeys.length; i++) {
        var key = facetKeys[i];
        if ((before[key] || '') !== (after[key] || '')) {
            return true;
        }
    }
    return false;
}

function updateFacetSelect(config, items, selectedValue, placeholderOverride) {
    var select = document.getElementById(config.selectId);
    if (!select) {
        return '';
    }
    var field = document.querySelector('[' + config.fieldAttr + '="' + config.key + '"]');
    var persistVisible = !!(field && field.dataset.persistVisible === 'true');
    var placeholder = placeholderOverride || ((config.selectId.indexOf('browse') === 0 || config.selectId.indexOf('hero') === 0)
        ? getBrowseFacetPlaceholder(config.key)
        : ('Select a ' + humanizeFacetLabel(config.key).toLowerCase()));
    var arabic = window.I18N_LOCALE === 'ar';
    var normalizedItems = (items || []).map(function(item) {
        var value = normalizeFacetItemValue(item);
        // The value is the English the index is filtered by; the label is what the
        // reader picks from. /v1/browse/facets carries the Arabic beside the English
        // for the three facets that are names rather than numbers.
        var label = (arabic && item && item.nameAr) ? String(item.nameAr).trim() : value;
        // "al-qism 1" is a name with a numeral in it, and a volume is a numeral
        // outright. Both read in the page's digits on the Arabic site, the way
        // every other number on it does.
        if (arabic) {
            label = localeDigits(label);
        }
        return {
            value: value,
            label: label,
            count: item && item.count ? item.count : 0
        };
    }).filter(function(item) {
        return item.value !== '';
    });
    var hasItems = normalizedItems.length > 0;
    select.innerHTML = '<option value=\"\">' + placeholder + '</option>';
    normalizedItems.forEach(function(item) {
        var option = document.createElement('option');
        option.value = item.value;
        option.textContent = (item.label === item.value
                ? formatFacetDisplay(config.key, item.value)
                : item.label)
            + ' (' + formatHadithCount(item.count) + ')';
        select.appendChild(option);
    });
    select.disabled = persistVisible ? false : !hasItems;
    if (field) {
        field.classList.toggle('is-hidden', !persistVisible && !hasItems);
    }
    if (!hasItems) {
        select.value = '';
        return '';
    }
    var normalizedSelected = (selectedValue || '').trim();
    if (normalizedSelected && normalizedItems.some(function(item) { return item.value === normalizedSelected; })) {
        select.value = normalizedSelected;
        return normalizedSelected;
    }
    select.value = '';
    return '';
}

function buildFacetSummary(facets) {
    var summary = [];
    browseFacetConfig.forEach(function(config) {
        var items = facets[config.key] || [];
        if (items.length) {
            summary.push(items.length + ' ' + humanizeFacetLabel(config.key).toLowerCase());
        }
    });
    return summary.join(' · ');
}

/**
 * Puts the chrome into search or collection state.
 *
 * <p>Was syncReadingModeUI, and carried a third state: reading mode hid the search bar and
 * replaced the nav with a scope chip. A scope-only query now navigates to the book,
 * volume, part or chapter page instead, so nothing enters that state and nothing is left
 * to leave it in.
 */
function syncChromeForQuery(query, sortFields, facetOnly) {
    var queryBar = document.getElementById('queryBar');
    var hadithView = document.getElementById('hadithView');
    var welcome = document.getElementById('welcome');
    var activeCollectionMode = isCollectionMode();
    if (hadithView) {
        hadithView.classList.toggle('is-collection-mode', activeCollectionMode);
    }
    if (document && document.body) {
        document.body.classList.toggle('is-collection-mode', activeCollectionMode);
        document.body.classList.toggle('is-search-mode', (!!query || !!facetOnly) && !activeCollectionMode);
    }
    if (queryBar) {
        queryBar.classList.toggle('is-hidden', activeCollectionMode);
        queryBar.classList.toggle('is-visible', !activeCollectionMode);
    }
    if (welcome) {
        welcome.classList.toggle('d-none', activeCollectionMode);
    }
    setupSearchMatchToggle(activeCollectionMode ? '' : query, activeCollectionMode ? '' : sortFields);
}

function setupModeSwitch(query, sortFields) {
    setupSearchMatchToggle(query, sortFields);
}

function setupSearchMatchToggle(query, sortFields) {
    // Legacy function - now handled by dropdown
    // This is kept for compatibility but doesn't do anything
    searchMatchMode = resolveSearchMatchModeParam();
    updateSearchModeDropdownDisplay();
}

function applySearchMatchMode(mode, query, sortFields) {
    var nextMode = normalizeSearchMatchMode(mode);
    if (searchMatchMode === nextMode) {
        return;
    }
    searchMatchMode = nextMode;
    var currentQuery = getQueryStringValue('q') || query || '';
    var currentSort = getQueryStringValue('sort_fields') || sortFields || '';

    // Update UI but don't redirect - the new dropdown handles this differently
    setupSearchMatchToggle(query, sortFields);
}

function loadRecentUpdates() {
    var container = document.getElementById('recentUpdatesList');
    if (!container) {
        return;
    }
    container.innerHTML = '';
    for (var si = 0; si < 4; si++) {
        var skel = document.createElement('div');
        skel.className = 'home-skeleton-card';
        skel.innerHTML = '<div class="home-skeleton-bar home-skeleton-bar--date"></div>' +
            '<div class="home-skeleton-bar home-skeleton-bar--title"></div>' +
            '<div class="home-skeleton-bar home-skeleton-bar--line1"></div>' +
            '<div class="home-skeleton-bar home-skeleton-bar--line2"></div>';
        container.appendChild(skel);
    }
    fetch('/recent_updates.json?v=2')
        .then(function(resp) { return resp.json(); })
        .then(function(items) {
            var updates = Array.isArray(items) ? items.slice() : [];
            updates.sort(function(a, b) {
                return String(b.date || '').localeCompare(String(a.date || ''));
            });
            if (!updates.length) {
                container.innerHTML = '<div class="text-muted">No updates yet.</div>';
                return;
            }
            container.innerHTML = '';
            var displayUpdates = updates.slice(0, 2);
            displayUpdates.forEach(function(update) {
                // The card lifts on hover, so it has to answer a click. The text is wrapped
                // in the link rather than the card itself: a card can carry a video, and an
                // iframe inside an anchor is both invalid and hostile - every attempt to
                // press play would navigate away instead.
                var card = document.createElement('article');
                card.className = 'recent-update-card';
                var localised = entryText(update, 'highlights');
                var highlights = Array.isArray(localised) ? localised : [];
                var link = document.createElement('a');
                link.className = 'recent-update-card__link';
                link.href = localeHref('/updates.html');
                link.innerHTML =
                    '<div class="recent-update-date">' + escapeHtml(update.date || '') + '</div>' +
                    '<h3 class="recent-update-title">'
                        + escapeHtml(entryText(update, 'title') || t('js.update', 'Update')) + '</h3>' +
                    '<p class="recent-update-summary">'
                        + escapeHtml(entryText(update, 'summary') || '') + '</p>';
                // Three, always. One entry ships six bullets and the next four, so the
                // two cards stood at different heights and the row read as broken. The
                // rest are on the updates page, which is what the card links to.
                var HOME_HIGHLIGHTS = 3;
                if (highlights.length) {
                    var list = document.createElement('ul');
                    list.className = 'recent-update-list';
                    highlights.slice(0, HOME_HIGHLIGHTS).forEach(function(item) {
                        var li = document.createElement('li');
                        li.textContent = item;
                        list.appendChild(li);
                    });
                    if (highlights.length > HOME_HIGHLIGHTS) {
                        var more = document.createElement('li');
                        more.className = 'recent-update-list__more';
                        more.textContent = t('js.updateMore', '+{0} more in this release')
                            .replace('{0}', localeDigits(highlights.length - HOME_HIGHLIGHTS));
                        list.appendChild(more);
                    }
                    link.appendChild(list);
                }
                card.appendChild(link);
                // An entry may carry its clip at the top level or inside `why`, which is
                // where the updates page reads it from. The rijāl release has it only
                // there, so the home card showed no clip at all while the updates page
                // played one.
                var why = update.why || {};
                var clip = update.previewVideo || why.previewVideo
                    || (/\.mp4($|\?)/.test(why.video || '') ? why.video : '');
                var clipPoster = update.previewPoster || why.previewPoster || why.poster || '';
                if (clip) {
                    // A silent loop that runs only while the card is on screen: a preview of
                    // what the update ships, not a player to operate. The iframe path below
                    // cannot do this - a cross-origin player will not loop or stay quiet on
                    // our say-so - which is why a file of our own is what a new entry names.
                    var preview = document.createElement('div');
                    // The modifier drops the height cap that exists for the 4:3 recording
                    // in the older entry; this one is wider than it is tall and would sit
                    // letterboxed inside it.
                    // One shape for every card. The recordings are 4:3, 16:9 and
                    // 1600x1088, and left to themselves they made three different
                    // cards; the frame is fixed and the picture is cropped into it.
                    preview.className = 'recent-update-video recent-update-video--file';
                    var video = document.createElement('video');
                    video.className = 'recent-update-video__file';
                    video.src = clip;
                    if (clipPoster) {
                        video.poster = clipPoster;
                    }
                    // The properties, not just the attributes: autoplay policy reads the
                    // muted state, and nothing is fetched until the card is scrolled to.
                    video.muted = true;
                    video.loop = true;
                    video.playsInline = true;
                    video.preload = 'none';
                    video.setAttribute('aria-label',
                        update.videoTitle || update.title || 'Preview');
                    preview.appendChild(video);
                    card.appendChild(preview);
                    playPreviewWhileVisible(video);
                } else if (update.video) {
                    // The older entries carry a cross-origin player, which cannot be trusted
                    // to stay silent, so it waits to be pressed.
                    var frame = document.createElement('div');
                    frame.className = 'recent-update-video';
                    frame.style.aspectRatio = update.videoAspect || '16 / 9';
                    var iframe = document.createElement('iframe');
                    iframe.src = update.video;
                    iframe.title = update.videoTitle || update.title || 'Walkthrough';
                    iframe.loading = 'lazy';
                    iframe.setAttribute('allow', 'fullscreen; picture-in-picture');
                    iframe.setAttribute('allowfullscreen', '');
                    frame.appendChild(iframe);
                    card.appendChild(frame);
                }
                container.appendChild(card);
            });
        })
        .catch(function() {
            container.innerHTML = '<div class="text-muted">Unable to load updates right now.</div>';
        });
}

/*
 * Plays a card's preview only while it is on screen, and never for a reader who asked for
 * reduced motion - they get the poster and the controls instead. So does anyone whose
 * browser refuses to autoplay: iOS in Low Power Mode rejects play() without a word.
 */
function playPreviewWhileVisible(video) {
    var reduceMotion = window.matchMedia &&
        window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion) {
        video.controls = true;
        return;
    }
    if (!('IntersectionObserver' in window)) {
        video.autoplay = true;
        return;
    }
    new IntersectionObserver(function(entries) {
        if (!entries[0].isIntersecting) {
            video.pause();
            return;
        }
        var playing = video.play();
        if (playing && playing.catch) {
            playing.catch(function() {
                video.controls = true;
            });
        }
    }, { threshold: 0.4 }).observe(video);
}

/**
 * Tafsir text for v-html: escaped, with only the <em> around the span chosen for the
 * narration put back. The text is scraped from outside sites and must not carry markup.
 */
function escapeKeepingEm(value) {
    return escapeHtml(String(value || '')).replace(/&lt;(\/?)em&gt;/g, '<$1em>');
}

function escapeHtml(value) {
    var div = document.createElement('div');
    div.textContent = value == null ? '' : String(value);
    return div.innerHTML;
}

function quranicCitationStyleAttr(source) {
    var text = String(source || '').trim();
    if (!text) {
        return '';
    }
    var hash = 0;
    for (var i = 0; i < text.length; i++) {
        hash = ((hash << 5) - hash + text.charCodeAt(i)) | 0;
    }
    var hue = Math.abs(hash) % 360;
    var bg = 'hsla(' + hue + ', 72%, 92%, 0.98)';
    var border = 'hsla(' + hue + ', 42%, 56%, 0.36)';
    var ink = 'hsl(' + hue + ', 58%, 34%)';
    return ' style="background:' + bg + ';border-color:' + border + ';color:' + ink + ';"';
}

function buildPdfExportMarkup(options) {
    var opts = options || {};
    var narrations = Array.isArray(opts.narrations) ? opts.narrations : [];
    // Not `arabic`: the map callback below declares its own `arabic` for the
    // narration's Arabic text, and a var hoists over the whole callback — so the
    // flag read as undefined exactly where it was asked whether to drop the
    // English, and every Arabic export carried both columns.
    var arabicSite = window.I18N_LOCALE === 'ar';
    var title = escapeHtml(opts.title || t('pdf.exportTitle', 'Hadith Export'));
    var subtitle = escapeHtml(opts.subtitle || '');
    var metaLine = escapeHtml(opts.metaLine || '');
    // In the page's language, not the browser's: an Arabic export dated in
    // en-US because that is what the machine is set to reads as a leak.
    var generatedAt = escapeHtml(new Date().toLocaleString(arabicSite ? 'ar' : 'en-GB'));
    var cards = narrations.map(function(narration, index) {
        var ordinal = String(typeof opts.resultOrdinal === 'function'
            ? opts.resultOrdinal(narration, index)
            : (index + 1));
        // "Hadith 12" in an Arabic export counts in Arabic-Indic digits, the way
        // every other number on the Arabic site does.
        var number = escapeHtml(arabicSite ? localeDigits(ordinal) : ordinal);
        var reference = escapeHtml((typeof opts.referenceLine === 'function'
            ? opts.referenceLine(narration)
            : '') || '');
        // The Arabic export carries the Arabic. The reader chose a language, and the
        // card on screen already shows one column rather than two — a PDF that puts
        // the English back is the one place the choice would not hold.
        var english = arabicSite ? '' : ((narration && (narration.englishContent || narration.english)) || '');
        var arabic = (narration && (narration.arabicContent || narration.arabic)) || '';
        var tags = Array.isArray(narration && narration.topic_tags) ? narration.topic_tags : [];
        var tagsHtml = tags.length
            ? '<div class="pdf-card__tags">' + tags.map(function(tag) {
                var label = typeof opts.tagLabel === 'function' ? opts.tagLabel(tag) : tag;
                return '<span class="pdf-tag">' + escapeHtml(label || tag) + '</span>';
            }).join('') + '</div>'
            : '';
        return '' +
            '<article class="pdf-card">' +
                '<div class="pdf-card__top">' +
                    '<div class="pdf-card__index">'
                        + escapeHtml(t('pdf.hadithNumber', 'Hadith {0}').replace('{0}', number))
                        + '</div>' +
                    (reference ? '<div class="pdf-card__reference">' + reference + '</div>' : '') +
                '</div>' +
                '<div class="pdf-card__body">' +
                    (english ? '<div class="pdf-card__english">' + english + '</div>' : '') +
                    (arabic ? '<div class="pdf-card__arabic" dir="rtl">' + arabic + '</div>' : '') +
                    tagsHtml +
                '</div>' +
            '</article>';
    }).join('');

    return '<!doctype html>' +
        '<html lang="' + (arabicSite ? 'ar' : 'en') + '" dir="' + (arabicSite ? 'rtl' : 'ltr') + '"><head><meta charset="utf-8">' +
        '<title>' + title + '</title>' +
        '<link rel="preconnect" href="https://fonts.googleapis.com">' +
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>' +
        '<link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Manrope:wght@500;700;800&family=Literata:opsz,wght@7..72,400;7..72,600;7..72,700&display=swap" rel="stylesheet">' +
        '<style>' +
        ':root{color-scheme:light;--ink:#1d2f3f;--muted:#6e6251;--paper:#f8f1e4;--card:#fffdf8;--line:rgba(64,49,26,.14);--accent:#8b6b31;--accent-strong:#174d77;}' +
        '*{box-sizing:border-box;}html,body{margin:0;padding:0;background:var(--paper);color:var(--ink);font-family:"Literata",Georgia,serif;line-height:1.7;}' +
        'body{padding:28px;}body::before{content:"";position:fixed;inset:0;background:radial-gradient(circle at top left,rgba(139,107,49,.08),transparent 32%),radial-gradient(circle at top right,rgba(23,77,119,.06),transparent 28%);pointer-events:none;}' +
        '.pdf-shell{position:relative;max-width:980px;margin:0 auto;}' +
        '.pdf-header{padding:24px 28px;border:1px solid var(--line);border-radius:24px;background:linear-gradient(145deg,rgba(255,253,248,.98),rgba(244,232,207,.96));box-shadow:0 20px 45px rgba(57,42,21,.12);}' +
        '.pdf-eyebrow{font:800 11px/1 "Manrope",sans-serif;letter-spacing:.18em;text-transform:uppercase;color:var(--accent);}' +
        '.pdf-title{margin:8px 0 6px;font:800 34px/1.08 "Manrope",sans-serif;color:#163247;}' +
        '.pdf-subtitle{font-size:15px;color:#50473c;}' +
        '.pdf-meta{margin-top:10px;font:600 12px/1.4 "Manrope",sans-serif;letter-spacing:.04em;text-transform:uppercase;color:#7a6a55;}' +
        '.pdf-grid{display:grid;gap:18px;margin-top:22px;}' +
        '.pdf-card{break-inside:avoid;page-break-inside:avoid;border:1px solid var(--line);border-radius:22px;background:var(--card);padding:22px 24px;box-shadow:0 12px 28px rgba(57,42,21,.08);}' +
        '.pdf-card:not(:last-child){break-after:page;page-break-after:always;}' +
        '.pdf-card__top{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid rgba(64,49,26,.09);}' +
        '.pdf-card__index{font:800 12px/1.2 "Manrope",sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--accent-strong);}' +
        '.pdf-card__reference{font:600 12px/1.4 "Manrope",sans-serif;color:#617284;text-align:right;}' +
        '.pdf-card__english{font-size:16px;color:#243546;}' +
        '.pdf-card__english,.pdf-card__arabic,.pdf-card__reference,.pdf-meta,.pdf-subtitle{overflow-wrap:anywhere;}' +
        '.pdf-card__arabic{margin-top:18px;padding-top:16px;border-top:1px dashed rgba(64,49,26,.12);font:700 24px/1.9 "Amiri","Scheherazade New",serif;color:#1c2f41;}' +
        '.pdf-card__tags{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px;}' +
        '.pdf-tag{display:inline-flex;align-items:center;padding:4px 10px;border-radius:999px;background:rgba(23,77,119,.08);border:1px solid rgba(23,77,119,.12);font:700 11px/1.2 "Manrope",sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#1f5c86;}' +
        (arabicSite ? (
          '[dir="rtl"] .pdf-card__index,[dir="rtl"] .pdf-meta,[dir="rtl"] .pdf-eyebrow,'
          + '[dir="rtl"] .pdf-tag{letter-spacing:normal;text-transform:none;}'
          + '[dir="rtl"] .pdf-card__reference{text-align:left;}'
          + '[dir="rtl"] .pdf-title{font-family:"Amiri",serif;line-height:1.5;}'
          + '[dir="rtl"] .pdf-card__arabic{margin-top:0;padding-top:0;border-top:0;}'
        ) : '') +
        '@page{size:auto;margin:16mm;}@media print{body{padding:0;background:#fff;}body::before{display:none;}.pdf-shell{max-width:none;}.pdf-header{box-shadow:none;border-radius:0;border:0;border-bottom:1px solid #ddd;padding:0 0 16px;background:#fff;}.pdf-grid{margin-top:16px;}.pdf-card{box-shadow:none;background:#fff;}.pdf-card:not(:last-child){break-after:page;page-break-after:always;}}' +
        '</style></head><body>' +
        '<div class="pdf-shell">' +
            '<header class="pdf-header">' +
                '<div class="pdf-eyebrow">'
                    + escapeHtml(t('pdf.eyebrow', 'The Hadith Database')) + '</div>' +
                '<h1 class="pdf-title">' + title + '</h1>' +
                (subtitle ? '<div class="pdf-subtitle">' + subtitle + '</div>' : '') +
                '<div class="pdf-meta">' + metaLine.replace(/^\s*·\s*/, '') + (metaLine ? ' · ' : '')
                    + escapeHtml(t('pdf.generated', 'Generated {0}').replace('{0}', generatedAt))
                    + '</div>' +
            '</header>' +
            '<section class="pdf-grid">' + cards + '</section>' +
        '</div>' +
        '</body></html>';
}

function openPdfExportWindow(options) {
    var frameId = 'rewayaatPdfExportFrame';
    var existing = document.getElementById(frameId);
    if (existing && existing.parentNode) {
        existing.parentNode.removeChild(existing);
    }
    var iframe = document.createElement('iframe');
    iframe.id = frameId;
    iframe.setAttribute('aria-hidden', 'true');
    // A page-sized frame, out of sight. At 0x0 a browser that prints a frame at its own
    // size laid the export out in no width at all: right-to-left text overflows to the
    // left, so the Arabic export printed past the page's edge.
    iframe.style.position = 'fixed';
    iframe.style.top = '0';
    iframe.style.left = '-10000px';
    iframe.style.width = '794px';
    iframe.style.height = '1123px';
    iframe.style.border = '0';
    iframe.style.opacity = '0';
    iframe.style.pointerEvents = 'none';
    document.body.appendChild(iframe);

    var html = buildPdfExportMarkup(options);
    var frameWindow = iframe.contentWindow;
    var frameDocument = frameWindow ? frameWindow.document : null;
    if (!frameWindow || !frameDocument) {
        if (iframe.parentNode) {
            iframe.parentNode.removeChild(iframe);
        }
        if (typeof swal === 'function') {
            swal(t('js.exportUnavailableTitle', 'Export unavailable'),
                t('js.exportUnavailableBody',
                  'Unable to prepare the PDF export in this browser.'), 'warning');
        }
        return;
    }

    iframe.onload = function() {
        // Once, and only when the Amiri and Manrope faces have arrived: printed before
        // that, the first page comes out in a fallback face.
        var fontsReady = frameDocument.fonts && frameDocument.fonts.ready
            ? frameDocument.fonts.ready : Promise.resolve();
        var timeout = new Promise(function(resolve) { window.setTimeout(resolve, 2500); });
        Promise.race([fontsReady, timeout]).then(function() {
            try {
                frameWindow.focus();
                frameWindow.print();
            } finally {
                window.setTimeout(function() {
                    if (iframe.parentNode) {
                        iframe.parentNode.removeChild(iframe);
                    }
                }, 1000);
            }
        });
    };
    frameDocument.open();
    frameDocument.write(html);
    frameDocument.close();
}

function normalizeArabicForSimilarHighlight(text) {
    if (text == null) {
        return '';
    }
    var normalized = String(text)
        .replace(SIMILAR_ARABIC_DIACRITIC_PATTERN, '')
        .replace(/أ/g, 'ا')
        .replace(/إ/g, 'ا')
        .replace(/آ/g, 'ا')
        .replace(/ٱ/g, 'ا')
        .replace(/ى/g, 'ي')
        .replace(/ؤ/g, 'و')
        .replace(/ئ/g, 'ي')
        .replace(/ة/g, 'ه')
        .replace(/ـ/g, '');
    normalized = normalized.replace(SIMILAR_NON_ARABIC_PATTERN, ' ');
    return normalized.replace(SIMILAR_MULTI_SPACE_PATTERN, ' ').trim();
}

function stripSimilarContentPrefixes(token) {
    var clean = token == null ? '' : String(token);
    for (var i = 0; i < 3; i++) {
        var stripped = clean;
        if (stripped.length > 5 && (stripped.indexOf('وال') === 0 || stripped.indexOf('فال') === 0
                || stripped.indexOf('بال') === 0 || stripped.indexOf('كال') === 0)) {
            stripped = stripped.substring(1);
        } else if (stripped.length > 4 && stripped.indexOf('لل') === 0 && stripped.indexOf('لله') !== 0) {
            stripped = stripped.substring(2);
        } else if (stripped.length > 4 && stripped.indexOf('ال') === 0 && stripped.indexOf('الله') !== 0) {
            stripped = stripped.substring(2);
        } else if (stripped.length > 4 && (stripped.indexOf('و') === 0 || stripped.indexOf('ف') === 0
                || stripped.indexOf('ب') === 0 || stripped.indexOf('ك') === 0)) {
            stripped = stripped.substring(1);
        }
        if (stripped === clean) {
            break;
        }
        clean = stripped;
    }
    return clean;
}

function normalizeDistinctiveArabicToken(token) {
    var normalized = normalizeArabicForSimilarHighlight(token);
    if (!normalized || normalized.indexOf(' ') >= 0) {
        return '';
    }
    normalized = stripSimilarContentPrefixes(normalized);
    if (!normalized || normalized === 'الله' || normalized.length < 3) {
        return '';
    }
    return normalized;
}

var ARABIC_SUGGESTION_STOPWORDS = new Set([
    'قال', 'قلت', 'يقول', 'فقال', 'قالت', 'يقولون', 'عليه', 'السلام', 'عليهم', 'من', 'في', 'على',
    'الى', 'عن', 'ما', 'لا', 'ان', 'اذا', 'ثم', 'كان', 'كانت', 'هذا', 'هذه', 'ذلك', 'تلك', 'كل',
    'قد', 'لم', 'لن', 'له', 'لها', 'لهم', 'عند', 'بعد', 'قبل', 'بين', 'يا', 'هو', 'هي', 'هم',
    'كما', 'به', 'بها', 'عنه', 'عنها', 'مع', 'او', 'اي', 'ايضا', 'عبد', 'ابو', 'ابن', 'بن', 'رسول',
    'الله', 'شيء', 'علي', 'ابي', 'فقلت', 'فقالوا', 'قالوا'
].map(function(term) {
    return normalizeDistinctiveArabicToken(term) || normalizeArabicForSimilarHighlight(term);
}).filter(function(term) {
    return !!term;
}));
var ARABIC_SUGGESTION_LIMIT = 3;
var ARABIC_SUGGESTION_FETCH_SIZE = 3;

function buildArabicSuggestionExistingMap(queryText) {
    var existing = Object.create(null);
    (extractQueryState(queryText || '').keywordTerms || []).forEach(function(term) {
        var normalized = normalizeDistinctiveArabicToken(stripWrappingQuotes(term || ''));
        if (normalized) {
            existing[normalized] = true;
        }
    });
    return existing;
}

function filterArabicSuggestionCandidates(candidates, queryText, limit) {
    var existing = buildArabicSuggestionExistingMap(queryText);
    var seen = Object.create(null);
    var maxItems = Math.max(1, Number(limit) || ARABIC_SUGGESTION_LIMIT);
    var suggestions = [];
    (Array.isArray(candidates) ? candidates : []).forEach(function(candidate) {
        if (suggestions.length >= maxItems) {
            return;
        }
        var display = stripWrappingQuotes(candidate || '');
        var normalized = normalizeDistinctiveArabicToken(display);
        if (!display || !normalized || !isArabic(display) || ARABIC_SUGGESTION_STOPWORDS.has(normalized)
                || existing[normalized] || seen[normalized]) {
            return;
        }
        seen[normalized] = true;
        suggestions.push(display);
    });
    return suggestions;
}

function deriveArabicSuggestionTermsFromNarrations(narrations, queryText, limit) {
    var items = Array.isArray(narrations) ? narrations : [];
    var existing = buildArabicSuggestionExistingMap(queryText);
    var docCounts = Object.create(null);
    var totalCounts = Object.create(null);
    var desired = Math.max(1, Number(limit) || ARABIC_SUGGESTION_LIMIT);

    items.forEach(function(item) {
        var raw = strip((item && (item.arabicContent || item.arabic || '')) || '').trim();
        if (!raw) {
            return;
        }
        var seenInDoc = Object.create(null);
        SIMILAR_ARABIC_TOKEN_PATTERN.lastIndex = 0;
        var match;
        while ((match = SIMILAR_ARABIC_TOKEN_PATTERN.exec(raw)) !== null) {
            var normalized = normalizeDistinctiveArabicToken(match[0]);
            if (!normalized || existing[normalized] || ARABIC_SUGGESTION_STOPWORDS.has(normalized)) {
                continue;
            }
            totalCounts[normalized] = (totalCounts[normalized] || 0) + 1;
            if (!seenInDoc[normalized]) {
                docCounts[normalized] = (docCounts[normalized] || 0) + 1;
                seenInDoc[normalized] = true;
            }
        }
    });

    var ranked = Object.keys(docCounts);
    if (!ranked.length) {
        return [];
    }
    var minDocCount = ranked.some(function(term) {
        return docCounts[term] >= 2;
    }) ? 2 : 1;
    ranked = ranked.filter(function(term) {
        return docCounts[term] >= minDocCount;
    });
    ranked.sort(function(a, b) {
        var docDelta = docCounts[b] - docCounts[a];
        if (docDelta !== 0) {
            return docDelta;
        }
        var totalDelta = totalCounts[b] - totalCounts[a];
        if (totalDelta !== 0) {
            return totalDelta;
        }
        return b.length - a.length;
    });
    return ranked.slice(0, desired);
}

function buildSimilarHighlightTermSet(terms) {
    var termSet = new Set();
    if (!Array.isArray(terms)) {
        return termSet;
    }
    terms.forEach(function(term) {
        var clean = term == null ? '' : String(term).trim();
        if (clean) {
            termSet.add(clean);
        }
    });
    return termSet;
}

function resolveSimilarHighlightToken(tokenText, highlightKey) {
    if (!tokenText) {
        return '';
    }
    if (highlightKey === 'syntactic') {
        var normalized = normalizeArabicForSimilarHighlight(tokenText);
        return normalized.indexOf(' ') >= 0 ? '' : normalized;
    }
    return normalizeDistinctiveArabicToken(tokenText);
}

function buildSimilarHighlightFragment(text, highlightSpec) {
    if (!text || !highlightSpec || !highlightSpec.key || !highlightSpec.termSet || !highlightSpec.termSet.size) {
        return null;
    }
    SIMILAR_ARABIC_TOKEN_PATTERN.lastIndex = 0;
    var match;
    var cursor = 0;
    var changed = false;
    var fragment = document.createDocumentFragment();
    while ((match = SIMILAR_ARABIC_TOKEN_PATTERN.exec(text)) !== null) {
        var start = match.index;
        var tokenText = match[0];
        if (start > cursor) {
            fragment.appendChild(document.createTextNode(text.slice(cursor, start)));
        }
        var compareToken = resolveSimilarHighlightToken(tokenText, highlightSpec.key);
        if (compareToken && highlightSpec.termSet.has(compareToken)) {
            var span = document.createElement('span');
            span.className = 'similar-term-highlight similar-term-highlight--' + highlightSpec.toneSuffix;
            span.textContent = tokenText;
            fragment.appendChild(span);
            changed = true;
        } else {
            fragment.appendChild(document.createTextNode(tokenText));
        }
        cursor = start + tokenText.length;
    }
    if (!changed) {
        return null;
    }
    if (cursor < text.length) {
        fragment.appendChild(document.createTextNode(text.slice(cursor)));
    }
    return fragment;
}

function applySimilarArabicHighlight(htmlText, highlightSpec) {
    var raw = htmlText == null ? '' : String(htmlText);
    if (!raw || !highlightSpec || !highlightSpec.termSet || !highlightSpec.termSet.size || !document || !document.createElement) {
        return raw;
    }
    var container = document.createElement('div');
    container.innerHTML = raw;
    var showText = window.NodeFilter ? window.NodeFilter.SHOW_TEXT : 4;
    var walker = document.createTreeWalker(container, showText, null, false);
    var textNodes = [];
    while (walker.nextNode()) {
        textNodes.push(walker.currentNode);
    }
    textNodes.forEach(function(node) {
        if (!node || !node.parentNode || !node.nodeValue || !node.nodeValue.trim()) {
            return;
        }
        var fragment = buildSimilarHighlightFragment(node.nodeValue, highlightSpec);
        if (fragment) {
            node.parentNode.replaceChild(fragment, node);
        }
    });
    return container.innerHTML;
}

var ALLAH_TAG_PLACEHOLDER_PATTERN = /\uE000(\d+)\uE001/g;
var HTML_TAG_CAPTURE_PATTERN = /<[^>]*>/g;
var ENGLISH_ALLAH_PATTERN = /\bAll[aā]h\b/gi;
var ARABIC_DIACRITIC_BLOCK = "\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640";
var ARABIC_ALLAH_PATTERN = new RegExp("(?:\\u0671|\\u0627)?\\u0644[" + ARABIC_DIACRITIC_BLOCK + "]*\\u0644[" +
    ARABIC_DIACRITIC_BLOCK + "]*\\u0647[" + ARABIC_DIACRITIC_BLOCK + "]*", "g");

function styleAllahMentions(htmlText) {
    var raw = htmlText == null ? '' : String(htmlText);
    if (!raw) {
        return '';
    }
    var placeholders = [];
    var tokenized = raw.replace(HTML_TAG_CAPTURE_PATTERN, function(tag) {
        var marker = '\uE000' + placeholders.length + '\uE001';
        placeholders.push(tag);
        return marker;
    });
    tokenized = tokenized
        .replace(ENGLISH_ALLAH_PATTERN, function(match) {
            return '<span class="allah-mention">' + match + '</span>';
        })
        .replace(ARABIC_ALLAH_PATTERN, function(match) {
            return '<span class="allah-mention">' + match + '</span>';
        });
    return tokenized.replace(ALLAH_TAG_PLACEHOLDER_PATTERN, function(_, idx) {
        var parsed = Number(idx);
        return Number.isFinite(parsed) && placeholders[parsed] ? placeholders[parsed] : '';
    });
}

function truncateWordsPreservingFormatting(text, maxWords) {
    var raw = (text == null ? '' : String(text)).trim();
    if (!raw) {
        return '';
    }
    var matcher = raw.match(/\S+/g);
    if (!matcher || matcher.length <= maxWords) {
        return raw;
    }
    var count = 0;
    var idx = 0;
    var rgx = /\S+/g;
    var m;
    while ((m = rgx.exec(raw)) !== null) {
        count += 1;
        idx = m.index + m[0].length;
        if (count >= maxWords) {
            break;
        }
    }
    return raw.substring(0, idx).trim() + '...';
}

function loadBrowseBooks() {
    var heroRefineToggle = document.getElementById('heroRefineToggle');
    var heroRefinePanel = document.getElementById('heroRefinePanel');
    var heroBookSelect = document.getElementById('heroBookSelect');
    var bookSelect = document.getElementById('browseBookSelect');
    var submitBtn = document.getElementById('browseSubmitBtn');
    if (!heroBookSelect && !bookSelect) {
        return;
    }
    setBrowsePanelVisible(false);
    setBrowseBookFieldVisible(false);
    updateBrowseSubmitState({ book: '' });
    var meta = document.getElementById('browseMeta');
    if (meta) {
        // The cards are links to the book pages now, not filter triggers, so the old
        // "choose a book to unlock filters" line no longer describes anything.
        meta.textContent = '';
    }
    var heroMeta = document.getElementById('heroBrowseMeta');
    if (heroMeta) {
        heroMeta.textContent = t('filter.hint', 'Choose optional filters to refine your search.');
    }
    if (heroRefineToggle && heroRefinePanel && !heroRefineToggle.dataset.bound) {
        heroRefineToggle.addEventListener('click', function() {
            setHeroRefinePanelVisible(heroRefinePanel.classList.contains('is-hidden'));
        });
        heroRefineToggle.dataset.bound = 'true';
    }
    if (heroBookSelect && !heroBookSelect.dataset.bound) {
        heroBookSelect.addEventListener('change', function() {
            handleHeroSelectionChange(true);
        });
        heroFacetConfig.forEach(function(config) {
            var select = document.getElementById(config.selectId);
            if (select) {
                select.addEventListener('change', function() {
                    setHeroRefinePanelVisible(true);
                    handleHeroSelectionChange(false);
                });
            }
        });
        heroBookSelect.dataset.bound = 'true';
    }
    if (!bookSelect.dataset.bound) {
        bookSelect.addEventListener('change', function() {
            indicateActionButtonPending('browseSubmitBtn');
            handleBrowseSelectionChange(true);
        });
        browseFacetConfig.forEach(function(config) {
            var select = document.getElementById(config.selectId);
            if (select) {
                select.addEventListener('change', function() {
                    indicateActionButtonPending('browseSubmitBtn');
                    handleBrowseSelectionChange(false);
                });
            }
        });
        if (submitBtn) {
            submitBtn.addEventListener('click', function() {
                clearActionButtonPending('browseSubmitBtn');
                startBrowseFlow();
            });
        }
        bookSelect.dataset.bound = 'true';
    }

    fetch('/v1/browse/books')
        .then(function(resp) { return resp.json(); })
        .then(function(data) {
            var bookList = document.getElementById('browseBookList');
            if (bookList && bookList.dataset.skeleton) {
                bookList.innerHTML = '';
                delete bookList.dataset.skeleton;
            }
            populateBrowseBooks(data || []);
        })
        .catch(function() {
            if (meta) {
                meta.textContent = 'Unable to load books right now.';
            }
        });
}

function setHeroRefinePanelVisible(visible) {
    var panel = document.getElementById('heroRefinePanel');
    var toggle = document.getElementById('heroRefineToggle');
    if (!panel || !toggle) {
        return;
    }
    panel.classList.toggle('is-hidden', !visible);
    toggle.classList.toggle('is-open', !!visible);
    toggle.setAttribute('aria-expanded', visible ? 'true' : 'false');
}

function setBrowseBookFieldVisible(visible) {
    var field = document.getElementById('browseBookField');
    if (!field) {
        return;
    }
    if (field.dataset.persistVisible === 'true') {
        field.classList.remove('is-hidden');
        return;
    }
    field.classList.toggle('is-hidden', !visible);
}

function setBrowsePanelVisible(visible) {
    var panel = document.getElementById('browseFacetPanel');
    if (!panel) {
        return;
    }
    panel.classList.toggle('is-hidden', !visible);
}

function populateBrowseBooks(books) {
    var heroBookSelect = document.getElementById('heroBookSelect');
    var bookSelect = document.getElementById('browseBookSelect');
    var bookList = document.getElementById('browseBookList');
    if (!heroBookSelect && !bookSelect) {
        return;
    }
    populateBookSelect(heroBookSelect, books, t('filter.allBooks', 'All Books'));
    populateBookSelect(bookSelect, books, t('filter.selectBook', 'Select a book'));
    // The bookcase itself is drawn by the server (fragments/bookshelf.html), covers and
    // all, so it is not rebuilt here. A phone shows the first four books and this toggle.
    var MOBILE_BOOK_LIMIT = 4;
    if (bookList && books.length > MOBILE_BOOK_LIMIT && !bookList.querySelector('.browse-book-drawer-toggle')) {
        var toggle = document.createElement('button');
        toggle.className = 'browse-book-drawer-toggle';
        toggle.type = 'button';
        toggle.textContent = t('js.showAllBooks', 'Show all {0} books').replace('{0}', localeDigits(books.length));
        toggle.addEventListener('click', function() {
            var expanded = bookList.classList.toggle('is-expanded');
            toggle.textContent = expanded
                ? t('js.showFewerBooks', 'Show fewer books')
                : t('js.showAllBooks', 'Show all {0} books').replace('{0}', localeDigits(books.length));
        });
        bookList.appendChild(toggle);
    }
}

function populateBookSelect(select, books, placeholder) {
    if (!select) {
        return;
    }
    select.innerHTML = '<option value=\"\">' + placeholder + '</option>';
    (books || []).forEach(function(item) {
        var name = item.name || item.key || '';
        // The list is built here, so the Arabic name has to travel with the data;
        // /v1/browse/books carries it as nameAr.
        var displayName = (window.I18N_LOCALE === 'ar' && item.nameAr) ? item.nameAr : name;
        if (!name) {
            return;
        }
        var count = item.count || 0;
        var option = document.createElement('option');
        // The value stays the English name: it is the key the browse endpoint filters
        // on. Only what the reader sees changes.
        option.value = name;
        option.textContent = displayName + ' (' + formatHadithCount(count) + ')';
        select.appendChild(option);
    });
}

function resetHeroFacetSelects() {
    heroFacetConfig.forEach(function(config) {
        updateFacetSelect(config, [], '');
    });
}

function resetBrowseFacetSelects() {
    browseFacetConfig.forEach(function(config) {
        updateFacetSelect(config, [], '');
    });
}

function handleHeroSelectionChange(resetFacets) {
    var selections = getHeroSelections();
    var meta = document.getElementById('heroBrowseMeta');
    setHeroRefinePanelVisible(true);
    if (!selections.book) {
        resetHeroFacetSelects();
        if (meta) {
            meta.textContent = t('filter.hint', 'Choose optional filters to refine your search.');
        }
        return;
    }
    if (resetFacets) {
        selections.volume = '';
        selections.part = '';
        selections.section = '';
        selections.chapter = '';
    }
    if (meta) {
        meta.textContent = t('js.loadingFilters', 'Loading filters...');
    }
    fetchHeroFacets(selections);
}

function handleBrowseSelectionChange(resetFacets) {
    var selections = getBrowseSelections();
    var meta = document.getElementById('browseMeta');
    if (!selections.book) {
        setBrowsePanelVisible(false);
        setBrowseBookFieldVisible(false);
        resetBrowseFacetSelects();
        updateBrowseSubmitState(selections);
        if (meta) {
            meta.textContent = t('js.chooseBookFirst', 'Choose a book to unlock volume, part, section, and chapter filters.');
        }
        return;
    }
    setBrowsePanelVisible(true);
    setBrowseBookFieldVisible(true);
    if (resetFacets) {
        selections.volume = '';
        selections.part = '';
        selections.section = '';
        selections.chapter = '';
    }
    if (meta) {
        meta.textContent = t('js.loadingFilters', 'Loading filters...');
    }
    updateBrowseSubmitState(selections);
    fetchBrowseFacets(selections);
}

function fetchHeroFacets(filters) {
    var activeFilters = cloneFacetSelections(filters || getHeroSelections());
    activeFilters.book = (filters && filters.book) ? filters.book : getSelectValue('heroBookSelect');
    var url = buildFacetsUrl(activeFilters);
    fetch(url)
        .then(function(resp) { return resp.json(); })
        .then(function(data) {
            applyHeroFacets(data, activeFilters);
        })
        .catch(function() {
            var meta = document.getElementById('heroBrowseMeta');
            if (meta) {
                meta.textContent = 'Unable to load filters for this book.';
            }
            resetHeroFacetSelects();
        });
}

function fetchBrowseFacets(filters) {
    var activeFilters = cloneFacetSelections(filters || getBrowseSelections());
    activeFilters.book = (filters && filters.book) ? filters.book : getSelectValue('browseBookSelect');
    var url = buildFacetsUrl(activeFilters);
    fetch(url)
        .then(function(resp) { return resp.json(); })
        .then(function(data) {
            applyBrowseFacets(data, activeFilters);
        })
        .catch(function() {
            var meta = document.getElementById('browseMeta');
            if (meta) {
                meta.textContent = 'Unable to load filters for this book.';
            }
            resetBrowseFacetSelects();
            updateBrowseSubmitState(activeFilters);
        });
}

function applyHeroFacets(data, selections) {
    var facets = (data && data.facets) ? data.facets : {};
    var currentSelections = cloneFacetSelections(selections || getHeroSelections());
    currentSelections.book = (selections && selections.book) ? selections.book : getSelectValue('heroBookSelect');
    var resolvedSelections = cloneFacetSelections(currentSelections);
    resolvedSelections.book = currentSelections.book;
    heroFacetConfig.forEach(function(config) {
        var items = facets[config.key] || [];
        var selectedValue = resolvedSelections[config.key];
        resolvedSelections[config.key] = updateFacetSelect(config, items, selectedValue);
    });
    var meta = document.getElementById('heroBrowseMeta');
    if (meta) {
        var summary = buildFacetSummary(facets);
        meta.textContent = summary ? ('Available: ' + summary + '.') : 'No extra filters found for this book.';
    }
    if (facetSelectionsChanged(currentSelections, resolvedSelections)) {
        fetchHeroFacets(resolvedSelections);
    }
}

function applyBrowseFacets(data, selections) {
    var facets = (data && data.facets) ? data.facets : {};
    var currentSelections = cloneFacetSelections(selections || getBrowseSelections());
    currentSelections.book = (selections && selections.book) ? selections.book : getSelectValue('browseBookSelect');
    var resolvedSelections = cloneFacetSelections(currentSelections);
    resolvedSelections.book = currentSelections.book;
    browseFacetConfig.forEach(function(config) {
        var items = facets[config.key] || [];
        var selectedValue = resolvedSelections[config.key];
        resolvedSelections[config.key] = updateFacetSelect(config, items, selectedValue);
    });
    var meta = document.getElementById('browseMeta');
    if (meta) {
        var summary = buildFacetSummary(facets);
        meta.textContent = summary ? ('Available: ' + summary + '.') : 'No facets found for this book.';
    }
    if (facetSelectionsChanged(currentSelections, resolvedSelections)) {
        fetchBrowseFacets(resolvedSelections);
        return;
    }
    updateBrowseSubmitState(resolvedSelections);
}

function getHeroSelections() {
    return {
        book: getSelectValue('heroBookSelect'),
        volume: getSelectValue('heroVolumeSelect'),
        part: getSelectValue('heroPartSelect'),
        section: getSelectValue('heroSectionSelect'),
        chapter: getSelectValue('heroChapterSelect')
    };
}

function getBrowseSelections() {
    return {
        book: getSelectValue('browseBookSelect'),
        volume: getSelectValue('browseVolumeSelect'),
        part: getSelectValue('browsePartSelect'),
        section: getSelectValue('browseSectionSelect'),
        chapter: getSelectValue('browseChapterSelect')
    };
}

function updateBrowseSubmitState(selections) {
    var btn = document.getElementById('browseSubmitBtn');
    if (!btn) {
        return;
    }
    var currentSelections = selections || getBrowseSelections();
    btn.disabled = !currentSelections.book;
    if (btn.disabled) {
        clearActionButtonPending('browseSubmitBtn');
    }
}

/**
 * Browsing a book, volume or chapter goes to that page, not into reading mode.
 *
 * Those pages carry the same hadith cards, the same tag facet and the same actions, and
 * they are real URLs a reader can share or a search engine can index — which the
 * reading-mode result set is not. Reading mode still exists and its URLs still work;
 * nothing routes to it from here any more.
 *
 * The URL is resolved server-side because the slugs come from BookCatalog.slugify, and
 * a second implementation here would drift from the routes it has to match.
 */
function startBrowseFlow(scopedSelections) {
    var selections = scopedSelections || getBrowseSelections();
    if (!selections.book) {
        return;
    }
    var params = new URLSearchParams();
    ['book', 'volume', 'part', 'section', 'chapter'].forEach(function(key) {
        if (selections[key]) {
            params.set(key, selections[key]);
        }
    });
    fetch('/v1/browse/page?' + params.toString(), { credentials: 'same-origin' })
        .then(function(resp) { return resp.json(); })
        .then(function(data) {
            if (data && data.ok && data.url) {
                window.location.href = localeHref(data.url);
                return;
            }
            // No page of its own: fall back to the search the panel used to run.
            executeSearchSubmission(selections, { ignoreSearchTerms: true });
        })
        .catch(function() {
            executeSearchSubmission(selections, { ignoreSearchTerms: true });
        });
}

function sanitizeQueryValue(value) {
    return value.replace(/\"/g, '').trim();
}

function escapeSearchTermQuotes(value) {
    return String(value || '').replace(/\\/g, '\\\\').replace(/"/g, '\\"');
}

function humanizeFacetLabel(key) {
    if (!key) {
        return 'Section';
    }
    return key.charAt(0).toUpperCase() + key.slice(1);
}

function changeCardWidth() {
    return;
}

function validQuery(query) {
    if (query.trim().length < 2) {
        return false;
    }
    return true;
}

/**
 * Main method responsible for displaying queries using Vue.js. Stores the
 * created Vue instance in the global vueApp variable.
 */
function setupVue(query, page, sortFields) {
    // clear welcome page content, keeping a copy so returning home needs no round trip
    captureWelcomeMarkup();
    document.getElementById('welcome').innerHTML = '';
    // Setup hadith vue component
    vueApp = new Vue({
        el: '#hadithView',
        data: {
            narrations: [],
            allNarrations: [],
            narrationsLoading: true,
            queryStr: query,
            sortFields: sortFields,
            page: isCollectionMode() ? page : 1,
            totalHits: 0,
            narratorMatches: [],
            narratorMatchesExpanded: false,
            pageSize: SEARCH_PAGE_SIZE,
            book_blurbs: bookBlurbs,
            collectionMode: isCollectionMode(),
            // On the Arabic site the narration shows its Arabic only. The English is a
            // translation of the same text, and a reader who chose Arabic did not ask for
            // a parallel column; hiding it also lets the Arabic use the full width.
            arabicSite: (window.I18N_LOCALE === 'ar'),
            collectionId: resolveCollectionIdParam(),
            collectionTitle: '',
            collectionMeta: null,
            isEditingCollectionTitle: false,
            editingCollectionTitle: '',
            entryContext: resolveEntryContextParam(),
            authStateProxy: authState,
            taxonomy: {},
            activeTopicTags: getInitialTopicTags(),
            tagFilterExpanded: false,
            topicTagFacets: {},
            // Book and narrator pins. Slugs and ids, as in the address; the server's
            // appliedFilters replace them once it has normalised them.
            activeBooks: getInitialFacetParams().books,
            activeNarrators: getInitialFacetParams().narrators,
            activeVerses: getInitialFacetParams().verses,
            // Labels for the pins, from appliedFilters: a pinned man is not always among
            // the thirty counted (no results, say), and his chip still needs his name.
            appliedFacetLabels: { books: {}, narrators: {}, verses: {} },
            bookFacets: [],
            narratorFacets: [],
            verseFacets: [],
            verseFilterExpanded: false,
            verseHelpOpen: false,
            // False once a first page answers without the facet keys: the kill switch.
            facetsEnabled: true,
            bookFilterExpanded: false,
            narratorFilterExpanded: false,
            narratorHelpOpen: false,
            facetOpen: initialFacetOpen(),
            // A later page that came back empty while the total says more: stop asking.
            appendExhausted: false,
            // The last search request failed: never shown as «no narrations match».
            searchFailed: false,
            // Passages near a quotation nothing holds; never mixed in with results.
            closestWording: [],
            baseNarrationTotal: 0,
            searchResultOrdinalMap: {},
            visibleNarrationCount: INITIAL_VISIBLE_NARRATIONS,
            searchAppendInFlight: false,
            narrationRevealObserver: null,
            arabicSuggestionObserver: null,
            arabicSuggestionLoading: false,
            arabicSuggestionTerms: [],
            arabicSuggestionInputTerms: [],
            arabicSuggestionToastShown: false,
            arabicSuggestionThresholdPassed: false,
            snippetExpandedKeys: {},
            notesExpandedKeys: {},
            narrationExpandedKeys: {},
            collections: userCollectionsCache,
            collectionSearchQuery: '',
            sidecarWidth: 304,
            sidecarResizeState: null,
            mobileViewport: typeof window !== 'undefined' ? window.innerWidth <= 768 : false,
            // Phones: the filters live in a bottom sheet, opened from the bar above the results.
            filterSheetOpen: false
        },
        // runs when the Vue instance has initialized.
        mounted: function() {
            this.loadTaxonomy();
            this.fetchNarrations();
            this.$nextTick(this.ensureNarratorSearch);
            this.initCollectionSidebar();
            this.restoreSidecarWidthPreference();
            var self = this;
            this._handleSidecarResizeMove = function(e) {
                self.handleSidecarResizeMove(e);
            };
            this._handleSidecarResizeEnd = function() {
                self.stopSidecarResize();
            };
            this._handleSidecarResizeWindow = function() {
                self.handleSidecarResizeWindow();
            };
            this._handleViewportResize = function() {
                self.handleViewportResize();
            };
            window.addEventListener('pointermove', this._handleSidecarResizeMove);
            window.addEventListener('pointerup', this._handleSidecarResizeEnd);
            window.addEventListener('pointercancel', this._handleSidecarResizeEnd);
            window.addEventListener('resize', this._handleSidecarResizeWindow);
            window.addEventListener('resize', this._handleViewportResize);
            this.handleViewportResize();
            document.addEventListener('click', function(e) {
                if (!e.target.closest('.chip-dropdown')) {
                    self.narrations.forEach(function(n) {
                        n.similarDropdownOpen = false;
                        n.quranicDropdownOpen = false;
                    });
                }
            });
        },
        beforeDestroy: function() {
            window.removeEventListener('pointermove', this._handleSidecarResizeMove);
            window.removeEventListener('pointerup', this._handleSidecarResizeEnd);
            window.removeEventListener('pointercancel', this._handleSidecarResizeEnd);
            window.removeEventListener('resize', this._handleSidecarResizeWindow);
            window.removeEventListener('resize', this._handleViewportResize);
            document.body.classList.remove('is-resizing-sidecar');
            if (this._narratorSelect) {
                this._narratorSelect.destroy();
                this._narratorSelect = null;
            }
        },
        watch: {
            headingPlain: function(text) {
                // Tabs and bookmarks read sensibly while a filter is on.
                if (!this.collectionMode && this.hasAnyPins && text) {
                    document.title = text + ' \u2014 ' + t('site.name', 'The Hadith Database');
                }
            },
            narratorCapReached: function() {
                this.syncNarratorSearchState();
            },
            activeNarrators: {
                immediate: true,
                handler: function(ids) {
                    window.chosenNarrators = (ids || []).slice();
                    if (window.markChosenNarrators) {
                        window.markChosenNarrators(window.chosenNarrators);
                    }
                }
            },
            mobileViewport: function(mobile) {
                // Widened past a phone with the sheet up: the panel is inline again.
                if (!mobile && this.filterSheetOpen) {
                    this.closeFilterSheet();
                }
            },
            narratorFacetVisible: function() {
                this.$nextTick(this.ensureNarratorSearch);
            }
        },
        computed: {
            queryState: function() {
                return extractQueryState(this.queryStr || '');
            },
            sidecarStyleVars: function() {
                return {
                    '--hadith-sidecar-width': this.clampSidecarWidth(this.sidecarWidth) + 'px'
                };
            },
            activeScopeFilters: function() {
                return this.queryState.scopeFilters;
            },
            hasActiveScope: function() {
                return this.queryState.hasScope;
            },
            hasKeywordQuery: function() {
                return !!this.queryState.keywordQuery;
            },
            hasAnyPins: function() {
                return this.activeTopicTags.length > 0
                    || this.activeBooks.length > 0
                    || this.activeNarrators.length > 0
                    || this.activeVerses.length > 0;
            },
            /** How many narrations the list can reach: the server's filtered total, never past the window. */
            revealTotal: function() {
                var target = this.hasAnyPins ? (Number(this.totalHits) || 0) : this.filteredNarrationTotal;
                return Math.min(target, SEARCH_WINDOW_CAP);
            },
            windowCapReached: function() {
                return !this.collectionMode
                    && this.allNarrations.length >= SEARCH_WINDOW_CAP
                    && (Number(this.totalHits) || 0) > SEARCH_WINDOW_CAP;
            },
            windowCapText: function() {
                return t('js.facets.windowCap',
                    'Showing the first {0}. Add words or filters to narrow the list.')
                    .replace('{0}', localeDigits(SEARCH_WINDOW_CAP.toLocaleString(
                        window.I18N_LOCALE === 'ar' ? 'ar-EG' : undefined)));
            },
            hasMoreNarrationsToReveal: function() {
                if (this.collectionMode || this.appendExhausted) {
                    return false;
                }
                // The server filters by topic, book and narrator, so what is on the page is
                // the answer and the total is the server's: counting matches among the
                // loaded hundred stopped the scroll after the first page.
                return this.narrations.length < this.revealTotal;
            },
            scopeBreadcrumbText: function() {
                if (!this.hasActiveScope) {
                    return '';
                }
                var parts = [];
                if (this.activeScopeFilters.book) {
                    parts.push(this.activeScopeFilters.book);
                }
                if (this.activeScopeFilters.volume) {
                    parts.push(formatFacetDisplay('volume', this.activeScopeFilters.volume));
                }
                if (this.activeScopeFilters.part) {
                    parts.push(this.activeScopeFilters.part);
                }
                if (this.activeScopeFilters.section) {
                    parts.push(this.activeScopeFilters.section);
                }
                if (this.activeScopeFilters.chapter) {
                    parts.push(this.activeScopeFilters.chapter);
                }
                return parts.join(' / ');
            },
            totalPages: function() {
                var hits = Number(this.totalHits) || 0;
                return Math.max(1, Math.ceil(hits / this.pageSize));
            },
            pageLabel: function() {
                return 'Page ' + this.page + ' of ' + this.totalPages;
            },
            narratorMatchesShown: function() {
                return this.narratorMatchesExpanded
                    ? this.narratorMatches
                    : this.narratorMatches.slice(0, 3);
            },
            /** Words in the search box, as opposed to a bare filter. */
            hasWords: function() {
                var words = String(this.queryStr || '').trim();
                return !!words && words !== '*' && words !== '*:*';
            },
            /**
             * The heading as the pieces a template can draw without v-html. «Narrations with
             * {names} in the chain» carries links, so it is a before and an after around
             * the names and not one string.
             */
            /** A new list is on its way and the old one is gone: no count is true yet. */
            resultsRefreshing: function() {
                return !this.collectionMode && this.narrationsLoading && this.allNarrations.length === 0;
            },
            headingParts: function() {
                var count = this.resultsRefreshing ? '\u2026' : localeDigits((Number(this.totalHits) || 0).toLocaleString(
                    window.I18N_LOCALE === 'ar' ? 'ar-EG' : undefined));
                if (!this.collectionMode && !this.hasWords && this.activeNarrators.length > 0) {
                    var pattern = t('js.facets.withInChain', 'Narrations with {0} in the chain');
                    var at = pattern.indexOf('{0}');
                    return {
                        kind: 'narrators',
                        before: at < 0 ? '' : pattern.slice(0, at),
                        after: at < 0 ? '' : pattern.slice(at + 3),
                        count: count
                    };
                }
                return { kind: 'text', text: this.headingText, count: count };
            },
            resultsHeadingText: function() {
                return this.headingText;
            },
            /** The heading as plain text, for document.title and for the headings that are only text. */
            headingText: function() {
                // Between a pin and its answer the old count would be wrong: say it is coming.
                if (this.resultsRefreshing && this.hasWords) {
                    return t('js.facets.searching', 'Searching\u2026');
                }
                if (this.collectionMode) {
                    if (this.activeTopicTags.length > 0) {
                        return t('js.showingSaved', 'Showing {0}/{1} saved hadith')
                            .replace('{0}', localeDigits(this.matchingNarrationsCount))
                            .replace('{1}', localeDigits(this.filteredNarrationTotal));
                    }
                    return this.collectionTitle || t('js.savedHadith', 'Saved Hadith');
                }
                var shown = (Number(this.totalHits) || 0).toLocaleString(
                    window.I18N_LOCALE === 'ar' ? 'ar-EG' : undefined);
                if (this.hasAnyPins && this.hasWords) {
                    // totalHits is the filtered total. It used to be the largest single
                    // tag's count, which is wrong for two tags: the intersection is smaller.
                    var base = Number(this.baseNarrationTotal) || Number(this.totalHits) || 0;
                    return t('js.showingResults', 'Showing {0}/{1} results')
                        .replace('{0}', localeDigits(shown))
                        .replace('{1}', localeDigits(base.toLocaleString(
                            window.I18N_LOCALE === 'ar' ? 'ar-EG' : undefined)));
                }
                if (this.hasAnyPins && this.activeNarrators.length > 0) {
                    return t('js.facets.withInChain', 'Narrations with {0} in the chain')
                        .replace('{0}', this.activeNarrators.map(function(id) {
                            return this.narratorLabelFor(id);
                        }, this).join(this.narratorJoiner))
                        + ' \u2014 ' + localeDigits(shown);
                }
                if (this.hasAnyPins && this.activeVerses.length > 0) {
                    var verseLabels = this.verseFilterOptions.filter(function(o) { return o.pinned; })
                        .map(function(o) { return o.label; });
                    return t('js.facets.linkedToVerse', 'Narrations linked to {0}')
                        .replace('{0}', verseLabels.join(this.narratorJoiner))
                        + ' \u2014 ' + localeDigits(shown);
                }
                if (this.hasAnyPins) {
                    return t('js.facets.narrationCount', '{0} narrations').replace('{0}', localeDigits(shown));
                }
                return t('js.resultsFound', '{0} results found.').replace('{0}', localeDigits(shown));
            },
            /** Between two names: «A and B»; in Arabic «و» joins the next name, «أ وب». */
            narratorJoiner: function() {
                var and = t('js.facets.and', 'and');
                return this.arabicSite ? ' ' + and : ' ' + and + ' ';
            },
            headingPlain: function() {
                return this.headingText;
            },
            /** Zero results under a pin: an inline panel, not the «No results» dialog. */
            showNoneMatch: function() {
                return !this.collectionMode && !this.narrationsLoading && this.hasAnyPins
                    && !this.searchFailed
                    && this.allNarrations.length === 0 && (Number(this.totalHits) || 0) === 0;
            },
            /** One book pinned and no words: the book's own chapter pages are a better way in. */
            browseBookLink: function() {
                if (this.collectionMode || this.hasWords || this.activeBooks.length !== 1
                        || this.activeNarrators.length > 0 || this.activeTopicTags.length > 0) {
                    return null;
                }
                var slug = this.activeBooks[0];
                var option = this.bookFilterOptions.filter(function(o) { return o.slug === slug; })[0];
                if (!option) {
                    return null;
                }
                var pattern = t('js.facets.browseBook', 'Browse {0} by chapter \u2192');
                var at = pattern.indexOf('{0}');
                return {
                    href: localeHref('/books/' + slug),
                    before: at < 0 ? pattern : pattern.slice(0, at),
                    after: at < 0 ? '' : pattern.slice(at + 3),
                    label: option.label
                };
            },
            matchingNarrationsCount: function() {
                var self = this;
                // In reading mode or collection mode, filtering is done server-side
                // so totalHits/baseNarrationTotal is the correct count
                if (this.collectionMode) {
                    var base = Number(this.baseNarrationTotal) || 0;
                    if (base > 0) {
                        return base;
                    }
                    return Number(this.totalHits) || 0;
                }
                // In search mode the server has already filtered, and its total is the count.
                if (this.hasAnyPins) {
                    return Number(this.totalHits) || 0;
                }
                return Array.isArray(this.allNarrations) ? this.allNarrations.length : 0;
            },
            filteredNarrationsAll: function() {
                var self = this;
                // Only a collection filters in the browser: its endpoint pages by tag on the
                // server too, but a saved set is small and the pills there count what is loaded.
                if (!this.collectionMode || !this.activeTopicTags.length) {
                    return this.allNarrations;
                }
                return this.allNarrations.filter(function(item) {
                    return self.matchesActiveTopicTags(item);
                });
            },
            filteredNarrationTotal: function() {
                // Total results from server (not just the loaded page)
                var base = Number(this.baseNarrationTotal) || 0;
                if (base > 0) {
                    return base;
                }
                return Number(this.totalHits) || 0;
            },
            unfilteredNarrationTotal: function() {
                var base = Number(this.baseNarrationTotal) || 0;
                if (base > 0) {
                    return base;
                }
                return Array.isArray(this.allNarrations) ? this.allNarrations.length : 0;
            },
            resultsStatusText: function() {
                var visibleCount = Array.isArray(this.narrations) ? this.narrations.length : 0;
                if (this.collectionMode) {
                    return t('js.showingSaved', 'Showing {0}/{1} saved hadith')
                        .replace('{0}', localeDigits(visibleCount))
                        .replace('{1}', localeDigits(this.filteredNarrationTotal));
                }
                return '';
            },
            matchingNarrationsTotal: function() {
                var self = this;
                if (!this.collectionMode) {
                    return this.hasAnyPins ? (Number(this.totalHits) || 0) : this.filteredNarrationTotal;
                }
                if (!this.activeTopicTags.length) {
                    return this.filteredNarrationTotal;
                }
                return this.allNarrations.filter(function(item) {
                    return self.matchesActiveTopicTags(item);
                }).length;
            },
            topicTagTotalForActive: function() {
                // Sum facet counts for all active topic tags (server-side accurate total)
                var facetCounts = this.topicTagFacets || {};
                var activeTags = this.activeTopicTags || [];
                var total = 0;
                activeTags.forEach(function(tag) {
                    var c = Number(facetCounts[tag]);
                    if (c > total) { total = c; }
                });
                return total;
            },
            tagFilterOptions: function() {
                var taxonomy = this.taxonomy || {};
                var activeTags = this.activeTopicTags || [];
                var facetCounts = this.topicTagFacets || {};
                var counts = {};
                // Use backend facet counts for accurate totals across full result set
                // (both in reading mode and search mode)
                Object.keys(facetCounts).forEach(function(tag) {
                    if (!tag) {
                        return;
                    }
                    var count = Number(facetCounts[tag]);
                    counts[tag] = isNaN(count) ? 0 : count;
                });
                return Object.keys(counts).concat(activeTags.filter(function(tag) {
                    return !(tag in counts);
                })).filter(function(tag, index, tags) {
                    return !!tag && tags.indexOf(tag) === index;
                }).filter(function(tag) {
                    // Filter out parent tags that are not taggable (e.g., "prayer" when its children are the selectable tags)
                    var tagInfo = taxonomy[tag];
                    return !tagInfo || tagInfo.taggable !== false;
                }).map(function(tag) {
                    return {
                        slug: tag,
                        label: (taxonomy[tag]
                            && ((window.I18N_LOCALE === 'ar' && taxonomy[tag].ar) || taxonomy[tag].en))
                            || tag,
                        count: counts[tag] || 0
                    };
                }).sort(function(left, right) {
                    var leftActive = activeTags.indexOf(left.slug) >= 0 ? 1 : 0;
                    var rightActive = activeTags.indexOf(right.slug) >= 0 ? 1 : 0;
                    if (rightActive !== leftActive) {
                        return rightActive - leftActive;
                    }
                    if (right.count !== left.count) {
                        return right.count - left.count;
                    }
                    return left.label.localeCompare(right.label);
                });
            },
            visibleTagFilterOptions: function() {
                var options = Array.isArray(this.tagFilterOptions) ? this.tagFilterOptions : [];
                var visibleCount = this.mobileViewport ? 5 : INITIAL_VISIBLE_TAG_FILTERS;
                if (this.tagFilterExpanded) {
                    return options;
                }
                return options.slice(0, visibleCount);
            },
            hasCollapsedTagFilters: function() {
                var visibleCount = this.mobileViewport ? 5 : INITIAL_VISIBLE_TAG_FILTERS;
                return Array.isArray(this.tagFilterOptions)
                    && this.tagFilterOptions.length > visibleCount;
            },
            /**
             * The three tiles stay put. A section with one option or none is shown settled
             * (see facetSettled) rather than taken away: a tile that vanishes moves the others
             * and hides a fact worth seeing - that every result is in one book.
             */
            topicFacetVisible: function() {
                if (this.collectionMode) {
                    return this.tagFilterOptions.length >= 2 || this.activeTopicTags.length > 0;
                }
                return true;
            },
            /** The scope breadcrumb already shows and clears a book written into the words. */
            bookFacetVisible: function() {
                return !this.collectionMode && this.facetsEnabled && !this.hasActiveScope;
            },
            narratorFacetVisible: function() {
                return !this.collectionMode && this.facetsEnabled;
            },
            bookCapReached: function() {
                return this.activeBooks.length >= FACET_MAX_BOOKS;
            },
            narratorCapReached: function() {
                return this.activeNarrators.length >= FACET_MAX_NARRATORS;
            },
            verseFacetVisible: function() {
                return !this.collectionMode && this.facetsEnabled;
            },
            verseCapReached: function() {
                return this.activeVerses.length >= FACET_MAX_VERSES;
            },
            /** Verses linked to these results, most linked first, as «Al-Baqara 2:255». */
            verseFilterOptions: function() {
                var self = this;
                var rows = {};
                (this.verseFacets || []).forEach(function(facet) {
                    if (facet && facet.key) {
                        rows[facet.key] = facet;
                    }
                });
                this.activeVerses.forEach(function(key) {
                    if (!rows[key]) {
                        rows[key] = Object.assign({ key: key, count: null },
                            self.appliedFacetLabels.verses[key] || {});
                    }
                });
                return Object.keys(rows).map(function(key) {
                    var row = rows[key];
                    var name = self.arabicSite ? (row.surahAr || row.surahEn) : (row.surahEn || row.surahAr);
                    var other = self.arabicSite ? row.surahEn : row.surahAr;
                    var label = (name ? name + ' ' : '') + localeDigits(key);
                    return {
                        key: key,
                        label: label,
                        title: other ? label + ' \u00b7 ' + other : label,
                        count: row.count === null || row.count === undefined ? null : Number(row.count),
                        pinned: self.activeVerses.indexOf(key) >= 0
                    };
                }).sort(pinnedFirstByCount);
            },
            visibleVerseFilterOptions: function() {
                return collapseOptions(this.verseFilterOptions, this.verseFilterExpanded, this.mobileViewport);
            },
            hasCollapsedVerseFilters: function() {
                return this.verseFilterOptions.length > visibleFilterCount(this.mobileViewport);
            },
            bookFilterOptions: function() {
                var self = this;
                var rows = {};
                (this.bookFacets || []).forEach(function(facet) {
                    if (facet && facet.slug) {
                        rows[facet.slug] = facet;
                    }
                });
                this.activeBooks.forEach(function(slug) {
                    if (!rows[slug]) {
                        // pinned but not counted in these results: still shown, still removable
                        rows[slug] = Object.assign({ slug: slug, count: null },
                            self.appliedFacetLabels.books[slug] || {});
                    }
                });
                return Object.keys(rows).map(function(slug) {
                    var row = rows[slug];
                    var label = (self.arabicSite && row.nameAr) || row.name || slug;
                    return {
                        slug: slug,
                        label: label,
                        title: (self.arabicSite ? (row.name || '') : (row.nameAr || '')) || label,
                        count: row.count === null || row.count === undefined ? null : Number(row.count),
                        pinned: self.activeBooks.indexOf(slug) >= 0
                    };
                }).sort(pinnedFirstByCount);
            },
            visibleBookFilterOptions: function() {
                return collapseOptions(this.bookFilterOptions, this.bookFilterExpanded, this.mobileViewport);
            },
            hasCollapsedBookFilters: function() {
                return this.bookFilterOptions.length > visibleFilterCount(this.mobileViewport);
            },
            narratorFilterOptions: function() {
                var self = this;
                var rows = {};
                (this.narratorFacets || []).forEach(function(facet) {
                    if (facet && facet.id) {
                        rows[facet.id] = facet;
                    }
                });
                this.activeNarrators.forEach(function(id) {
                    if (!rows[id]) {
                        rows[id] = Object.assign({ id: id, count: null },
                            self.appliedFacetLabels.narrators[id] || {});
                    }
                });
                return Object.keys(rows).map(function(id) {
                    var row = rows[id];
                    // One name: his page's heading. Never an alias - aliases are shared
                    // between men, so a chip made of one would look like another man.
                    var ar = String(row.display_ar || '').trim();
                    var en = String(row.display_en || '').trim();
                    var label = self.arabicSite ? (ar || en) : (en || ar);
                    var other = self.arabicSite ? en : ar;
                    // Until the answer names him, an ellipsis: «n000394» in a heading reads
                    // as a broken page, and a shared link always opens on that moment.
                    return {
                        id: id,
                        slug: row.slug || '',
                        ar: ar,
                        unnamed: !label,
                        label: label || '\u2026',
                        title: other && other !== label ? label + ' \u00b7 ' + other : (label || ''),
                        hint: '',
                        count: row.count === null || row.count === undefined ? null : Number(row.count),
                        pinned: self.activeNarrators.indexOf(id) >= 0
                    };
                }).sort(pinnedFirstByCount);
            },
            visibleNarratorFilterOptions: function() {
                var shown = collapseOptions(this.narratorFilterOptions, this.narratorFilterExpanded,
                    this.mobileViewport);
                // Two visible pills with one label look like one man: tell them apart.
                var groups = {};
                shown.forEach(function(option) {
                    if (option.unnamed) {
                        return;
                    }
                    var key = option.label.trim().toLowerCase();
                    (groups[key] = groups[key] || []).push(option);
                });
                var arabicSite = this.arabicSite;
                return shown.map(function(option) {
                    var group = option.unnamed ? [] : groups[option.label.trim().toLowerCase()];
                    var hint = '';
                    if (group.length > 1) {
                        var sameAr = group.filter(function(other) { return other.ar === option.ar; }).length;
                        hint = (!arabicSite && option.ar && sameAr === 1) ? option.ar : '\u00b7 ' + option.id;
                    }
                    return Object.assign({}, option, { hint: hint });
                });
            },
            hasCollapsedNarratorFilters: function() {
                return this.narratorFilterOptions.length > visibleFilterCount(this.mobileViewport);
            },
            /** How many filter tiles stand side by side. */
            visibleFacetCount: function() {
                return [this.topicFacetVisible, this.bookFacetVisible, this.narratorFacetVisible,
                    this.verseFacetVisible].filter(Boolean).length || 1;
            },
            /**
             * How many options each section holds, for its tile. The narrator list is the
             * top 30 men of these results, so a full list says «30+»: the box finds the rest.
             */
            facetAvailable: function() {
                function phrase(n, one, many, plus) {
                    if (!n) {
                        return '';
                    }
                    var shown = localeDigits(String(n)) + (plus ? '+' : '');
                    return (n === 1 && !plus ? one : many).replace('{0}', shown);
                }
                return {
                    topic: phrase(this.tagFilterOptions.length,
                        t('js.facets.topicsOne', '1 topic'), t('js.facets.topicsMany', '{0} topics')),
                    book: phrase(this.bookFilterOptions.length,
                        t('js.facets.booksOne', '1 book'), t('js.facets.booksMany', '{0} books')),
                    narrator: phrase(this.narratorFilterOptions.length,
                        t('js.facets.narratorsOne', '1 narrator'), t('js.facets.narratorsMany', '{0} narrators'),
                        (this.narratorFacets || []).length >= 30),
                    verse: phrase(this.verseFilterOptions.length,
                        t('js.facets.versesOne', '1 verse'), t('js.facets.versesMany', '{0} verses'),
                        (this.verseFacets || []).length >= 30)
                };
            },
            /** The first few options of each section, shown on its tile while it is closed. */
            facetPreview: function() {
                // Side by side only: on a phone the sheet shows every option a tap away, and
                // a preview there would only make the sheet longer.
                var size = this.mobileViewport ? 0 : 3;
                var self = this;
                function cut(rows, key) {
                    if (self.facetSettled[key]) {
                        return { items: [], more: 0 };
                    }
                    return { items: rows.slice(0, size), more: Math.max(0, rows.length - size) };
                }
                return {
                    topic: cut(this.tagFilterOptions.map(function(o) {
                        return { key: o.slug, label: o.label, title: o.label, count: o.count,
                            pinned: self.activeTopicTags.indexOf(o.slug) >= 0, disabled: false };
                    }), 'topic'),
                    book: cut(this.bookFilterOptions.map(function(o) {
                        return { key: o.slug, label: o.label, title: o.title, count: o.count, pinned: o.pinned,
                            disabled: self.bookCapReached && !o.pinned };
                    }), 'book'),
                    narrator: cut(this.narratorFilterOptions.map(function(o) {
                        return { key: o.id, label: o.label, title: o.title, count: o.count, pinned: o.pinned,
                            disabled: self.narratorCapReached && !o.pinned };
                    }), 'narrator'),
                    verse: cut(this.verseFilterOptions.map(function(o) {
                        return { key: o.key, label: o.label, title: o.title, count: o.count, pinned: o.pinned,
                            disabled: self.verseCapReached && !o.pinned };
                    }), 'verse')
                };
            },
            /** A section with nothing to choose between: one option or none, and no pin. */
            facetSettled: function() {
                return {
                    topic: this.tagFilterOptions.length <= 1 && this.activeTopicTags.length === 0,
                    book: this.bookFilterOptions.length <= 1 && this.activeBooks.length === 0,
                    narrator: this.narratorFilterOptions.length <= 1 && this.activeNarrators.length === 0,
                    verse: this.verseFilterOptions.length <= 1 && this.activeVerses.length === 0
                };
            },
            /** Every pin in force, for the phone's Filter button. */
            pinCount: function() {
                return this.activeTopicTags.length + this.activeBooks.length + this.activeNarrators.length
                    + this.activeVerses.length;
            },
            /** The sheet's closing button says what closing it will show. */
            sheetShowLabel: function() {
                if (this.resultsRefreshing) {
                    return t('js.facets.searching', 'Searching\u2026');
                }
                var n = Number(this.totalHits) || 0;
                if (n === 1) {
                    return t('js.facets.showResultsOne', 'Show 1 result');
                }
                return t('js.facets.showResults', 'Show {0} results').replace('{0}',
                    localeDigits(n.toLocaleString(window.I18N_LOCALE === 'ar' ? 'ar-EG' : undefined)));
            },
            /** The line under each tile's title: what it is set to, or that it is open. */
            facetSummary: function() {
                var self = this;
                function list(labels, none) {
                    if (!labels.length) {
                        return none;
                    }
                    return labels.length === 1 ? labels[0]
                        : labels[0] + ' ' + t('js.facets.andMore', '+{0}').replace('{0}', localeDigits(String(labels.length - 1)));
                }
                var settled = this.facetSettled;
                function only(options, pattern) {
                    return options.length === 1
                        ? pattern.replace('{0}', options[0].label)
                        : t('js.facets.noneHere', 'None in these results');
                }
                return {
                    topic: settled.topic ? only(this.tagFilterOptions, t('js.facets.onlyOne', 'Only {0}'))
                        : list(this.activeTopicTags.map(function(tag) { return self.taxonomyLabel(tag); }),
                        t('js.facets.anyTopic', 'Any topic')),
                    book: settled.book ? only(this.bookFilterOptions, t('js.facets.allInBook', 'All in {0}'))
                        : list(this.bookFilterOptions.filter(function(o) { return o.pinned; })
                        .map(function(o) { return o.label; }), t('js.facets.allBooks', 'All books')),
                    narrator: settled.narrator ? only(this.narratorFilterOptions, t('js.facets.onlyOne', 'Only {0}'))
                        : list(this.narratorFilterOptions.filter(function(o) { return o.pinned; })
                        .map(function(o) { return o.label; }), t('js.facets.anyNarrator', 'Any narrator')),
                    verse: settled.verse ? only(this.verseFilterOptions, t('js.facets.onlyOne', 'Only {0}'))
                        : list(this.verseFilterOptions.filter(function(o) { return o.pinned; })
                        .map(function(o) { return o.label; }), t('js.facets.anyVerse', 'Any verse'))
                };
            },
            /** Every pin as one chip, for the row above the sections. */
            activeFilterChips: function() {
                var self = this;
                var chips = [];
                this.narratorFilterOptions.filter(function(o) { return o.pinned; }).forEach(function(o) {
                    chips.push({ kind: 'narrator', key: o.id, label: o.label, title: o.title,
                        typeLabel: t('js.facets.narrator', 'Narrator'),
                        href: self.narratorPageHref(o) });
                });
                this.verseFilterOptions.filter(function(o) { return o.pinned; }).forEach(function(o) {
                    chips.push({ kind: 'verse', key: o.key, label: o.label, title: o.title,
                        typeLabel: t('js.facets.verse', 'Verse'), href: '' });
                });
                this.bookFilterOptions.filter(function(o) { return o.pinned; }).forEach(function(o) {
                    chips.push({ kind: 'book', key: o.slug, label: o.label, title: o.title,
                        typeLabel: t('js.facets.book', 'Book'), href: '' });
                });
                this.activeTopicTags.forEach(function(tag) {
                    var label = self.taxonomyLabel(tag);
                    chips.push({ kind: 'topic', key: tag, label: label, title: label,
                        typeLabel: t('js.facets.topic', 'Topic'), href: '' });
                });
                return chips;
            },
            isAuthenticated: function() {
                return this.authStateProxy && this.authStateProxy.authenticated;
            },
            filteredCollections: function() {
                var self = this;
                var collections = this.collections || [];
                var query = (this.collectionSearchQuery || '').toLowerCase().trim();
                if (!query) {
                    return collections;
                }
                return collections.filter(function(col) {
                    return (col.name || '').toLowerCase().indexOf(query) >= 0;
                });
            }
        },
        methods: {
            // The page's own strings reach the template through here. t() is a module
            // function and a template can only call a method, so the narrator strip was
            // carrying its English inline — on a site that serves Arabic.
            t: function(key, fallback) {
                return t(key, fallback);
            },
            // Arabic-Indic digits on the Arabic site. Another module function a template
            // cannot reach, for the same reason t() needed this treatment.
            localeDigits: function(value) {
                return localeDigits(value);
            },
            // «1 books» is wrong in English and «١١ كتب» is wrong in Arabic. The rule
            // lives in narrator-preview.js, which every page carrying a chain loads;
            // without it the bare plural still reads.
            narratorCount: function(howMany, base) {
                if (typeof window.narratorCountPhrase === 'function') {
                    return window.narratorCountPhrase(howMany, base);
                }
                return t(base, '{0}').replace('{0}', localeDigits(howMany));
            },
            // What the rail badge counts: every step the panel draws.
            namedInChain: function(narration) {
                return ((narration && narration.chain_people) || []).filter(function(one) {
                    return !!(one && one.t);
                }).length;
            },
            // The panel comes from the server, drawn by the same fragment as a hadith's own
            // page, so the two cannot come to draw one chain differently.
            openRijalPanel: function(narration) {
                var self = this;
                var id = narration._id || narration.id;
                var shown = function(first) {
                    self.$nextTick(function() {
                        var card = document.getElementById(self.narrationDomId(narration));
                        var body = card && card.querySelector('[data-rijal-ids]');
                        if (body && typeof window.rijalPanelShown === 'function') {
                            window.rijalPanelShown(body, first);
                        }
                    });
                };
                if (narration.rijalPanel) {
                    shown(false);
                    return;
                }
                if (narration.rijalLoading) {
                    return;
                }
                narration.rijalLoading = true;
                narration.rijalFailed = false;
                fetch((window.I18N_LOCALE === 'ar' ? '/ar' : '') + '/hadith/' + encodeURIComponent(id) + '/rijal')
                    .then(function(response) {
                        if (!response.ok) {
                            throw new Error('rijal ' + response.status);
                        }
                        return response.text();
                    })
                    .then(function(html) {
                        // The page's own card keeps the panel shut until its tab is opened.
                        narration.rijalPanel = html.replace('panel-body d-none rijal', 'panel-body rijal');
                        shown(true);
                    })
                    .catch(function() {
                        narration.rijalFailed = true;
                    })
                    .then(function() {
                        narration.rijalLoading = false;
                    });
            },
            // The Imams he transmitted under, in the language of the page.
            imamLine: function(narrator) {
                var life = narrator && narrator.life;
                if (!life) {
                    return '';
                }
                var arabic = window.I18N_LOCALE === 'ar';
                var names = (arabic ? life.imams_ar : life.imams) || [];
                return names.join(arabic ? '\u060c ' : ', ');
            },
            loadTaxonomy: function() {
                var self = this;
                return fetchTaxonomyMap()
                    .then(function(map) {
                        self.taxonomy = map;
                        return map;
                    })
                    .catch(function() {
                        self.taxonomy = {};
                        return {};
                    });
            },
            ensureEditorTaxonomy: function() {
                if (this.taxonomy && Object.keys(this.taxonomy).length) {
                    return Promise.resolve(this.taxonomy);
                }
                return this.loadTaxonomy();
            },
            canEditNarrations: function() {
                return currentUserCanEditHadith();
            },
            toggleTagFilterExpansion: function() {
                this.tagFilterExpanded = !this.tagFilterExpanded;
            },
            handleViewportResize: function() {
                this.mobileViewport = typeof window !== 'undefined' && window.innerWidth <= 768;
            },
            isMobileViewport: function() {
                return this.mobileViewport;
            },
            visibleNarrationTopicTags: function(narration) {
                var tags = Array.isArray(narration && narration.topic_tags) ? narration.topic_tags : [];
                if (!this.isMobileViewport() || narration.mobileTagsExpanded
                        || tags.length <= MOBILE_VISIBLE_TAGS) {
                    return tags;
                }
                return tags.slice(0, MOBILE_VISIBLE_TAGS);
            },
            shouldShowNarrationTagToggle: function(narration) {
                var tags = Array.isArray(narration && narration.topic_tags) ? narration.topic_tags : [];
                return this.isMobileViewport() && tags.length > MOBILE_VISIBLE_TAGS;
            },
            toggleNarrationTags: function(narration) {
                if (!narration) {
                    return;
                }
                this.$set(narration, 'mobileTagsExpanded', !narration.mobileTagsExpanded);
            },
            /**
             * A UI string, for the Vue templates.
             *
             * Templates resolve names against the component instance, not the window, so
             * the global t() is not reachable from a {{ }} expression. This is the same
             * lookup under a name the template can see.
             */
            /**
             * The badge on a similar-hadith row. The values are wording, conceptual and
             * thematic, produced by the judging pass and stored in the index in English,
             * so they are labels to translate rather than data to change.
             */
            matchTypeLabel: function(kind) {
                if (!kind) { return ''; }
                return t('match.' + kind, kind);
            },
            tr: function(key, fallback) {
                return t(key, fallback);
            },
            num: function(value) {
                return localeDigits(value);
            },
            // A Vue template resolves a call against the instance, not the window, so the
            // helpers the related list needs get their own door here.
            localeField: function(record, field) {
                return localeField(record, field);
            },
            localeHref: function(path) {
                return localeHref(path);
            },
            /**
             * A related narration's number, as the reader's script writes it.
             *
             * No hash in Arabic: it is a Latin convention, and a right-to-left line puts
             * it after the numeral, so "#1" comes out reading "1#".
             */
            similarNumberLabel: function(similar) {
                if (!similar || !similar.number) {
                    return '';
                }
                return window.I18N_LOCALE === 'ar'
                    ? localeDigits(similar.number)
                    : '#' + similar.number;
            },
            /** "Al-Kafi · Vol. 2 · #829", the head of the card on a phone, as
                HadithCardFactory.reference writes it for the server's card. */
            cardReference: function(narration) {
                var volume = strip(String(narration.volume || '')).trim();
                return [
                    strip(String(localeField(narration, 'book') || '')).trim(),
                    volume ? t('card.volumeShort', 'Vol. {0}').replace('{0}', localeDigits(volume)) : '',
                    this.similarNumberLabel({ number: strip(String(narration.number || '')).trim() })
                ].filter(Boolean).join(' · ');
            },
            taxonomyLabel: function(slug) {
                // taxonomy.json carries both: {"slug":"prayer","en":"Prayer","ar":"صلاة"}.
                // Only the English was ever read, so the Arabic site showed English tags.
                var entry = this.taxonomy[slug];
                if (!entry) { return slug; }
                if (window.I18N_LOCALE === 'ar' && entry.ar) { return entry.ar; }
                return entry.en || slug;
            },
            taxonomyCategory: function(slug) {
                return (this.taxonomy[slug] && this.taxonomy[slug].category) || 'other';
            },
            taxonomyParent: function(slug) {
                return (this.taxonomy[slug] && this.taxonomy[slug].parent) || '';
            },
            /**
             * Writes the filter state into the address bar, in the canonical order
             * (buildSearchUrl), without adding a history entry: Back still leaves the page in
             * one step and the address always reproduces what is on screen. Anything else in
             * the address (sort, focus, collection id) is kept as it is.
             */
            syncFacetUrl: function() {
                if (!window.history || !window.history.replaceState) {
                    return;
                }
                try {
                    var params = new URLSearchParams(window.location.search || '');
                    var own = ['q', 'match_mode', 'topic_tags', 'book', 'narrator', 'verse'];
                    var extra = [];
                    var collectionMode = this.collectionMode;
                    params.forEach(function(value, key) {
                        if (own.indexOf(key) >= 0 || (key === 'page' && !collectionMode)) {
                            return;
                        }
                        extra.push([key, value]);
                    });
                    // With the kill switch off the server ignores book and narrator, and
                    // the address keeps them: harmless, and a reader's link stays whole.
                    var books = this.facetsEnabled ? this.activeBooks : params.getAll('book');
                    var narrators = this.facetsEnabled ? this.activeNarrators : params.getAll('narrator');
                    var verses = this.facetsEnabled ? this.activeVerses : params.getAll('verse');
                    var query = buildSearchUrl({
                        q: params.get('q'),
                        matchMode: params.get('match_mode'),
                        topicTags: this.activeTopicTags,
                        books: books,
                        narrators: narrators,
                        verses: verses,
                        extra: extra
                    });
                    window.history.replaceState({}, '', window.location.pathname + query + window.location.hash);
                } catch (e) {
                    // ignore
                }
            },
            matchesActiveTopicTags: function(narration) {
                if (!this.activeTopicTags.length) {
                    return true;
                }
                var tags = Array.isArray(narration && narration.topic_tags) ? narration.topic_tags : [];
                return this.activeTopicTags.every(function(tag) {
                    return tags.indexOf(tag) >= 0;
                });
            },
            applyTagFilter: function(slug) {
                if (!slug) {
                    return;
                }
                var idx = this.activeTopicTags.indexOf(slug);
                if (idx >= 0) {
                    this.activeTopicTags.splice(idx, 1);
                } else {
                    this.activeTopicTags.push(slug);
                }
                trackFilter('topic', slug, idx >= 0 ? 'remove' : 'add');
                // Keep tag filter collapsed when selecting tags
                this.tagFilterExpanded = false;
                this.afterPinChange();
            },
            clearTagFilters: function() {
                if (!this.activeTopicTags.length) {
                    return;
                }
                this.activeTopicTags.forEach(function(tag) { trackFilter('topic', tag, 'remove'); });
                this.activeTopicTags = [];
                this.tagFilterExpanded = false;
                this.afterPinChange();
            },
            /** Every pin change ends here: reset the reveal, rewrite the address, ask again. */
            afterPinChange: function() {
                this.visibleNarrationCount = INITIAL_VISIBLE_NARRATIONS;
                this.syncFacetUrl();
                // Nothing left to look for: the unfiltered list would be all 50,038, so go home.
                if (!this.collectionMode && !this.hasWords && !this.hasAnyPins) {
                    window.location.assign(localeHref('/'));
                    return;
                }
                this.fetchNarrations();
            },
            toggleBook: function(slug) {
                var idx = this.activeBooks.indexOf(slug);
                if (idx >= 0) {
                    this.activeBooks.splice(idx, 1);
                } else if (this.bookCapReached) {
                    return;
                } else {
                    this.activeBooks.push(slug);
                }
                trackFilter('book', slug, idx >= 0 ? 'remove' : 'add');
                this.afterPinChange();
            },
            toggleNarrator: function(id) {
                var idx = this.activeNarrators.indexOf(id);
                if (idx >= 0) {
                    this.activeNarrators.splice(idx, 1);
                } else if (this.narratorCapReached) {
                    return;
                } else {
                    this.activeNarrators.push(id);
                }
                trackFilter('narrator', id, idx >= 0 ? 'remove' : 'add');
                this.afterPinChange();
            },
            toggleVerse: function(key) {
                var idx = this.activeVerses.indexOf(key);
                if (idx >= 0) {
                    this.activeVerses.splice(idx, 1);
                } else if (this.verseCapReached) {
                    return;
                } else {
                    this.activeVerses.push(key);
                }
                trackFilter('verse', key, idx >= 0 ? 'remove' : 'add');
                this.afterPinChange();
            },
            toggleVerseFilterExpansion: function() {
                this.verseFilterExpanded = !this.verseFilterExpanded;
            },
            /** A man chosen in the search box; pinning him twice does nothing. */
            pinNarratorFromSearch: function(man) {
                if (!man || !man.value || this.activeNarrators.indexOf(man.value) >= 0
                        || this.narratorCapReached) {
                    return;
                }
                this.$set(this.appliedFacetLabels.narrators, man.value, {
                    id: man.value, display_ar: man.ar, display_en: man.en, slug: man.slug
                });
                this.toggleNarrator(man.value);
            },
            removeChip: function(chip) {
                if (!chip) {
                    return;
                }
                if (chip.kind === 'narrator') {
                    this.toggleNarrator(chip.key);
                } else if (chip.kind === 'verse') {
                    this.toggleVerse(chip.key);
                } else if (chip.kind === 'book') {
                    this.toggleBook(chip.key);
                } else {
                    this.applyTagFilter(chip.key);
                }
            },
            clearAllFilters: function() {
                this.activeNarrators.forEach(function(id) { trackFilter('narrator', id, 'remove'); });
                this.activeBooks.forEach(function(slug) { trackFilter('book', slug, 'remove'); });
                this.activeTopicTags.forEach(function(tag) { trackFilter('topic', tag, 'remove'); });
                this.activeVerses.forEach(function(key) { trackFilter('verse', key, 'remove'); });
                this.activeNarrators = [];
                this.activeVerses = [];
                this.activeBooks = [];
                this.activeTopicTags = [];
                this.tagFilterExpanded = false;
                this.afterPinChange();
            },
            toggleFacet: function(key) {
                if (this.facetSettled[key]) {
                    return;
                }
                var opening = !this.facetOpen[key];
                // Side by side, the sections share one panel beneath them: one at a time.
                if (opening && !this.mobileViewport) {
                    var self = this;
                    ['topic', 'book', 'narrator', 'verse'].forEach(function(other) {
                        if (other !== key) {
                            self.$set(self.facetOpen, other, false);
                        }
                    });
                }
                this.$set(this.facetOpen, key, opening);
                if (key === 'narrator' && this.facetOpen.narrator) {
                    this.$nextTick(this.ensureNarratorSearch);
                }
            },
            toggleBookFilterExpansion: function() {
                this.bookFilterExpanded = !this.bookFilterExpanded;
            },
            toggleNarratorFilterExpansion: function() {
                this.narratorFilterExpanded = !this.narratorFilterExpanded;
            },
            /** «His narrations» on the strip: the search filtered to one man. */
            narratorSearchHref: function(narrator) {
                if (!narrator || !NARRATOR_ID_PATTERN.test(narrator.person_id || '')) {
                    return '';
                }
                return localeHref('/?narrator=' + narrator.person_id);
            },
            narratorPageHref: function(option) {
                if (!option || !option.id) {
                    return '#';
                }
                return localeHref('/narrator/' + option.id + (option.slug ? '/' + option.slug : ''));
            },
            openFilterSheet: function() {
                this.filterSheetOpen = true;
                document.body.classList.add('search-sheet-open');
                var self = this;
                this.$nextTick(function() {
                    if (self.$refs.sheetClose) {
                        self.$refs.sheetClose.focus();
                    }
                });
            },
            closeFilterSheet: function() {
                if (!this.filterSheetOpen) {
                    return;
                }
                this.filterSheetOpen = false;
                document.body.classList.remove('search-sheet-open');
                var self = this;
                this.$nextTick(function() {
                    if (self.$refs.filterOpen) {
                        self.$refs.filterOpen.focus();
                    }
                });
            },
            /** Escape closes the sheet, and Tab goes round inside it while it is up. */
            sheetKeydown: function(event) {
                if (!this.mobileViewport || !this.filterSheetOpen) {
                    return;
                }
                // Escape in the narrator box closes its list of names, not the sheet.
                var inFinder = event.target && event.target.closest && event.target.closest('.search-facet__find');
                if (event.key === 'Escape' && !inFinder) {
                    event.preventDefault();
                    this.closeFilterSheet();
                    return;
                }
                if (event.key !== 'Tab') {
                    return;
                }
                var sheet = this.$refs.filterSheet;
                var focusable = Array.prototype.filter.call(
                    sheet.querySelectorAll('button:not([disabled]), input, select, a[href], [tabindex]:not([tabindex="-1"])'),
                    function(el) { return el.offsetParent !== null; });
                if (!focusable.length) {
                    return;
                }
                var first = focusable[0];
                var last = focusable[focusable.length - 1];
                if (event.shiftKey && document.activeElement === first) {
                    event.preventDefault();
                    last.focus();
                } else if (!event.shiftKey && document.activeElement === last) {
                    event.preventDefault();
                    first.focus();
                }
            },
            /** A click on a closed section's preview pins or unpins, as the full list does. */
            pickPreview: function(kind, key) {
                if (kind === 'topic') {
                    this.applyTagFilter(key);
                } else if (kind === 'book') {
                    this.toggleBook(key);
                } else if (kind === 'narrator') {
                    this.toggleNarrator(key);
                } else if (kind === 'verse') {
                    this.toggleVerse(key);
                }
            },
            /** His heading as the page names him, for the sentence above the results. */
            narratorLabelFor: function(id) {
                var found = this.narratorFilterOptions.filter(function(o) { return o.id === id; })[0];
                return found ? found.label : '\u2026';
            },
            /** The pinned narrators as links for the heading. */
            headingNarrators: function() {
                return this.narratorFilterOptions.filter(function(o) { return o.pinned; });
            },
            /**
             * The «Find a narrator» box: a single-select Tom Select that loads men from
             * /v1/narrators as the reader types, the way the header search does.
             *
             * Men the box must not offer: Imams (they cannot be pinned), anything that is not
             * an n-id, and men who stand in no resolved chain (pinning one always returns
             * nothing). The server's order is kept and every answer replaces the last.
             */
            ensureNarratorSearch: function() {
                var self = this;
                var el = this.$refs && this.$refs.narratorFind;
                if (!el || typeof window.TomSelect !== 'function') {
                    return;
                }
                if (this._narratorSelect) {
                    if (this._narratorSelect.input === el) {
                        return;
                    }
                    this._narratorSelect.destroy();
                    this._narratorSelect = null;
                }
                var count = function(n) {
                    return typeof window.narratorCountPhrase === 'function'
                        ? window.narratorCountPhrase(n, 'js.facets.chainsCount')
                        : t('js.facets.chainsCount', '{0} narrations').replace('{0}', localeDigits(n));
                };
                var control = new window.TomSelect(el, {
                    maxItems: 1,
                    create: false,
                    persist: false,
                    closeAfterSelect: true,
                    valueField: 'value',
                    labelField: 'text',
                    searchField: ['text', 'other'],
                    placeholder: t('js.facets.findNarrator', 'Find a narrator\u2026'),
                    score: function() { return function() { return 1; }; },
                    loadThrottle: 250,
                    shouldLoad: function(query) { return String(query || '').trim().length >= 2; },
                    load: function(query, callback) {
                        var term = String(query || '').trim();
                        var ts = this;
                        fetch('/v1/narrators?q=' + encodeURIComponent(term) + '&per_page=8&with_chains=1')
                            .then(function(response) { return response.ok ? response.json() : null; })
                            .then(function(payload) {
                                var men = ((payload && payload.narrators) || []).filter(function(man) {
                                    return man && man.kind !== 'imam' && NARRATOR_ID_PATTERN.test(man.person_id || '')
                                        && Number(man.chains) > 0;
                                });
                                ts.clearOptions();
                                ts.loadedSearches = {};
                                callback(men.map(function(man) {
                                    var ar = man.display_ar || '';
                                    var en = man.display_en || '';
                                    var name = self.arabicSite ? (ar || en) : (en || ar);
                                    return {
                                        value: man.person_id,
                                        text: name,
                                        // the other language, on the English site only
                                        other: self.arabicSite ? '' : (name === en ? ar : en),
                                        ar: ar, en: en, slug: man.slug || '',
                                        matched: self.matchedName(man),
                                        imams: self.imamLine(man),
                                        count: count(Number(man.chains))
                                    };
                                }));
                            })
                            .catch(function() { callback(); });
                    },
                    render: {
                        option: function(data, escape) {
                            var meta = [];
                            if (data.other) { meta.push('<bdi>' + escape(data.other) + '</bdi>'); }
                            if (data.imams) { meta.push('<bdi>' + escape(data.imams) + '</bdi>'); }
                            meta.push(escape(data.count));
                            return '<div class="search-facet__opt">'
                                + '<div class="search-facet__opt-name"><bdi>' + escape(data.text) + '</bdi></div>'
                                + (data.matched ? '<div class="narrator-option__matched">' + escape(data.matched) + '</div>' : '')
                                + '<div class="search-facet__opt-meta">' + meta.join(' \u00b7 ') + '</div></div>';
                        },
                        item: function(data, escape) {
                            return '<div><bdi>' + escape(data.text) + '</bdi></div>';
                        },
                        no_results: function(data, escape) {
                            return '<div class="no-results">' + escape(t('js.noSuggestions', 'No results found')) + '</div>';
                        }
                    },
                    onItemAdd: function(value) {
                        var ts = this;
                        var man = ts.options[value];
                        setTimeout(function() {
                            ts.clear(true);
                            ts.clearOptions();
                            ts.close();
                        }, 0);
                        self.pinNarratorFromSearch(man);
                    }
                });
                if (control.control_input) {
                    control.control_input.setAttribute('aria-label', t('js.facets.findNarrator', 'Find a narrator\u2026'));
                }
                this._narratorSelect = control;
                this.syncNarratorSearchState();
            },
            syncNarratorSearchState: function() {
                var control = this._narratorSelect;
                if (!control) {
                    return;
                }
                var capped = this.narratorCapReached;
                if (capped) { control.disable(); } else { control.enable(); }
                if (control.wrapper) {
                    if (capped) {
                        control.wrapper.setAttribute('title', t('js.facets.narratorsCap', 'Up to 3 narrators'));
                    } else {
                        control.wrapper.removeAttribute('title');
                    }
                }
            },
            clearScope: function() {
                var queryState = extractQueryState(this.queryStr || '');
                var nextQuery = queryState.keywordQuery || '*:*';
                redirectToSearchResult(nextQuery, 1, this.sortFields || '', '', searchMatchMode, 'search');
            },
            buildCollectionViewUrl: function(collectionId) {
                return '/collection/' + encodeURIComponent(collectionId);
            },
            isCollectionActive: function(collectionId) {
                return this.collectionMode && this.collectionId === collectionId;
            },
            initCollectionSidebar: function() {
                var self = this;
                var sidebar = document.getElementById('collectionSidebar');
                var collapseBtn = document.getElementById('sidebarCollapseBtn');
                var expandBtn = document.getElementById('sidebarExpandBtn');
                var searchInput = document.getElementById('collectionSearchInput');

                if (!sidebar) return;

                // Collapse button
                if (collapseBtn) {
                    collapseBtn.addEventListener('click', function() {
                        sidebar.classList.add('is-collapsed');
                        if (expandBtn) {
                            expandBtn.style.display = 'flex';
                        }
                    });
                }

                // Expand button
                if (expandBtn) {
                    expandBtn.addEventListener('click', function() {
                        sidebar.classList.remove('is-collapsed');
                        expandBtn.style.display = 'none';
                    });
                }

                // Search input
                if (searchInput) {
                    searchInput.addEventListener('input', function(e) {
                        self.collectionSearchQuery = e.target.value;
                    });
                }

                // Update collections when auth state changes
                this.$watch('authStateProxy', function(newAuthState) {
                    if (newAuthState && newAuthState.authenticated) {
                        // Reload collections when user logs in
                        apiJSON('/v1/collections', { method: 'GET' }).then(function(resp) {
                            if (resp.ok && resp.data && resp.data.collections) {
                                self.collections = resp.data.collections;
                            }
                        });
                    } else {
                        self.collections = [];
                    }
                });
            },
            searchResultOrdinalKey: function(narration) {
                return narration ? String(narration._id || narration.id || '').trim() : '';
            },
            assignSearchResultOrdinal: function(narration, fallbackOrdinal) {
                if (!narration || this.collectionMode) {
                    return narration;
                }
                var key = this.searchResultOrdinalKey(narration);
                var resolvedOrdinal = 0;
                if (key && this.searchResultOrdinalMap[key]) {
                    resolvedOrdinal = Number(this.searchResultOrdinalMap[key]) || 0;
                }
                if (resolvedOrdinal < 1) {
                    resolvedOrdinal = Number(narration._resultOrdinal);
                }
                if (isNaN(resolvedOrdinal) || resolvedOrdinal < 1) {
                    resolvedOrdinal = Number(fallbackOrdinal) || 0;
                }
                if (resolvedOrdinal > 0) {
                    narration._resultOrdinal = resolvedOrdinal;
                    if (key && !this.activeTopicTags.length) {
                        this.searchResultOrdinalMap[key] = resolvedOrdinal;
                    }
                }
                return narration;
            },
            resultOrdinal: function(narration, index) {
                if (!this.collectionMode) {
                    var storedOrdinal = Number(narration && narration._resultOrdinal);
                    if (!isNaN(storedOrdinal) && storedOrdinal > 0) {
                        return storedOrdinal;
                    }
                    return Number(index) + 1;
                }
                var pageNum = Number(this.page);
                if (isNaN(pageNum) || pageNum < 1) {
                    pageNum = 1;
                }
                var size = Number(this.pageSize);
                if (isNaN(size) || size < 1) {
                    size = 20;
                }
                var idx = Number(index);
                if (isNaN(idx) || idx < 0) {
                    idx = 0;
                }
                return ((pageNum - 1) * size) + idx + 1;
            },
            narrationHref: function(narration) {
                return (window.I18N_LOCALE === 'ar' ? '/ar' : '') + '/hadith/' + encodeURIComponent(narration._id);
            },
            narrationReferenceLine: function(narration) {
                if (!narration) {
                    return '';
                }
                // Displayed metadata reads from the _ar fields where the index has them.
                // Only the display: the same values build book:"..." query filters
                // elsewhere and those must stay in the language the index is keyed on.
                var parts = [];
                if (narration.book) {
                    parts.push(strip(localeField(narration, 'book')));
                }
                if (narration.volume) {
                    parts.push(strip(narration.volume));
                }
                if (narration.chapter) {
                    parts.push(strip(localeField(narration, 'chapter')));
                } else if (narration.section) {
                    parts.push(strip(localeField(narration, 'section')));
                } else if (narration.part) {
                    parts.push(strip(localeField(narration, 'part')));
                }
                if (narration.number) {
                    parts.push(t('js.hadith', 'Hadith') + ' #' + strip(narration.number));
                }
                return parts.join(' · ');
            },
            plainExcerpt: function(rawText, maxWords) {
                var text = strip(rawText || '').replace(/\s+/g, ' ').trim();
                if (!text) {
                    return '';
                }
                var words = text.split(' ');
                if (words.length <= maxWords) {
                    return text;
                }
                return words.slice(0, maxWords).join(' ') + '...';
            },
            englishPreview: function(narration) {
                return this.plainExcerpt((narration && (narration.englishContent || narration.english)) || '', 34);
            },
            arabicPreview: function(narration) {
                return this.plainExcerpt((narration && (narration.arabicContent || narration.arabic)) || '', 28);
            },
            sidecarWidthLimits: function() {
                var viewportWidth = Math.max(1024, window.innerWidth || 0);
                return {
                    min: 248,
                    max: Math.max(296, Math.min(460, Math.round(viewportWidth * 0.36)))
                };
            },
            clampSidecarWidth: function(value) {
                var limits = this.sidecarWidthLimits();
                var parsed = Number(value);
                if (isNaN(parsed)) {
                    parsed = 304;
                }
                return Math.max(limits.min, Math.min(limits.max, Math.round(parsed)));
            },
            restoreSidecarWidthPreference: function() {
                var nextWidth = 304;
                try {
                    nextWidth = Number(window.localStorage.getItem(SIDECAR_WIDTH_STORAGE_KEY)) || nextWidth;
                } catch (e) {
                    nextWidth = 304;
                }
                this.sidecarWidth = this.clampSidecarWidth(nextWidth);
            },
            persistSidecarWidthPreference: function() {
                try {
                    window.localStorage.setItem(SIDECAR_WIDTH_STORAGE_KEY, String(this.clampSidecarWidth(this.sidecarWidth)));
                } catch (e) {
                    return;
                }
            },
            startSidecarResize: function(evt) {
                if ((window.innerWidth || 0) <= 768) {
                    return;
                }
                var clientX = evt && typeof evt.clientX === 'number' ? evt.clientX : NaN;
                if (!isFinite(clientX)) {
                    return;
                }
                // A tree has a width of its own, so that dragging it wide does not leave every
                // other tab wide as well (the hadith page's twin is in hub-pages.js).
                var card = evt.target && evt.target.closest ? evt.target.closest('.hadith-card') : null;
                var tree = card && card.querySelector('.rijal--tree');
                this.sidecarResizeState = {
                    startX: clientX,
                    startWidth: tree ? card.querySelector('.hadith-sidecar').getBoundingClientRect().width
                        : this.clampSidecarWidth(this.sidecarWidth),
                    way: card && getComputedStyle(card).direction === 'rtl' ? -1 : 1,
                    tree: tree ? card : null
                };
                if (tree) {
                    card.classList.add('is-resizing');
                }
                document.body.classList.add('is-resizing-sidecar');
            },
            handleSidecarResizeMove: function(evt) {
                if (!this.sidecarResizeState) {
                    return;
                }
                var clientX = evt && typeof evt.clientX === 'number' ? evt.clientX : NaN;
                if (!isFinite(clientX)) {
                    return;
                }
                var state = this.sidecarResizeState;
                var nextWidth = state.startWidth + state.way * (clientX - state.startX);
                if (state.tree) {
                    var limits = this.sidecarWidthLimits();
                    var most = Math.max(limits.max, state.tree.getBoundingClientRect().width - 340);
                    state.tree.style.setProperty('--tree-width',
                        Math.min(most, Math.max(limits.min, nextWidth)) + 'px');
                    return;
                }
                this.sidecarWidth = this.clampSidecarWidth(nextWidth);
            },
            stopSidecarResize: function() {
                if (!this.sidecarResizeState) {
                    return;
                }
                if (this.sidecarResizeState.tree) {
                    this.sidecarResizeState.tree.classList.remove('is-resizing');
                }
                this.sidecarWidth = this.clampSidecarWidth(this.sidecarWidth);
                this.sidecarResizeState = null;
                document.body.classList.remove('is-resizing-sidecar');
                this.persistSidecarWidthPreference();
            },
            handleSidecarResizeWindow: function() {
                this.sidecarWidth = this.clampSidecarWidth(this.sidecarWidth);
            },
            resetSidecarWidth: function(evt) {
                var card = evt && evt.target && evt.target.closest ? evt.target.closest('.hadith-card') : null;
                if (card && card.querySelector('.rijal--tree')) {
                    card.style.removeProperty('--tree-width');
                    return;
                }
                this.sidecarWidth = this.clampSidecarWidth(304);
                this.persistSidecarWidthPreference();
            },
            toggleNarrationExpanded: function(narration) {
                if (!narration) {
                    return;
                }
                narration.expanded = !narration.expanded;
                if (!narration.expanded) {
                    narration.detailsOpen = false;
                    narration.relatedOpen = false;
                }
            },
            toggleNarrationDetails: function(narration) {
                if (!narration) {
                    return;
                }
                narration.detailsOpen = !narration.detailsOpen;
            },
            toggleNarrationRelated: function(narration) {
                if (!narration || !Array.isArray(narration.related) || narration.related.length === 0) {
                    return;
                }
                narration.relatedOpen = !narration.relatedOpen;
            },
            activateNarrationTab: function(evt) {
                var btn = evt && evt.currentTarget ? evt.currentTarget : null;
                if (!btn) {
                    return;
                }
                if (window.bootstrap && window.bootstrap.Tab) {
                    window.bootstrap.Tab.getOrCreateInstance(btn).show();
                    return;
                }
                var nav = btn.closest('.nav-tabs');
                if (nav) {
                    Array.prototype.slice.call(nav.querySelectorAll('.nav-link')).forEach(function(node) {
                        node.classList.remove('active');
                        node.setAttribute('aria-selected', 'false');
                    });
                }
                btn.classList.add('active');
                btn.setAttribute('aria-selected', 'true');
                var targetSelector = btn.getAttribute('data-bs-target');
                if (!targetSelector) {
                    return;
                }
                var tabContent = btn.closest('section');
                if (!tabContent) {
                    return;
                }
                Array.prototype.slice.call(tabContent.querySelectorAll('.tab-pane')).forEach(function(pane) {
                    pane.classList.remove('show');
                    pane.classList.remove('active');
                });
                var targetPane = tabContent.querySelector(targetSelector);
                if (targetPane) {
                    targetPane.classList.add('show');
                    targetPane.classList.add('active');
                }
            },
            decorateNarration: function(value) {
                if (!value) {
                    return value;
                }
                if (value.notes) {
                    value.notes = marked(value.notes);
                }
                // Once, and not in the template: every count that arrives redraws every card.
                value.reference = this.cardReference(value);
                // The index stores a bare number; the word in front of it is display,
                // so it comes from the bundle and reads الجزء 4 on the Arabic site.
                if (value.volume && String(value.volume).indexOf('Volume ') !== 0
                        && !/^\D/.test(String(value.volume))) {
                    value.volume = t('book.volumeNumber', 'Volume {0}').replace('{0}', value.volume);
                }
                value = socialMediaDecoratedHadith(value);
                value = decorateNarrationForSimilarity(value);
                return value;
            },
            refreshVisibleNarrations: function() {
                if (this.collectionMode) {
                    this.narrations = this.filteredNarrationsAll.slice();
                } else {
                    this.narrations = this.filteredNarrationsAll.slice(0, this.visibleNarrationCount);
                }
                this.narrations.forEach(function(item) {
                    if (!item._similarPrefetched) {
                        item._similarPrefetched = true;
                        this.prefetchSimilarCount(item);
                    }
                    if (!item._quranicInsightsPrefetched) {
                        item._quranicInsightsPrefetched = true;
                        this.prefetchQuranicInsightsCount(item);
                    }
                }, this);
                var self = this;
                this.$nextTick(function() {
                    self.setupNarrationRevealObserver();
                    self.setupArabicSuggestionObserver();
                });
            },
            increaseVisibleNarrations: function() {
                if (this.collectionMode || !this.hasMoreNarrationsToReveal) {
                    return;
                }
                var nextVisibleCount = Math.min(
                    this.revealTotal,
                    (Math.max(0, Number(this.visibleNarrationCount) || 0) + REVEAL_BATCH_SIZE)
                );
                if (nextVisibleCount > this.allNarrations.length
                        && this.allNarrations.length < Math.min(this.totalHits, SEARCH_WINDOW_CAP)) {
                    this.visibleNarrationCount = nextVisibleCount;
                    if (!this.searchAppendInFlight) {
                        this.page = Math.max(1, Number(this.page) || 1) + 1;
                        this.fetchNarrations({ append: true });
                    }
                    return;
                }
                this.visibleNarrationCount = nextVisibleCount;
                this.refreshVisibleNarrations();
            },
            teardownNarrationRevealObserver: function() {
                if (this.narrationRevealObserver && typeof this.narrationRevealObserver.disconnect === 'function') {
                    this.narrationRevealObserver.disconnect();
                }
                this.narrationRevealObserver = null;
            },
            teardownArabicSuggestionObserver: function() {
                if (this.arabicSuggestionObserver && typeof this.arabicSuggestionObserver.disconnect === 'function') {
                    this.arabicSuggestionObserver.disconnect();
                }
                this.arabicSuggestionObserver = null;
            },
            setupNarrationRevealObserver: function() {
                this.teardownNarrationRevealObserver();
                if (this.collectionMode || !this.hasMoreNarrationsToReveal || typeof IntersectionObserver === 'undefined') {
                    return;
                }
                var sentinel = this.$refs && this.$refs.scrollSentinel;
                if (!sentinel) {
                    return;
                }
                var self = this;
                this.narrationRevealObserver = new IntersectionObserver(function(entries) {
                    entries.forEach(function(entry) {
                        if (entry && entry.isIntersecting) {
                            self.increaseVisibleNarrations();
                        }
                    });
                }, { rootMargin: '280px 0px' });
                this.narrationRevealObserver.observe(sentinel);
            },
            setupArabicSuggestionObserver: function() {
                this.teardownArabicSuggestionObserver();
                if (this.collectionMode || this.arabicSuggestionThresholdPassed
                        || typeof IntersectionObserver === 'undefined') {
                    return;
                }
                var thresholdNode = this.$el
                    ? this.$el.querySelector('.hadith-entry[data-result-ordinal="21"]')
                    : null;
                if (!thresholdNode) {
                    return;
                }
                var self = this;
                this.arabicSuggestionObserver = new IntersectionObserver(function(entries) {
                    entries.forEach(function(entry) {
                        if (!entry || !entry.isIntersecting) {
                            return;
                        }
                        self.arabicSuggestionThresholdPassed = true;
                        self.maybeShowArabicSuggestionToast();
                        self.teardownArabicSuggestionObserver();
                    });
                }, { rootMargin: '0px 0px -12% 0px', threshold: 0.35 });
                this.arabicSuggestionObserver.observe(thresholdNode);
            },
            dismissArabicSuggestion: function() {
                this.arabicSuggestionLoading = false;
                this.arabicSuggestionTerms = [];
                this.arabicSuggestionInputTerms = [];
                this.arabicSuggestionToastShown = false;
                this.arabicSuggestionThresholdPassed = false;
                this.teardownArabicSuggestionObserver();
                closeArabicSuggestionToast();
            },
            maybeShowArabicSuggestionToast: function() {
                if (this.collectionMode || this.arabicSuggestionToastShown) {
                    return;
                }
                if (!this.arabicSuggestionThresholdPassed) {
                    return;
                }
                if (!Array.isArray(this.arabicSuggestionTerms) || this.arabicSuggestionTerms.length < 1) {
                    return;
                }
                showArabicSuggestionToast(this.arabicSuggestionTerms.slice(0, 3));
                this.arabicSuggestionToastShown = true;
            },
            addArabicSuggestionToSearchBar: function(suggestionInput) {
                var suggestions = [];
                if (suggestionInput && String(suggestionInput).trim()) {
                    suggestions = [String(suggestionInput)];
                } else if (Array.isArray(this.arabicSuggestionTerms)) {
                    suggestions = this.arabicSuggestionTerms.slice();
                }
                suggestions = suggestions.map(function(term) {
                    return stripWrappingQuotes(term || '');
                }).filter(function(term) {
                    return !!term;
                });
                if (!suggestions.length) {
                    return;
                }
                if (!searchSelectControl) {
                    initSelect2('searchTerms');
                }
                if (!searchSelectControl) {
                    return;
                }

                var addedCount = 0;
                for (var i = 0; i < suggestions.length; i++) {
                    var suggestion = suggestions[i];
                    var token = suggestion.indexOf(' ') >= 0 ? ('"' + suggestion + '"') : suggestion;
                    var normalizedToken = normalizeTermForCompare(token);
                    var exists = (searchSelectControl.items || []).some(function(item) {
                        return normalizeTermForCompare(item) === normalizedToken;
                    });
                    if (exists) {
                        continue;
                    }
                    if (!searchSelectControl.options[token]) {
                        searchSelectControl.addOption({ value: token, text: token });
                    }
                    searchSelectControl.addItem(token, true);
                    addedCount++;
                }
                updateSearchPlaceholder(searchSelectControl);
                if (addedCount > 0) {
                    indicatePendingSearchTerms();
                    showSearchUpdateToast();
                }
                if (suggestionInput && this.arabicSuggestionTerms.length) {
                    var normalizedChosen = normalizeTermForCompare(suggestionInput);
                    this.arabicSuggestionTerms = this.arabicSuggestionTerms.filter(function(term) {
                        return normalizeTermForCompare(term) !== normalizedChosen;
                    });
                } else {
                    this.dismissArabicSuggestion();
                }
            },
            copyNarrationField: function(narration, field) {
                if (!narration) {
                    return;
                }
                var raw = '';
                if (field === 'arabic') {
                    raw = narration.arabicContent || narration.arabic || '';
                } else {
                    raw = narration.englishContent || narration.english || '';
                }
                var text = strip(raw || '').trim();
                if (!text) {
                    return;
                }
                if (navigator && navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(text)
                        .then(function() {
                            showToast(t('toast.copiedText', 'Copied {0} text.').replace('{0}', t('toast.what.' + (field === 'arabic' ? 'arabic' : 'english'), field === 'arabic' ? 'Arabic' : 'English')), 'information');
                        })
                        .catch(function() {
                            showToast(t('toast.copyTextFailed', 'Unable to copy text.'), 'warning');
                        });
                    return;
                }
                try {
                    var textArea = document.createElement('textarea');
                    textArea.value = text;
                    textArea.style.position = 'fixed';
                    textArea.style.opacity = '0';
                    document.body.appendChild(textArea);
                    textArea.select();
                    document.execCommand('copy');
                    document.body.removeChild(textArea);
                    showToast(t('toast.copiedText', 'Copied {0} text.').replace('{0}', t('toast.what.' + (field === 'arabic' ? 'arabic' : 'english'), field === 'arabic' ? 'Arabic' : 'English')), 'information');
                } catch (err) {
                    showToast(t('toast.copyTextFailed', 'Unable to copy text.'), 'warning');
                }
            },
            copyHadithStaticUrl: function(id) {
                var hadithId = (id || '').toString().trim();
                if (!hadithId) {
                    return;
                }
                this.resolveHadithShareUrl(hadithId).then(function(url) {
                    if (!url) {
                        showToast(t('toast.linkBuildFailed', 'Unable to build link.'), 'warning');
                        return;
                    }
                    if (navigator && navigator.clipboard && navigator.clipboard.writeText) {
                        navigator.clipboard.writeText(url)
                            .then(function() {
                                showToast(t('toast.linkCopied', 'Link copied.'), 'information');
                            })
                            .catch(function() {
                                showToast(t('toast.linkCopyFailed', 'Unable to copy link.'), 'warning');
                            });
                        return;
                    }
                    try {
                        var textArea = document.createElement('textarea');
                        textArea.value = url;
                        textArea.style.position = 'fixed';
                        textArea.style.opacity = '0';
                        document.body.appendChild(textArea);
                        textArea.select();
                        document.execCommand('copy');
                        document.body.removeChild(textArea);
                        showToast(t('toast.linkCopied', 'Link copied.'), 'information');
                    } catch (err) {
                        showToast(t('toast.linkCopyFailed', 'Unable to copy link.'), 'warning');
                    }
                }).catch(function() {
                    showToast(t('toast.linkBuildFailed', 'Unable to build link.'), 'warning');
                });
            },
            /**
             * Puts the generated share card on the clipboard as an image, not as a link,
             * so it pastes straight into WhatsApp or the newsletter editor.
             *
             * ClipboardItem is unevenly supported and the clipboard API throws outside a
             * secure context or outside a user gesture, so every failure falls back to
             * opening the PNG in a tab. The action must never silently do nothing.
             */
            shareHadithCardImage: function(narration) {
                var hadithId = narration && (narration._id || narration.id);
                if (!hadithId || !window.HadithShareCard) {
                    return;
                }
                // Same dialog the book and narration pages open, from the same file.
                window.HadithShareCard.open(hadithId, this.narrationShareLabel(narration));
            },
            narrationShareLabel: function(narration) {
                if (!narration) { return ''; }
                var book = localeField(narration, 'book') || t('js.narration', 'Narration');
                return (book + (narration.number ? (' #' + narration.number) : '')).trim();
            },
            requestArabicSuggestion: function(resultNarrations) {
                this.dismissArabicSuggestion();
                if (this.collectionMode) {
                    return;
                }
                var englishTerms = extractEnglishKeywordTerms(this.queryStr || '')
                    .map(function(term) { return stripWrappingQuotes(term); })
                    .filter(function(term) { return !!term; });
                if (!englishTerms.length) {
                    return;
                }
                var self = this;
                this.arabicSuggestionInputTerms = englishTerms.slice(0, 8);
                this.arabicSuggestionLoading = true;
                var fallbackSuggestions = deriveArabicSuggestionTermsFromNarrations(
                    resultNarrations || this.narrations,
                    this.queryStr || '',
                    ARABIC_SUGGESTION_LIMIT
                );
                var url = '/v1/terms/significant?size=' + ARABIC_SUGGESTION_FETCH_SIZE + '&inputTerms=' +
                    encodeURIComponent(this.arabicSuggestionInputTerms.join(','));
                fetch(url)
                    .then(function(resp) { return resp.json(); })
                    .then(function(data) {
                        var suggestions = filterArabicSuggestionCandidates(
                            data,
                            self.queryStr || '',
                            ARABIC_SUGGESTION_LIMIT
                        );
                        if (suggestions.length < ARABIC_SUGGESTION_LIMIT && fallbackSuggestions.length) {
                            fallbackSuggestions.forEach(function(term) {
                                if (suggestions.length >= ARABIC_SUGGESTION_LIMIT
                                        || suggestions.indexOf(term) !== -1) {
                                    return;
                                }
                                suggestions.push(term);
                            });
                        }
                        if (suggestions.length) {
                            self.arabicSuggestionTerms = suggestions;
                            self.maybeShowArabicSuggestionToast();
                        }
                    })
                    .catch(function() {
                        if (fallbackSuggestions.length) {
                            self.arabicSuggestionTerms = fallbackSuggestions;
                            self.maybeShowArabicSuggestionToast();
                            return;
                        }
                        self.dismissArabicSuggestion();
                    })
                    .finally(function() {
                        self.arabicSuggestionLoading = false;
                    });
            },
            /**
             * Takes what the server says about the facets from a first-page answer.
             *
             * The counts become the pills. The pins the server applied replace the ones the
             * page asked for: it lowercases ids, drops the unknown and the surplus, follows a
             * merged narrator to the man he moved to. The address is rewritten to match, and
             * a narrator that could not be found is said so once.
             *
             * Returns true when there is nothing left to show: no words and not one pin
             * survived, in which case the welcome page is put back instead of the whole corpus.
             */
            adoptFacets: function(respJSON) {
                if (!Array.isArray(respJSON.bookFacets)) {
                    // The facet keys are absent: the server has them switched off. The page
                    // keeps the address as it was and shows no Book or Narrator section.
                    this.facetsEnabled = false;
                    this.bookFacets = [];
                    this.narratorFacets = [];
                    this.verseFacets = [];
                    this.activeBooks = [];
                    this.activeNarrators = [];
                    this.activeVerses = [];
                    // /?narrator=… with the filter off has nothing left to show.
                    if (!this.hasWords && !this.hasAnyPins) {
                        document.body.classList.remove('is-search-mode');
                        displayWelcomeContent();
                        return true;
                    }
                    return false;
                }
                this.facetsEnabled = true;
                this.bookFacets = respJSON.bookFacets;
                this.narratorFacets = Array.isArray(respJSON.narratorFacets) ? respJSON.narratorFacets : [];
                this.verseFacets = Array.isArray(respJSON.verseFacets) ? respJSON.verseFacets : [];
                var applied = respJSON.appliedFilters;
                if (!applied) {
                    return false;
                }
                var self = this;
                var books = (applied.books || []).map(function(book) {
                    self.$set(self.appliedFacetLabels.books, book.slug, book);
                    return book.slug;
                });
                var narrators = (applied.narrators || []).map(function(man) {
                    self.$set(self.appliedFacetLabels.narrators, man.id, man);
                    return man.id;
                });
                var verses = (applied.verses || []).map(function(verse) {
                    self.$set(self.appliedFacetLabels.verses, verse.key, verse);
                    return verse.key;
                });
                var changed = !sameList(books, this.activeBooks) || !sameList(narrators, this.activeNarrators)
                    || !sameList(verses, this.activeVerses);
                this.activeBooks = books;
                this.activeNarrators = narrators;
                this.activeVerses = verses;
                if ((applied.droppedNarrators || []).length) {
                    showToast(t('js.facets.narratorNotFound', 'That narrator could not be found.'), 'warning');
                    changed = true;
                }
                if (changed) {
                    this.syncFacetUrl();
                }
                if (!this.hasWords && !this.hasAnyPins) {
                    document.body.classList.remove('is-search-mode');
                    displayWelcomeContent();
                    return true;
                }
                return false;
            },
            // fetches more narrations to display using the API.
            fetchNarrations: function(options) {
                var self = this;
                var appendMode = !!(options && options.append);
                if (appendMode && (this.collectionMode || this.searchAppendInFlight)) {
                    return;
                }
                if (appendMode) {
                    this.searchAppendInFlight = true;
                }
                this.narrationsLoading = true;
                this.dismissArabicSuggestion();
                this.teardownNarrationRevealObserver();
                if (!appendMode) {
                    this.narrations = [];
                    this.allNarrations = [];
                    this.topicTagFacets = {};
                    this.appendExhausted = false;
                    this.searchFailed = false;
                    this.closestWording = [];
                    this.baseNarrationTotal = 0;
                    this.collectionTitle = '';
                    this.collectionMeta = null;
                    this.searchResultOrdinalMap = {};
                    if (!this.collectionMode) {
                        this.page = 1;
                    }
                }
                var applyIncomingNarrations = function(respJSON) {
                    if (respJSON.error) {
                        self.searchFailed = true;
                        self.dismissArabicSuggestion();
                        swal(t('js.oops', 'Oops...'),
                            self.collectionMode
                                ? t('js.collectionOpenFailed',
                                    'Something went wrong while opening this collection.')
                                : t('js.searchFailed',
                                    'Something went wrong while fetching your hadith, please try a different search.'));
                        return;
                    }
                    var items = Array.isArray(respJSON.collection) ? respJSON.collection : [];
                    if (!self.collectionMode && !appendMode && self.adoptFacets(respJSON)) {
                        // Every pin was dropped and there are no words: this is the welcome page.
                        return;
                    }
                    if (appendMode && items.length < 1) {
                        // The total says more but the server has no more to give: stop asking.
                        self.appendExhausted = true;
                    }
                    if (items.length < 1 && self.allNarrations.length === 0) {
                        self.dismissArabicSuggestion();
                        if (!self.collectionMode && self.hasAnyPins) {
                            // Zero under a filter is an answer, not an error: the panel in
                            // the page says so and keeps the filters in reach.
                            self.baseNarrationTotal = Number(respJSON.baseResultSetSize) || 0;
                            self.totalHits = 0;
                            self.topicTagFacets = respJSON.topicTagFacets || {};
                            return;
                        }
                        if (self.collectionMode) {
                            self.allNarrations = [];
                            self.narrations = [];
                            self.baseNarrationTotal = 0;
                            self.totalHits = Number(respJSON.totalResultSetSize) || 0;
                            self.topicTagFacets = respJSON.topicTagFacets || {};
                            return;
                        }
                        if (Array.isArray(respJSON.closestWording) && respJSON.closestWording.length) {
                            self.closestWording = respJSON.closestWording;
                            self.totalHits = 0;
                            self.topicTagFacets = {};
                            return;
                        }
                        swal(t('js.oops', 'Oops...'),
                            t('js.noResults', 'No results seem to match your query!'),
                            "error");
                        return;
                    }
                    var ordinalOffset = appendMode ? self.allNarrations.length : 0;
                    var incoming = items.map(function(value, idx) {
                        var narration = self.decorateNarration(value);
                        return self.assignSearchResultOrdinal(narration, ordinalOffset + idx + 1);
                    });
                    self.allNarrations = appendMode
                        ? self.allNarrations.concat(incoming)
                        : incoming;
                    if (!self.collectionMode && !appendMode) {
                        self.visibleNarrationCount = INITIAL_VISIBLE_NARRATIONS;
                    }
                    self.refreshVisibleNarrations();
                    // totalResultSetSize is the filtered count (e.g., 368 matching topic tag)
                    // baseResultSetSize is the unfiltered count (e.g., 1242 total in reading scope)
                    var filteredCount = Number(respJSON.totalResultSetSize) || incoming.length;
                    self.totalHits = filteredCount;
                    // A later page ran no aggregation and no base count; what the first page
                    // gave is still on screen and is kept. (Collections send everything every time.)
                    if (!appendMode || self.collectionMode) {
                        var baseCount = Number(respJSON.baseResultSetSize) || filteredCount;
                        self.baseNarrationTotal = baseCount;
                        self.topicTagFacets = respJSON.topicTagFacets || {};
                    }
                    self.requestArabicSuggestion(incoming);
                    self.$nextTick(function() {
                        self.focusNarrationFromQuery();
                        self.resumeReading();
                    });
                };
                if (this.collectionMode) {
                    apiJSON('/v1/collections/' + encodeURIComponent(this.collectionId), { method: 'GET' })
                        .then(function(metaResp) {
                            if (metaResp.status === 401) {
                                rwySignInPrompt(t('toast.signInToView', 'Sign in to view your collection.'));
                                return null;
                            }
                            if (!metaResp.ok || !metaResp.data || !metaResp.data.ok) {
                                swal(t('js.collectionUnavailableTitle', 'Collection unavailable'),
                                    (metaResp.data && metaResp.data.message)
                                        || t('js.collectionLoadFailed', 'Unable to load this collection.'), 'error');
                                return null;
                            }
                            self.collectionMeta = metaResp.data.collection || null;
                            self.collectionTitle = (self.collectionMeta && self.collectionMeta.name) || 'Saved Hadith';
                            var collectionUrl = '/v1/collections/' + encodeURIComponent(this.collectionId) +
                                '/hadith?page=' + self.page + '&per_page=' + self.pageSize;
                            self.activeTopicTags.forEach(function(tag) {
                                collectionUrl += '&topic_tags=' + encodeURIComponent(tag);
                            });
                            return apiJSON(collectionUrl, { method: 'GET' });
                        }.bind(this))
                        .then(function(resp) {
                            if (!resp) {
                                return;
                            }
                            applyIncomingNarrations(resp.data || {});
                        })
                        .catch(function() {
                            swal(t('js.collectionUnavailableTitle', 'Collection unavailable'),
                                t('js.collectionLoadFailedNow',
                                  'Unable to load this collection right now.'), 'error');
                        })
                        .finally(function() {
                            self.narrationsLoading = false;
                        });
                    return;
                }
                // Every request is numbered and only the latest is heard: toggling pins quickly
                // sends several, and an older answer arriving last would put back a list the
                // reader has already filtered away.
                var requestSeq = this._searchRequestSeq = (this._searchRequestSeq || 0) + 1;
                var isCurrent = function() { return requestSeq === self._searchRequestSeq; };
                var xhr = new XMLHttpRequest();
                xhr.onload = function() {
                    if (!isCurrent()) {
                        return;
                    }
                    if (xhr.readyState == XMLHttpRequest.DONE) {
                        var respJSON = {};
                        if (xhr.responseText) {
                            try {
                                respJSON = JSON.parse(xhr.responseText);
                            } catch (err) {
                                respJSON = { error: true };
                            }
                        }
                        applyIncomingNarrations(respJSON);
                    }
                }
                xhr.onerror = function() {
                    if (!isCurrent()) {
                        return;
                    }
                    self.searchFailed = true;
                    self.dismissArabicSuggestion();
                    swal(t('js.oops', 'Oops...'),
                        t('js.searchFailed',
                          'Something went wrong while fetching your hadith, please try a different search.'));
                };
                xhr.onloadend = function() {
                    if (!isCurrent()) {
                        return;
                    }
                    self.narrationsLoading = false;
                    self.searchAppendInFlight = false;
                    clearPendingSearchTermsIndicator();
                };
                var queryToUse = this.queryStr;
                var requestPage = Math.max(1, Number(this.page) || 1);
                var requestPageSize = SEARCH_PAGE_SIZE;
                var reqUrl = '/v1/narrations?q=' + encodeURIComponent(queryToUse) +
                '&page=' + requestPage +
                '&per_page=' + requestPageSize;
                if (this.sortFields) {
                    reqUrl += '&sort_fields=' + this.sortFields
                }
                this.activeTopicTags.forEach(function(tag) {
                    reqUrl += '&topic_tags=' + encodeURIComponent(tag);
                });
                // The server filters by these, and normalises them; see adoptFacets.
                this.activeBooks.forEach(function(slug) {
                    reqUrl += '&book=' + encodeURIComponent(slug);
                });
                this.activeNarrators.forEach(function(id) {
                    reqUrl += '&narrator=' + encodeURIComponent(id);
                });
                this.activeVerses.forEach(function(key) {
                    reqUrl += '&verse=' + encodeURIComponent(key);
                });
                reqUrl += '&match_mode=' + encodeURIComponent(resolveSearchMatchModeParam());
                xhr.open('GET', reqUrl);
                xhr.send();
                this.fetchNarratorMatches(queryToUse);
            },
            /**
             * Narrators whose name answers to the same query.
             *
             * A reader searching «Sahl b. Ziyad» usually wants the man, not the 2,000
             * narrations he stands in, and until now there was nowhere for that to land. The
             * strip appears only when the query really names someone the Rijal books head:
             * a query that matches nothing shows nothing, and a query that matches a man
             * weakly — one whose entry count is low and whose name only half-matches — is not
             * worth a strip above the narrations either.
             */
            /** «/narrator/n000515/sahl-ibn-ziyad» — the id resolves it, the name reads. */
            narratorUrl: function(narrator) {
                if (!narrator || !narrator.person_id) {
                    return '#';
                }
                return localeHref('/narrator/' + narrator.person_id + (narrator.slug ? '/' + narrator.slug : ''));
            },
            /** The name he answered by, where it is not the one shown (matched-name.js). */
            matchedName: function(narrator) {
                return window.rewayaatMatchedName(narrator);
            },
            fetchNarratorMatches: function(query) {
                var self = this;
                var text = (query || '').trim();
                if (text.length < 3 || this.collectionMode) {
                    this.narratorMatches = [];
                    return;
                }
                fetch('/v1/narrators?q=' + encodeURIComponent(text) + '&per_page=12')
                    .then(function(response) { return response.ok ? response.json() : null; })
                    .then(function(payload) {
                        var found = (payload && payload.narrators) || [];
                        // A name three thousand men share names nobody. «muhammad» matched
                        // 3,685 and the strip offered three obscure ones as though the
                        // reader had asked for them; «zurara» matches 25 and «bazanti» 3.
                        // Past this many the query is a word, not a man, and the strip is
                        // worse than nothing above the narrations.
                        if (payload && !namesSomebody(payload)) {
                            self.narratorMatches = [];
                            return;
                        }
                        // Three are shown and the rest wait behind a button: a name
                        // like «al-Hasan» is borne by a dozen men the books head
                        // separately, and the reader who wants the twelfth should not
                        // have to leave the results to find him.
                        self.narratorMatchesExpanded = false;
                        self.narratorMatches = found.filter(function(narrator) {
                            return narrator && narrator.entry_count > 0;
                        }).slice(0, 12);
                    })
                    .catch(function() { self.narratorMatches = []; });
            },
            narrationDomId: function(narration) {
                if (!narration) {
                    return '';
                }
                var id = narration._id || narration.id || '';
                return id ? ('hadith-' + domSafeHadithId(id)) : '';
            },
            /**
             * A reader who opened the fortieth result and came back is at the fortieth result.
             * The page asks for its results again on the way back and draws the first sixteen,
             * so what was on screen is found again (search-place.js) as the pages come in.
             */
            resumeReading: function() {
                var place = this.collectionMode ? null : window.SearchPlace && window.SearchPlace.pending();
                if (!place) {
                    return;
                }
                var at = this.allNarrations.findIndex(function(narration) {
                    return (narration._id || narration.id) === place.id;
                });
                if (at < 0) {
                    var more = this.allNarrations.length < Math.min(this.totalHits, SEARCH_WINDOW_CAP, place.ordinal);
                    if (!more) {
                        window.SearchPlace.forget();
                    } else if (!this.searchAppendInFlight) {
                        this.page = Math.max(1, Number(this.page) || 1) + 1;
                        this.fetchNarrations({ append: true });
                    }
                    return;
                }
                this.visibleNarrationCount = Math.max(this.visibleNarrationCount, at + 3);
                this.refreshVisibleNarrations();
                this.$nextTick(function() { window.SearchPlace.restore(); });
            },
            focusNarrationFromQuery: function() {
                var focusId = getQueryStringValue('focus_id');
                if (!focusId) {
                    return;
                }
                var element = document.getElementById('hadith-' + domSafeHadithId(focusId));
                if (!element) {
                    return;
                }
                Array.prototype.slice.call(document.querySelectorAll('.hadith-card.hadith-focus')).forEach(function(node) {
                    if (node !== element) {
                        node.classList.remove('hadith-focus');
                    }
                });
                element.classList.add('hadith-focus');
                if (element.scrollIntoView) {
                    element.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
            },
            // The card is no longer height-capped, so an opened related/tafsir
            // panel can sit below the fold and the click looks like a no-op.
            // The panel renders only once its content has loaded, and the
            // loading state has a minimum duration, so poll briefly rather
            // than guess at the timing.
            revealNarrationPanel: function(narration, tab, chosen) {
                var self = this;
                var domId = this.narrationDomId(narration);
                // On a phone it opens as a sheet, and there is nowhere to go (card-sheet.js).
                if (window.CardSheet && window.CardSheet.inUse()) { return; }
                if (!domId || typeof window === 'undefined' || !window.requestAnimationFrame) {
                    return;
                }
                var deadline = Date.now() + 2500;
                var reduced = window.matchMedia
                    && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
                function attempt() {
                    // Bail if the reader moved on while the panel was loading.
                    if (self.activeNarrationSidecarTab(narration) !== tab) {
                        return;
                    }
                    var card = document.getElementById(domId);
                    var panel = card ? card.querySelector('.hadith-inline-context') : null;
                    if (panel && tab === 'quran') {
                        // Opening the tab leaves a choice of verses on screen; choosing one,
                        // or having only one, goes to the verse and its summary.
                        if (chosen || narration.quranicInsightsItems.length === 1) {
                            TafsirExplanation.reveal(panel);
                        }
                        return;
                    }
                    if (panel && chosen) {
                        TafsirExplanation.reveal(panel);
                        return;
                    }
                    if (panel && panel.scrollIntoView) {
                        // 'nearest' is deliberate: it does nothing when the panel is
                        // already visible, so the page is never yanked around.
                        panel.scrollIntoView({
                            behavior: reduced ? 'auto' : 'smooth',
                            block: 'nearest'
                        });
                        return;
                    }
                    if (Date.now() < deadline) {
                        window.requestAnimationFrame(attempt);
                    }
                }
                this.$nextTick(attempt);
            },
            activeNarrationSidecarTab: function(narration) {
                if (!narration) {
                    return 'metadata';
                }
                var activeTab = String(narration.sidecarActiveTab || 'metadata').trim();
                // The panels this card knows. «rijal» was added when the chain panel came
                // to the search results, and leaving it out of the list here is what made
                // the tab light up and the panel stay on metadata.
                if (['similar', 'quran', 'rijal'].indexOf(activeTab) < 0) {
                    return 'metadata';
                }
                // The rijal tab is not drawn for a narration without an isnad, so it cannot
                // be the selected one either. Nothing sets it today but a click on the
                // button, which is absent; this keeps it so if a default or a link ever does.
                if (activeTab === 'rijal' && this.isNarrationSidecarTabDisabled(narration, activeTab)) {
                    return 'metadata';
                }
                return activeTab;
            },
            setNarrationSidecarTab: function(narration, tab) {
                if (!narration) {
                    return;
                }
                var nextTab = String(tab || 'metadata').trim();
                if (['similar', 'quran', 'rijal'].indexOf(nextTab) < 0) {
                    nextTab = 'metadata';
                }
                if (this.isNarrationSidecarTabDisabled(narration, nextTab)) {
                    return;
                }
                narration.sidecarActiveTab = nextTab;
                if (nextTab === 'similar' && !narration.similarItemsLoaded && !narration.similarItemsLoading) {
                    this.fetchSimilarNarrations(narration, null, true);
                }
                if (nextTab === 'quran' && !narration.quranicInsightsItemsLoaded && !narration.quranicInsightsItemsLoading) {
                    this.fetchQuranicInsights(narration, true);
                }
                if (nextTab === 'rijal') {
                    this.openRijalPanel(narration);
                }
                if (nextTab === 'similar' || nextTab === 'quran') {
                    this.revealNarrationPanel(narration, nextTab);
                }
            },
            isNarrationSidecarTabActive: function(narration, tab) {
                return this.activeNarrationSidecarTab(narration) === tab;
            },
            // A tab with nothing behind it only takes up room. It appears once its count is
            // known, and stays while it is open, where a failed load says so.
            isNarrationSidecarTabShown: function(narration, tab) {
                return this.isNarrationSidecarTabActive(narration, tab)
                    || this.resolvedNarrationRailCount(narration, tab) > 0;
            },
            isNarrationSidecarTabDisabled: function(narration, tab) {
                if (!narration) {
                    return true;
                }
                if (tab === 'metadata') {
                    return false;
                }
                if (tab === 'similar') {
                    return narration.similarCountLoading
                        || narration.similarCount === null
                        || Number(narration.similarCount) <= 0;
                }
                if (tab === 'quran') {
                    return narration.quranicInsightsCountLoading
                        || narration.quranicInsightsCount === null
                        || Number(narration.quranicInsightsCount) <= 0;
                }
                // The chain is on the narration already — nothing is fetched to decide
                // whether there is one — so the panel is open whenever the resolver read an
                // isnād out of it. Anything else this card does not know is still refused.
                if (tab === 'rijal') {
                    return !this.namedInChain(narration);
                }
                return true;
            },
            resolvedNarrationRailCount: function(narration, tab) {
                if (!narration) {
                    return 0;
                }
                var rawCount = null;
                if (tab === 'similar') {
                    rawCount = narration.similarCount;
                } else if (tab === 'quran') {
                    rawCount = narration.quranicInsightsCount;
                }
                if (rawCount === null || typeof rawCount === 'undefined') {
                    return null;
                }
                return Math.max(0, Number(rawCount) || 0);
            },
            narrationRailCountLabel: function(narration, tab) {
                if (!narration) {
                    return '0';
                }
                if (tab === 'similar') {
                    if (narration.similarCountLoading || narration.similarCount === null) {
                        return '...';
                    }
                } else if (tab === 'quran') {
                    if (narration.quranicInsightsCountLoading || narration.quranicInsightsCount === null) {
                        return '...';
                    }
                }
                var resolvedCount = this.resolvedNarrationRailCount(narration, tab);
                return resolvedCount === null ? '0' : String(resolvedCount);
            },
            narrationSidecarTitle: function(narration) {
                var activeTab = this.activeNarrationSidecarTab(narration);
                if (activeTab === 'similar') {
                    return 'Similar Hadith';
                }
                if (activeTab === 'quran') {
                    return 'Quranic Insights';
                }
                return 'Hadith Metadata';
            },
            similarCountText: function(narration) {
                if (!narration || typeof narration.similarCount !== 'number' || narration.similarCount <= 0) {
                    return '';
                }
                return narration.similarCount + ' similar hadith found';
            },
            showSimilarTrigger: function(narration) {
                return !!(narration && typeof narration.similarCount === 'number' && narration.similarCount > 0);
            },
            prefetchSimilarCount: function(narration) {
                if (!narration) {
                    return;
                }
                if (narration.similarCountLoading || narration.similarCount !== null) {
                    return;
                }
                var sourceId = narration._id || narration.id;
                if (!sourceId) {
                    narration.similarCount = 0;
                    return;
                }
                var loadingStartedAt = Date.now();
                narration.similarCountLoading = true;
                fetch('/v1/narrations/similar?lang=' + (window.I18N_LOCALE || 'en') + '&id=' + encodeURIComponent(sourceId) + '&per_page=0')
                    .then(function(resp) { return resp.json(); })
                    .then(function(data) {
                        var total = Number(data && data.totalResultSetSize);
                        if (isNaN(total)) {
                            narration.similarCount = (data && data.collection && data.collection.length) ? data.collection.length : 0;
                            return;
                        }
                        narration.similarCount = Math.max(0, total);
                    })
                    .catch(function() {
                        narration.similarCount = 0;
                    })
                    .finally(function() {
                        finishSimilarCountLoadingState(narration, loadingStartedAt);
                    });
            },
            toggleSimilarPanel: function(narration) {
                this.setNarrationSidecarTab(narration, 'similar');
            },
            fetchSimilarNarrations: function(narration, perPage, includeAll) {
                var sourceId = narration ? (narration._id || narration.id) : '';
                if (!sourceId || narration.similarItemsLoading) {
                    return;
                }
                var loadingStartedAt = Date.now();
                narration.similarItemsLoading = true;
                if (narration.similarCount === null) {
                    narration.similarCountLoading = true;
                }
                narration.similarError = '';
                var size = perPage || 10;
                var reqUrl = '/v1/narrations/similar?lang=' + (window.I18N_LOCALE || 'en') + '&id=' + encodeURIComponent(sourceId);
                if (includeAll) {
                    reqUrl += '&all=true';
                } else {
                    reqUrl += '&per_page=' + size;
                }
                fetch(reqUrl)
                    .then(function(resp) { return resp.json(); })
                    .then(function(data) {
                        var incoming = (data && data.collection) ? data.collection : [];
                        var total = Number(data && data.totalResultSetSize);
                        narration.similarItems = incoming.map(function(item) {
                            if (item.volume && String(item.volume).indexOf('Volume') !== 0) {
                                item.volume = t('book.volumeNumber', 'Volume {0}').replace('{0}', item.volume);
                            }
                            return item;
                        });
                        narration.similarItemsLoaded = true;
                        narration.similarCount = isNaN(total) ? narration.similarItems.length : Math.max(0, total);
                        if (!narration.similarItems.length || narration.similarCount <= 0) {
                            narration.similarItems = [];
                            narration.similarCount = 0;
                            if (narration.sidecarActiveTab === 'similar') {
                                narration.sidecarActiveTab = 'metadata';
                            }
                            return;
                        }
                        if (narration.similarActiveIndex >= narration.similarItems.length) {
                            narration.similarActiveIndex = 0;
                        }
                    })
                    .catch(function() {
                        narration.similarItems = [];
                        narration.similarItemsLoaded = true;
                        narration.similarCount = 0;
                        narration.similarError = 'Unable to load similar hadith right now.';
                    })
                    .finally(function() {
                        finishSimilarLoadingState(narration, loadingStartedAt);
                    });
            },
            selectSimilarTab: function(narration, index) {
                if (!narration || !narration._id) {
                    return;
                }
                if (index < 0 || index >= narration.similarItems.length) {
                    return;
                }
                narration.similarActiveIndex = index;
                narration.sidecarActiveTab = 'similar';
                this.revealNarrationPanel(narration, 'similar', true);
            },
            quranicInsightsCountText: function(narration) {
                if (!narration || typeof narration.quranicInsightsCount !== 'number' || narration.quranicInsightsCount <= 0) {
                    return '';
                }
                return narration.quranicInsightsCount + ' Quranic verses matched';
            },
            showQuranicInsightsTrigger: function(narration) {
                return !!(narration && typeof narration.quranicInsightsCount === 'number' && narration.quranicInsightsCount > 0);
            },
            prefetchQuranicInsightsCount: function(narration) {
                if (!narration) {
                    return;
                }
                if (narration.quranicInsightsCountLoading || narration.quranicInsightsCount !== null) {
                    return;
                }
                var sourceId = narration._id || narration.id;
                if (!sourceId) {
                    narration.quranicInsightsCount = 0;
                    return;
                }
                var loadingStartedAt = Date.now();
                narration.quranicInsightsCountLoading = true;
                fetch('/v1/narrations/quranic_insights?id=' + encodeURIComponent(sourceId) + '&count_only=true')
                    .then(function(resp) { return resp.json(); })
                    .then(function(data) {
                        narration.quranicInsightsCount = Math.max(0, Number(data && data.count) || 0);
                    })
                    .catch(function() {
                        narration.quranicInsightsCount = 0;
                    })
                    .finally(function() {
                        finishQuranicInsightsCountLoadingState(narration, loadingStartedAt);
                    });
            },
            toggleQuranicInsightsPanel: function(narration) {
                this.setNarrationSidecarTab(narration, 'quran');
            },
            fetchQuranicInsights: function(narration, includeAll) {
                var sourceId = narration ? (narration._id || narration.id) : '';
                if (!sourceId || narration.quranicInsightsItemsLoading) {
                    return;
                }
                var loadingStartedAt = Date.now();
                narration.quranicInsightsItemsLoading = true;
                if (narration.quranicInsightsCount === null) {
                    narration.quranicInsightsCountLoading = true;
                }
                narration.quranicInsightsError = '';
                var reqUrl = '/v1/narrations/quranic_insights?id=' + encodeURIComponent(sourceId);
                if (includeAll) {
                    reqUrl += '&all=true';
                }
                fetch(reqUrl)
                    .then(function(resp) { return resp.json(); })
                    .then(function(data) {
                        var incoming = Array.isArray(data && data.candidates) ? data.candidates : [];
                        function buildSourceOptions(tafsirSnippets, sources) {
                            var options = [];
                            var seenByAlias = {};
                            function canonicalAlias(value) {
                                return strip(value || '').trim().toLowerCase();
                            }
                            function ensureOption(slug, label, url) {
                                var normalizedSlug = canonicalAlias(slug);
                                var normalizedLabel = canonicalAlias(label);
                                var existing = (normalizedSlug && seenByAlias[normalizedSlug]) || (normalizedLabel && seenByAlias[normalizedLabel]);
                                if (!existing) {
                                    existing = {
                                        slug: strip(slug || label || '').trim(),
                                        label: strip(label || slug || '').trim(),
                                        url: '',
                                        count: 0
                                    };
                                    options.push(existing);
                                }
                                if (normalizedSlug) {
                                    seenByAlias[normalizedSlug] = existing;
                                }
                                if (normalizedLabel) {
                                    seenByAlias[normalizedLabel] = existing;
                                }
                                if (!existing.slug) {
                                    existing.slug = strip(slug || label || '').trim();
                                }
                                if (!existing.label) {
                                    existing.label = strip(label || slug || '').trim();
                                }
                                if (url && !existing.url) {
                                    existing.url = url;
                                }
                                return existing;
                            }
                            (Array.isArray(tafsirSnippets) ? tafsirSnippets : []).forEach(function(snippet) {
                                var slug = strip(snippet && snippet.tafsir_slug ? snippet.tafsir_slug : '').trim();
                                var label = strip(snippet && snippet.tafsir_name ? snippet.tafsir_name : '').trim();
                                var url = strip(snippet && snippet.source_url ? snippet.source_url : '').trim();
                                if (!slug && !label) {
                                    return;
                                }
                                ensureOption(slug, label, url).count += 1;
                            });
                            (Array.isArray(sources) ? sources : []).forEach(function(source) {
                                var label = strip(source || '').trim();
                                if (!label) {
                                    return;
                                }
                                ensureOption('', label);
                            });
                            return options;
                        }
                        narration.quranicInsightsItems = incoming.map(function(item) {
                            var tafsirSnippets = Array.isArray(item.tafsir_snippets) ? item.tafsir_snippets.map(function(s) {
                                return {
                                    tafsir_slug: s.tafsir_slug || '',
                                    tafsir_name: s.tafsir_name || '',
                                    commentary_text: s.commentary_text_highlighted || s.commentary_text || '',
                                    source_url: s.source_url || '',
                                    section_title: s.section_title || '',
                                    commentary_score: Number(s.commentary_score) || 0,
                                    // v2 index: the span chosen for this narration, and the passage's language.
                                    preview: s.preview || '',
                                    language: s.language || 'en'
                                };
                            }) : [];
                            // Only passages in the page's language: English on the English site, Arabic on the Arabic.
                            var pageLanguage = window.I18N_LOCALE === 'ar' ? 'ar' : 'en';
                            tafsirSnippets = tafsirSnippets.filter(function(s) { return s.language === pageLanguage; });
                            var availableSources = buildSourceOptions(tafsirSnippets, item.sources);
                            return {
                                verse_key: item.verse_key || '',
                                reference: item.reference || item.verse_key || '',
                                surah_name_english: item.surah_name_english || '',
                                surah_number: Number(item.surah_number) || 0,
                                ayah_number: Number(item.ayah_number) || 0,
                                text_english: item.text_english || '',
                                text_arabic: item.text_arabic || '',
                                combined_score: Number(item.combined_score) || 0,
                                shared_tags: Array.isArray(item.shared_tags) ? item.shared_tags : [],
                                tafsir_snippet_count: Number(item.tafsir_snippet_count) || 0,
                                kind: item.kind || '',
                                mention: item.mention || '',
                                cited: item.cited || '',
                                surah_name_arabic: item.surah_name_arabic || '',
                                reason: item.reason || '',
                                reason_ar: item.reason_ar || '',
                                sources: Array.isArray(item.sources) ? item.sources : [],
                                tafsir_snippets: tafsirSnippets,
                                availableSources: availableSources,
                                activeSourceSlug: availableSources.length ? availableSources[0].slug : ''
                            };
                        });
                        narration.tafsirExplanationHtml = TafsirExplanation.html(data && data.explanation);
                        narration.quranicInsightsItemsLoaded = true;
                        narration.quranicInsightsCount = Math.max(0, Number(data && data.count) || narration.quranicInsightsItems.length);
                        if (!narration.quranicInsightsItems.length || narration.quranicInsightsCount <= 0) {
                            narration.quranicInsightsItems = [];
                            narration.quranicInsightsCount = 0;
                            if (narration.sidecarActiveTab === 'quran') {
                                narration.sidecarActiveTab = 'metadata';
                            }
                            return;
                        }
                        if (narration.quranicInsightsActiveIndex >= narration.quranicInsightsItems.length) {
                            narration.quranicInsightsActiveIndex = 0;
                        }
                    })
                    .catch(function() {
                        narration.quranicInsightsItems = [];
                        narration.quranicInsightsItemsLoaded = true;
                        narration.quranicInsightsCount = 0;
                        narration.quranicInsightsError = 'Unable to load Quranic insights right now.';
                    })
                    .finally(function() {
                        finishQuranicInsightsLoadingState(narration, loadingStartedAt);
                    });
            },
            selectQuranicInsightTab: function(narration, index) {
                if (!narration || !narration._id) {
                    return;
                }
                if (index < 0 || index >= narration.quranicInsightsItems.length) {
                    return;
                }
                narration.quranicInsightsActiveIndex = index;
                narration.sidecarActiveTab = 'quran';
                this.$set(narration, 'quranTab', 0);
                this.ensureQuranicInsightSourceSelection(narration.quranicInsightsItems[index]);
                this.revealNarrationPanel(narration, 'quran', true);
            },
            /** An ayah number in Arabic-Indic digits, for the end-of-verse marker. */
            arabicDigits: function(n) {
                if (!n) { return ''; }
                return String(n).replace(/[0-9]/g, function(d) { return String.fromCharCode(0x0660 + Number(d)); });
            },
            alIslamSurahSlug: function(item) {
                if (!item || !item.surah_name_english) return '';
                return item.surah_name_english.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');
            },
            activeQuranicInsight: function(narration) {
                if (!narration || !narration.quranicInsightsItems || !narration.quranicInsightsItems.length) {
                    return null;
                }
                var idx = narration.quranicInsightsActiveIndex || 0;
                if (idx < 0 || idx >= narration.quranicInsightsItems.length) {
                    idx = 0;
                }
                var item = narration.quranicInsightsItems[idx];
                this.ensureQuranicInsightSourceSelection(item);
                return item;
            },
            ensureQuranicInsightSourceSelection: function(item) {
                if (!item) {
                    return '';
                }
                var sources = Array.isArray(item.availableSources) ? item.availableSources : [];
                if ((!item.activeSourceSlug || sources.every(function(source) { return source.slug !== item.activeSourceSlug; })) && sources.length) {
                    item.activeSourceSlug = sources[0].slug;
                }
                return item.activeSourceSlug || '';
            },
            quranicInsightSources: function(item) {
                return item && Array.isArray(item.availableSources) ? item.availableSources : [];
            },
            activeQuranicInsightSource: function(narration) {
                var item = this.activeQuranicInsight(narration);
                if (!item) {
                    return null;
                }
                var activeSlug = this.ensureQuranicInsightSourceSelection(item);
                var sources = this.quranicInsightSources(item);
                for (var i = 0; i < sources.length; i += 1) {
                    if (sources[i].slug === activeSlug) {
                        return sources[i];
                    }
                }
                return sources.length ? sources[0] : null;
            },
            /** Tab labels for a verse's tafsir passages; numbered when one source gives two. */
            quranTabLabels: function(item) {
                var SHORT = {
                    'enlightening-commentary': 'Enlightening Commentary', 'al-mizan': 'al-Mīzān',
                    'quranic-reflections': 'Quranic Reflections', 'pooya-mir-ahmad-ali': 'Pooya',
                    'imam-askari': 'Tafsīr al-ʿAskarī', 'fatima-zahra': 'Fāṭima in the Qurʾān',
                    'khomeini-hamd': 'Khomeini on al-Ḥamd', 'al-bayan': 'al-Bayān', 'divine-lights': 'Divine Lights',
                    'ar-amthal': 'الأمثل', 'ar-tafsir-al-qummi': 'تفسير القمي', 'ar-kanz-al-daqaiq': 'كنز الدقائق'
                };
                var seen = {};
                return ((item && item.tafsir_snippets) || []).map(function(sn) {
                    var base = SHORT[sn.tafsir_slug] || sn.tafsir_name || sn.tafsir_slug || 'Tafsir';
                    seen[base] = (seen[base] || 0) + 1;
                    return seen[base] > 1 ? base + ' ' + localeDigits(seen[base]) : base;
                });
            },
            quranTab: function(narration) {
                return (narration && narration.quranTab) || 0;
            },
            setQuranTab: function(narration, index) {
                this.$set(narration, 'quranTab', index);
            },
            quranSurahName: function(item) {
                if (!item) { return ''; }
                return (window.I18N_LOCALE === 'ar' && item.surah_name_arabic) || item.surah_name_english || '';
            },
            /** Why this verse is linked, in the reader's language; '' for old-index links. */
            quranReason: function(item) {
                return (item && localeField(item, 'reason')) || '';
            },
            /** Whether the hadith mentions the verse and whether commentaries quote it; '' without an explanation. */
            tafsirLabels: function(item) {
                return TafsirExplanation.labels(item);
            },
            quranKindLabel: function(item) {
                if (item && item.mention) { return TafsirExplanation.mention(item); }
                return (item && item.kind) ? t('quran.kind.' + item.kind, '') : '';
            },
            /** A passage has more to show than its preview. */
            snippetHasMore: function(snippet, narration) {
                var plain = (snippet.commentary_text || '').replace(/<\/?em>/g, '').trim();
                if (snippet.preview) {
                    return snippet.preview.replace(/\s*…$/, '').length < plain.length;
                }
                return this.snippetPreview(snippet.commentary_text, narration).length < plain.length;
            },
            snippetPreview: function(text, narration) {
                if (!text) return '';
                var s = escapeKeepingEm(text);
                // If text has <em> tags, show context around first highlight
                var emIdx = s.indexOf('<em>');
                if (emIdx >= 0) {
                    var CONTEXT = 80;
                    var lastEmEnd = s.lastIndexOf('</em>');
                    // If the full text is short enough, just return it all
                    if (s.length <= 400) {
                        return this.highlightTopicTags(s, narration);
                    }
                    // Extract context before <em>
                    var rawBefore = s.substring(Math.max(0, emIdx - CONTEXT), emIdx);
                    var firstSpace = rawBefore.indexOf(' ');
                    var before = firstSpace > 0 ? rawBefore.substring(firstSpace + 1) : rawBefore;
                    // Extract context after last </em>
                    var rawAfter = s.substring(lastEmEnd + 5, Math.min(s.length, lastEmEnd + 5 + CONTEXT));
                    var lastSpace = rawAfter.lastIndexOf(' ');
                    var after = lastSpace > 0 ? rawAfter.substring(0, lastSpace) : rawAfter;
                    // Build preview
                    var emBlock = s.substring(emIdx, lastEmEnd + 5);
                    var prefix = (emIdx > CONTEXT) ? '...' + before : s.substring(0, emIdx);
                    var suffix = (lastEmEnd + 5 + CONTEXT < s.length) ? after + '...' : s.substring(lastEmEnd + 5);
                    return this.highlightTopicTags(prefix + emBlock + suffix, narration);
                }
                // Strip em tags for plain-text preview
                var t = s.replace(/<\/?em>/g, '').trim();
                if (t.length <= 200) return this.highlightTopicTags(t, narration);
                // Extract first ~2 sentences
                var match = t.match(/^(.+?[.!?](?:\s|$)){1,2}/);
                if (match && match[0].length > 30 && match[0].length <= 350) {
                    return this.highlightTopicTags(match[0].trim(), narration);
                }
                return this.highlightTopicTags(t.substring(0, 180).trim() + '...', narration);
            },
            snippetPreviewLength: function(text) {
                return (this.snippetPreview(text) || '').length;
            },
            snippetFullHtml: function(snippet, narration) {
                // commentary_text already contains highlighted version (merged in JS mapping)
                var text = escapeKeepingEm((snippet && snippet.commentary_text) || '');
                if (!text) return '';
                // Strip trailing ellipsis from truncated snippets
                text = text.replace(/\s*\.{3,}\s*$/, '');
                // v2 passages are plain text in blank-line paragraphs.
                text = text.replace(/\n\s*\n/g, '<br><br>');
                return this.highlightTopicTags(text, narration);
            },
            highlightTopicTags: function(text, narration) {
                if (!text || !narration || !narration.topic_tags || !narration.topic_tags.length) return text;
                var tags = narration.topic_tags.filter(function(t) { return t && t.length > 2; });
                if (!tags.length) return text;
                // Sort by length descending to match longer tags first
                tags.sort(function(a, b) { return b.length - a.length; });
                var escaped = tags.map(function(t) { return t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); });
                var regex = new RegExp('\\b(' + escaped.join('|') + ')\\b', 'gi');
                // Split on HTML tags, only highlight in text portions
                var parts = text.split(/(<[^>]*>)/);
                for (var i = 0; i < parts.length; i++) {
                    if (parts[i].charAt(0) !== '<') {
                        parts[i] = parts[i].replace(regex, '<mark class="tag-highlight">$1</mark>');
                    }
                }
                return parts.join('');
            },
            snippetExpandKey: function(narration, sidx) {
                // Per verse as well as per passage, so opening one verse's first passage
                // does not leave the next verse's first passage open too.
                return (narration._id || narration.id || '') + '-verse-' + (narration.quranicInsightsActiveIndex || 0)
                    + '-snippet-' + sidx;
            },
            isSnippetExpanded: function(narration, sidx) {
                return !!this.snippetExpandedKeys[this.snippetExpandKey(narration, sidx)];
            },
            toggleSnippetExpand: function(narration, sidx) {
                var key = this.snippetExpandKey(narration, sidx);
                Vue.set(this.snippetExpandedKeys, key, !this.snippetExpandedKeys[key]);
            },
            // A long narration must not force the reader to scroll past the
            // whole text to reach the next result, so cards stay scannable and
            // long ones open on request. A clamp rather than an inner scroll
            // region, so the page keeps a single scrollbar.
            narrationExpandKey: function(narration) {
                return (narration._id || narration.id || '') + '-narration';
            },
            isNarrationCollapsible: function(narration) {
                if (!narration) {
                    return false;
                }
                var en = narration.englishContent || narration.english || '';
                var ar = narration.arabicContent || narration.arabic || '';
                var longest = Math.max(
                    en.replace(/<[^>]*>/g, '').trim().length,
                    ar.replace(/<[^>]*>/g, '').trim().length
                );
                return longest > NARRATION_COLLAPSE_THRESHOLD;
            },
            isNarrationExpanded: function(narration) {
                return !!this.narrationExpandedKeys[this.narrationExpandKey(narration)];
            },
            toggleNarrationExpand: function(narration) {
                var key = this.narrationExpandKey(narration);
                var expanding = !this.narrationExpandedKeys[key];
                var domId = this.narrationDomId(narration);
                var card = domId ? document.getElementById(domId) : null;
                // The control sits below the text it governs, so collapsing removes
                // content from above it: the page shrinks under the reader and the
                // narration ends up off the top of the viewport. Pin the button where it
                // already is on screen so the card stays put. Expanding needs no
                // correction - the card's top does not move, the text grows downward.
                var button = card ? card.querySelector('.text-toggle') : null;
                var anchorBefore = (!expanding && button)
                    ? button.getBoundingClientRect().top
                    : null;
                Vue.set(this.narrationExpandedKeys, key, expanding);
                if (anchorBefore === null) {
                    return;
                }
                this.$nextTick(function() {
                    var after = card.querySelector('.text-toggle');
                    if (!after) {
                        return;
                    }
                    var delta = after.getBoundingClientRect().top - anchorBefore;
                    if (Math.abs(delta) > 1) {
                        window.scrollBy(0, delta);
                    }
                });
            },
            notesExpandKey: function(narration) {
                return (narration._id || narration.id || '') + '-notes';
            },
            // Long notes are previewed rather than shown in full: the reading
            // card is height-capped, so an unbounded note squeezes the
            // narration text out of the layout entirely.
            /**
             * A narration's notes, in the reader's language or not at all.
             *
             * Unlike a book or chapter name, a note does not fall back to its English: it
             * is translator's commentary running to thousands of characters, and an
             * untranslated one is a wall of English on an Arabic page rather than a
             * citation the reader can still use. The pair is notes/notes_ar.
             */
            notesFor: function(narration) {
                if (!narration) {
                    return '';
                }
                return window.I18N_LOCALE === 'ar'
                    ? (narration.notes_ar || '')
                    : (narration.notes || '');
            },
            isNotesCollapsible: function(narration) {
                var notes = this.notesFor(narration);
                return notes.replace(/<[^>]*>/g, '').trim().length > NOTES_COLLAPSE_THRESHOLD;
            },
            isNotesExpanded: function(narration) {
                return !!this.notesExpandedKeys[this.notesExpandKey(narration)];
            },
            toggleNotesExpand: function(narration) {
                var key = this.notesExpandKey(narration);
                Vue.set(this.notesExpandedKeys, key, !this.notesExpandedKeys[key]);
            },
            quranContextSegments: function(narration) {
                var insight = this.activeQuranicInsight(narration);
                if (!insight) {
                    return [];
                }
                var activeSource = this.activeQuranicInsightSource(narration);
                var segments = [];
                if (insight.reference) {
                    segments.push(insight.reference);
                }
                if (insight.surah_name_english) {
                    segments.push(insight.surah_name_english);
                }
                if (activeSource && activeSource.label) {
                    segments.push(activeSource.label);
                }
                return segments;
            },
            similarTabTitle: function(similar, index) {
                var book = localeField(similar, 'book');
                var number = similar && similar.number
                    ? t('crumb.hadithNumber', 'Hadith {0}').replace('{0}', localeDigits(similar.number))
                    : '';
                if (book && number) {
                    return book + ' · ' + number;
                }
                return book || number
                    || t('crumb.hadithNumber', 'Hadith {0}').replace('{0}', localeDigits(index + 1));
            },
            similarMainTitle: function(similar) {
                if (!similar) {
                    return t('sidecar.similarHadith', 'Similar hadith');
                }
                var parts = [];
                var book = localeField(similar, 'book');
                if (book) {
                    parts.push(book);
                }
                if (similar.number) {
                    // The reader's own word and digits: "Hadith #12" put both the English
                    // noun and a Latin convention into an otherwise Arabic heading.
                    parts.push(t('crumb.hadithNumber', 'Hadith {0}')
                        .replace('{0}', localeDigits(similar.number)));
                }
                return parts.length ? parts.join(' · ') : this.similarTabTitle(similar, 0);
            },
            similarContextSegments: function(similar) {
                if (!similar) {
                    return [];
                }
                var segments = [];
                function pushSegment(text, level, clickable) {
                    if (!text) {
                        return;
                    }
                    segments.push({
                        text: text,
                        level: level || '',
                        clickable: clickable !== false
                    });
                }
                // Each level in the reader's language. These were the English columns,
                // so an Arabic card named the related narration's part and chapter in
                // English underneath an Arabic heading.
                pushSegment(localeDigits(similar.volume), 'volume');
                pushSegment(localeField(similar, 'part'), 'part');
                pushSegment(localeField(similar, 'section'), 'section');
                pushSegment(localeField(similar, 'chapter'), 'chapter');
                pushSegment(localeField(similar, 'source'), 'source');
                return segments;
            },
            jumpLevelForSimilar: function(similar) {
                if (!similar) {
                    return 'book';
                }
                if (similar.chapter) {
                    return 'chapter';
                }
                if (similar.section) {
                    return 'section';
                }
                if (similar.part) {
                    return 'part';
                }
                if (similar.volume) {
                    return 'volume';
                }
                return 'book';
            },
            jumpToSimilarHadith: function(similar, level) {
                if (!similar || !similar.book) {
                    return;
                }
                var targetLevel = level || this.jumpLevelForSimilar(similar);
                var selections = {
                    book: strip(similar.book || '').trim(),
                    volume: '',
                    part: '',
                    section: '',
                    chapter: '',
                    source: ''
                };
                if (targetLevel === 'volume' || targetLevel === 'part' || targetLevel === 'section' || targetLevel === 'chapter') {
                    selections.volume = strip(similar.volume || '').replace(/^Volume\s+/i, '').trim();
                }
                if (targetLevel === 'part' || targetLevel === 'section' || targetLevel === 'chapter') {
                    selections.part = strip(similar.part || '').trim();
                }
                if (targetLevel === 'section' || targetLevel === 'chapter') {
                    selections.section = strip(similar.section || '').trim();
                }
                if (targetLevel === 'chapter') {
                    selections.chapter = strip(similar.chapter || '').trim();
                }
                if (targetLevel === 'source') {
                    selections.source = strip(similar.source || '').trim();
                }
                var nextQuery = buildQueryFromFilters(selections);
                var nextSort = buildSortFields(selections);
                // Redirect to filtered search results (page 1), not to specific hadith in reading mode
                redirectToSearchResult(nextQuery, 1, nextSort, null,
                    resolveSearchMatchModeParam(), 'browse');
            },
            similarityColor: function(similar) {
                return 'green';
            },

            similarityScorePercent: function(similar) {
                return 0;
            },
            isSimilarHighlightActive: function(narration, item) {
                if (!narration || !item || !item.highlightKey) {
                    return false;
                }
                return narration.similarHighlightKey === item.highlightKey;
            },
            similarHighlightSpec: function(narration) {
                return null;
            },
            renderNarrationArabicHtml: function(narration) {
                return narration ? (narration.arabicContent || narration.arabic || '') : '';
            },
            renderSimilarArabicHtml: function(narration) {
                var similar = this.activeSimilar(narration);
                return similar ? (similar.arabicContent || similar.arabic || '') : '';
            },
            safeSimilarPercent: function(value) {
                var percent = Number(value);
                if (isNaN(percent) || percent <= 0) {
                    return 0;
                }
                return Math.max(0, Math.min(100, percent));
            },
            activeSimilar: function(narration) {
                if (!narration || !narration.similarItems || !narration.similarItems.length) {
                    return null;
                }
                var idx = narration.similarActiveIndex || 0;
                if (idx < 0 || idx >= narration.similarItems.length) {
                    idx = 0;
                }
                return narration.similarItems[idx];
            },
            similarLocationLabel: function(narration) {
                if (!narration) {
                    return '';
                }
                var parts = [];
                if (narration.volume) {
                    parts.push(narration.volume);
                }
                if (narration.part) {
                    parts.push(localeField(narration, 'part'));
                }
                if (narration.section) {
                    parts.push(localeField(narration, 'section'));
                }
                if (narration.chapter) {
                    parts.push(narration.chapter);
                }
                return parts.join(' · ');
            },
            saveNarrationToCollection: function(narration) {
                if (!narration) {
                    return;
                }
                var hadithId = narration._id || narration.id;
                if (!hadithId) {
                    return;
                }
                openSaveHadithModal(hadithId);
            },
            openNarrationEditor: function(narration) {
                if (!narration || !this.canEditNarrations()) {
                    return;
                }
                var hadithId = narration._id || narration.id;
                if (!hadithId) {
                    return;
                }
                // Navigate to the dedicated edit page with return URL
                var returnUrl = encodeURIComponent(window.location.pathname + window.location.search);
                window.location.href = '/edit?id=' + encodeURIComponent(hadithId) + '&returnTo=' + returnUrl;
            },
            removeNarrationFromCurrentCollection: function(narration) {
                if (!this.collectionMode || !this.collectionId || !narration) {
                    return;
                }
                var hadithId = narration._id || narration.id;
                if (!hadithId) {
                    return;
                }
                var self = this;
                apiJSON('/v1/collections/' + encodeURIComponent(this.collectionId) + '/hadith/' + encodeURIComponent(hadithId), {
                    method: 'DELETE'
                }).then(function(resp) {
                    if (!resp.ok || !resp.data || !resp.data.ok) {
                        swal(t('js.removeFailedTitle', 'Remove failed'),
                            (resp.data && resp.data.message)
                                || t('js.removeFailedBody',
                                     'Unable to remove hadith from this collection.'), 'error');
                        return;
                    }
                    var collection = resp.data.collection || self.collectionMeta || null;
                    var totalRemaining = Array.isArray(collection && collection.hadith_ids) ? collection.hadith_ids.length : 0;
                    self.collectionMeta = collection;
                    self.collectionTitle = (collection && collection.name) || self.collectionTitle;
                    loadAndRenderCollections(false);
                    showToast(t('toast.removedFromCollection', 'Removed from collection.'), 'success');
                    var maxPage = Math.max(1, Math.ceil(Math.max(0, totalRemaining) / self.pageSize));
                    var targetPage = Math.min(self.page, maxPage);
                    if (targetPage !== self.page) {
                        openCollectionPage(self.collectionId, targetPage, self.activeTopicTags.slice());
                        return;
                    }
                    self.fetchNarrations();
                });
            },
            startEditCollectionTitle: function() {
                this.editingCollectionTitle = this.collectionTitle || '';
                this.isEditingCollectionTitle = true;
                var self = this;
                this.$nextTick(function() {
                    var input = self.$refs.collectionTitleInput;
                    if (input) {
                        input.focus();
                        input.select();
                    }
                });
            },
            saveCollectionTitle: function() {
                var newName = (this.editingCollectionTitle || '').trim();
                if (!newName) {
                    showToast(t('toast.collectionNameEmpty', 'Collection name cannot be empty.'), 'error');
                    return;
                }
                if (newName === this.collectionTitle) {
                    this.isEditingCollectionTitle = false;
                    return;
                }
                var self = this;
                apiJSON('/v1/collections/' + encodeURIComponent(this.collectionId), {
                    method: 'PATCH',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: newName })
                }).then(function(resp) {
                    if (!resp.ok || !resp.data || !resp.data.ok) {
                        swal(t('js.updateFailedTitle', 'Update failed'),
                            (resp.data && resp.data.message)
                                || t('js.updateFailedBody',
                                     'Unable to update collection name.'), 'error');
                        return;
                    }
                    self.collectionTitle = newName;
                    self.collectionMeta = resp.data.collection || self.collectionMeta;
                    self.isEditingCollectionTitle = false;
                    loadAndRenderCollections(false);
                    showToast(t('toast.collectionRenamed', 'Collection name updated.'), 'success');
                });
            },
            cancelEditCollectionTitle: function() {
                this.isEditingCollectionTitle = false;
                this.editingCollectionTitle = '';
            },
            exportNarrationsPdf: function() {
                var sourceNarrations = this.filteredNarrationsAll;
                var narrations = Array.isArray(sourceNarrations) ? sourceNarrations.slice() : [];
                if (!narrations.length) {
                    return;
                }
                var self = this;
                var subtitle = '';
                if (this.collectionMode) {
                    subtitle = t('pdf.collection', 'Collection: {0}')
                        .replace('{0}', this.collectionTitle || t('js.savedHadith', 'Saved Hadith'));
                } else if (this.queryStr) {
                    subtitle = t('pdf.searchQuery', 'Search query: {0}').replace('{0}', strip(this.queryStr));
                }
                var tagSummary = this.activeTopicTags.map(function(tag) {
                    return this.taxonomyLabel(tag);
                }, this).join(', ');
                var metaLine = this.resultsStatusText;
                if (tagSummary) {
                    metaLine += ' · ' + t('pdf.tags', 'Tags: {0}').replace('{0}', tagSummary);
                }
                // The books and narrators the list is limited to, by the labels on screen.
                var pinnedBooks = this.bookFilterOptions.filter(function(o) { return o.pinned; })
                    .map(function(o) { return o.label; }).join(', ');
                var pinnedMen = this.narratorFilterOptions.filter(function(o) { return o.pinned; })
                    .map(function(o) { return o.label; }).join(', ');
                if (pinnedBooks) {
                    metaLine += ' · ' + t('js.facets.book', 'Book') + ': ' + pinnedBooks;
                }
                if (pinnedMen) {
                    metaLine += ' · ' + t('js.facets.narrator', 'Narrator') + ': ' + pinnedMen;
                }
                openPdfExportWindow({
                    title: this.collectionMode
                        ? (this.collectionTitle || t('js.savedHadith', 'Saved Hadith'))
                        : t('js.searchResults', 'Search Results'),
                    subtitle: subtitle,
                    metaLine: metaLine,
                    narrations: narrations,
                    resultOrdinal: function(narration, index) {
                        return self.resultOrdinal(narration, index);
                    },
                    referenceLine: function(narration) {
                        return self.narrationReferenceLine(narration);
                    },
                    tagLabel: function(tag) {
                        return self.taxonomyLabel(tag);
                    }
                });
            },
            isActiveClass: function(text) {
                if (text && text.includes('<span')) {
                    return "is-active"
                } else {
                    return '';
                }
            },
            buildHadithShareUrl: function(id, pageNum) {
                var hadithId = (id || '').toString().trim();
                if (!hadithId) {
                    return location.protocol + '//' + location.host + '/';
                }
                return location.protocol + '//' + location.host + '/hadith/' + encodeURIComponent(hadithId);
            },
            resolveHadithShareUrl: function(id) {
                var hadithId = (id || '').toString().trim();
                if (!hadithId) {
                    return Promise.resolve(location.protocol + '//' + location.host + '/');
                }
                return Promise.resolve(this.buildHadithShareUrl(hadithId, 1));
            },
            reportNarrationHref: function(narration) {
                var hadithId = narration ? (narration._id || narration.id || '') : '';
                var shareUrl = this.buildHadithShareUrl(hadithId, 1);
                var descriptor = [];
                if (narration && narration.book) {
                    descriptor.push(strip(narration.book));
                }
                if (narration && narration.number) {
                    descriptor.push('#' + strip(narration.number));
                }
                var subject = 'Hadith Report: ' + (descriptor.length ? descriptor.join(' ') : ('Hadith ' + hadithId));
                var bodyLines = [
                    'Please review the hadith linked below.',
                    '',
                    'Hadith link: ' + shareUrl,
                    'Hadith id: ' + (hadithId || 'Unknown'),
                    '',
                    'Issue summary:',
                    '- ',
                    '',
                    'What seems incorrect:',
                    '- ',
                    '',
                    'Suggested correction (optional):',
                    '- ',
                    '',
                    'Additional context:',
                    '- '
                ];
                return 'mailto:rewayaat.org@gmail.com?subject='
                    + encodeURIComponent(subject)
                    + '&body=' + encodeURIComponent(bodyLines.join('\n'));
            },
            showHadithURL: function(id) {
                var hadithId = (id || '').toString().trim();
                if (!hadithId) {
                    return;
                }
                var self = this;
                this.resolveHadithShareUrl(hadithId).then(function(url) {
                var wrapper = document.createElement("div");
                var title = document.createElement("h3");
                title.textContent = t('js.hadithUrl', 'Hadith URL');
                var pre = document.createElement("pre");
                pre.textContent = url;
                var actions = document.createElement("div");
                actions.className = "share-actions";
                var copyBtn = document.createElement("button");
                copyBtn.className = "icon-action icon-action--copy";
                copyBtn.type = "button";
                copyBtn.setAttribute("aria-label", t('js.copyUrl', 'Copy URL'));
                copyBtn.title = t('js.copyUrl', 'Copy URL');
                copyBtn.innerHTML = '<i class="fa fa-copy" aria-hidden="true"></i>';
                copyBtn.addEventListener("click", function() {
                    if (navigator && navigator.clipboard && navigator.clipboard.writeText) {
                        navigator.clipboard.writeText(url).then(function() {
                            copyBtn.innerHTML = '<i class="fa fa-check" aria-hidden="true"></i>';
                            showToast(t('toast.linkCopied', 'Link copied.'), 'information');
                        }).catch(function() {});
                    } else {
                        var textArea = document.createElement("textarea");
                        textArea.value = url;
                        textArea.style.position = "fixed";
                        textArea.style.opacity = "0";
                        document.body.appendChild(textArea);
                        textArea.select();
                        try {
                            document.execCommand("copy");
                            copyBtn.innerHTML = '<i class="fa fa-check" aria-hidden="true"></i>';
                            showToast(t('toast.linkCopied', 'Link copied.'), 'information');
                        } catch (err) {}
                        document.body.removeChild(textArea);
                    }
                });
                actions.appendChild(copyBtn);
                wrapper.appendChild(title);
                wrapper.appendChild(pre);
                wrapper.appendChild(actions);
                swal({
                    content: wrapper
                });
                });
            }
        }
    });
}

function decorateNarrationForSimilarity(narration) {
    if (!narration) {
        return narration;
    }
    narration.similarCount = null;
    narration.similarCountLoading = false;
    narration.similarItems = [];
    narration.similarItemsLoaded = false;
    narration.similarItemsLoading = false;
    narration.similarError = '';
    narration.similarOpen = false;
    narration.similarDropdownOpen = false;
    narration.similarActiveIndex = 0;
    narration.similarHighlightKey = '';
    narration.similarHighlightTone = '';
    narration.quranicInsightsCount = null;
    narration.quranicInsightsCountLoading = false;
    narration.quranicInsightsItems = [];
    narration.quranicInsightsItemsLoaded = false;
    narration.tafsirExplanationHtml = "";
    narration.quranicInsightsItemsLoading = false;
    narration.quranicInsightsError = '';
    narration.quranicInsightsOpen = false;
    narration.quranicDropdownOpen = false;
    narration.quranicInsightsActiveIndex = 0;
    narration.rijalPanel = '';
    narration.rijalLoading = false;
    narration.rijalFailed = false;
    narration.sidecarActiveTab = 'metadata';
    narration.selectedForCollection = false;
    return narration;
}

function finishSimilarLoadingState(narration, loadingStartedAt) {
    var elapsed = Math.max(0, Date.now() - (loadingStartedAt || 0));
    var remaining = Math.max(0, similarLoadingMinDurationMs - elapsed);
    window.setTimeout(function() {
        narration.similarItemsLoading = false;
        narration.similarCountLoading = false;
    }, remaining);
}

function finishSimilarCountLoadingState(narration, loadingStartedAt) {
    var elapsed = Math.max(0, Date.now() - (loadingStartedAt || 0));
    var remaining = Math.max(0, similarLoadingMinDurationMs - elapsed);
    window.setTimeout(function() {
        if (!narration.similarItemsLoading) {
            narration.similarCountLoading = false;
        }
    }, remaining);
}

function finishQuranicInsightsLoadingState(narration, loadingStartedAt) {
    var elapsed = Math.max(0, Date.now() - (loadingStartedAt || 0));
    var remaining = Math.max(0, similarLoadingMinDurationMs - elapsed);
    window.setTimeout(function() {
        narration.quranicInsightsItemsLoading = false;
        narration.quranicInsightsCountLoading = false;
    }, remaining);
}

function finishQuranicInsightsCountLoadingState(narration, loadingStartedAt) {
    var elapsed = Math.max(0, Date.now() - (loadingStartedAt || 0));
    var remaining = Math.max(0, similarLoadingMinDurationMs - elapsed);
    window.setTimeout(function() {
        if (!narration.quranicInsightsItemsLoading) {
            narration.quranicInsightsCountLoading = false;
        }
    }, remaining);
}

/**
 * Adds relevant social media URLS as properties of the given hadith object.
 */
function socialMediaDecoratedHadith(hadithObj) {
    var hadithId = escapeSearchTermQuotes(hadithObj && (hadithObj._id || hadithObj.id || ''));
    var hadithURL = encodeURIComponent(location.protocol + "//" + location.host +
        "/?q=" + encodeURIComponent('id:"' + hadithId + '"') + "&match_mode=precise");
    var hadithDesc = "";
    if (hadithObj.book) {
        hadithDesc += hadithObj.book + " ";
    }
    if (hadithObj.edition) {
        hadithDesc += " (" + hadithObj.edition + "), ";
    } else {
        hadithDesc += ", ";
    }
    if (hadithObj.number) {
        hadithDesc += "#" + hadithObj.number + ", ";
    }
    if (hadithObj.chapter) {
        hadithDesc += hadithObj.chapter + ", ";
    }
    if (hadithObj.volume) {
        hadithDesc += "VOL. " + hadithObj.volume;
    }
    // keep the overall hadithDesc + hadithURL < 260 (to stay within twitter max
    // length)
    if ((hadithDesc.length + hadithURL.length) > 260) {
        hadithTextDesiredLen = 260 - hadithURL.length;
        hadithDesc = hadithDesc.substring(0, hadithTextDesiredLen);
    }
    hadithDesc = hadithDesc.replaceAll('<span class="highlight">', '');
    hadithDesc = hadithDesc.replaceAll('</span>', '');
    hadithDesc = encodeURIComponent(hadithDesc.replace(/(^,)|(,$)/g, "").trim());
    var hadithText = "Hadith " + hadithObj.number + " chapter " + hadithObj.chapter + " from " + hadithObj.book;
    if (hadithObj.english) {
        hadithText = encodeURIComponent(hadithObj.english.replaceAll(
            '<span class="highlight">', '').replaceAll('</span>', ''));
    }
    hadithObj["facebook"] = "https://www.facebook.com/sharer/sharer.php?u=" +
        hadithURL;
    hadithObj["twitter"] = "https://twitter.com/intent/tweet/?text=" +
        hadithDesc + "&url=" + hadithURL;
    return hadithObj;
}

function setupSearchModeDropdown() {
    var control = document.getElementById('searchModeDropdown');
    var searchBtn = document.getElementById('searchBtn1');
    var choices;

    if (!control) {
        return;
    }
    choices = control.querySelectorAll('.search-mode-option');
    if (!choices.length) {
        return;
    }

    searchMatchMode = resolveSearchMatchModeParam();
    updateSearchModeDropdownDisplay();

    Array.prototype.forEach.call(choices, function(option) {
        option.addEventListener('click', function(event) {
            event.preventDefault();
            event.stopPropagation();
            var mode = this.dataset.mode;
            if (mode) {
                selectSearchMode(mode);
                dismissSearchModeMenu(this);
                submitSearchQuery(mode);
            }
        });
    });

    var submitMenu = control.closest('.search-submit-menu');
    if (submitMenu) {
        ['mouseleave', 'focusin'].forEach(function(type) {
            submitMenu.addEventListener(type, function() {
                submitMenu.classList.remove('is-dismissed');
            });
        });
    }

    if (searchBtn) {
        searchBtn.addEventListener('mousedown', function() {
            var pending = getPendingSearchTerms();
            if (pending.length) {
                commitPendingSearchTermsToControl(pending);
            }
        });
        searchBtn.addEventListener('click', function() {
            selectSearchMode('flexible');
            submitSearchQuery('flexible');
        });
    }

    function selectSearchMode(mode) {
        var normalizedMode = normalizeSearchMatchMode(mode);
        if (searchMatchMode === normalizedMode) {
            updateSearchModeDropdownDisplay();
            return;
        }

        searchMatchMode = normalizedMode;
        updateSearchModeDropdownDisplay();
    }

    // The menu opens on :hover/:focus-within, so a clicked option would leave it open
    // under the pointer; it stays closed until the pointer leaves or focus comes back.
    function dismissSearchModeMenu(option) {
        option.blur();
        if (submitMenu) {
            submitMenu.classList.add('is-dismissed');
        }
    }
}

function showSearchToast() {
    // Remove existing toast if any
    var existingToast = document.querySelector('.search-toast');
    if (existingToast) {
        existingToast.remove();
    }

    // Create new toast
    var toast = document.createElement('div');
    toast.className = 'search-toast';

    // Get current search terms
    var selectedTerms = getSelectedSearchTerms();
    var pendingTerms = getPendingSearchTerms();
    var allTerms = mergeSearchTerms(selectedTerms, pendingTerms.length ? pendingTerms : getSelectedSearchTerms());

    // Suggested terms based on common search patterns
    var suggestedTerms = ['حديث', 'سنة', 'علم', 'فضل', 'أحكام', 'تفسير', 'الإمام علي', 'الرسول'];

    // Build toast content
    toast.innerHTML = `
        <div class="search-toast__title">Not finding what you're looking for?</div>
        <div class="search-toast__subtitle">Consider adding one or more of these search terms to broaden your results.</div>
        <div class="search-toast__suggestions">
            <div class="search-toast__suggestions-title">Suggested terms:</div>
            <div class="search-toast__suggestions-list">
                ${suggestedTerms.slice(0, 6).map(term =>
                    `<span class="search-toast__suggestion">${term}</span>`
                ).join('')}
            </div>
        </div>
    `;

    document.body.appendChild(toast);

    // Show toast
    setTimeout(function() {
        toast.classList.add('show');
    }, 10);

    // Hide toast after 5 seconds
    setTimeout(function() {
        toast.classList.remove('show');
        setTimeout(function() {
            toast.remove();
        }, 300);
    }, 5000);
}

// Initialize search mode dropdown when DOM is ready
if (typeof $ === 'function' && typeof document !== 'undefined') {
    $(document).ready(function() {
        setupSearchModeDropdown();
    });
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        normalizeSearchMatchMode: normalizeSearchMatchMode,
        resolveSearchMatchModeValue: resolveSearchMatchModeValue,
        getSearchModeLabel: getSearchModeLabel,
        shouldTriggerSearchOnEnter: shouldTriggerSearchOnEnter
    };
}
