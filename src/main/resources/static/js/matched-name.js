/*
 * Which of a man's names a search found him by.
 *
 * «Bazanti» answers with «Ahmad ibn Muhammad ibn Abi Nasr Zayd», and every list that shows him
 * says «Also named al-Bazanti» under it. The server decides the name (NameMatch); this words
 * it, once, for the header search, the search page and the finder on a narrator's page.
 */
(function () {
    'use strict';

    function t(key, fallback) {
        var value = (window.I18N || {})[key];
        return typeof value === 'string' && value.length ? value : fallback;
    }

    window.rewayaatMatchedName = function (man) {
        var by = man && man.matched;
        var name = by && (window.I18N_LOCALE === 'ar' ? by.ar || by.en : by.en || by.ar);
        if (!name) {
            return '';
        }
        var say = by.kind === 'conjecture' ? t('js.matched.conjecture', 'Possibly also {0}')
            : by.kind === 'variant' ? t('js.matched.variant', 'Also printed as {0}')
            : by.kind === 'title' ? t('js.matched.title', 'Also indexed as {0}')
            : t('js.matched.name', 'Also named {0}');
        // Isolated, so an Arabic name does not turn the English around it.
        return say.replace('{0}', '\u2068' + name + '\u2069');
    };

    /** A search suggestion, with the name that answered under the one he is headed by. */
    window.rewayaatSuggestion = function (data, escape) {
        return '<div><bdi>' + escape(data.text) + '</bdi>'
            + (data.matched ? '<div class="narrator-option__matched">' + escape(data.matched) + '</div>' : '')
            + '</div>';
    };
})();
