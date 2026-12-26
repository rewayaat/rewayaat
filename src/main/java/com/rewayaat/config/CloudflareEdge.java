package com.rewayaat.config;

import java.util.List;

/**
 * Tells whether a connection came from Cloudflare, so that the reader's address it reports can be
 * believed. The ranges are Cloudflare's published IPv4 list (cloudflare.com/ips-v4), the same list
 * k8s/ingress.yaml carries; the cluster is only reached over IPv4.
 */
public final class CloudflareEdge {

    /** The header in which Cloudflare names the reader. Anyone can send it. */
    public static final String READER_HEADER = "CF-Connecting-IP";

    private static final List<String> RANGES = List.of(
            "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
            "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
            "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
            "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22");

    private CloudflareEdge() {
    }

    /** True only for a dotted IPv4 address inside one of the ranges. */
    public static boolean contains(String address) {
        long value = toLong(address);
        return value >= 0 && RANGES.stream().anyMatch(range -> {
            int slash = range.indexOf('/');
            int shift = 32 - Integer.parseInt(range.substring(slash + 1));
            return value >> shift == toLong(range.substring(0, slash)) >> shift;
        });
    }

    private static long toLong(String address) {
        if (address == null || !address.matches("\\d{1,3}(\\.\\d{1,3}){3}")) {
            return -1;
        }
        long value = 0;
        for (String part : address.split("\\.")) {
            int octet = Integer.parseInt(part);
            if (octet > 255) {
                return -1;
            }
            value = value << 8 | octet;
        }
        return value;
    }
}
