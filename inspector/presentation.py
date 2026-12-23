"""Build display labels without changing the report export schema."""

LABELS = {
    "selected_ip": "Selected IP",
    "resolved_addresses": "Resolved addresses",
    "http_version": "HTTP version",
    "likely_cdn": "Likely CDN",
    "hostname_verified": "Hostname verified",
    "valid_from": "Valid from",
    "days": "Full days remaining",
    "fingerprint_sha256": "SHA-256 fingerprint",
    "asn": "ASN",
    "first_as_holder": "Network operator",
    "possible_host": "Possible host",
    "dnssec_signed": "DNSSEC signed",
    "ttl_seconds": "TTL (seconds)",
    "Content-Length": "Content length (bytes)",
    "Age": "Cache age (seconds)",
}
TITLES = {
    "Delivery": "CDN & caching",
    "TLS": "TLS certificate",
    "Registration": "Domain registration",
    "Network": "Network provider",
}


def display_hops(report):
    for hop in report["hops"]:
        groups = []
        for name, fields in hop["sections"].items():
            rows = []
            for key, value in fields.items():
                if value is None:
                    continue
                label = LABELS.get(key, key.replace("_", " "))
                if isinstance(value, bool):
                    value = "Yes" if value else "No"
                rows.append((label[0].upper() + label[1:], value))
            groups.append((TITLES.get(name, name), rows))
        yield dict(hop, groups=groups)
