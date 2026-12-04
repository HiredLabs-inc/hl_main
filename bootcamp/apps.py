from django.apps import AppConfig


class BootcampConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "bootcamp"
    verbose_name = "Boot camp"

    def ready(self):
        from pipeline import services as pipeline_services

        from . import services

        if services.status_rule not in pipeline_services.STATUS_RULES:
            pipeline_services.STATUS_RULES.append(services.status_rule)
