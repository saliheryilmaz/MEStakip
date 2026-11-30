"""SCF2440 lot numaralarının stok kartlarıyla eşleştirilmesi."""
from decimal import Decimal, InvalidOperation
import re

from django.db import transaction

from erp.models import StokKart, StokLot


def lotlari_aktar(rows):
    if not isinstance(rows, list):
        raise ValueError('DİA geçerli bir lot listesi döndürmedi.')

    with transaction.atomic():
        kartlar = dict(StokKart.objects.select_for_update().order_by('pk').values_list('stok_kodu', 'pk'))
        lotlar = {}
        gorulen = set()
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError('Geçersiz lot satırı.')
            kod = str(row.get('stokkodu') or '').strip()
            numara = str(row.get('numarasi') or '').strip()
            if not kod or not numara or len(numara) > 255:
                raise ValueError('Lot numarası veya stok kodu geçersiz.')
            if kod not in kartlar:
                raise ValueError('Rapordaki lot için eşleşen stok kartı bulunamadı.')
            yil = str(row.get('note') or '').strip()
            if not re.fullmatch(r'(19|20)[0-9]{2}', yil):
                yil = ''
            try:
                miktar = Decimal(str(row['miktar']))
            except (KeyError, InvalidOperation) as exc:
                raise ValueError('Lot miktarı okunamadı.') from exc
            if not miktar.is_finite():
                raise ValueError('Geçersiz lot miktarı.')
            anahtar = (kartlar[kod], numara)
            satir = (anahtar, row.get('_key'), row.get('_key_sis_depo'), yil, miktar)
            if satir in gorulen:
                continue
            gorulen.add(satir)
            if anahtar in lotlar:
                onceki = lotlar[anahtar]
                if onceki.uretim_yili != yil:
                    raise ValueError('Aynı lot için farklı üretim yılları bulundu.')
                onceki.miktar += miktar
            else:
                lotlar[anahtar] = StokLot(stok_id=kartlar[kod], numara=numara, uretim_yili=yil, miktar=miktar)
            fatura_key = str(row.get('_key_scf_faturaalis') or '').strip()
            if fatura_key.isdecimal() and int(fatura_key) > 0:
                faturalar = lotlar[anahtar].alis_fatura_anahtarlari
                if fatura_key not in faturalar:
                    faturalar.append(fatura_key)
        StokLot.objects.all().delete()
        StokLot.objects.bulk_create(lotlar.values(), batch_size=500)
    return len(lotlar)
