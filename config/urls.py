from django.urls import include, path
from planner.views import api_index

urlpatterns = [
    path("", api_index, name="api-index"),
    path("api/", include("planner.urls")),
]
