"""One public URL, one request per hop, no response bodies stored."""

import http.client
import hashlib
import ipaddress
import re
import socket
import ssl
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit, urljoin, quote


def parse(raw):
    if len(raw) > 2048 or re.search(r"[\x00-\x20\\\x7f]", raw):
        raise ValueError
    url = urlsplit(raw if "://" in raw else "https://" + raw)
    port = {"https": 443, "http": 80}.get(url.scheme)
    if not port or url.port not in (None, port) or url.username is not None:
        raise ValueError
    host = (url.hostname or "").encode("idna").decode().lower()
    if not re.fullmatch(r"[a-z0-9.-]{1,253}", host) or "." not in host:
        raise ValueError
    return url, host, port


def resolve(host, port):
    addresses = list(
        dict.fromkeys(
            x[4][0]
            for x in socket.getaddrinfo(host + ".", port, type=socket.SOCK_STREAM)
        )
    )
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global or ip.is_multicast:
            raise ValueError
    # Pin the connection to a checked IPv4 address. Show both families.
    return addresses, next((ip for ip in addresses if ":" not in ip), None)


def inspect_url(raw):
    hops = []
    try:
        for i in range(5):
            url, host, port = parse(raw)
            start = time.monotonic()
            addresses, peer = resolve(host, port)
            dns = time.monotonic()
            hop = dict(
                host=host,
                scheme=url.scheme,
                path=url.path or "/",
                addresses=addresses,
                peer=peer,
            )
            hops.append(hop)
            if not peer:
                return hops, "A public IPv4 address is required."
            conn = http.client.HTTPConnection(host, port, timeout=4)
            try:
                conn.sock = socket.create_connection((peer, port), timeout=4)
                tcp = time.monotonic()
                if port == 443:
                    conn.sock = ssl.create_default_context().wrap_socket(
                        conn.sock, server_hostname=host
                    )
                    cert = conn.sock.getpeercert()
                    issuer = dict(pair for group in cert["issuer"] for pair in group)
                    expires = datetime.fromtimestamp(
                        ssl.cert_time_to_seconds(cert["notAfter"]), timezone.utc
                    )
                    hop.update(
                        protocol=conn.sock.version(),
                        issuer=issuer.get("organizationName")
                        or issuer.get("commonName"),
                        expires=expires.isoformat(),
                        valid_from=datetime.fromtimestamp(
                            ssl.cert_time_to_seconds(cert["notBefore"]), timezone.utc
                        ).isoformat(),
                        subject=dict(
                            pair for group in cert["subject"] for pair in group
                        ).get("commonName"),
                        serial=cert.get("serialNumber"),
                        fingerprint_sha256=hashlib.sha256(
                            conn.sock.getpeercert(binary_form=True)
                        ).hexdigest(),
                        cipher=conn.sock.cipher()[0],
                        hostname_verified=True,
                        days=(expires - datetime.now(timezone.utc)).days,
                    )
                ready = time.monotonic()
                path = quote(url.path or "/", safe="/%:@!$&'()*+,;=-._~")
                conn.request(
                    "GET",
                    path,
                    headers={"User-Agent": "NetLens/1.0", "Connection": "close"},
                )
                with conn.getresponse() as response:
                    end = time.monotonic()
                    location = response.getheader("Location")
                    hop.update(
                        status=response.status,
                        version={10: "HTTP/1.0", 11: "HTTP/1.1"}.get(response.version),
                        headers={
                            k: (response.getheader(k) or "")[:512].strip() or None
                            for k in (
                                "Server",
                                "Content-Type",
                                "Content-Length",
                                "Content-Encoding",
                                "Connection",
                                "Last-Modified",
                                "ETag",
                                "Cache-Control",
                                "Age",
                                "Expires",
                                "CF-Cache-Status",
                                "X-Cache",
                                "Via",
                                "CF-Ray",
                                "X-Amz-Cf-Id",
                                "X-Vercel-Id",
                            )
                        },
                    )
            finally:
                conn.close()
            total = end - start
            hop["total"] = round(total * 1000, 1)
            hop["phases"] = [
                (label, round(t * 1000, 1), round(100 * t / total, 2))
                for label, t in [
                    ("DNS", dns - start),
                    ("TCP", tcp - dns),
                    ("TLS setup", ready - tcp),
                    ("HTTP headers", end - ready),
                ]
            ]
            if hop["status"] not in (301, 302, 303, 307, 308) or not location:
                return hops, ""
            raw = urljoin(url.geturl(), location)
        return hops, "Stopped after five requests."
    except ValueError:
        return (
            hops,
            "Use a public HTTP or HTTPS domain with its standard port and no credentials. Private destinations are blocked.",
        )
    except ssl.SSLError:
        return hops, "TLS handshake or certificate verification failed."
    except socket.gaierror:
        return hops, "DNS lookup failed. Check the domain and your connection."
    except TimeoutError:
        return hops, "The connection timed out."
    except (OSError, http.client.HTTPException):
        return hops, "Unable to complete the HTTP request."
