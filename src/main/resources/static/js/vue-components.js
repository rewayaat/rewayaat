
    Vue.component(
            'pagination', {
                template: `
                    <nav v-if="showList" :aria-label="t('js.pageNavigation', 'Page navigation')">
                        <ul class="pagination pagination-sm justify-content-center">
                            <li class="page-item pagination__first" :class="{disabled: currentPage <= 1}">
                                <a class="page-link" href="#" @click.prevent="goToPage(1)" aria-label="First">
                                    <span aria-hidden="true">&laquo;</span>
                                </a>
                            </li>
                            <li class="page-item" :class="{disabled: currentPage <= 1}">
                                <a class="page-link" href="#" @click.prevent="goToPage(currentPage - 1)" aria-label="Previous">
                                    <span aria-hidden="true">&lsaquo;</span>
                                </a>
                            </li>
                            <li v-for="page in visiblePages" :key="page" class="page-item pagination__number" :class="{active: page === currentPage}">
                                <a v-if="page !== '...'" class="page-link" href="#" @click.prevent="goToPage(page)">{{ page }}</a>
                                <span v-else class="page-link">...</span>
                            </li>
                            <li class="page-item pagination__mobile-label">
                                <span class="page-link">{{ currentPage }} / {{ totalPages }}</span>
                            </li>
                            <li class="page-item" :class="{disabled: currentPage >= totalPages}">
                                <a class="page-link" href="#" @click.prevent="goToPage(currentPage + 1)" aria-label="Next">
                                    <span aria-hidden="true">&rsaquo;</span>
                                </a>
                            </li>
                            <li class="page-item pagination__last" :class="{disabled: currentPage >= totalPages}">
                                <a class="page-link" href="#" @click.prevent="goToPage(totalPages)" aria-label="Last">
                                    <span aria-hidden="true">&raquo;</span>
                                </a>
                            </li>
                        </ul>
                    </nav>
                `,
                computed: {
                    currentPage: function() {
                        return this.$root.page || 1;
                    },
                    totalPages: function() {
                        return this.$root.totalPages || 1;
                    },
                    showList: function() {
                        // Only show pagination if there are multiple pages
                        return this.totalPages > 1;
                    },
                    visiblePages: function() {
                        var pages = [];
                        var current = this.currentPage;
                        var total = this.totalPages;
                        var delta = 2; // Number of pages to show on each side

                        // Always show first page
                        if (current > delta + 2) {
                            pages.push(1);
                            if (current > delta + 3) {
                                pages.push('...');
                            }
                        }

                        // Show pages around current
                        var start = Math.max(2, current - delta);
                        var end = Math.min(total - 1, current + delta);

                        for (var i = start; i <= end; i++) {
                            pages.push(i);
                        }

                        // Always show last page
                        if (current < total - delta - 1) {
                            if (current < total - delta - 2) {
                                pages.push('...');
                            }
                            pages.push(total);
                        } else if (total > 1) {
                            pages.push(total);
                        }

                        return pages;
                    }
                },
                methods: {
                    // Each component carries its own: a method on one is not in scope in
                    // another's template, and the paginator's aria-label needs it here.
                    t: function(key, fallback) {
                        var table = window.I18N || {};
                        var value = table[key];
                        return (typeof value === 'string' && value.length) ? value : fallback;
                    },
                    goToPage: function(pageNum) {
                        if (pageNum < 1 || pageNum > this.totalPages || pageNum === this.currentPage) {
                            return;
                        }
                        // URL-based navigation, so a page of a collection is linkable.
                        var query = this.$root.queryStr || '';
                        var sortFields = this.$root.sortFields || '';
                        redirectToSearchResult(query, pageNum, sortFields);
                    }
                }
            }
    );

    Vue.component(
            'hadith-details', {
                template: `
                    <div class="hadith-details">
                       <div class="meta-item"
                            v-for="item in visibleMetadataItems"
                            v-bind:key="item.key">
                          <div class="meta-icon"><i v-bind:class="item.icon" aria-hidden="true"></i></div>
                          <div>
                             <div class="meta-label">{{ item.label }}</div>
                             <div class="meta-text"
                                  v-bind:class="{link: item.clickable}"
                                  v-html="item.html"
                                  v-on:click="handleMetadataClick(item)"></div>
                          </div>
                       </div>
                       <button type="button"
                               class="hadith-details__mobile-toggle"
                               v-if="hasCollapsedMobileMetadata"
                               v-bind:aria-expanded="mobileExpanded ? 'true' : 'false'"
                               v-on:click="mobileExpanded = !mobileExpanded">
                          <span>{{ mobileExpanded ? t('js.showFewerDetails', 'Show fewer details') : t('js.showAllDetails', 'Show all details') }}</span>
                          <i class="fa"
                             v-bind:class="mobileExpanded ? 'fa-angle-up' : 'fa-angle-down'"
                             aria-hidden="true"></i>
                       </button>
                    </div>
                `,
                props: {
                    narration: {
                        type: Object,
                        required: true
                    },
                    hadithNumber: {
                        type: [Number, String],
                        default: null
                    }
                },
                data: function() {
                    return {
                        mobileExpanded: false,
                        mobileViewport: typeof window !== 'undefined' ? window.innerWidth <= 768 : false
                    };
                },
                computed: {
                    metadataItems: function() {
                        var items = [];
                        if (this.hadithNumber !== null && this.hadithNumber !== undefined && this.hadithNumber !== '') {
                            items.push({
                                key: 'hadith-number',
                                icon: 'fa fa-hashtag',
                                label: t('js.hadith', 'Hadith') + ' #',
                                html: this.escapeHtml(localeDigits(this.hadithNumber)),
                                clickable: false
                            });
                        }
                        if (this.isRealValue(this.narration.book)) {
                            items.push({
                                key: 'book',
                                icon: 'fa fa-book',
                                label: t('filter.book', 'Book'),
                                html: localeField(this.narration, 'book'),
                                clickable: true,
                                onClick: this.showSpecific.bind(this, this.narration, 'book')
                            });
                        }
                        if (this.isRealValue(this.narration.volume)) {
                            items.push({
                                key: 'volume',
                                icon: 'fa fa-layer-group',
                                label: t('filter.volume', 'Volume'),
                                html: localeField(this.narration, 'volume'),
                                clickable: true,
                                onClick: this.showSpecific.bind(this, this.narration, 'volume')
                            });
                        }
                        // Section is shown but not clickable, unlike the levels around
                        // it. It is not a level: within one book, volume and part, a
                        // section value maps to exactly one chapter - it is the chapter's
                        // number, and its values are bare integers that repeat across
                        // books ('1' appears 1,159 times). So it has nowhere of its own to
                        // go, and sending it to the chapter page would make two adjacent
                        // rows do the identical thing. It stays as citation data, read
                        // rather than followed.
                        if (this.isRealValue(this.narration.section)) {
                            items.push({
                                key: 'section',
                                icon: 'fa fa-bookmark',
                                label: t('filter.section', 'Section'),
                                html: localeField(this.narration, 'section'),
                                clickable: false
                            });
                        }
                        if (this.isRealValue(this.narration.part)) {
                            items.push({
                                key: 'part',
                                icon: 'fa fa-clone',
                                label: t('filter.part', 'Part'),
                                html: localeField(this.narration, 'part'),
                                clickable: true,
                                onClick: this.showSpecific.bind(this, this.narration, 'part')
                            });
                        }
                        if (this.isRealValue(this.narration.chapter)) {
                            items.push({
                                key: 'chapter',
                                icon: 'fa fa-heading',
                                label: t('filter.chapter', 'Chapter'),
                                html: localeField(this.narration, 'chapter'),
                                clickable: true,
                                onClick: this.showSpecific.bind(this, this.narration, 'chapter')
                            });
                        }
                        if (this.isRealValue(this.narration.source)) {
                            items.push({
                                key: 'source',
                                icon: 'fa fa-arrow-right-from-bracket',
                                label: t('js.source', 'Source'),
                                html: localeField(this.narration, 'source'),
                                clickable: false
                            });
                        }
                        if (this.isRealValue(this.narration.cited_from)) {
                            items.push({
                                key: 'cited_from',
                                icon: 'fa fa-quote-right',
                                label: t('js.citedFrom', 'Cited from'),
                                html: this.markedText(localeField(this.narration, 'cited_from')),
                                clickable: false
                            });
                        }
                        if (this.isRealValue(this.narration.edition)) {
                            items.push({
                                key: 'edition',
                                icon: 'fa fa-pen-to-square',
                                label: t('js.edition', 'Edition'),
                                html: this.escapeHtml('(' + this.narration.edition + ')'),
                                clickable: false
                            });
                        }
                        if (this.isRealValue(this.narration.publisher)) {
                            items.push({
                                key: 'publisher',
                                icon: 'fa fa-building',
                                label: t('js.publisher', 'Publisher'),
                                html: this.markedText(localeField(this.narration, 'publisher')) + this.editMark(),
                                clickable: false
                            });
                        }
                        return items;
                    },
                    visibleMetadataItems: function() {
                        if (!this.mobileViewport || this.mobileExpanded || this.metadataItems.length <= 2) {
                            return this.metadataItems;
                        }
                        return this.metadataItems.slice(0, 2);
                    },
                    hasCollapsedMobileMetadata: function() {
                        return this.mobileViewport && this.metadataItems.length > 2;
                    }
                },
                mounted: function() {
                    if (typeof window !== 'undefined') {
                        this._handleMobileViewportResize = this.handleViewportResize.bind(this);
                        window.addEventListener('resize', this._handleMobileViewportResize);
                        this.handleViewportResize();
                    }
                },
                beforeDestroy: function() {
                    if (typeof window !== 'undefined' && this._handleMobileViewportResize) {
                        window.removeEventListener('resize', this._handleMobileViewportResize);
                    }
                },
                methods: {
                    // Vue resolves a template call against the instance, not the window,
                    // so the component needs its own door to the catalogue.
                    t: function(key, fallback) {
                        return t(key, fallback);
                    },
                    isRealValue: function(val) {
                        if (!val) return false;
                        var s = String(val).replace(/<[^>]*>/g, '').trim().toLowerCase();
                        return s !== '' && s !== 'content';
                    },
                    // The asterisk after a publisher's name: publisher-edits.js opens it. The
                    // Arabic site shows no translation, so it has no changes to explain.
                    editMark: function() {
                        var edits = this.narration.publisher_edits;
                        if (!Array.isArray(edits) || !edits.length || window.I18N_LOCALE === 'ar') {
                            return '';
                        }
                        var attr = function(value) {
                            return String(value).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
                        };
                        return '<button type="button" class="edit-mark" aria-haspopup="dialog" aria-expanded="false" aria-label="'
                            + attr(t('js.publisherEdits.open', 'See what we changed in this translation'))
                            + '" data-edits="' + attr(JSON.stringify(edits)) + '">*</button>';
                    },
                    escapeHtml: function(value) {
                        var div = document.createElement('div');
                        div.textContent = value == null ? '' : String(value);
                        return div.innerHTML;
                    },
                    // A metadata value a search matched arrives with the matched words in
                    // <span class="highlight">, which QueryStringQueryResult overlays from the
                    // .text sub-field. Escaped whole, the markup showed as text ("li <span
                    // class=...>Ibn</span> Abi al-Hadid"); rendered raw, the value could carry
                    // any HTML. So: escape everything, then give back exactly the highlight
                    // pairs, and nothing else.
                    markedText: function(value) {
                        return this.escapeHtml(value).replace(
                            /&lt;span class="highlight"&gt;([\s\S]*?)&lt;\/span&gt;/g,
                            '<span class="highlight">$1</span>');
                    },
                    handleViewportResize: function() {
                        this.mobileViewport = window.innerWidth <= 768;
                        if (!this.mobileViewport) {
                            this.mobileExpanded = false;
                        }
                    },
                    handleMetadataClick: function(item) {
                        if (item && item.clickable && typeof item.onClick === 'function') {
                            item.onClick();
                        }
                    },
                    showBookBlurb: function(bookName) {
                        showBookBlurb(bookName)
                    },
                    showSpecific: function(narration, targetLevel) {
                        if (!narration || !narration.book) {
                            return;
                        }
                        var selections = {
                            book: strip(narration.book).trim(),
                            volume: '',
                            part: '',
                            section: '',
                            chapter: ''
                        };
                        if (targetLevel === 'volume' || targetLevel === 'part' || targetLevel === 'section' || targetLevel === 'chapter') {
                            selections.volume = strip(String(narration.volume || '')).replace(/^Volume\s+/i, '').trim();
                        }
                        if (targetLevel === 'part' || targetLevel === 'section' || targetLevel === 'chapter') {
                            selections.part = strip(narration.part || '').trim();
                        }
                        if (targetLevel === 'section') {
                            selections.section = strip(narration.section || '').trim();
                        }
                        if (targetLevel === 'chapter') {
                            selections.chapter = strip(narration.chapter || '').trim();
                        }
                        function runSearch() {
                            var query = buildQueryFromFilters(selections);
                            var sortFields = buildSortFields(selections);
                            redirectToSearchResult(query, 1, sortFields);
                        }

                        // Book, volume, part and chapter each have a page of their own, so
                        // the metadata row goes there rather than to a scoped search: it is
                        // a real URL, it carries the same cards, and it is the page a reader
                        // would have found from Google. Section is the one level with no
                        // page, so it keeps the search it always ran.
                        if (['book', 'volume', 'part', 'chapter'].indexOf(targetLevel) < 0) {
                            runSearch();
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
                                    // The endpoint answers with the page's path; which
                                    // language of it the reader gets is this side's to
                                    // decide, and a card on the Arabic site sends them to
                                    // the Arabic book, volume, part or chapter.
                                    window.location.href = localeHref(data.url);
                                    return;
                                }
                                runSearch();
                            })
                            .catch(runSearch);
                    }
                }
            }
    );
