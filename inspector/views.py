from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from .probe import inspect_url
from .reports import snapshot, downloads


@require_http_methods(["GET", "POST"])
def home(request):
    context = {}
    if request.method == "POST":
        extended = request.POST.get("extended") == "on"
        hops, error = inspect_url(request.POST.get("url", "").strip())
        report = snapshot(hops, error, extended)
        context = dict(
            report=report,
            extended=extended,
            files=list(downloads(report)) if hops else [],
        )
    response = render(request, "inspector/home.html", context)
    response["Cache-Control"] = "no-store"
    return response
