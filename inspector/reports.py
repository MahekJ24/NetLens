"""Versioned inspection snapshots and presentation-independent export formats."""

import base64
import csv
import io
import json
import textwrap
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from .enrichment import enrich

COLORS = ["#128579", "#376ec6", "#9653b8", "#c26c19"]


def sections(h):
    headers = h.get("headers", {})
    server = (headers.get("Server") or "").lower()
    cdn = None
    if headers.get("CF-Ray") or server == "cloudflare":
        cdn = "Cloudflare"
    elif (
        headers.get("X-Amz-Cf-Id") or "cloudfront" in (headers.get("Via") or "").lower()
    ):
        cdn = "Amazon CloudFront"
    elif headers.get("X-Vercel-Id"):
        cdn = "Vercel"
    return {
        "Connection": dict(
            selected_ip=h["peer"],
            resolved_addresses=", ".join(h["addresses"]),
            http_version=h.get("version"),
        ),
        "Server": {
            k: headers.get(k)
            for k in (
                "Server",
                "Content-Type",
                "Content-Length",
                "Content-Encoding",
                "Connection",
                "Last-Modified",
                "ETag",
            )
        },
        "Delivery": {
            "likely_cdn": cdn,
            **{
                k: headers.get(k)
                for k in (
                    "Cache-Control",
                    "Age",
                    "Expires",
                    "CF-Cache-Status",
                    "X-Cache",
                    "Via",
                )
            },
        },
        "TLS": {
            k: h.get(k)
            for k in (
                "hostname_verified",
                "protocol",
                "cipher",
                "issuer",
                "subject",
                "serial",
                "valid_from",
                "expires",
                "days",
                "fingerprint_sha256",
            )
        },
    }


def snapshot(hops, error, extended):
    report = dict(
        schema_version="1.0",
        generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        error=error or None,
        measured_ms=round(sum(h.get("total", 0) for h in hops), 1),
        lookup_status="skipped" if extended else "disabled",
        hops=[],
    )
    for h in hops:
        offset = 0
        phases = []
        for name, ms, pct in h.get("phases", []):
            phases.append(
                dict(name=name, ms=ms, percent=pct, start_percent=round(offset, 2))
            )
            offset += pct
        report["hops"].append(
            dict(
                url=h["scheme"] + "://" + h["host"] + h["path"],
                status=h.get("status"),
                total_ms=h.get("total"),
                phases=phases,
                sections=sections(h),
            )
        )
    if extended and hops and hops[-1]["peer"]:
        target = hops[-1]
        data = enrich(target["host"], target["peer"])
        report["lookup_status"] = "requested"
        groups = report["hops"][-1]["sections"]
        network = data["network"]
        holder = network.get("first_as_holder")
        provider = None
        if holder and not groups["Delivery"]["likely_cdn"]:
            for key, label in [
                ("amazon", "AWS"),
                ("digitalocean", "DigitalOcean"),
                ("hetzner", "Hetzner"),
                ("ovh", "OVHcloud"),
                ("linode", "Linode"),
            ]:
                if key in holder.lower():
                    provider = label
                    break
        groups["Network"] = {
            k: network.get(k) for k in ("prefix", "asn", "first_as_holder")
        }
        groups["Network"]["possible_host"] = provider
        groups["Registration"] = {
            "domain": data["domain"],
            **{
                k: data["registration"].get(k)
                for k in (
                    "registrar",
                    "registered",
                    "updated",
                    "expires",
                    "status",
                    "dnssec_signed",
                )
            },
        }
        for kind, row in data["dns"].items():
            groups["DNS " + kind] = {
                k: row.get(k) for k in ("name", "status", "ttl_seconds")
            }
            for i, value in enumerate(row.get("values", []), 1):
                groups["DNS " + kind]["answer_" + str(i)] = value
    return report


def fields(hop):
    for section, items in hop["sections"].items():
        for key, value in items.items():
            yield section, key, value


def csv_data(report):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(
        [
            "schema_version",
            "generated_utc",
            "hop",
            "url",
            "section",
            "field",
            "value",
            "unit",
        ]
    )

    def row(i, url, section, key, value, unit=""):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            value = "'" + value
        writer.writerow(
            [
                report["schema_version"],
                report["generated_utc"],
                i,
                url,
                section,
                key,
                value,
                unit,
            ]
        )

    for key in ("error", "lookup_status", "measured_ms"):
        row(0, "", "Report", key, report[key], "ms" if key == "measured_ms" else "")
    for i, h in enumerate(report["hops"], 1):

        def write(group, key, value, unit=""):
            row(i, h["url"], group, key, value, unit)

        write("HTTP", "status", h["status"])
        write("Timing", "total_ms", h["total_ms"], "ms")
        for phase in h["phases"]:
            write("Timing", phase["name"], phase["ms"], "ms")
            write("Share", phase["name"], phase["percent"], "%")
        for group, key, value in fields(h):
            write(
                group,
                key,
                value,
                {
                    "ttl_seconds": "s",
                    "Age": "s",
                    "days": "days",
                    "Content-Length": "bytes",
                }.get(key, ""),
            )
    return out.getvalue().encode("utf-8-sig")


def pdf_data(report):
    out = io.BytesIO()
    c = Canvas(out, pagesize=A4)
    c.setTitle("NetLens | URL inspection")
    y = 0

    def line(x, pos, value, size=10, color="#182f43", font="Helvetica"):
        c.setFont(font, size)
        c.setFillColor(color)
        c.drawString(x, pos, str(value))

    def page(index):
        nonlocal y
        if y:
            c.showPage()
        line(38, 786, "NetLens", 23, "#128579", "Helvetica-Bold")
        line(350, 789, report["generated_utc"] + "   /   HOP " + str(index), 10)
        line(
            38,
            29,
            "NETLENS   /   REPORT 1.0      •      Times in ms     /     Missing fields omitted     /     Provider estimates only",
            8,
        )
        line(530, 29, c.getPageNumber(), 9)
        y = 749

    def block(key, value):
        nonlocal y
        for j, part in enumerate(textwrap.wrap(str(value), 68) or ["-"]):
            if y < 59:
                page(i)
            line(38, y, key if not j else "", 9, "#456478")
            line(178, y, part, 9, "#182f43", "Courier")
            y -= 14

    for i, h in enumerate(report["hops"], 1):
        page(i)
        line(
            38,
            y,
            "HTTP "
            + str(h["status"] or "incomplete")
            + "     /     "
            + str(h["total_ms"] if h["total_ms"] is not None else "—")
            + " ms",
            16,
            font="Helvetica-Bold",
        )
        y -= 23
        block("URL", h["url"])
        if i == 1:
            block("Measured across hops", str(report["measured_ms"]) + " ms")
            block("Extra lookups", report["lookup_status"])
            if report["error"]:
                block("Inspection note", report["error"])
        y -= 8
        for phase, color in zip(h["phases"], COLORS):
            if y < 60:
                page(i)
            line(38, y, phase["name"], 9)
            c.setFillColor("#ebf1f5")
            c.rect(178, y, 300, 7, fill=1, stroke=0)
            c.setFillColor(color)
            c.rect(
                178 + 3 * phase["start_percent"],
                y,
                3 * phase["percent"],
                7,
                fill=1,
                stroke=0,
            )
            line(492, y, str(phase["ms"]) + " ms", 9)
            y -= 16
        last = None
        for group, key, value in fields(h):
            if value is None:
                continue
            if group != last or y < 62:
                if y < 95:
                    page(i)
                y -= 8
                line(38, y, group.upper(), 10, "#128579", "Helvetica-Bold")
                y -= 17
                last = group
            block(key.replace("_", " "), value)
    c.save()
    return out.getvalue()


def downloads(report):
    stamp = report["generated_utc"].replace(":", "").replace("-", "")
    for ext, mime, data in [
        ("json", "application/json", json.dumps(report, indent=2).encode()),
        ("csv", "text/csv", csv_data(report)),
        ("pdf", "application/pdf", pdf_data(report)),
    ]:
        yield dict(
            name="netlens-" + stamp + "." + ext,
            ext=ext.upper(),
            href="data:" + mime + ";base64," + base64.b64encode(data).decode(),
        )
