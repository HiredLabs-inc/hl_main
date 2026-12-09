from django.urls import path

from . import views

app_name = "bootcamp"

urlpatterns = [
    path("bootcamp/form/<str:token>/", views.form_view, name="form"),
    path(
        "bootcamp/partners/unsubscribe/<str:token>/",
        views.unsubscribe_view,
        name="unsubscribe",
    ),
    path(
        "staff/bootcamp/enrollments/<int:enrollment_pk>/forms/",
        views.request_form_view,
        name="request_form",
    ),
    path("staff/bootcamp/forms/<int:pk>/send/", views.send_link_view, name="send_link"),
    path("staff/bootcamp/forms/<int:pk>/reopen/", views.reopen_view, name="reopen"),
]
