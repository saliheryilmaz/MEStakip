"""Faturalanan depo fişlerinden ebat ve araç satış özeti."""
from collections import Counter, defaultdict

from dashboard.otel_plan import ebat
from erp.models import DepoFisi


def satis_ozetini_al(fis):
    ebatlar = Counter()
    for kalem in fis.kalemler.select_related('stok').all():
        olcu = ebat(kalem.stok.aciklama)
        if olcu:
            ebatlar[olcu] += kalem.adet
    return {'marka': fis.arac_marka, 'model': fis.arac_model, 'ebatlar': dict(ebatlar)}


def faturali_ebat_analizi():
    adetler = Counter()
    araclar = defaultdict(Counter)
    islemler = Counter()
    fisler = DepoFisi.objects.filter(durum='onaylandi').exclude(fatura_no='')
    for veri in fisler.values_list('satis_ozeti', flat=True).iterator():
        if not veri or not veri['ebatlar']:
            continue
        adetler.update(veri['ebatlar'])
        marka, model = (' '.join(veri[k].split()).casefold().replace('i\u0307', 'i') for k in ('marka', 'model'))
        if marka and model:
            araclar[marka, model].update(veri['ebatlar'])
            islemler[marka, model] += 1

    def sirala(sayilar):
        return sorted(sayilar.items(), key=lambda item: (-item[1], item[0]))

    return {
        'toplam': sum(adetler.values()),
        'ebatlar': sirala(adetler),
        'araclar': [
            {'ad': f'{marka.title()} {model.title()}', 'ebatlar': sirala(araclar[marka, model]), 'fis': adet}
            for (marka, model), adet in sirala(islemler)
        ],
    }
