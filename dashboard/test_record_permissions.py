from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import TransactionCategory, UserProfile


class RecordPermissionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('personel', is_staff=True)
        self.client.force_login(self.user)
        self.categories = reverse('dashboard:kategoriler')
        self.assertEqual(self.client.post(self.categories, {'kategori_adi': 'Servis'}).status_code, 302)
        self.category = TransactionCategory.objects.get(created_by=self.user, name='Servis')
        self.edit = reverse('dashboard:kategori_duzenle', args=[self.category.pk])
        self.delete = reverse('dashboard:kategori_sil', args=[self.category.pk])

    def test_manager_can_read_and_create_but_cannot_change_own_record(self):
        self.assertEqual(self.client.get(self.categories).status_code, 200)
        self.assertEqual(self.client.post(self.edit, {'kategori_adi': 'Başka'}).status_code, 403)
        for method in (self.client.get, self.client.post, self.client.delete):
            self.assertEqual(method(self.delete).status_code, 403)
        self.category.refresh_from_db()
        self.assertEqual(self.category.name, 'Servis')

    def test_other_write_entry_points_are_restricted(self):
        for name, args in [
            ('dashboard:update_quotation', [1]), ('dashboard:users', []),
            ('erp:depo_fisi_detay', [1]), ('erp:fatura_listesi', []),
            ('mesbul:not_sil', [1]), ('admin:auth_user_add', []),
        ]:
            with self.subTest(name=name):
                self.assertEqual(self.client.post(reverse(name, args=args)).status_code, 403)

    def test_role_change_takes_effect_in_current_session(self):
        UserProfile.objects.filter(user=self.user).update(role='admin')
        self.assertEqual(self.client.post(self.edit, {'kategori_adi': 'Atölye'}).status_code, 302)
        self.category.refresh_from_db()
        self.assertEqual(self.category.name, 'Atölye')
        self.assertEqual(self.client.post(self.delete).status_code, 302)
        self.assertFalse(TransactionCategory.objects.filter(pk=self.category.pk).exists())
