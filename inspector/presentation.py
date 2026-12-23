"""Build display labels without changing the report export schema."""

from datetime import datetime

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


def display_hops(report):
    for hop in report["hops"]:
        groups, dns = [], []
        sections = hop["sections"]
        tls = sections["TLS"]
        life = None
        if tls["valid_from"] and tls["expires"]:
            start = datetime.fromisoformat(tls["valid_from"])
            end = datetime.fromisoformat(tls["expires"])
            now = datetime.fromisoformat(report["generated_utc"].replace("Z", "+00:00"))
            duration = max(1, (end - start).total_seconds())
            life = dict(
                start=start.date().isoformat(),
                end=end.date().isoformat(),
                days=round(duration / 86400),
                used=max(
                    0, min(100, round((now - start).total_seconds() * 100 / duration))
                ),
            )
        mismatch = None
        for name, fields in sections.items():
            if name.startswith("DNS "):
                answers = [v for k, v in fields.items() if k.startswith("answer_")]
                dns.append(dict(kind=name[4:], answers=answers, **fields))
                peer = sections["Connection"]["selected_ip"]
                if name == "DNS A" and answers and peer not in answers:
                    mismatch = peer
                continue
            rows = []
            for key, value in fields.items():
                label = LABELS.get(key, key.replace("_", " "))
                if isinstance(value, bool):
                    value = "✓ Yes" if value else "× No"
                rows.append((label[0].upper() + label[1:], value))
            groups.append((name, rows))
        ticks = [round((hop["total_ms"] or 0) * i / 4, 1) for i in (1, 2, 3)]
        yield dict(
            hop, ticks=ticks, groups=groups, dns=dns, life=life, mismatch=mismatch
        )
