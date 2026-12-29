# Frigate Diagnostic Multi-Model

**0.18.4-4 · Home Assistant amd64 · pornire manuală**

Alege între două teste. `four_models` compară patru modele care propun un nume pentru aceeași față. `yunet_intel` păstrează Intel 0095 și schimbă metoda prin care YuNet găsește fața. Astfel poți vedea separat efectul rezoluției și al modelului.

> Aplicația nu publică MQTT și nu comandă yala. **Custom Autonomous poate comanda yala în paralel**, inclusiv în testul direct cu Intel. Dacă dorești o probă fără impuls, verifică separat automatizările de acces.

**Sistem de referință** — mini-PC x86-64 cu **Intel Core i5-4250U**, cameră Hikvision, detecție configurată la 1280 × 720 px și 5 cadre/s. Intervalul de eșantionare al diagnosticului este separat de frecvența camerei.

## Pregătirea unei sesiuni

1. Verifică imaginea în Custom Autonomous. Aplicația folosește o adresă internă fixă pentru Custom Autonomous instalat din același depozit, pe portul 5000. O instalare din alt depozit poate avea alt nume intern. Nu există un câmp de configurare pentru schimbarea sursei în această versiune. Serverul Frigate original poate rămâne oprit.
2. Verifică dacă sunt înscrise cel puțin două persoane în `/media/frigate/clips/faces` din Home Assistant. Multi citește galeria standard, ignoră `train` și calculează reprezentările pentru fiecare model. Custom folosește o copie privată. Dacă ai schimbat înscrierile după import, compară conținutul galeriilor înainte de a interpreta diferențele de nume.
3. În **Configurare**, înlocuiește `camera_test` cu cheia reală din Custom. Exemplul rulează două ore, cu o cerere la trei secunde.

```yaml
benchmark: yunet_intel
camera: camera_intrare
duration_minutes: 120
active_seconds: 3
```

4. Salvează opțiunile și pornește aplicația. La prima rulare descarcă aproximativ 454 MB și verifică amprentele fișierelor. Urmărește `MULTI GALLERY` și `MULTI READY`. Cronometrul începe după pregătire.
5. Pentru celălalt test, schimbă doar `benchmark` în `four_models` și pornește o sesiune nouă. Păstrează camera, traseul și condițiile de lumină cât mai apropiate.

`duration_minutes` acceptă 5–1440 de minute, iar `active_seconds` 2–60 de secunde. Capturile continuă chiar fără evenimente de persoană. `idle_seconds` este ignorat. O trecere mai scurtă decât intervalul de captură poate lipsi complet din raport.

### Cum știi că prima probă a reușit?

În fila **Jurnal** caută `MULTI source Custom Autonomous` pentru dimensiunea imaginii primite, apoi `MULTI GALLERY` și `MULTI READY`. Cu o față vizibilă așteaptă cel puțin două intervale de captură. Caută `YUNET sample` sau `MULTI sample`, în funcție de modul ales. Dacă vezi `MULTI fetch issue`, verifică fluxul live, cheia camerei și sursa internă. Dacă apare `Need at least two enrolled identities`, verifică galeria standard și fotografiile omise la import.

## Testul 1 · YuNet cu Intel 0095

În `yunet_intel` cele patru variante procesează același JPEG în ordine rotativă. Numai Intel clasifică fețele.

| Profil | Lățimea imaginii analizate de YuNet | Fire OpenCV |
| --- | --- | --- |
| `base` | Originală | 1 |
| `parallel` | Originală | 2 |
| `w896` | Maximum 896 px | 2 |
| `w640` | Maximum 640 px | 2 |

YuNet păstrează proporțiile, folosește pragul 0,7 și proiectează poziția feței și reperele în imaginea originală pentru aliniere. `box` conține poziția x, y, lățimea și înălțimea. `detect_ms` include redimensionarea. `total_ms` include și alinierea, calculul reprezentării și comparația.

| Câmp din sumar | Cum îl interpretezi față de `base` |
| --- | --- |
| `hits` | Dreptunghiurile se suprapun suficient, cu IoU de cel puțin 0,5 |
| `miss` | Profilul a ratat fața văzută de referință |
| `other_box` | Suprapunerea este sub 0,5, posibil altă față |
| `extra` | Doar profilul comparat a găsit o față |
| `disagree` | Numele diferă pentru fețe suprapuse |

Sumarul exclude duplicatele și calculează timpii pe `hits`. Verifică și `miss`, mai ales sub 40 px lățime. Un profil rapid poate rata fețele îndepărtate. Dacă toate variantele ratează aceeași față, doar filmarea sau observația independentă poate dezvălui ratarea. În Custom, verificarea la rezoluție integrală este condiționată. Testul de aici rulează toate variantele.

## Testul 2 · Patru modele

În `four_models` YuNet detectează fața o dată. Modelele rulează succesiv în ordine rotativă.

| Model | Aliniere | Rezultate de urmărit |
| --- | --- | --- |
| FaceNet Small | Frigate | Scor nativ și timp |
| ArcFace Large | Frigate | Scor nativ și timp |
| OpenCV SFace | Cinci repere YuNet pe cadru | Cosinus și diferența față de locul doi |
| Intel 0095 | Cinci repere YuNet pe cadru | Cosinus și diferența față de locul doi |

`candidate` este prima alegere chiar și pentru un necunoscut. `cos` măsoară similaritatea cu acea alegere, iar `margin` diferența față de a doua. `same_top` indică acordul între modele. Confirmă manual identitatea și evaluează separat fiecare model. Pragurile și scorurile nu sunt interschimbabile.

`ms` include alinierea și clasificarea. `total_ms` adaugă detecția comună și estimează costul fiecărui model rulat separat. Transferul, așteptarea cadrului și impulsul releului sunt excluse.

## Cum verifici rezultatele

- **Capturi** — `MULTI ACTIVE` arată intervalul recent `gap_ms`, cadrele înlocuite `dropped`, cererile ratate `missed` și erorile. Când procesarea întârzie, rămâne în așteptare doar ultimul cadru. Urmărește CPU, RAM și cadrele pierdute în Custom.
- **Fișiere** — în directorul de configurare al aplicației Multi-Model (`/config` în container), `multi-*.json` conține sumarul, iar `multi-*.jsonl` probele în UTC. Exclude rândurile `duplicate`. Protejează jurnalele și rapoartele care conțin nume. Rapoartele nu includ fotografii sau vectori faciali.
- **Distanță** — se analizează cea mai mare față eligibilă, de minimum 750 px². Grupează probele după lățime, de exemplu sub 40, 40–79 și cel puțin 80 px. În `four_models` poți folosi și `h`, `area`, `light` și `sharpness`. Pentru metri, marchează distanțe reale și păstrează același zoom.
- **Precizie și viteză** — treci pe rând prin cadru cu persoane înscrise și neînscrise. Notează orele, persoana și distanța. Pentru fiecare grup raportează numărul de probe, identificările corecte, confuziile, ratările, mediana și percentila 95 a timpilor. O propunere greșită în diagnostic nu dovedește o autorizare greșită în Custom.

## Surse

- [Frigate](https://github.com/blakeblackshear/frigate/tree/v0.18.4) și [modelele native](https://github.com/NickM-27/facenet-onnx/releases/tag/v1.0).
- [OpenCV SFace FP32](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) și [Intel 0095 FP32](https://github.com/openvinotoolkit/open_model_zoo/tree/master/models/intel/face-reidentification-retail-0095).

Modelele sunt descărcate separat și își păstrează licențele proprii.
