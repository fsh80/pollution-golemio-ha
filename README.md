# Golemio Prostředí pro Home Assistant

Integrace zobrazí stav ovzduší z nejbližší stanice ČHMÚ (přes [Golemio API](https://api.golemio.cz/docs/openapi/)) (rozhraní Air quality v2). Proč právě tato rozhraní: viz [docs/analyza.md](docs/analyza.md) (doporučeno Air quality v2, použito v integraci).

## Co získáte
- **Index kvality ovzduší** (1A = velmi dobrá až dobrá … 3B = zhoršená až špatná; 0 = neúplná data) s popisem, barvou a časem měření v atributech
- Senzory složek: NO₂, PM10, PM2.5, O₃, SO₂, CO… (podle toho, co stanice měří)
- Aktualizace každých 20 minut (data v API se stejně cachují 20 min)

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
