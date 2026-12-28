package com.rewayaat.service;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class NarratorDirectoryTest {

    @Test
    void theArticleAndTheMarksDoNotDecideWhereANameFiles() {
        assertEquals("hasan ibn ali", NarratorDirectory.sortKeyEn("al-Ḥasan ibn 'Alī"));
        assertEquals("abd allah", NarratorDirectory.sortKeyEn("'Abd Allāh"));
        assertEquals("ala ibn razin", NarratorDirectory.sortKeyEn("al-'Ala' ibn Razin"));
        assertEquals("ali ibn ribat", NarratorDirectory.sortKeyEn("Ali ibn Ribat"));
        assertEquals("", NarratorDirectory.sortKeyEn("أبو رافع"));
    }

    @Test
    void theSeatsOfTheHamzaFileTogether() {
        assertEquals("ابان بن تغلب", NarratorDirectory.sortKeyAr("أبان بن تغلب"));
        assertEquals("حسن بن محبوب", NarratorDirectory.sortKeyAr("الحسن بن محبوب"));
    }
}
