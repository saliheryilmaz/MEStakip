from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Cari


class CariEkstreTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("ekstre-personel"))
        self.cari = Cari.objects.create(cari_kodu="C1", dia_key="1", unvan="Test Cari")
        self.url = reverse("erp:cari_ekstre", args=[self.cari.pk])

    @patch("dia_integration.services.cari_hareket_service.DiaClient")
    @patch("dia_integration.services.cari_hareket_service.cari_ekstre_pdf_al")
    def test_selected_account_opens_locally_even_with_old_pdf_link(self, pdf, client):
        Cari.objects.create(cari_kodu="C2", dia_key="2", unvan="Diğer", rapor_ekstresi=[
            {"tarih": "2026-01-01", "fisno": "BASKA-FIS"}
        ])
        self.cari.rapor_ekstresi = [
            {"tarih": "2026-02-02", "fisno": "ODEME", "yerelalacak": "40"},
            {"tarih": "2026-02-01", "fisno": "SATIS", "yerelborc": "100"},
        ]
        self.cari.save()
        response = self.client.get(self.url, {"rapor_pdf": "1"})
        self.assertContains(response, "Hesap hareketleri")
        self.assertNotContains(response, "BASKA-FIS")
        self.assertEqual([h["belge"] for h in response.context["hareketler"]], ["SATIS", "ODEME"])
        self.assertEqual(response.context["borc_toplam"], 100)
        self.assertEqual(response.context["alacak_toplam"], 40)
        pdf.assert_not_called()
        client.assert_not_called()

    def test_missing_and_empty_statements_have_distinct_messages(self):
        self.assertContains(self.client.get(self.url), "henüz aktarılmamış")
        self.cari.rapor_ekstresi = []
        self.cari.save()
        self.assertContains(self.client.get(self.url), "hesap hareketi bulunmuyor")
