from django.apps import AppConfig


class AlertsConfig(AppConfig):
    name = "apps.alerts"
    label = "alerts"

    def ready(self):
        from apps.alerts import receivers  # noqa: F401  (connects the signal receivers)
