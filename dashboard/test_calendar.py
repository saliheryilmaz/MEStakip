from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Event


class CalendarTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("planner")
        self.client.force_login(self.user)
        self.url = reverse("dashboard:calendar")

    def test_month_boundaries_week_start_and_personal_agenda(self):
        selected = date(2028, 1, 31)
        for owner, title in [(self.user, "Lastik değişimi"),
                             (get_user_model().objects.create_user("other"), "Başka kullanıcı")]:
            Event.objects.create(created_by=owner, title=title, date=selected, time="11:35")
        for mode in ("month", "week", "day"):
            response = self.client.get(self.url, {"view": mode, "date": selected.isoformat()})
            self.assertContains(response, "Lastik değişimi")
            self.assertNotContains(response, "Başka kullanıcı")
            if mode == "month":
                self.assertEqual(response.context["following"], date(2028, 2, 29))
            if mode != "day":
                self.assertEqual(response.context["days"][0]["date"].weekday(), 0)

    def test_manager_adds_event_and_sees_it_on_selected_day(self):
        profile = self.user.userprofile
        profile.role = "yonetici"
        profile.save()
        self.assertContains(self.client.get(self.url), 'id="event-form"')
        response = self.client.post(reverse("dashboard:create_event"), {
            "title": "Müşteriyi ara", "date": "2028-02-01", "time": "14:15",
            "reminders": ["15"], "type": "reminder",
        }, content_type="application/json")
        self.assertTrue(response.json()["success"])
        self.assertContains(self.client.get(self.url, {"view": "day", "date": "2028-02-01"}), "14:15")
