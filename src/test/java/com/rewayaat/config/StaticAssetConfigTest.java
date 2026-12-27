package com.rewayaat.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;

import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.junit.jupiter.api.Test;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

class StaticAssetConfigTest {

    private static final String FINGERPRINTED = "/js/hub-pages-2497a7769e4dc157e37de9aeb223406a.js";

    private final Filter filter =
            new StaticAssetConfig(new MockEnvironment()).fingerprintedAssetCacheFilter().getFilter();

    @Test
    void aFingerprintedFileIsKeptForAYear() throws Exception {
        assertThat(cacheControlWhen(response -> response.setStatus(200))).contains("immutable");
    }

    @Test
    void aMissingFingerprintedFileIsNeverStored() throws Exception {
        assertThat(cacheControlWhen(response -> response.sendError(404))).isEqualTo("no-store");
        assertThat(cacheControlWhen(response -> response.sendError(404, "gone"))).isEqualTo("no-store");
        assertThat(cacheControlWhen(response -> response.setStatus(503))).isEqualTo("no-store");
    }

    private String cacheControlWhen(Answer answer) throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", FINGERPRINTED);
        MockHttpServletResponse response = new MockHttpServletResponse();
        HttpServlet servlet = new HttpServlet() {
            @Override
            protected void service(HttpServletRequest req, HttpServletResponse res) throws IOException {
                answer.give(res);
            }
        };
        filter.doFilter(request, response, new MockFilterChain(servlet));
        return response.getHeader("Cache-Control");
    }

    private interface Answer {
        void give(HttpServletResponse response) throws IOException;
    }
}
