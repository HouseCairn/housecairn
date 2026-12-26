"""Web route of the logbook, under /h/<home_id>/ (docs/adr/0116)."""

from django.urls import path

from housecairn.logbook import views

app_name = "logbook"

urlpatterns = [
    path("logbook/", views.LogbookView.as_view(), name="make"),
]
