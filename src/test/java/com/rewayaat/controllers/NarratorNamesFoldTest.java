package com.rewayaat.controllers;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** «Also named» shows each name once, however the books spelled or declined it. */
class NarratorNamesFoldTest {

    @Test
    void hamzaOnTheAlifIsOneName() {
        assertEquals(List.of("محمد بن أبي عمير"),
                NarratorPageController.distinctNames(List.of("محمد بن أبي عمير", "محمد بن ابي عمير")));
    }

    @Test
    void aKunyaInThreeCasesIsOneKunyaAndTheNominativeIsKept() {
        assertEquals(List.of("أبو أحمد"),
                NarratorPageController.distinctNames(List.of("أبا أحمد", "أبي أحمد", "أبو أحمد", "ابو احمد")));
    }

    @Test
    void aGenitiveInsideANasabIsNotAKunya() {
        // «ابن أبي عمير» and «ابن أبو عمير» would be different strings; only a kunya word not
        // after «بن» is folded, so the nasab keeps its own form and is not merged with a kunya.
        assertEquals(List.of("ابن أبي عمير", "أبو عمير"),
                NarratorPageController.distinctNames(List.of("ابن أبي عمير", "أبو عمير")));
    }

    @Test
    void persianLettersAndDiacriticsFold() {
        assertEquals(List.of("علي بن إبراهيم"),
                NarratorPageController.distinctNames(List.of("علي بن إبراهيم", "علی بن ابراهيم", "عليّ بن إبراهيم")));
    }
}
