# Analýza: Microclimate v2 vs. Air quality v2

Podklad: OpenAPI specifikace Golemio Output Gateway (`/docs/static/output-gateway/openapi.json`), stav k 16. 12. 2026. Autentizace u obou: hlavička `X-Access-Token`. Poznámka: z prostředí, kde integrace vznikala, nebyl přístup k živému API (bez klíče), proto je analýza založená na schématech a příkladech ve specifikaci, ne na živých datech.

| Kritérium | Air quality v2 (`/v2/airqualitystations`) | Microclimate v2 (`/v2/microclimate/*`) |
|---|---|---|
| Zdroj | Stanice ČHMÚ | Senzory městského mikroklimatu (vybrané lokality) |
| Nejbližší stanice | **Server-side**: `latlng` + `range` (třídění podle vzdálenosti) | Žádný prostorový filtr; `points` vrátí všechny body se `lat/lng`, vzdálenost se počítá u klienta |
| „Aktuální stav“ | **Jedním voláním** (GeoJSON, `measurement` = poslední hodnoty) | Tři volání (points → measurements s `from`), poslední hodnotu je třeba vybrat u klienta |
| Obsah | Hodinový index kvality ovzduší (1A–3B), složky NO2, PM10, PM2.5, O3, SO2, CO… s jednotkou; číselníky indexů (popis, barva) | Teplota vzduchu/povrchu, vlhkost a další veličiny dle bodu (`measures`) |
| Aktualizace / cache | `s-maxage=1200` (20 min) | `s-maxage=3600` (1 h) |
| Pokrytí | Praha, desítky stanic, jen aktivní (`active`) | Menší počet lokalit, často pilotní/časově omezené |
| Stabilita schématu | Jednoduché, stabilní | Měřené veličiny se liší bod od bodu |

## Doporučení

**Hlavní zdroj: Air quality v2.** Odpovídá zadání „stav prostředí v místě bydliště + nejbližší stanice“: nejbližší stanici umí vybrat samo API, jedno volání dá aktuální index i složky a data mají srozumitelný, normovaný význam (index 1A–3B s popisem a barvou).

**Microclimate v2 se v integraci nepoužívá** (možný budoucí doplněk): přidal by teplotu a další veličiny nejbližšího bodu, ale pokrytí je řídké a nejbližší bod může být kilometry daleko, proto není výchozí.

## Návrh entit
- `sensor` Index kvality ovzduší (stav např. `1B`, atributy: popis, barva, čas měření, všechny složky)
- `sensor` pro každou složku (µg/m³, device class PM10/PM2.5/NO2/O3/SO2/CO)

Aktualizace výchozí 20 min (cache API 1200 s), uživatelsky 15–240 min.
