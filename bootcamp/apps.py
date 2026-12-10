from django.apps import AppConfig


class BootcampConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "bootcamp"
    verbose_name = "Boot camp"

    def ready(self):
        from pipeline import services as pipeline_services

        from . import runner, services

        if services.status_rule not in pipeline_services.STATUS_RULES:
            pipeline_services.STATUS_RULES.append(services.status_rule)
        if runner.after_change not in pipeline_services.AFTER_CHANGE_HOOKS:
            pipeline_services.AFTER_CHANGE_HOOKS.append(runner.after_change)
