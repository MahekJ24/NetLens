from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from .probe import inspect_url


@require_http_methods(["GET", "POST"])
def home(request):
    raw = request.POST.get("url", "").strip()
    hops, error = inspect_url(raw) if request.method == "POST" else ([], "")
    response = render(
        request, "inspector/home.html", dict(raw=raw, hops=hops, error=error)
    )
    response["Cache-Control"] = "no-store"
    return response
