# NetLens

NetLens is a local Django web app that traces a public URL through HTTP redirects. Each hop shows the IP address used, the HTTPS certificate details, and how long it took to receive the response headers. It runs without accounts, a database, or third-party API keys.

For example, if a link redirects twice before returning a `404`, use the hop arrows to see which server issued each redirect and which path returned the error.

## Quick start

Clone the repository and choose either Docker or Python. Live checks require internet access.

```sh
git clone https://github.com/MahekJ24/NetLens.git
cd NetLens
```

### Docker

From the repository root, start Docker Engine or Docker Desktop and run:

```sh
docker compose up --build -d --wait
docker compose ps
```

Open [NetLens](http://127.0.0.1:8080/). Compose builds the local image and maps loopback port 8080 to Gunicorn on container port 8000. Health checks request the dashboard without contacting an external site. Run the first command again after changing code.

```sh
docker compose exec web python manage.py test
docker compose logs --tail=50 web
docker compose down
```

The last command removes the container and project network. The image remains available. No persistent volume or database is needed.

Alternatively, use Docker directly without Compose. Stop any running instance on port 8080 first.

```sh
docker build -t netlens .
docker run --rm -p 127.0.0.1:8080:8000 netlens
```

Open [NetLens on port 8080](http://127.0.0.1:8080/).

### Python

These commands use Python 3.12 and a POSIX shell.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m gunicorn --bind 127.0.0.1:8000 --timeout 50 netlens.wsgi:application
```

Open [NetLens on port 8000](http://127.0.0.1:8000/).

## Reading a report

Enter a URL such as `https://example.com` and select **Inspect**. NetLens defaults to HTTPS when the scheme is omitted. The final hop opens first. Use the arrows to review redirects. The Show buttons toggle individual sections without repeating requests or changing exports. The theme button switches between light and dark mode.

| Section | What it shows |
| --- | --- |
| DNS | Addresses returned by the system resolver and the IPv4 address selected for the connection |
| Certificate | Negotiated TLS version, certificate issuer, expiry date, and full days remaining for verified HTTPS connections |
| HTTP | Status code, server header, and content type when available |
| Timing | Time spent resolving DNS, connecting over TCP, setting up TLS, and waiting for HTTP response headers |

NetLens opens a new connection for each hop. Timings reflect the network of the machine or container running Django. DNS results may be cached. Measurement ends when the response headers arrive, before the page body downloads or a browser renders the page.

## Scope and privacy

- **Local use only.** Keep the app bound to localhost. Each inspection sends real GET requests to the destination. Only inspect sites you have permission to check.
- **Avoid sensitive URLs.** The local app receives the full input. It omits query strings and fragments from outbound requests at every hop, so links that depend on query parameters may behave differently. NetLens stores no inspection history.
- **Network limits.** NetLens supports HTTP on port 80 and HTTPS on port 443. It checks resolved addresses at each hop, rejects private destinations, and attempts only the first public IPv4 address. IPv6-only sites are unsupported.
- **Redirect limit.** Each inspection makes up to five requests to the target, including the initial request.

## Development

The [Django project](netlens/) contains settings, routing, and the WSGI entry point. The [view](inspector/views.py) handles form submissions and renders the [report template](inspector/templates/inspector/home.html). The [network probe](inspector/probe.py) handles URL validation, DNS resolution, TLS verification, HTTP requests, and timing.

Run the [tests](inspector/tests.py) from an activated Python environment or use the Docker image built above. The tests simulate network responses and require no external sites.

```sh
python manage.py test -v 2
```

```sh
docker run --rm netlens python manage.py test -v 2
```

## Optional infrastructure details

Select **Extra lookups** before inspecting to enrich the last validated host. The default inspection works without these services. Extra lookup time is excluded from the waterfall.

- RIPEstat receives the selected IPv4 address and returns routing information. NetLens shows the network prefix, announcing AS numbers and first AS holder. A possible host is a best-effort match against selected network names. CDN indicators suppress this estimate. Neither an AS holder nor a CDN identifies the origin with certainty.
- NetLens uses a bundled public suffix list and IANA's RDAP directory to find the registry for a registrable domain. The registry receives the domain. Registrar, dates, status and DNSSEC delegation data depend on registry coverage. Personal contacts are excluded.
- The configured resolver receives A, AAAA, CNAME and CAA queries for the host, MX, NS, TXT and SOA for the registrable domain (or host), and PTR for the selected IP. Each record type includes the queried name, result status, TTL in seconds and up to ten answers of 512 characters each.

For each hop, the report includes selected HTTP headers, cache indicators, and a TLS summary when verified. The certificate fingerprint is SHA-256 over the leaf certificate. The HTTP version is the one used for this request. CDN estimates use response headers. Missing data can mean an unsupported field, a failed lookup or an omitted header. HTTP header values are limited to 512 characters.

## Report formats · version 1.0

Use the download buttons below the final hop. All three files come from one snapshot without repeating requests. Filenames follow `netlens-YYYYMMDDTHHMMSSZ.ext` in UTC. Review paths, DNS text and response metadata before sharing. There is no report history.

| Format | Fixed layout |
| --- | --- |
| PDF | A4 portrait. Each hop starts on a new page with the timestamp, HTTP status, URL, timing waterfall and grouped details. The first page includes the measured total and any error. Missing fields are omitted. |
| CSV | UTF-8 with BOM, comma separator, one field per row. Columns in order are `schema_version,generated_utc,hop,url,section,field,value,unit`. Hop 0 contains report metadata. Requests start at 1. Missing values are empty. Potential formula values are prefixed with an apostrophe. |
| JSON | UTF-8 object with `schema_version`, `generated_utc`, `error`, `measured_ms`, `lookup_status` and an ordered `hops` array. Each hop contains `url`, `status`, `total_ms`, `phases` and `sections`. Missing scalar values are null. |

Each phase has a name, duration in milliseconds, percentage of its hop and starting percentage. The measured total sums completed hops only. Sections follow Connection, Server, Delivery and TLS, then optional Network, Registration and DNS groups on the last hop. Lookup status indicates whether enrichment was disabled, skipped or requested. Partial reports remain downloadable when at least one hop was recorded.
