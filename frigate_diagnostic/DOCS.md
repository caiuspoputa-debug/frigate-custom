# Frigate Diagnostic (Single)

**0.18.4-5 · Home Assistant amd64 · pornire manuală**

Single compară **FaceNet Small** cu **ArcFace Large** pe aceeași față aliniată. Este util pentru a afla cât durează clasificarea și cât de des coincid alegerile. Pentru numele propus, dimensiunea feței sau Intel 0095 folosește Diagnostic Multi-Model.

**Sistem de referință** — mini-PC x86-64 cu **Intel Core i5-4250U**, cameră Hikvision, detecție configurată la 1280 × 720 px și 5 cadre/s. Aplicația citește imaginile serverului prin rețeaua internă Home Assistant.

## Configurare și pornire

1. Verifică dacă serverul Frigate ales rulează, camera are imagini și există persoane înscrise în galeria standard `/media/frigate/clips/faces`. Aplicația citește acest director fără să îl modifice.
2. În Home Assistant deschide **Configurare → Aplicații → Frigate → Informații** și copiază valoarea **Hostname** a serverului sursă. În **Frigate Diagnostic → Configurare** pune valoarea la `frigate_host`. Înlocuiește `frigate-exemplu` cu numele intern copiat și `camera_intrare` cu cheia de sub `cameras:` din configurația acelui server. Scrie doar numele gazdei, fără protocol, port, cale sau date de acces.

```yaml
frigate_host: frigate-exemplu
camera: camera_intrare
duration_minutes: 60
active_interval_ms: 1500
idle_seconds: 15
```

3. Salvează opțiunile. Pornește aplicația și așteaptă `LIVE READY`. Prima pornire necesită internet pentru modele. Durata sesiunii începe după pregătirea galeriei. Fiecare pornire creează o sesiune nouă.
4. Treci prin cadru la distanțe diferite. Notează ora și cine a trecut. Verifică dacă în `LIVE ACTIVE` cresc contoarele `frames` și `pairs`. La expirare apare `LIVE FINISHED`, iar la oprire manuală `LIVE STOPPED`.

| Opțiune | Interval acceptat | Efect |
| --- | --- | --- |
| `duration_minutes` | 1–1440 min | Durata măsurării |
| `active_interval_ms` | 500–60 000 ms | Intervalul țintă între verificări, cu captură la fiecare verificare când există un eveniment activ de persoană |
| `idle_seconds` | 1–600 s | Intervalul dintre capturi în lipsa unui astfel de eveniment |

Aplicația citește `events` și `latest.jpg` prin API-ul intern pe portul 5000. Ignoră imaginile identice consecutive și analizează cel mult două fețe pe cadru. O pereche reprezintă rezultatele celor două modele pentru o singură față. Aceeași persoană poate genera multe perechi.

## Citirea rezultatelor

`LIVE pair` afișează ora UTC, verdictul la 0,95, apoi scorul și timpul Small, urmate de scorul și timpul Large. Pentru o verificare rapidă este suficient jurnalul. Pentru analiză, deschide directorul de configurare al aplicației Frigate Diagnostic printr-un manager de fișiere cu acces la configurațiile aplicațiilor. Acesta apare în container ca `/config`. Acolo găsești două fișiere.

- `comparison-*.json` conține totalurile orare UTC pentru pragurile 0,90 și 0,95.
- `comparison-*.jsonl` apare la prima pereche. Fiecare rând conține `small_ms`, `large_ms`, scorurile, `same_candidate`, `at90`, `at95` și indicatori de iluminare. Rapoartele nu conțin fotografii sau nume.

| Verdict | Semnificație la pragul ales |
| --- | --- |
| `agree` | Ambele trec pragul și aleg același nume |
| `conflict` | Ambele trec pragul și aleg nume diferite |
| `small_only` sau `large_only` | Doar modelul indicat trece pragul |
| `neither` | Ambele rămân sub prag |

Două modele pot fi de acord și pot greși împreună. Un scor de 0,95 nu demonstrează o precizie de 95%. Modelele rulează în paralel, iar timpii includ calculul reprezentării feței și comparația cu galeria. Captura, detectarea și alinierea sunt excluse.

## Dacă lipsesc rezultatele

- **`LIVE RETRY` sau `LIVE issue`** — verifică gazda, camera și disponibilitatea API-ului. Dacă Frigate original este oprit, gazda implicită poate fi inaccesibilă. Nu porni încă o instanță care ar concura pentru Coral sau MQTT.
- **`frames` crește, `pairs` rămâne zero** — verifică vizibilitatea feței, iluminarea și dimensiunea în cadru. O persoană cu spatele poate declanșa o captură fără să ofere o față utilizabilă.
- **Apar cadre pierdute pe serverul principal** — mărește intervalul sau oprește diagnosticul.

Single nu publică MQTT și nu comandă yala. Automatizările serverului principal rămân active dacă nu le dezactivezi separat. Păstrează portul 5000 în rețeaua internă a aplicațiilor.
