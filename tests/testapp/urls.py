from django.urls import path
from django.http import HttpResponse


def simple_view(request):
    return HttpResponse("ok")


def another_view(request, pk):
    return HttpResponse("ok")


urlpatterns = [
    path("simple/", simple_view, name="simple"),
    path("item/<int:pk>/", another_view, name="item-detail"),
]
