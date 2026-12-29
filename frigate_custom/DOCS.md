# Frigate Custom Autonomous

Aplicație separată bazată pe Frigate 0.18.4 pentru amd64. Nu apelează API-ul altui Frigate. Pornește manual și utilizează fluxurile directe sau go2rtc local din propria configurație. Are propriile fișiere de configurare, bază de date și stocare persistentă. Nu necesită alte aplicații de diagnostic.

## Migrare locală

1. Fă backup configurației originale. Instalează aplicația, încă oprită. Copiază numai config.yml sau config.yaml din directorul aplicației originale în directorul aplicației autonome. Nu muta fișierul. Poți folosi și numele original.yml. Nu publica parolele, adresele sau imaginile. La prima pornire copia devine original.yml. Configurațiile cu parole prin variabile de mediu, TLS, acceleratoare dedicate sau modele externe necesită și resursele locale respective.
2. Selectează mode preview, preview_camera cu cheia exactă a camerei și import_faces dacă ai dreptul să copiezi galeria. Fișierele înscrise în media/frigate/clips/faces se copiază o singură dată. Sunt excluse train și legăturile simbolice. Stocarea media sursă este montată numai pentru citire. Fotografiile și înregistrările noii instanțe rămân separat în /data/custom-media, accesibile în aplicație prin /media/frigate. Verifică spațiul și backupurile înainte să activezi înregistrarea. Nu se importă istoricul.
3. Preview păstrează detecția camerei selectate și configurația locală go2rtc. Verifică numărul de fluxuri suportate de cameră. Nu folosi în paralel un accelerator exclusiv. MQTT este blocat în preview. Notificările, ONVIF, înregistrările și snapshoturile acestei instanțe sunt dezactivate în previzualizare. Galeria și modelele procesate local nu depind de serviciul original. Descărcarea inițială a modelelor necesită internet.
4. Numai după verificarea fluxurilor, restaurării și automatizărilor, oprește sursa anterioară înainte de a activa același client MQTT. Mode active pornește din copia inițială cu toate camerele și setările originale de broker, cu modificările faciale descrise mai jos. Configurațiile de probă și active se salvează separat la schimbarea modului. Nu modifica fișierele în timp ce aplicația rulează. Nu publica simultan pe același prefix. Verifică separat porturile WebRTC și adresa din integrarea Home Assistant. URL-urile notificărilor trebuie testate cu evenimente noi. Pentru revenire oprește Custom înainte să repornești originalul. Nu șterge niciuna dintre aplicații.

## Recunoaștere

Intel 0095 CPU este ales la import. YuNet încearcă lățimea 640, apoi cadrul nativ la incertitudine. Rezultatele contradictorii se resping. Reîncercările pentru camera de test sunt la 1 și 10 secunde. În preview, 0,55 cosinus și 0,25 diferență între primii doi sunt valori experimentale folosite pentru măsurători. Nu sunt praguri validate de acces. În active nu se transferă aceste valori. Fără custom_min_cosine și custom_min_margin calibrate în configurația activă, Intel nu etichetează. Se aplică suplimentar pragurile Frigate. Câmpul score nu este un procent. Fluxul cu reverificare include model, cos, margin și route în mesajul de tip face. Nu activa o automatizare de acces pe baza vechilor procente.

Modelul se alege din face_recognition.custom_model. Small folosește FaceNet nativ și scor Frigate. Large folosește ArcFace și este mai lent pe CPU în proba inițială. SFace este rapid și necesită calibrare proprie. Intel 0095 a oferit cea mai mică latență de clasificare în probele inițiale și are nevoie de praguri proprii. native respectă model_size. custom_full_retry și custom_yunet_width controlează reverificarea pentru Intel și SFace cu YuNet. Verifică jurnalul CUSTOM și FACE_DIAG. Nu conecta rezultatele neverificate la controlul accesului.

## Handover cu Coral USB

În configurația Frigate, adaugă aceste câmpuri în secțiunea existentă `face_recognition`, înlocuind numele camerei.

```yaml
face_recognition:
  retry_cameras: [camera_test]
  retry_unknown_seconds: 1
  retry_known_seconds: 10
  retry_diagnostics: true
```

Seria inițială rămâne rapidă. Apoi, cât timp persoana este urmărită, intervalele minime sunt o secundă înainte de identificare și zece după identificare. Zero dezactivează reîncercările respective. Pe camerele selectate, numele curent trebuie să coincidă cu cel ponderat, iar scorul publicat este limitat la scorul curent. Intervalul releului se controlează separat în Home Assistant.

Pentru comparație folosește intrări `NATIVE_TEST` și `INTEL_TEST` cu același `sample`. Acestea provin din aceeași imagine a aceleiași persoane urmărite. Unele probe au o singură intrare. `face_px` indică lățimea și înălțimea decupajului în cadrul de detecție original, `area_px2` aria, iar `frame_px` rezoluția cadrului. Intel recalculează dimensiunile după redimensionare. La respingere, dimensiunea Intel poate descrie ultima față evaluată. 0x0 indică lipsa unei măsurători valide. Compară potrivirile corecte la aceeași rezoluție și orientare. Pixelii nu dau automat distanța în metri. `total_ms` măsoară procesarea locală, fără timpul de așteptare în coadă sau comanda releului. Numele rămân în jurnalele locale.

Modul handover încarcă toate camerele din original.yml și păstrează detectorul Coral USB, modelul facial nativ, pragurile și MQTT. Nu folosește profilul experimental active. Setează preview_camera pentru a limita comparația Intel la camera aleasă. Oprește mai întâi instanța care utilizează același Coral și client MQTT. La schimbarea modului se păstrează separat configurațiile existente. Nu edita fișierele când aplicația rulează.

Procesarea Intel este separată, cu cel mult o probă nouă pe secundă. Nu controlează accesul și nu publică rezultate. Consultă INTEL_TEST în jurnalele locale, care pot conține nume. Rezultatele native continuă prin traseul Frigate obișnuit. Configurează integrarea Home Assistant către noua instanță. La revenire oprește Custom înainte de pornirea instanței originale și restaurează URL-ul integrării. Nu se transferă istoricul sau baza de date a celeilalte instanțe.

## Intel principal în modul handover

Activează intel_primary în opțiunile aplicației numai după configurarea automatizării. Implicit este dezactivat. Profilul necesită model_size large pentru diagnostic și detectorul de persoane Coral. Funcționează numai pe preview_camera. Pentru această opțiune, singurele rezultate faciale MQTT de acces sunt cele Intel. Păstrează regulile de autorizare și temporizarea în Home Assistant.

YuNet caută fața la lățimea 640, apoi la rezoluție integrală dacă e nevoie. Pentru fiecare eveniment, două probe succesive distincte la cel mult 1,5 s distanță trebuie să indice același nume, cosinus de minimum 0,70 și diferență de minimum 0,35 la ambele probe. Se resping cadrele vechi. O lipsă a feței invalidează perechea. Reîncercările folosesc retry_unknown_seconds și retry_known_seconds, cu minimum 10 s după confirmare. Large compară asincron același decupaj, fără drept de publicare. Nu există protecție validată contra fotografiilor sau înregistrărilor. Testează cu persoane înscrise și neînscrise.

Pe tracked_object_update verifică type face, model intel_0095, confirmed true, frames 2, cos, margin, timestamp proaspăt, id, camera și name. score și cos reprezintă cel mai mic cosinus din pereche. Nu sunt procente. Oprește automatizarea înainte să schimbi profilul dacă nu ai verificat filtrarea.

În interfața Home Assistant deschide Jurnal facial. Imaginile de la poartă, decupajele și evaluările rămân în /data/face-review.sqlite, accesibil prin Ingress. Retenția este de șapte zile, cu maxim 512 MiB de imagini, întâi se elimină cele mai vechi. Nu se arhivează cadrele fără față utilizabilă. Mesajul transmis nu certifică deschiderea mecanică. Evaluările Corect și Greșit privesc decizia Intel și nu modifică galeria. Poți anula o evaluare. Nu expune interfața internă 5000 în rețea.
