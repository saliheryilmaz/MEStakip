"""Wheel-Size Avrupa araç kataloğu."""
import hashlib
import json
import re

import requests
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET


from karsilastirma.views import yerel_stok_eslesmeleri


class CatalogError(Exception):
    pass


def catalog(resource, filters):
    if not settings.WHEEL_SIZE_API_KEY:
        raise CatalogError("Wheel-Size bağlantısı için sunucuda WHEEL_SIZE_API_KEY tanımlanmalı.")
    digest = hashlib.sha256(json.dumps(filters, sort_keys=True).encode()).hexdigest()
    cache_key = f"wheel-size:eudm:{resource}:{digest}"
    rows = cache.get(cache_key)
    if rows is not None:
        return rows
    try:
        response = requests.get(
            f"https://api.wheel-size.com/v2/{resource}/",
            params={**filters, "region": "eudm", "user_key": settings.WHEEL_SIZE_API_KEY},
            timeout=(3, 8), allow_redirects=False,
        )
        if response.status_code in (401, 403):
            raise CatalogError("Wheel-Size erişimi reddetti. API anahtarı ve abonelik yetkisini kontrol edin.")
        if response.status_code == 429:
            raise CatalogError("Wheel-Size sorgu sınırına ulaşıldı. Daha sonra tekrar deneyin.")
        response.raise_for_status()
        rows = response.json()["data"]
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError
    except (requests.RequestException, KeyError, ValueError, TypeError):
        raise CatalogError("Wheel-Size kataloğuna şu anda ulaşılamıyor. Tekrar deneyin.") from None
    cache.set(cache_key, rows, 3600)
    return rows


STEPS = (
    ("make", "Marka", "makes"), ("model", "Model", "models"),
    ("year", "Model yılı", "years"), ("modification", "Motor / versiyon", "modifications"),
)


def inventory_by_size(vehicles):
    sizes = {}
    for vehicle in vehicles:
        for pair in vehicle.get("wheels", []):
            for axle in ("front", "rear"):
                wheel = pair.get(axle) or {}
                tire = wheel.get("tire") or wheel.get("tire_full") or ""
                # Keep commercial suffixes and half-inch rims distinct.
                match = re.fullmatch(r"(\d{3})\s*/\s*(\d{2})\s*(Z?R)\s*(\d{2}(?:\.5)?)([A-Z]?)", tire.strip(), re.I)
                if not match:
                    continue
                width, profile, construction, rim, suffix = match.groups()
                size = f"{width}/{profile}{construction.upper()}{rim}{suffix.upper()}"
                if size in sizes:
                    continue
                products = yerel_stok_eslesmeleri(size, tam_ebat=True)
                sizes[size] = {"size": size, "products": products, "quantity": sum(p.adet for p in products)}
    return sorted(sizes.values(), key=lambda item: (-item["quantity"], item["size"]))


@login_required
@require_GET
def lookup(request):
    fields, selected, vehicles = [], {}, []
    error = ""
    try:
        for key, label, resource in STEPS:
            options = []
            for row in catalog(resource, selected):
                value = str(row["slug"])
                name = str(row.get("name") or value)
                if key == "modification":
                    generation = (row.get("generation") or {}).get("name")
                    if generation:
                        name = f"{name} · {generation}"
                options.append((value, name))
            if key == "year":
                options.sort(reverse=True)
            choice = request.GET.get(key, "")
            fields.append({"key": key, "label": label, "options": options, "choice": choice})
            if choice not in dict(options):
                break
            selected[key] = choice
        if "modification" in selected:
            vehicles = catalog("search/by_model", selected)
    except CatalogError as exc:
        error = str(exc)
    for key, label, _ in STEPS[len(fields):]:
        fields.append({"key": key, "label": label, "disabled": True})
    return render(request, "dashboard/wheel_fitment.html", {
        "inventory": inventory_by_size(vehicles),
        "fields": fields, "vehicles": vehicles, "error": error, "searched": "modification" in selected,
    })


@login_required
@require_GET
def get_oe_tire_data(request):
    """Eski ölçü hesaplayıcı için yalnızca tek anlamlı OE ölçüsünü döndür."""
    filters = {key: request.GET.get(key, "").strip() for key in ("make", "model", "year")}
    if not all(filters.values()) or not re.fullmatch(r"[0-9]{4}", filters["year"]):
        return JsonResponse({"error": "Marka, model ve yıl gereklidir."}, status=400)
    for key in ("generation", "modification"):
        if request.GET.get(key):
            filters[key] = request.GET[key]
    try:
        vehicles = catalog("search/by_model", filters)
    except CatalogError as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    if not vehicles:
        return JsonResponse({"error": "Avrupa kataloğunda kayıt bulunamadı."}, status=404)
    sizes = set()
    for vehicle in vehicles:
        for wheel in vehicle.get("wheels", []):
            if wheel.get("is_stock"):
                for axle in ("front", "rear"):
                    tire = (wheel.get(axle) or {}).get("tire")
                    if tire:
                        sizes.add(tire)
    if len(vehicles) != 1 or len(sizes) != 1:
        return JsonResponse({"error": "Araç Ebat Rehberi üzerinden versiyonu ve aks ölçülerini kontrol edin."}, status=409)
    tire = sizes.pop()
    match = re.fullmatch(r"(\d+)/(\d+)\s*R(\d+)", tire, re.I)
    if not match:
        return JsonResponse({"error": "Ölçü hesaplayıcı bu ebat biçimini desteklemiyor."}, status=422)
    width, profile, rim = map(int, match.groups())
    vehicle = vehicles[0]
    return JsonResponse({"success": True, "source": "wheel_size_api", "data": {
        "tire": tire, "width": width, "profile": profile, "rim": rim,
        "diameter": round(width * profile / 50 + rim * 25.4, 1),
        "vehicle": {"make": vehicle["make"]["name"], "model": vehicle["model"]["name"],
                    "year": filters["year"], "generation": (vehicle.get("generation") or {}).get("name", ""),
                    "trim": vehicle.get("trim"), "engine": (vehicle.get("engine") or {}).get("fuel", "")},
    }})
