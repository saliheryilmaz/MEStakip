"""İş kaydı değişiklikleri için ortak HTTP yetki sınırı."""
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.utils.deprecation import MiddlewareMixin


# Bu ekranların bazıları GET isteğiyle de kayıt değiştirebilir.
ADMIN_SCREENS = frozenset("""
dashboard:transaction_sil dashboard:transaction_duzenle dashboard:siparis_duzenle
dashboard:siparis_sil dashboard:siparis_whatsapp dashboard:siparis_kontrol_edildi
dashboard:siparis_teslim_edildi dashboard:quotation_edit dashboard:garanti_belgesi_edit
dashboard:cikma_lastik_duzenle dashboard:cikma_lastik_sat dashboard:cikma_lastik_sil
dashboard:kategori_duzenle dashboard:kategori_sil dashboard:excel_dosya_sil
dashboard:filo_duzenle dashboard:filo_sil dashboard:filo_durum_degistir
dashboard:lastik_saklama_duzenle dashboard:lastik_saklama_sil dashboard:lastik_saklama_cikis
dashboard:lastik_saklama_cikma_aktar erp:fatura_sync mesbul:abonelik_yonetim
""".split())

# Yeni işlem uçları incelemeden yazma yetkisi kazanmaz.
CREATE_ROUTES = frozenset("""
dashboard:finance dashboard:yeni_lastik dashboard:kategoriler dashboard:cikma_lastikler
dashboard:save_garanti_belgesi dashboard:save_quotation dashboard:save_e_teklif
dashboard:filo_ekle dashboard:filo_excel_yukle dashboard:lastik_saklama_giris
dashboard:lastik_saklama_excel_yukle dashboard:lastik_depo_ekle dashboard:create_event
dashboard:malzeme_excel_upload dashboard:malzeme_excel_kaydet
erp:depo_fisi_istek erp:depo_fisi_kalem_ekle erp:tahsilat_profil mesbul:not_ekle
""".split())

# Kişisel hesap, bildirim ve sorgu işlemleri.
PERSONAL_OR_QUERY = frozenset("""
dashboard:login dashboard:logout dashboard:settings dashboard:security
dashboard:manager_assistant_query dashboard:clear_chat_history
dashboard:mark_notification_read dashboard:mark_all_notifications_read
dashboard:dismiss_notification dashboard:mark_notification_sent dashboard:snooze_notification
dashboard:lastik_mevsim_ai dashboard:expenses_3d_insights dashboard:get_oe_tire_data
dashboard:debug_excel_headers mesbul:sonuclar mesbul:uyelik_talep
""".split())


def can_manage_records(user):
    if not user.is_authenticated or not user.is_active:
        return False
    profile = getattr(user, 'userprofile', None)
    return profile.is_admin() if profile else user.is_superuser


class RecordPermissionMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        user = request.user
        role = getattr(getattr(user, 'userprofile', None), 'role', None)
        request.can_manage_records = can_manage_records(user)
        if request.can_manage_records:
            return
        if match.namespace == 'admin':
            if user.is_authenticated and match.url_name not in ('login', 'logout'):
                raise PermissionDenied
            return
        if match.namespace not in ('dashboard', 'erp', 'mesbul', 'dia_integration'):
            return
        if match.view_name in ADMIN_SCREENS:
            if not user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            raise PermissionDenied
        if request.method in ('GET', 'HEAD', 'OPTIONS'):
            return
        if request.method == 'POST':
            if match.view_name in PERSONAL_OR_QUERY:
                return
            if user.is_authenticated and role == 'yonetici' and match.view_name in CREATE_ROUTES:
                return
        raise PermissionDenied('Bu işlem için Admin yetkisi gerekir.')
