"""Optional, independent lookups for the last validated host."""

from concurrent.futures import ThreadPoolExecutor
import json
import ipaddress
import dns.resolver
import dns.exception
import requests
import tldextract

extract = tldextract.TLDExtract(cache_dir=None, suffix_list_urls=())
TYPES = "A AAAA CNAME MX NS TXT SOA CAA PTR".split()


def fetch(url, **params):
    with requests.get(
        url,
        params=params,
        timeout=2,
        stream=True,
        allow_redirects=False,
        headers={"Accept-Encoding": "identity"},
    ) as response:
        if response.status_code != 200:
            raise ValueError
        body = response.raw.read(1_000_001)
        if len(body) > 1_000_000:
            raise ValueError
        return json.loads(body)


def network(ip):
    base = "https://stat.ripe.net/data/"
    data = fetch(base + "network-info/data.json", resource=ip)["data"]
    result = {
        "prefix": data.get("prefix"),
        "asn": ", ".join("AS" + str(a) for a in data["asns"]) or None,
    }
    if data["asns"]:
        try:
            result["first_as_holder"] = fetch(
                base + "as-overview/data.json", resource="AS" + str(data["asns"][0])
            )["data"]["holder"]
        except (ValueError, KeyError, TypeError, requests.RequestException):
            pass
    return result


def registration(domain):
    tld = domain.split(".")[-1]
    services = fetch("https://data.iana.org/rdap/dns.json")["services"]
    base = next(
        url
        for names, urls in services
        if tld in names
        for url in urls
        if url.startswith("https://")
    )
    data = fetch(base.rstrip("/") + "/domain/" + domain)
    dates = {e["eventAction"]: e["eventDate"] for e in data.get("events", [])}
    registrar = next(
        (
            field[3]
            for entity in data.get("entities", [])
            if "registrar" in entity.get("roles", [])
            for field in entity.get("vcardArray", [None, []])[1]
            if field[0] == "fn"
        ),
        None,
    )
    return dict(
        registrar=registrar,
        registered=dates.get("registration"),
        expires=dates.get("expiration"),
        updated=dates.get("last changed"),
        status=", ".join(data.get("status", [])) or None,
        dnssec_signed=data.get("secureDNS", {}).get("delegationSigned"),
    )


def records(name, kind):
    try:
        answer = dns.resolver.resolve(name + ".", kind, lifetime=2, search=False)
        return dict(
            name=name,
            status="ok",
            ttl_seconds=answer.rrset.ttl,
            values=[r.to_text()[:512] for r in list(answer)[:10]],
        )
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
        status = "no answer"
    except dns.exception.DNSException:
        status = "unavailable"
    return dict(name=name, status=status, ttl_seconds=None, values=[])


def enrich(host, ip):
    domain = extract(host).top_domain_under_public_suffix or None
    info = {"domain": domain, "network": {}, "registration": {}, "dns": {}}
    with ThreadPoolExecutor(max_workers=11) as pool:
        jobs = {"network": pool.submit(network, ip)}
        if domain:
            jobs["registration"] = pool.submit(registration, domain)
        for kind in TYPES:
            name = (domain or host) if kind in ("MX", "NS", "TXT", "SOA") else host
            if kind == "PTR":
                name = ipaddress.ip_address(ip).reverse_pointer
            jobs[kind] = pool.submit(records, name, kind)
        for key, job in jobs.items():
            try:
                result = job.result()
            except Exception:
                # A malformed registry response or resolver outage must not lose the HTTP report.
                result = {}
            if key in TYPES:
                info["dns"][key] = result
            else:
                info[key] = result
    return info
