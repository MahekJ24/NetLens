from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from .probe import inspect_url
from .reports import snapshot, downloads
from .presentation import display_hops


@require_http_methods(["GET", "POST"])
def home(request):
    context = {"controls": ["Timing", "Connection", "Server", "Delivery", "TLS"]}
    if request.method == "POST":
        extended = request.POST.get("extended") == "on"
        hops, error = inspect_url(request.POST.get("url", "").strip())
        report = snapshot(hops, error, extended)
        if report["lookup_status"] == "requested":
            context["controls"] += ["Network", "Registration", "DNS"]
        context.update(
            report=report,
            results=list(display_hops(report)),
            extended=extended,
            files=list(downloads(report)) if hops else [],
        )
    response = render(request, "inspector/home.html", context)
    response["Cache-Control"] = "no-store"
    return response
