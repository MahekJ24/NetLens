# NetLens | Local Django URL inspector

Paste a public URL to inspect DNS answers, TLS certificates, HTTP redirects and per-hop timings. Runs locally without accounts, a database or API keys.

    git clone https://github.com/MahekJ24/NetLens.git
    cd NetLens

Open the cloned NetLens folder in VS Code. Open a terminal there. Start Docker Desktop on your Mac.

## First deployment

    docker version
    docker build -t lens:1 .
    docker run -d --name lens -p 127.0.0.1:8080:8000 lens:1
    docker ps
    docker logs lens

Check that Docker version prints both client and server. Open http://127.0.0.1:8080 and try https://example.com. Try http://example.com to compare HTTP with HTTPS. A redirect depends on the site. A 404 still means a server answered.

## Understand the build

Read Dockerfile from top to bottom. FROM supplies Python and Linux. WORKDIR sets the current directory. ENV keeps Python output immediate and avoids bytecode files. COPY and RUN install dependencies before copying application code so source changes can reuse the dependency layer. USER switches to an unprivileged ID. EXPOSE documents the port. CMD starts Gunicorn which loads the application object from netlens/wsgi.py.

The final dot in build sends this folder as build context. The tag lens:1 names the image. Run creates a container from that image. Gunicorn listens on all container interfaces. The port mapping publishes it on your Mac's loopback interface only.

## Experiments

    docker exec lens python manage.py test -v 2
    docker exec lens id
    docker stop lens
    docker ps -a
    docker start lens

Refresh while stopped and again after starting. The image remains available. If port 8080 is busy, use 8081 on the left and a fresh container name. Check docker logs lens if startup fails.

Change the headline in inspector/templates/inspector/home.html. Refresh. The running container still has its original copy. Build a new image and compare both versions.

    docker build -t lens:2 .
    docker run -d --name lens2 -p 127.0.0.1:8081:8000 lens:2

Open http://127.0.0.1:8081. When finished, remove the two lab containers.

    docker rm -f lens lens2

## Optional Python-only run

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python manage.py test -v 2
    python -m gunicorn --bind 127.0.0.1:8000 --timeout 50 netlens.wsgi:application

## Scope

The netlens package contains Django settings, routing and WSGI. The inspector app handles form submissions and renders the report. Its probe.py module measures DNS, TCP, TLS setup (including context creation) and time from sending GET through receipt of headers. Each hop uses a new connection. No JavaScript runs and no page body is measured. The OS resolver can cache DNS. Results reflect the container's network. IPv6 addresses may appear but connections require public IPv4. Only the first IPv4 address is tried.

For personal localhost use only. Inspect trusted public sites you have permission to check. Requests reach the destination and may trigger actions. Never paste secrets. The local form receives the original URL, while outgoing requests omit queries and fragments, including on redirects. This can change routing. No database, background service, third-party lookup API or account is needed. Do not expose this server publicly.
