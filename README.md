# Golemio Prostředí pro Home Assistant

Integrace zobrazí stav ovzduší z nejbližší stanice ČHMÚ (přes [Golemio API](https://api.golemio.cz/docs/openapi/)) (rozhraní Air quality v2). Proč právě tato rozhraní: viz [docs/analyza.md](docs/analyza.md) (doporučeno Air quality v2, použito v integraci).

## Co získáte
- **Index kvality ovzduší** (1A = velmi dobrá až dobrá … 3B = zhoršená až špatná; 0 = neúplná data) s popisem, barvou a časem měření v atributech
- Senzory složek: NO₂, PM10, PM2.5, O₃, SO₂, CO… (podle toho, co stanice měří)
- Aktualizace každých 20 minut (data v API se stejně cachují 20 min)

## Odkud se data berou
Řetězec zdrojů má tři články:
1. **ČHMÚ (Český hydrometeorologický ústav)** provozuje stanice, které měří znečištění ovzduší (NO₂, PM10, PM2.5, O₃, SO₂, CO…) a z naměřených hodnot počítá **hodinový index kvality ovzduší** (1A–5C, v integraci se zobrazuje tak, jak ho vrátí API).
2. **Golemio** je datová platforma hlavního města Prahy, kterou provozuje Operátor ICT. Měření stanic ČHMÚ přebírá a zpřístupňuje je v jednotném API (<https://api.golemio.cz>, Output Gateway).
3. **Tato integrace** se Golemia ptá přes REST API a výsledek ukazuje v Home Assistantu. Sama nic neměří ani nepočítá, jen předává hodnoty z API (index i složky).

Používané endpointy (všechny `GET`, hlavička `X-Access-Token`):

| Endpoint | K čemu |
|---|---|
| `/v2/airqualitystations?latlng=…&range=…` | stanice seřazené podle vzdálenosti od zadané polohy, včetně posledního měření (GeoJSON) |
| `/v2/airqualitystations/indextypes` | číselník indexu: popis (cs/en) a barva pro každý kód 1A–5C |
| `/v2/airqualitystations/componenttypes` | číselník složek: název a jednotka |

Podle analýzy v [docs/analyza.md](docs/analyza.md) je rozhraní Microclimate v2 pro tento účel méně vhodné (bez prostorového filtru, řidší pokrytí), a proto se nepoužívá.

**Aktuálnost dat:** hodnoty jsou hodinové. Odpovědi API mají cache 20 minut (`s-maxage=1200`), proto se integrace ve výchozím stavu ptá každých 20 minut a častější dotazy by nepřinesly nic nového. Čas poslední hodnoty je v atributu `naměřeno`. Data jsou ze stanic ČHMÚ a mohou být předběžná, nejde o ověřená měření.

## Jak systém funguje
```
Golemio API ──► GolemioClient (api.py) ──► AirQualityCoordinator (coordinator.py) ──► senzory (sensor.py)
 (data ČHMÚ)    HTTP dotazy, chyby           jeden periodický dotaz, sdílená data      index + jedna entita na složku
```
**1. Nastavení (config flow).** Po zadání API klíče a polohy (předvyplněna z Home Assistantu) se zavolá `/v2/airqualitystations` s parametrem `latlng`. API vrátí stanice seřazené podle vzdálenosti, integrace nabídne 10 nejbližších **aktivních** a nejbližší předvybere. Do konfigurace se uloží ID, název a souřadnice zvolené stanice a API klíč. Klíč je uložen jen v konfiguraci Home Assistantu, nikoli v repozitáři.

**2. Aktualizace (coordinator).** Při startu se jednou stáhnou číselníky (indexy a složky). Poté se každých 20 minut (nastavitelné 15–240 min) znovu zavolá API s malým okruhem kolem vybrané stanice (`range` 200 m, při nezdaru 3 km) a z odpovědi se vybere stanice podle uloženého ID. Z ní se vezme hodinový index, hodnoty složek, čas měření a městská část. Všechny entity čtou tato sdílená data, takže jedna stanice znamená jeden dotaz na cyklus.

**3. Entity (sensor).** Stavem hlavního senzoru je kód indexu (např. `1B`), popis a barva se doplní z číselníku. Pro každou složku, kterou stanice zrovna hlásí, vznikne vlastní senzor s jednotkou z číselníku a odpovídající device class (PM10, PM2.5, NO₂, O₃, SO₂, CO). Pokud stanice později začne hlásit novou složku, entita se přidá sama. Dočasně nehlášená složka je „nedostupná“.

**4. Chyby.** Neplatný klíč (HTTP 401/403) spustí v Home Assistantu výzvu k novému přihlášení. Ostatní chyby sítě nebo API jen označí entity za nedostupné a při dalším cyklu se zkusí znovu. Stanice, která zmizela z odpovědi, vyvolá chybu aktualizace, dokud se neobjeví nebo ji nezměníte v Konfigurovat.

## Instalace
**HACS:** HACS → ⋮ → Vlastní repozitáře → URL tohoto repozitáře, kategorie *Integrace* → Stáhnout → restart HA.
**Ručně:** zkopírujte složku `custom_components/golemio_environment` do `config/custom_components/` a restartujte HA.

## Získání API klíče
1. Otevřete <https://api.golemio.cz/api-keys/auth> a přihlaste se/registrujte.
2. Vygenerujte klíč (zdarma). Klíč se posílá v hlavičce `X-Access-Token`.

## Nastavení
Nastavení → Zařízení a služby → Přidat integraci → **Golemio Prostředí**.
1. Zadejte **API klíč**. Poloha je předvyplněna z nastavení HA (lze přepsat). **Interval aktualizace**: výchozí 20 min (API odpovědi cachuje 20 min, častější dotazy nepřinesou nová data), minimum 15 min.
2. Vyberte stanici ze seznamu 10 nejbližších aktivních (nejbližší je předvybraná, uvedena je vzdálenost).

**Změna později:** u integrace → Konfigurovat: interval, poloha a výběr stanice. Další stanici přidáte přidáním integrace znovu.

## Entity
Názvy a počet entit vychází z dat API:
- `Index kvality ovzduší` (stav 1A–3B; atributy: popis, barva, čas měření, městská část, hodnoty složek)
- jeden senzor pro každou složku, kterou stanice právě hlásí (např. NO₂, PM10, PM2.5, O₃, SO₂, CO). Název a jednotka pocházejí z číselníku API; nová složka se přidá automaticky.

## Příklad automatizace
```yaml
automation:
  - alias: "Špatné ovzduší"
    trigger:
      - platform: template
        value_template: "{{ states('sensor.kvalita_ovzdusi_praha_4_chodov_index_kvality_ovzdusi')[0] | int(0) >= 3 }}"
    action:
      - service: notify.notify
        data:
          message: "Kvalita ovzduší: {{ state_attr('sensor.kvalita_ovzdusi_praha_4_chodov_index_kvality_ovzdusi','popis') }}"
```
(název entity upravte podle své stanice)

## Řešení potíží
- *Neplatný API klíč*: zkontrolujte klíč, případně jeho aktivaci na Golemio portálu.
- *Žádná aktivní stanice*: Golemio pokrývá Prahu a okolí; mimo ni nejsou stanice k dispozici.
- Senzor „nedostupný“: stanice dočasně nehlásí složku, vrátí se s dalším měřením.
- Logy: `logger: logs: custom_components.golemio_environment: debug`.

## Stav a omezení
Verze 0.2.0. Volání API (nejbližší stanice, filtr `range`, číselníky, formát dat) byla ověřena proti živému API; samotná integrace zatím nebyla spuštěna v Home Assistantu, proto případné chyby nahlaste. Repozitář: https://github.com/fsh80/pollution-golemio-ha
