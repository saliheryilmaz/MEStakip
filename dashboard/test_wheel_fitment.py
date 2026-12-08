from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from erp.models import StokKart


@override_settings(WHEEL_SIZE_API_KEY="test-only", CACHES={
    "default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"},
})
class WheelFitmentTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("catalog-user"))
        self.url = reverse("dashboard:wheel_fitment")

    @patch("dashboard.wheel_fitment.requests.get")
    def test_europe_only_and_axle_pair(self, get):
        product = StokKart.objects.create(stok_kodu="FRONT", aciklama="225/40R18 Touring",
                                             gercek_stok=4, fiyat2=3500)
        StokKart.objects.create(stok_kodu="EMPTY", aciklama="225/40R18 Empty", gercek_stok=0)
        StokKart.objects.create(stok_kodu="VAN", aciklama="225/40R18C", gercek_stok=8)
        rows = [
            [{"slug": "test", "name": "Test"}], [{"slug": "model", "name": "Model"}],
            [{"slug": 2020, "name": 2020}], [{"slug": "trim", "name": "Motor"}],
            [{"wheels": [{"is_stock": True, "front": {"tire": "225/40R18"},
                          "rear": {"tire": "245/35R18"}}, {"front": {"tire": "215/45R18"}}]}],
        ]
        get.side_effect = [Mock(status_code=200, **{"json.return_value": {"data": r}}) for r in rows]
        response = self.client.get(self.url, {"make": "test", "model": "model", "year": "2020",
                                              "modification": "trim", "region": "usdm"})
        for tire in ("225/40R18", "245/35R18", "215/45R18"):
            self.assertContains(response, tire)
        self.assertContains(response, reverse("erp:stok_detay", args=[product.pk]))
        self.assertContains(response, "4 adet · 1 stok kartı")
        self.assertNotContains(response, "225/40R18 Empty")
        self.assertContains(response, "Pozitif stok kaydı yok")
        self.assertContains(response, reverse("mesbul:index") + "?ebat=245/35R18")
        self.assertEqual(get.call_count, 5)
        for call in get.call_args_list:
            self.assertEqual(call.kwargs["params"]["region"], "eudm")
        self.assertEqual(get.call_args.kwargs["params"]["modification"], "trim")
        self.assertNotContains(response, "test-only")

    @override_settings(WHEEL_SIZE_API_KEY="")
    @patch("dashboard.wheel_fitment.requests.get")
    def test_missing_key(self, get):
        self.assertContains(self.client.get(self.url), "WHEEL_SIZE_API_KEY")
        get.assert_not_called()

    @patch("dashboard.wheel_fitment.requests.get")
    def test_quota_error(self, get):
        get.return_value.status_code = 429
        self.assertContains(self.client.get(self.url), "sorgu sınırına")
