from django.test import Client, TestCase


class HealthEndpointTests(TestCase):
    def test_health_reports_database_connectivity(self):
        response = Client().get("/api/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "ok"})
