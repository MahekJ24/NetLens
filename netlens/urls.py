from django.urls import path
from inspector.views import home

urlpatterns = [path("", home, name="home")]
