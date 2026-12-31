# Frigate Custom pentru Home Assistant

Trei aplicații pentru sisteme **amd64**, bazate pe Frigate 0.18.4. Fiecare se instalează și se pornește separat. Ai nevoie de Home Assistant cu magazin de aplicații și de o cameră care furnizează deja imagini în Frigate. Pentru Custom poți folosi și o configurație Frigate validă pregătită local.

> **Intel 0095 este în teste directe pe o cameră de acces.** În configurația testată, Intel poate declanșa prin Home Assistant o comandă reală a yalei. Large rulează doar pentru comparație. Testul continuă, iar precizia, distanța utilă și timpul până la deschidere sunt în curs de evaluare. La prima instalare, Custom are selectat profilul `preview`, cu MQTT oprit.

**[Notificări Android cu fotografie, zoom și LIVE în Home Assistant](frigate_custom/NOTIFICARI.md)** — ghid pentru Frigate Custom, cu pagina HTML, panoul YAML, testul pe un telefon și automatizarea completă.

## Ce aplicație aleg?

| Întrebarea ta | Aplicație și versiune | Sursa imaginilor | Ce obții |
| --- | --- | --- | --- |
| Small și Large aleg aceeași persoană? | [Frigate Diagnostic (Single)](frigate_diagnostic/DOCS.md) · 0.18.4-5 | Server Frigate configurabil | Scoruri, timpi de clasificare și acord între modele, fără nume |
| Ce model e mai rapid și ce fețe mici ratează YuNet la 640 px? | [Diagnostic Multi-Model](frigate_multi/DOCS.md) · 0.18.4-4 | Custom Autonomous pornit | Patru modele sau patru variante YuNet cu Intel, nume propuse și dimensiuni în pixeli |
| Cum rulez independent și verific fiecare decizie Intel? | [Custom Autonomous](frigate_custom/DOCS.md) · 0.18.4-10 | Camere directe sau go2rtc local | Frigate complet, reîncercări, MQTT și jurnal vizual în testul Intel |

## Pe ce sistem am testat?

| Componentă | Configurația de test |
| --- | --- |
| Server | Mini-PC cu **Intel Core i5-4250U**, platformă x86-64, Home Assistant și Coral USB. |
| Cameră | Hikvision. Fluxul de detecție este configurat la 1280 × 720 px și 5 cadre/s. |
| Detecție | Coral USB pentru persoane în Custom, YuNet pentru localizarea fețelor |
| Recunoaștere | Intel face-reidentification-retail-0095 prin OpenVINO pe CPU. ArcFace Large rulează separat pentru comparație. |

Aceste valori descriu testul local. Rezoluția este cea procesată de Frigate, iar camera poate avea un senzor cu rezoluție mai mare. Pentru a compara rezultate, notează și lumina, lățimea feței în pixeli și numărul de persoane înscrise. Cele două diagnostice externe citesc imagini de la un server existent și nu cer un Coral USB propriu.

## Instalare

1. În Home Assistant mergi la **Configurare → Aplicații → Instalează aplicația** (în engleză **Install app**). [Adaugă depozitul în Home Assistant](https://my.home-assistant.io/redirect/supervisor_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fcaiuspoputa-debug%2Ffrigate-custom) sau introdu manual `https://github.com/caiuspoputa-debug/frigate-custom` în meniul **⋮ → Depozite** (**Repositories**). Dacă aplicațiile lipsesc, alege **Check for updates**.
2. Instalează aplicația aleasă. Citește ghidul ei înainte de pornire. În exemple, înlocuiește `camera_intrare` cu cheia exactă din `cameras`.
3. Pentru măsurători comparabile, rulează un singur diagnostic extern la un moment dat. Custom poate funcționa singur.

## Prima probă, pas cu pas

1. Dacă ai deja Frigate original, începe cu **Frigate Diagnostic**. Dacă ai deja Custom și vrei să compari patru modele, alege **Multi-Model** cu `benchmark: four_models`. Pentru o instanță independentă începe cu **Custom** în `preview`. Instalează doar aplicația aleasă.
2. Deschide configurația Frigate și caută cheia aflată imediat sub `cameras:`. Dacă vezi `camera_intrare:`, scrie `camera_intrare` în opțiunile aplicației. Nu include semnul de la sfârșit sau prefixul `camera.` al entității Home Assistant.
3. Verifică imaginea live și galeria. În Frigate, deschide biblioteca de fețe, selectează numele și verifică fotografiile. Single și Multi citesc galeria standard din directorul media al Home Assistant. Custom folosește propria galerie după import. Verifică dacă sunt aceleași fotografii înainte de a compara rezultate.
4. Urmează ghidul aplicației din tabel. După pornire, în fila **Jurnal** (**Log**), caută `LIVE READY` pentru Single, `MULTI READY` pentru Multi sau `CUSTOM starting preview` pentru prima probă Custom. În Custom verifică și imaginea live.
5. Pentru o probă fără acționare, dezactivează mai întâi automatizările care comandă accesul. Treci prin cadru cu fața spre cameră, rămâi câteva secunde și notează ora. Verifică dacă apare o probă nouă. Repetă cu și fără ochelari. Ține separat imaginile folosite pentru înscriere și cele folosite pentru evaluare.

## Ce înseamnă un test sub 200 ms?

Single cronometrează clasificarea. Multi adaugă detectarea și alinierea în `total_ms`. În Custom, o autorizare Intel cere două cadre distincte. Măsoară separat timpul până la confirmare și până la impulsul releului. O singură probă sub 200 ms nu garantează deschiderea în 200 ms.

**Cele două diagnostice externe nu publică MQTT.** Instanța principală poate continua să comande yala în timpul testului. Pentru o probă fără deschidere, verifică în prealabil că automatizările de acces sunt dezactivate. Nu folosi simultan două instanțe cu același Coral USB sau același client MQTT.

Recunoașterea poate greși. Sistemul nu are protecție validată împotriva fotografiilor sau înregistrărilor. Păstrează local configurațiile, imaginile, jurnalele, rapoartele și datele de acces.
