package com.rewayaat.service;

import com.rewayaat.core.QueryMode;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class HadithQueryServiceTest {

    private final HadithQueryService service = new HadithQueryService();

    @Test
    void strictModePreservesKeywordAndScopedBookFilter() {
        assertEquals(
                "anger AND book:\"Nahj al-Balāgha\"",
                service.enhanceQuery("anger book:\"Nahj al-Balāgha\"", QueryMode.SEARCH, true)
        );
    }

    @Test
    void permissiveModeOnlyFuzziesKeywordTerms() {
        assertEquals(
                "(anger^6 OR anger~1) book:\"Nahj al-Balāgha\"",
                service.enhanceQuery("anger book:\"Nahj al-Balāgha\"", QueryMode.SEARCH, false)
        );
    }

    @Test
    void preciseModeAcceptsCanonicalAndLegacyAliases() {
        // Moved here from HadithControllerMatchModeTest when the check moved out of the
        // controller: the REST endpoint and the MCP search_hadith tool both read a
        // match_mode, and "precise" has to mean the same thing to both.
        assertTrue(service.isPreciseMatchMode("precise"));
        assertTrue(service.isPreciseMatchMode("strict"));
        assertTrue(service.isPreciseMatchMode("exact"));
        assertTrue(service.isPreciseMatchMode("  PRECISE  "));
        assertFalse(service.isPreciseMatchMode("flexible"));
        assertFalse(service.isPreciseMatchMode("permissive"));
        assertFalse(service.isPreciseMatchMode(""));
        assertFalse(service.isPreciseMatchMode(null));
    }

    @Test
    void flexibleModeBoostsExactTokenBeforeFuzzyFallback() {
        assertEquals(
                "(ghadir^6 OR ghadir~1)",
                service.enhanceQuery("ghadir", QueryMode.SEARCH, false)
        );
    }

    /**
     * Arabic is never fuzzied in flexible mode; the article is the only thing that may differ.
     *
     * <p>An Arabic root is short and its neighbours are all real words, so one edit finds a
     * different word rather than the intended one: غدير matches 26 narrations and 2,143
     * with a single edit. The index already folds the variation a reader actually types -
     * diacritics, alef and teh marbuta - so there is nothing left for fuzziness to repair.
     */
    @Test
    void flexibleModeDoesNotFuzzyArabic() {
        for (String word : new String[]{"غدير", "الصلاة"}) {
            String query = service.enhanceQuery(word, QueryMode.SEARCH, false);
            assertTrue(query.startsWith("(" + word + " OR "), query);
            assertFalse(query.contains("~"), query);
        }
        assertEquals("غدير الصلاة", service.enhanceQuery("غدير الصلاة", QueryMode.SEARCH, false));
    }

    /** A Latin term beside an Arabic one keeps its own treatment. */
    @Test
    void aMixedQueryFuzziesOnlyTheLatinTerm() {
        assertEquals("(prayer^6 OR prayer~1) الصلاة",
                service.enhanceQuery("prayer الصلاة", QueryMode.SEARCH, false));
    }

    // Punctuation a reader pastes. Each of these built a query the parser refused, and a
    // refused query is a 500 on the search page, not an empty result.

    @Test
    void aColonEndingAnArabicWordIsText() {
        // «قَالَ:» ends a clause; it does not name a field, and «قال: AND إن» cannot parse
        assertEquals(
                "قال\\: AND إن AND كره",
                service.enhanceQuery("قَالَ: إِنَّ كَرِهَ", QueryMode.SEARCH, true)
        );
    }

    @Test
    void aSalutationAndItsPunctuationBothGo() {
        // the salutation is dropped, and the colon it leaves behind is not a search term
        assertEquals(
                "قال AND الصلاة",
                service.enhanceQuery("قال (ع): الصلاة", QueryMode.SEARCH, true)
        );
    }

    @Test
    void aFieldNameWithNoValueIsText() {
        assertEquals(
                "al-Kafi\\: AND the AND book",
                service.enhanceQuery("al-Kafi: the book", QueryMode.SEARCH, true)
        );
    }

    @Test
    void aBracketedSalutationIsDropped() {
        // «[ع]» is a salutation, never a range
        assertEquals(
                "عن AND قال",
                service.enhanceQuery("عن [ع] قال", QueryMode.SEARCH, true)
        );
    }

    @Test
    void bracketsThatAreNotASalutationStayAsText() {
        assertEquals(
                "عن AND \\[الكافي\\] AND قال",
                service.enhanceQuery("عن [الكافي] قال", QueryMode.SEARCH, true)
        );
    }

    @Test
    void theSalutationGoesInEveryFormTheCorpusWritesIt() {
        for (String form : new String[] {"(ع)", "[ع]", "(عليه السلام)", "عليه السلام",
                                         "( عليه السلام )", "صلى الله عليه وآله"}) {
            assertEquals("قال AND الصلاة",
                    service.enhanceQuery("قال " + form + " الصلاة", QueryMode.SEARCH, true),
                    form);
        }
    }

    @Test
    void aQueryThatIsOnlyASalutationKeepsIt() {
        assertEquals("عليه AND السلام",
                service.enhanceQuery("عليه السلام", QueryMode.SEARCH, true));
    }

    @Test
    void aTatweelOnItsOwnLeavesNoEmptyTerm() {
        // «ـ» is all diacritic; dropping it must not leave «AND  AND»
        assertEquals(
                "الصلاة AND خير",
                service.enhanceQuery("الصلاة ـ خير", QueryMode.SEARCH, true)
        );
    }

    @Test
    void anUnclosedQuoteIsText() {
        assertEquals(
                "ما AND معنى AND \\\"الصلاة",
                service.enhanceQuery("ما معنى \"الصلاة", QueryMode.SEARCH, true)
        );
    }

    @Test
    void unbalancedParenthesesAreText() {
        assertEquals(
                "قال AND \\(ع AND الصلاة",
                service.enhanceQuery("قال (ع الصلاة", QueryMode.SEARCH, true)
        );
    }

    @Test
    void aScopedFieldKeepsItsColon() {
        assertEquals(
                "book:\"Al-Kāfi\" AND الصلاة",
                service.enhanceQuery("book:\"Al-Kāfi\" الصلاة", QueryMode.SEARCH, true)
        );
    }

    @Test
    void theIdAliasStillWorks() {
        assertEquals(
                "_id:Al-Kafi-Volume-6-Kulayni\\:2356",
                service.enhanceQuery("id:Al-Kafi-Volume-6-Kulayni:2356", QueryMode.SEARCH, true)
        );
    }

    @Test
    void balancedParenthesesThatAreNotASalutationAreLeftAlone() {
        assertEquals(
                "قال AND (الكافي) AND الصلاة",
                service.enhanceQuery("قال (الكافي) الصلاة", QueryMode.SEARCH, true)
        );
    }

    @Test
    void aJoinedAbdIsSplitAsTheBooksPrintIt() {
        assertEquals("عبد AND الله AND بن AND سنان",
                service.enhanceQuery("عبدالله بن سنان", QueryMode.SEARCH, true));
        assertEquals("عبيد الله الحلبي", HadithQueryService.splitJoinedAbd("عبيدالله الحلبي"));
        // «العبدالي» is not the compound: only a word starting «عبد»/«عبيد» is split
        assertEquals("العبدالي", HadithQueryService.splitJoinedAbd("العبدالي"));
    }

    @Test
    void aPlainNameIsAlsoReadAsAPhrase() {
        assertEquals("Muhammad ibn Muslim", service.phraseOf("Muhammad ibn Muslim"));
        assertEquals("عبد الله بن سنان", service.phraseOf("عبدالله بن سنان"));
        assertEquals("محمد بن مسلم", service.phraseOf("مُحَمَّد بن مُسْلِم"));
    }

    @Test
    void anythingButPlainWordsHasNoPhrase() {
        assertEquals(null, service.phraseOf("Zurara"));
        assertEquals(null, service.phraseOf("\"Muhammad ibn Muslim\""));
        assertEquals(null, service.phraseOf("book:\"al-Kafi\" prayer"));
        assertEquals(null, service.phraseOf("prayer AND fasting"));
        assertEquals(null, service.phraseOf("pray*"));
    }

    /** Some books print «و أنا» apart and the index keeps the two words; readers type «وأنا». */
    @Test
    void aQuotedPhraseIsTriedWithItsWawJoinedAndApart() {
        String query = service.enhanceQuery("\"حسين مني وأنا من حسين\"", QueryMode.SEARCH, false);
        assertTrue(query.startsWith("(\"حسين مني وأنا من حسين\" OR "), query);
        assertTrue(query.contains("\"حسين مني و أنا من حسين\""), query);
        assertTrue(service.enhanceQuery("\"حسين مني و أنا من حسين\"", QueryMode.SEARCH, false)
                .contains("\"حسين مني وأنا من حسين\""));
    }

    /** «أما الحوادث الواقعة» is printed «وأما الحوادث الواقعة», one word in the index. */
    @Test
    void aQuotedPhraseIsTriedWithTheWawItWasQuotedWithout() {
        assertEquals("(\"أما الحوادث الواقعة\" OR \"وأما الحوادث الواقعة\"^0.05)",
                service.enhanceQuery("\"أما الحوادث الواقعة\"", QueryMode.SEARCH, false));
    }

    /** The book prints every salutation the query drops, so the phrase stretches over them all. */
    @Test
    void aQuotedPhraseStretchesOverEachSalutation() {
        for (String query : new String[]{
            "\"جبرئيل عليه السلام إلى محمد صلى الله عليه وآله سبعة\"", "\"جبرئيل (ع) إلى محمد (ص) سبعة\""}) {
            assertTrue(service.enhanceQuery(query, QueryMode.SEARCH, false)
                    .startsWith("(\"جبرئيل إلى محمد سبعة\"~7 OR "), query);
        }
        assertFalse(service.enhanceQuery("\"قال الصادق عليه السلام إن\"", QueryMode.SEARCH, false).contains("~"));
    }

    /** One word in quotes was quoted to get that word and no other. */
    @Test
    void oneQuotedWordStaysExactlyAsTyped() {
        assertEquals("\"الصبر\"", service.enhanceQuery("\"الصبر\"", QueryMode.SEARCH, false));
        assertEquals("\"والصبر\"", service.enhanceQuery("\"والصبر\"", QueryMode.SEARCH, false));
    }

    @Test
    void quotedEnglishAndQuotedFieldValuesAreLeftAlone() {
        assertEquals("\"fear of God\"", service.enhanceQuery("\"fear of God\"", QueryMode.SEARCH, false));
        assertEquals("book_ar:\"الكافي وغيره\"",
                service.enhanceQuery("book_ar:\"الكافي وغيره\"", QueryMode.SEARCH, false));
    }

    /** Fuzzied like a word, an operator was a syntax error and the search failed. */
    @Test
    void operatorsJoinTheTermsInFlexibleMode() {
        assertEquals("(prayer^6 OR prayer~1) AND (fasting^6 OR fasting~1)",
                service.enhanceQuery("prayer AND fasting", QueryMode.SEARCH, false));
        assertEquals("الصبر OR الشكر", service.enhanceQuery("الصبر OR الشكر", QueryMode.SEARCH, false));
        assertEquals("الصبر NOT الشكر", service.enhanceQuery("الصبر NOT الشكر", QueryMode.SEARCH, false));
    }

    @Test
    void preciseModeKeepsTheOperatorAndJoinsTheRestWithAnd() {
        assertEquals("prayer OR fasting", service.enhanceQuery("prayer OR fasting", QueryMode.SEARCH, true));
        assertEquals("prayer AND NOT fasting AND night",
                service.enhanceQuery("prayer NOT fasting night", QueryMode.SEARCH, true));
        assertEquals("prayer AND fasting", service.enhanceQuery("prayer AND fasting", QueryMode.SEARCH, true));
    }

    @Test
    void anOperatorWithNothingToJoinIsDropped() {
        for (String query : new String[]{"AND الصبر", "الصبر OR", "OR الصبر NOT", "الصبر AND NOT"}) {
            assertEquals("الصبر", service.enhanceQuery(query, QueryMode.SEARCH, false), query);
        }
        assertEquals("الصبر AND الشكر", service.enhanceQuery("الصبر AND OR الشكر", QueryMode.SEARCH, false));
    }

    @Test
    void aQuotedSalutationIsSearchedForWhenItIsAllThereIs() {
        assertTrue(service.enhanceQuery("\"عليه السلام\"", QueryMode.SEARCH, false).startsWith("(\"عليه السلام\""));
    }

    @Test
    void oneArabicWordIsAlsoTriedWithAndWithoutItsArticle() {
        String bare = service.enhanceQuery("صبر", QueryMode.SEARCH, false);
        assertTrue(bare.startsWith("(صبر OR الصبر^0.0001 OR "), bare);
        assertTrue(bare.contains(" OR بالصبر^") && bare.contains(" OR للصبر^"), bare);
        String defined = service.enhanceQuery("الصَّبر", QueryMode.SEARCH, false);
        assertTrue(defined.startsWith("(الصبر OR صبر^0.0001 OR "), defined);
    }

    /** A reader who quotes a word, or asks for precise matching, wants that word. */
    @Test
    void anExactWordStaysExact() {
        assertEquals("\"صبر\"", service.enhanceQuery("\"صبر\"", QueryMode.SEARCH, false));
        assertEquals("صبر", service.enhanceQuery("صبر", QueryMode.SEARCH, true));
        assertEquals("صبر", service.enhanceQuery("صبر", QueryMode.LOOKUP, false));
        assertEquals("صبر جميل", service.enhanceQuery("صبر جميل", QueryMode.SEARCH, false));
        assertEquals("+صبر", service.enhanceQuery("+صبر", QueryMode.SEARCH, false));
    }

    @Test
    void wordsThatOnlyLookLikeTheyHaveAnArticleAreLeftAlone() {
        for (String word : new String[]{"الله", "لله", "والله", "والد", "والده", "والدين"}) {
            assertEquals(word, service.enhanceQuery(word, QueryMode.SEARCH, false));
        }
        assertFalse(service.enhanceQuery("له", QueryMode.SEARCH, false).contains("الله"));
    }
}
