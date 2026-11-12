from django.urls import path
from .views import api

urlpatterns = [path("<str:resource>/<str:action>/", api, name="planner-api")]
