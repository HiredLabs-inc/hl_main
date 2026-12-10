from django.urls import path

from . import session_views, views

app_name = "bootcamp"

urlpatterns = [
    path(
        "staff/bootcamp/sessions/",
        session_views.session_list_view,
        name="sessions",
    ),
    path(
        "staff/bootcamp/sessions/new/",
        session_views.session_new_view,
        name="session_new",
    ),
    path(
        "staff/bootcamp/sessions/<int:pk>/",
        session_views.session_view,
        name="session",
    ),
    path(
        "staff/bootcamp/sessions/<int:pk>/seats/",
        session_views.give_seats_view,
        name="give_seats",
    ),
    path(
        "staff/bootcamp/sessions/<int:pk>/export/<str:what>.csv",
        session_views.export_view,
        name="export",
    ),
    path(
        "staff/bootcamp/sessions/<int:pk>/flyer/",
        session_views.flyer_view,
        name="flyer",
    ),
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
    path(
        "staff/bootcamp/enrollments/<int:enrollment_pk>/emails/pause/",
        views.pause_view,
        name="pause",
    ),
    path(
        "staff/bootcamp/enrollments/<int:enrollment_pk>/emails/send/",
        views.send_now_view,
        name="send_now",
    ),
    path("staff/bootcamp/forms/<int:pk>/send/", views.send_link_view, name="send_link"),
    path("staff/bootcamp/forms/<int:pk>/reopen/", views.reopen_view, name="reopen"),
    path(
        "staff/bootcamp/forms/<int:pk>/checked/",
        views.clear_flag_view,
        name="clear_flag",
    ),
]
