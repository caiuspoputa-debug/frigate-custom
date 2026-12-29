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

## Galerie temporară pentru Large

Opțional, setează lab_read_gallery la true în face_recognition pentru a încărca galeria în memorie din aplicația standard ccab4aaf-frigate prin portul intern 5000. Folosește numai într-o rețea locală de încredere. Citirea folosește exclusiv GET, fără redirectări. Nu include directorul train. Nu copiază fotografiile în fișiere. Evenimentele de laborator pot conține etichete de identificare în baza de date proprie. Verifică numărul de identități și mostre prin FACE_DIAG gallery. La eroare de încărcare, oprește testul și verifică sursa.
