# Frigate Custom Lab

Aplicație neoficială pentru Home Assistant pe amd64, bazată pe [Frigate 0.18.4](https://github.com/blakeblackshear/frigate/tree/v0.18.4). Versiunea de laborator permite măsurarea reîncercărilor de recunoaștere facială pe camere selectate.

[Adaugă depozitul în Home Assistant](https://my.home-assistant.io/redirect/supervisor_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fcaiuspoputa-debug%2Ffrigate-custom)

Alternativ, adaugă manual în Setări → Aplicații → Magazin → Depozite adresa de mai jos.

```text
https://github.com/caiuspoputa-debug/frigate-custom
```

Depozitul oferă patru aplicații.

- [Frigate Custom Autonomous](frigate_custom/DOCS.md) folosește configurația și galeria proprii, cu mod de probă și MQTT configurabil în modul activ.

- [Frigate Diagnostic Multi-Model](frigate_multi/DOCS.md) compară patru modele folosind exclusiv fluxul din Frigate Custom Lab.

- [Frigate Diagnostic](frigate_diagnostic/DOCS.md) compară Small și Large pe fluxul original, cu acces la media doar pentru citire. Nu are nevoie de Frigate Custom Lab.
- [Frigate Custom Lab](frigate_retry/DOCS.md) rulează o instanță izolată cu reîncercări configurabile.

Pentru testarea reîncercărilor instalează **Frigate Custom Lab (unofficial)**. Supervisor construiește local imaginea din Dockerfile. Pornirea este manuală. Citește [configurarea și diagnosticul](frigate_retry/DOCS.md) înainte de a adăuga o cameră.

## Limitele Frigate Custom Lab

Aplicația rulează o instanță separată și consumă CPU, RAM și spațiu local. MQTT activat este respins. Nu sunt montate directoarele media sau configurația Home Assistant. Nu se importă automat camere, înregistrări sau identități. Folosește doar Ingress și nu conecta instanța la automatizări de acces.

## Verificări

Rulează python test_retry.py cu Python 3.11+, PyYAML și Pydantic 2. Testele izolează metodele cu dependențe simulate. GitHub Actions verifică și construcția imaginii și importurile, fără acces la camere.

## Licențe

Modificări față de Frigate e0780014718b952771387a121e2efa1d3b6638d4. Sunt păstrate licențele MIT pentru [Frigate](frigate_retry/LICENSE-frigate) și [manifestul aplicației](frigate_retry/LICENSE-addons). Modelele se descarcă separat și pot avea alte condiții de utilizare.
