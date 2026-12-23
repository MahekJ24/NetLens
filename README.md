# NetLens

NetLens is a local Django web app that traces a public URL through HTTP redirects. Each hop shows the IP address used, the HTTPS certificate details, and how long it took to receive the response headers. It runs without accounts, a database, or third-party API keys.

For example, if a link redirects twice before returning a `404`, expand each hop to see which server issued each redirect and which path returned the error.

## Quick start

Clone the repository and choose either Docker or Python. Live checks require internet access.

```sh
git clone https://github.com/MahekJ24/NetLens.git
cd NetLens
```

### Docker

With Docker running, build the image and start the container.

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

Enter a URL such as `https://example.com` and select **Inspect**. NetLens defaults to HTTPS when the scheme is omitted. Expand a hop to see its details.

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
- **Redirect limit.** Each inspection makes up to five requests, including the initial request.

## Development

The [Django project](netlens/) contains settings, routing, and the WSGI entry point. The [view](inspector/views.py) handles form submissions and renders the [report template](inspector/templates/inspector/home.html). The [network probe](inspector/probe.py) handles URL validation, DNS resolution, TLS verification, HTTP requests, and timing.

Run the [tests](inspector/tests.py) from an activated Python environment or use the Docker image built above. The tests simulate network responses and require no external sites.

```sh
python manage.py test -v 2
```

```sh
docker run --rm netlens python manage.py test -v 2
```
