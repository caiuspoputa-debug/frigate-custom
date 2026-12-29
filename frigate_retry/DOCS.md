# Configurarea laboratorului

La prima pornire deschide interfața prin Ingress. Folosește configurația proprie a aplicației. Nu copia fișierul complet din producție. Nu adăuga această instanță la integrarea Frigate. Evită detectoarele și acceleratoarele rezervate altor instanțe. Pornește cu o singură cameră la rezoluție mică și urmărește încărcarea sistemului. Oprește laboratorul dacă instanța principală pierde cadre.

Fragment pentru configurația Frigate. Înlocuiește numele generic camera_test cu cheia camerei definite local. Adaugă separat sursa video, detectorul și o galerie autorizată prin interfața laboratorului. Nu publica secrete sau imagini în depozit.

```yaml
mqtt:
  enabled: false
record:
  enabled: false
snapshots:
  enabled: false
face_recognition:
  enabled: true
  model_size: large
  arcface_openvino_cpu: true
  retry_diagnostics: true
  retry_cameras: [camera_test]
  retry_unknown_seconds: 1
  retry_known_seconds: 10
  save_attempts: 0
```

Intervalele sunt minime între inițierile suplimentare, fără garanție de timp real. Încercările native rapide rămân active până la limita de 12 clasificări sau 6 după etichetare. O persoană staționară încă urmărită poate primi o nouă încercare când fața devine vizibilă. Fiecare interval poate fi dezactivat cu 0. Implicit lista e goală și ambele intervale sunt zero. Pentru camerele selectate, numele curent trebuie să coincidă cu cel ponderat, iar scorul transmis intern este plafonat la scorul curent.

## Diagnostic

Caută FACE_DIAG în jurnal. probe numără încercările, gap_ms arată intervalul de la încercarea anterioară, iar classifications numără apelurile clasificatorului. locate_ms include pregătirea imaginii, classify_ms include alinierea și compararea, iar processing_ms include procesarea până la decizia internă. first_threshold_ms măsoară de la începutul urmăririi până la primul scor acceptat peste pragul configurat. Corectitudinea identității se verifică separat. peak_rss_mib și cpu_seconds descriu memoria maximă și timpul CPU cumulat al procesului. Aceste linii nu includ imagini sau nume.

ArcFace OpenVINO CPU FP32 este opțional și global pentru Large. Confirmă în jurnal mesajul ArcFace OpenVINO CPU FP32 active. La eroare de inițializare se revine la motorul standard. Pentru comparație setează arcface_openvino_cpu la false și repetă testul pe aceleași cadre.

Galeria de laborator și fișierele media din container se pot pierde la reconstruire. Nu folosi aplicația ca arhivă sau pentru a comanda accesul fizic.

## Galerie temporară pentru toate modelele

Opțional, setează lab_read_gallery la true în face_recognition pentru a încărca galeria în memorie din aplicația standard ccab4aaf-frigate prin portul intern 5000. Folosește numai într-o rețea locală de încredere. Citirea folosește exclusiv GET, fără redirectări. Nu include directorul train. Nu copiază fotografiile în fișiere. Evenimentele de laborator pot conține etichete de identificare în baza de date proprie. Verifică numărul de identități și mostre prin FACE_DIAG gallery. La eroare de încărcare, oprește testul și verifică sursa.

## Alegerea modelului în Frigate Custom Lab

Integrează câmpurile în blocul existent din configurația YAML a laboratorului. Nu dubla cheia face_recognition. Repornește numai laboratorul după schimbarea modelului. Nu modifica instanța de producție. Selectorul este global. Nu încarcă fișiere arbitrare.

```yaml
face_recognition:
  enabled: true
  lab_model: intel
  lab_read_gallery: true
  retry_diagnostics: true
  lab_yunet_width: 0
```

| lab_model | Avantaje | Limite |
|---|---|---|
| native | Păstrează alegerea existentă prin model_size. Valoare implicită. | Depinde de modelul configurat. |
| small | FaceNet nativ, scor Frigate și consum de timp mai mic decât Large în proba locală. | Alinierea cu repere adaugă timp. Verifică fețele laterale și necunoscute. |
| large | ArcFace nativ, suport opțional OpenVINO CPU și scor Frigate. | Cel mai lent pe procesorul testat. Un model mai mare nu garantează o primă alegere corectă. |
| sface | OpenCV SFace FP32, 128 componente, rapid cu reperele YuNet. | Necesită praguri proprii. Alinierea și orientarea pot schimba mult similaritatea. |
| intel | Intel face-reidentification-retail-0095 FP32, 256 componente, cel mai rapid clasificator în proba locală. | Necesită OpenVINO CPU, praguri proprii și validarea fețelor mici. Timpul de detecție se adaugă. |

lab_yunet_width limitează lățimea regiunii persoanei, 0 păstrează lățimea fără plafon suplimentar. În Frigate, YuNet primește de regulă regiunea persoanei. În diagnosticul Multi-Model primește cadrul complet. Nu transfera automat timpul sau lățimea optimă între cele două. Dacă detectorul furnizează deja atributul face, se folosesc repere locale în loc de YuNet.

Pentru intel și sface, FACE_DIAG raportează cos și margin. Fără ambele praguri lab_min_cosine și lab_min_margin, clasificatorul se abține de la etichetare. Sunt necesare cel puțin două identități. După calibrare, prima similaritate trebuie să atingă lab_min_cosine (0–1) și avantajul față de următoarea identitate să depășească lab_min_margin (0–2). Pragurile Frigate unknown_score și recognition_threshold se aplică suplimentar similarității brute. Aceasta nu este o probabilitate. Nu copia pragurile de la Small sau Large.

Pentru calibrare, separă trecerile folosite la reglaj de cele folosite la validare. Include persoane înscrise și necunoscute cu acordul lor, zi și seară, la repere de distanță măsurate. Numără identificările greșite, respingerile și fețele omise pe fiecare distanță. Compară mediana și percentila 90, inclusiv detecția. Nu folosi aceste rezultate de laborator pentru autorizarea accesului.

Modelele [SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) și [Intel 0095](https://github.com/openvinotoolkit/open_model_zoo/tree/master/models/intel/face-reidentification-retail-0095) se descarcă separat cu verificarea amprentelor. Vezi și [protocolul diagnosticului](https://github.com/caiuspoputa-debug/frigate-custom/blob/main/frigate_multi/DOCS.md).

## Intel 0095 cu reverificare

În blocul existent face_recognition setează lab_model la intel, lab_yunet_width la 640, lab_full_retry la true și retry_diagnostics la true. Adaugă camera în retry_cameras. Alege două praguri locale numai după calibrare. Fără ele testul măsoară ambele treceri fără să emită identități. Similaritatea brută nu poate fi convertită automat în scorul modelului nativ.

Cu YuNet și lab_full_retry activ, prima trecere folosește cadrul întreg la lățimea configurată. Se acceptă numai fețe cu centrul în zona persoanei urmărite. Intel primește mereu pixelii originali. Dacă lipsește o detecție sau scorurile sunt insuficiente, a doua trecere folosește același cadru complet la rezoluția detect, fără mărire artificială. Rezultatele trebuie să respecte și pragurile Frigate. Mai multe fețe eligibile în aceeași regiune, nume în conflict sau o suprapunere sub 50% duc la respingere. Dacă imaginea încape deja în lățimea aleasă, se face o singură trecere. Modul se aplică numai ramurii YuNet, fără atributul face furnizat de detectorul de obiecte.

FACE_DIAG route indică fast, full, native sau motivul respingerii. total_ms include ambele treceri dacă sunt necesare. Nu include încărcarea fluxului sau timpul de așteptare între cadre. MQTT rămâne blocat. Galeria prin lab_read_gallery și orice flux furnizat de o altă instanță depind de disponibilitatea ei.
