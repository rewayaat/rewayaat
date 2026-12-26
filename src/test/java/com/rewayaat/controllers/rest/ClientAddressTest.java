package com.rewayaat.controllers.rest;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** Whose address the forms' limits count against, with and without Cloudflare in front. */
class ClientAddressTest {

    @Test
    void aReaderBehindCloudflareIsTheOneItNames() {
        assertEquals("203.0.113.9", address("172.71.10.4", "203.0.113.9"));
        assertEquals("2001:db8::9", address("131.0.75.255", "2001:db8::9"));
    }

    @Test
    void theHeaderIsIgnoredFromAnyoneElse() {
        assertEquals("198.51.100.7", address("198.51.100.7", "203.0.113.9"));
        assertEquals("131.0.76.0", address("131.0.76.0", "203.0.113.9"));
        assertEquals("2001:db8::1", address("2001:db8::1", "203.0.113.9"));
    }

    @Test
    void withoutTheHeaderTheRecordedAddressStands() {
        assertEquals("172.71.10.4", address("172.71.10.4", null));
    }

    private static String address(String recorded, String named) {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader("X-Forwarded-For", "192.0.2.1, " + recorded);
        if (named != null) {
            request.addHeader("CF-Connecting-IP", named);
        }
        return ContactController.clientAddress(request);
    }
}
