# Frigate Custom Autonomous

**0.18.4-10 · Home Assistant amd64 · bazat pe Frigate 0.18.4**

## Actualizare și restaurare

Pentru instalările existente folosește **Actualizează** în pagina aplicației. Păstrează aplicația instalată și selectează crearea unei copii înainte de actualizare. În timpul repornirii, camerele și publicarea evenimentelor se întrerup temporar.

De la versiunea 0.18.4-10, Home Assistant descarcă imaginea din GitHub Container Registry. Copia aplicației păstrează opțiunile, configurația și datele proprii. Pentru restaurare pe un sistem nou este necesar accesul la imaginea aceleiași versiuni. Păstrează și o copie anterioară trecerii la GHCR pentru revenire.

> **Intel 0095 este în teste directe, cu yala activă pe camera selectată.** În acest test, Intel furnizează identitatea folosită de automatizarea de acces. Large rulează separat, doar pentru diagnostic. Nu poate confirma, bloca sau înlocui decizia Intel. Pragurile sunt experimentale. Precizia pentru necunoscuți, distanța utilă și atingerea constantă a țintei de 200 ms rămân de verificat.

Custom este o instanță Frigate autonomă. Citește camerele direct sau prin go2rtc local și își păstrează propria configurație, bază de date și galerie. Poate funcționa cu Frigate original și ambele diagnostice externe oprite.

## Înainte de instalare

Sistemul de test folosește un mini-PC x86-64 cu **Intel Core i5-4250U**, Coral USB și o cameră Hikvision. Frigate procesează fluxul de detecție la 1280 × 720 px și 5 cadre/s. Rezultatele pot diferi pe altă configurație.

Ai nevoie de Home Assistant cu magazin de aplicații și de un fișier Frigate valid, cu o cameră funcțională. Pentru prima verificare folosește `preview`. Dacă ai doar adresa camerei, pregătește mai întâi configurația Frigate. Fragmentele de mai jos completează un fișier existent.

| Unde introduci setările | Ce configurezi |
| --- | --- |
| Home Assistant → Configurare → Aplicații → Frigate Custom Autonomous → Configurare | Modul de lucru, camera aleasă, importul galeriei și opțiunea `intel_primary` |
| Fișierul YAML Frigate din directorul propriu al aplicației | Camere, fluxuri video, detector, MQTT și secțiunea `face_recognition` |
| Home Assistant → Configurare → Automatizări și scene | Cine poate primi acces, ce releu se comandă și intervalul minim dintre impulsuri |

## Ce am schimbat

- Am adăugat intervale configurabile pentru reluarea recunoașterii cât timp persoana rămâne în cadru.
- Am separat detecția persoanei pe Coral USB, localizarea feței cu YuNet și identificarea cu Intel 0095 prin OpenVINO pe CPU.
- Am introdus analiza la 640 px, reverificarea la rezoluție integrală când rezultatul e nesigur și confirmarea pe două cadre proaspete.
- Am păstrat evenimentele Frigate pentru notificări și am adăugat la mesajul facial informații despre model, confirmare și scoruri.
- Am adăugat un jurnal vizual local pentru verificarea deciziilor Intel și compararea cu Large.

## 1. Alege modul de lucru

| Opțiuni în aplicația Home Assistant | Ce se întâmplă |
| --- | --- |
| `mode: preview` | Profilul implicit pentru verificarea unei camere. MQTT, notificările, ONVIF, înregistrările și snapshoturile acestei instanțe sunt dezactivate. |
| `mode: handover` cu `intel_primary: false` | Preia configurația cu Coral USB și MQTT. Modelul nativ publică. Intel analizează cel mult o probă pe secundă pentru jurnalul tehnic `INTEL_TEST`. |
| `mode: handover` cu `intel_primary: true` | **Test direct.** Intel poate publica o confirmare facială pentru camera selectată. Large compară ulterior același decupaj. Jurnalul vizual este activ. |
| `mode: active` | Profil experimental separat, cu toate camerele și MQTT din configurația sursă. Folosește mecanismul `custom_model`. Evită acest profil pentru testul cu două confirmări. |

Opțiunea `preview_camera` alege camera pentru Intel și în `handover`. Restul camerelor din fișier rămân configurate. `intel_primary` este implicit `false`. Niciun profil nu instalează automatizarea Home Assistant a releului.

### Alegerea modelului în profilul experimental

În `active`, importul pornește cu Intel. Câmpul `face_recognition.custom_model` permite alegerea modelului. Cu `native`, valoarea `model_size` selectează modelul Frigate. Small folosește FaceNet, iar Large folosește ArcFace. Ambele păstrează scorurile native. SFace și Intel necesită calibrare separată. Un timp de clasificare mai mic trebuie evaluat împreună cu numărul de confuzii și de fețe ratate.

Pentru Intel și SFace, `custom_yunet_width` și `custom_full_retry` controlează lățimea de lucru și reverificarea la rezoluție integrală. În `active`, Intel are nevoie de `custom_min_cosine` și `custom_min_margin` calibrate pentru a atribui nume. Se aplică și pragurile Frigate. Verifică mesajele `CUSTOM` și `FACE_DIAG` înainte de a interpreta rezultatele.

## 2. Prima pornire și importul local

1. Instalează Custom și lasă-l oprit. Folosește un manager de fișiere care poate accesa configurațiile aplicațiilor. În directorul dedicat aplicației Custom (montat în container ca `/config`, separat de configurația generală Home Assistant) pune o singură copie a configurației originale, de preferat `original.yml`. La prima migrare este acceptat și un singur `config.yml` sau `config.yaml`, redenumit automat. Asigură local variabilele de mediu, certificatele, modelele externe și fluxurile necesare. Elimină dependențele de adresa serviciului Frigate anterior.
2. În fila **Configurare** a aplicației folosește profilul de previzualizare. Înlocuiește `camera_intrare` cu cheia exactă din `cameras`.

```yaml
mode: preview
preview_camera: camera_intrare
import_faces: true
intel_primary: false
```

3. Salvează opțiunile, pornește Custom, apoi deschide fila **Jurnal** și caută `CUSTOM starting preview`. Din **Informații → Deschide interfața web**, verifică imaginea live. Verifică și încărcarea modelelor și numărul de imagini importate în `CUSTOM enrolled images imported`. Prima descărcare necesită internet. Verifică numărul de conexiuni acceptate de cameră și disponibilitatea acceleratoarelor.
4. Cu `import_faces: true`, aplicația citește galeria standard din `/seed/frigate/clips/faces` doar dacă destinația lipsește. Omite `train` și legăturile simbolice. După import, adăugările și ștergerile din cele două galerii sunt independente.
5. Verifică spațiul disponibil. Custom folosește `/data/custom-media`, vizibil intern ca `/media/frigate`. Istoricul vechi și baza de date a originalului rămân separate.

### Cum adaugi fotografii în galeria Custom

În interfața Custom deschide biblioteca de fețe. Pentru o persoană nouă alege **Adaugă față**. Pentru o persoană înscrisă selectează numele din lista **Recunoașteri recente**, apoi **Încarcă imagine**. Verifică numele din fereastra de încărcare înainte de **Salvează**. Alege imagini clare, din unghiuri diferite, inclusiv cu și fără ochelari dacă este cazul. Verifică dacă numărul de imagini a crescut. Folosește numai fotografii cu identitate confirmată și permisiune de înscriere.

În testul Intel, după încărcarea galeriei verifică `CUSTOM local gallery` și `INTEL_PRIMARY ready` în jurnal. Evaluează rezultatul la o trecere nouă. Butoanele **Corect** și **Greșit** din jurnalul vizual nu adaugă fotografii în galerie.

### Cum atribui manual capturile Intel

În modul Intel principal, deschide **Biblioteca de fețe → Recunoașteri recente** din Custom. Capturile noi apar grupate după eveniment. Actualizează pagina dacă era deja deschisă. Deschide grupul și verifică fiecare decupaj înainte de a selecta persoana. Poți atribui și o imagine respinsă dacă ești sigur de identitate. Verifică apoi numărul de imagini din profil. La atribuire, Custom reîncarcă local galeria. Aplicația Frigate originală poate rămâne oprită.

- `face_recognition.save_attempts` stabilește numărul de fotografii păstrate în lista recentă, indiferent de numărul grupurilor. La atingerea limitei ies cele mai vechi. Zero oprește adăugarea în listă și importul, iar jurnalul propriu continuă să funcționeze.
- Un decupaj respins sau cu o singură confirmare este salvat ca `unknown`. Titlul grupului poate reflecta rezultatul întregului eveniment. Pentru o decizie individuală verifică **Jurnal facial**. Interfața standard poate afișa cosinusul Intel în format procentual. Acesta nu reprezintă o probabilitate.
- Pentru capturi anterioare actualizării, alege **Jurnal facial → Copiază în Recunoașteri recente** și confirmă. Se copiază cel mult 15 decupaje disponibile de la camera Intel, indiferent de filtrul vizual și în limita configurată. Importul manual poate readuce capturi atribuite anterior. Nu se execută automat la repornire.
- Salvarea în lista recentă, copierea din jurnal și evaluările nu înscriu automat o identitate și nu trimit comenzi către yală. Numai atribuirea explicită modifică profilul folosit la recunoașterile viitoare.

### Ce se păstrează la schimbarea modului

La schimbarea modului se păstrează configurația anterioară în `saved-<mod>.yml`. Dacă există o configurație salvată pentru modul ales, aceasta are prioritate față de `original.yml`. Modificările din Frigate original nu se sincronizează automat. Editează fișierele cu aplicația oprită.

## 3. Configurația Frigate pentru handover

În fișierul Frigate al profilului `handover` completează secțiunea existentă. Păstrează celelalte câmpuri, camerele, pragurile native și setările brokerului. La prima trecere în acest mod, sursa este `original.yml` din Custom.

```yaml
face_recognition:
  enabled: true
  custom_model: native
  model_size: large
  save_attempts: 15
  retry_cameras: [camera_intrare]
  retry_unknown_seconds: 1
  retry_known_seconds: 10
  retry_diagnostics: true
```

În `handover` se cer o cameră validă, un detector `edgetpu` pe USB, MQTT activ și recunoaștere nativă activată. Păstrează `native` și `large` pentru comparația Large. Opțiunea **`intel_primary` din Home Assistant** decide cine publică în testul direct.

Pentru Intel principal verifică și lista de obiecte urmărite. Include `person` și lasă localizarea feței în sarcina YuNet. Dacă adaugi `face` la obiectele urmărite de detector, modul Intel principal din această versiune nu se poate inițializa. Înscrie cel puțin două identități pentru a putea calcula diferența dintre primii doi candidați.

### Intervalele de 1 și 10 secunde

| Situație în testul Intel | Comportament pentru aceeași persoană urmărită |
| --- | --- |
| Încă neconfirmată, probă respinsă | Poate reîncerca după o secundă cu setările din exemplu |
| Prima probă validă | Poate folosi următorul cadru eligibil imediat ce trec 40 ms |
| Pereche confirmată | Următoarea verificare este permisă după cel puțin 10 secunde de la confirmare |
| Persoana se întoarce cu spatele după confirmare | Fără o față validă, nu se emite o nouă confirmare. După expirarea pauzei, fiecare probă respinsă permite o nouă încercare după o secundă cu setările din exemplu |
| Urmărirea se încheie | O urmărire nouă pornește cu propriile verificări |

Intervalele sunt minime. Intel aplică pauza de cel puțin 10 secunde numai după o pereche confirmată. După o respingere revine la intervalul pentru necunoscuți, chiar în aceeași urmărire. Valoarea zero pentru necunoscut revine la o secundă, iar pentru cunoscut la minimum 10. În procesarea nativă, reîncercările configurate se aplică după seria inițială rapidă, iar zero dezactivează reîncercarea respectivă.

## 4. Cum funcționează testul direct Intel

Înainte de comutare, dezactivează automatizarea de acces pentru validarea mesajelor. Oprește instanța care folosește același Coral USB și client MQTT. Evită publicarea simultană pe același prefix. Verifică separat integrarea Home Assistant și porturile WebRTC.

**Configurația testului direct** din fila aplicației permite publicarea rezultatelor reale.

```yaml
mode: handover
preview_camera: camera_intrare
import_faces: true
intel_primary: true
```

La pornire caută `CUSTOM Intel control, Large diagnostics only` și `INTEL_PRIMARY ready` cu `large=journal_only`. Dacă apare `INTEL_PRIMARY offline, access disabled`, verifică încărcarea modelelor și galeria. Large nu preia automat accesul.

1. Coral USB detectează persoana. Custom analizează o urmărire activă pe camera selectată.
2. YuNet caută fața la lățimea de 640 px. Când rezultatul e nesigur, se poate repeta analiza la rezoluție integrală. Un rezultat ambiguu este respins.
3. Intel compară fața cu galeria. Fiecare dintre cele două probe trebuie să aibă **cosinus ≥ 0,70** și **diferență față de al doilea candidat ≥ 0,35**.
4. Două cadre succesive distincte trebuie să indice același nume pentru același eveniment, la **40–1 500 ms** distanță. Se verifică prospețimea cadrelor, cu o vechime maximă de 1,5 s și toleranță de 0,1 s în viitor. O probă fără față utilizabilă întrerupe perechea.
5. La confirmare, Custom poate trimite mesajul facial. Home Assistant aplică separat lista de persoane autorizate și regulile releului.

Pragurile testului direct sunt în codul `policy.py` și `observer.py`. Câmpurile `custom_min_cosine` și `custom_min_margin` din profilul experimental nu schimbă aceste praguri. Valorile 0,55 și 0,25 din previzualizare sunt pentru măsurători. Sistemul nu are protecție validată împotriva fotografiilor sau înregistrărilor.

## 5. MQTT, notificări și impulsul yalei

Pentru alerte pe telefon, urmează [ghidul de instalare a panoului cu zoom și LIVE](NOTIFICARI.md). Instalează mai întâi pagina și panoul, apoi testează o notificare pe un singur telefon înainte de a activa automatizarea. Ghidul include verificarea pe date mobile cu Tailscale.

La prefixul implicit, `frigate/events` rămâne sursa evenimentelor de persoană. Confirmările faciale Intel se urmăresc pe `frigate/tracked_object_update`. Dacă ai schimbat prefixul, adaptează ambele topicuri.

| Câmpuri în mesajul facial | Ce verifici |
| --- | --- |
| `type`, `model`, `confirmed`, `frames` | `face`, `intel_0095`, `true`, `2` |
| `camera`, `id`, `name` | Camera permisă, evenimentul urmărit și numele exact din lista de acces |
| `timestamp`, `review` | Ora cadrului de confirmare și referința probei din jurnal |
| `score`, `cos`, `margin` | `score` și `cos` sunt cel mai mic cosinus al perechii. `margin` este cea mai mică diferență din pereche. Valorile nu sunt procente |

În configurația locală de test, automatizarea verifică și vechimea mesajului de cel mult două secunde, releul oprit și cel puțin zece secunde de la ultima declanșare acceptată. Rulează în modul `single` cu o așteptare de zece secunde. Această limită începe la declanșarea automatizării. Temporizarea mecanică a yalei este separată de impulsul Sonoff. O confirmare Intel nu garantează un impuls la fiecare zece secunde.

Pentru notificări, direcționează integrarea Home Assistant către Custom și testează un eveniment nou. Verifică imaginea la `/api/frigate/notifications/<id>/snapshot.jpg` și deschiderea camerei din notificare. Calea din mesaj poate rămâne aceeași dacă integrarea rezolvă corect evenimentul nou. Nu expune portul intern 5000.

## 6. Cum verifici o trecere în jurnalul facial

1. Deschide Custom prin Home Assistant și apasă **Jurnal facial**, apoi **Actualizează**. Începe cu **Toate probele**. Folosește **Mai vechi** pentru pagina următoare.
2. Compară scena și decupajul cu numele propus. Verifică dimensiunea feței, cosinusul, diferența dintre candidați și timpul Intel. Rezultatul Large poate apărea mai târziu sau poate lipsi când procesarea este ocupată.
3. Filtrează probele transmise, respinse și dezacordurile dintre modele. Marchează **Corect** sau **Greșit** numai când poți verifica identitatea. Lasă cazurile incerte neevaluate. **Anulează** retrage evaluarea. Aceste etichete se referă la Intel și nu reantrenează modelele.
4. Pentru aceeași cheie `review` caută `INTEL_PRIMARY` și `LARGE_DIAG`. `first` indică prima probă eligibilă, `pair` o pereche acceptată, iar `rejected` o probă respinsă. Cadrele fără față utilizabilă pot lipsi din jurnal.
5. Verifică separat urma automatizării și istoricul releului. **Transmis** arată că rezultatul a fost trimis către automatizare. Confirmarea deschiderii fizice necesită observație sau un senzor.

Jurnalul local `/data/face-review.sqlite` păstrează imagini și evaluări cel mult șapte zile, cu o limită de 512 MiB pentru imagini. Cele mai vechi probe pot dispărea mai devreme. Protejează accesul la interfață, jurnale și datele biometrice.

### Cum evaluăm testul

- **Viteză** — raportează mediana și percentila 95 pentru `total_ms` Intel. Timpul Large măsoară clasificarea decupajului. Pentru timpul până la acces compară prima apariție, a doua confirmare, declanșarea automatizării și impulsul real.
- **Precizie** — separă propunerile greșite de confirmările greșite și de impulsurile neautorizate. Verifică și trecerile persoanelor cunoscute care au fost respinse. Include necunoscuți numai cu acționarea dezactivată.
- **Distanță** — folosește `face_px` și repere măsurate la sol. Large primește același decupaj în acest test. Pentru fețele ratate înainte de clasificare folosește și filmarea. Dimensiunea în pixeli singură nu stabilește distanța în metri.

## 7. Dacă prima pornire nu reușește

| Ce observi | Ce verifici |
| --- | --- |
| `CUSTOM startup failed` | Verifică dacă există o singură configurație originală, dacă numele camerei este exact și dacă fișierul poate fi citit. În `handover` verifică și detectorul Coral USB, MQTT și modelul nativ. |
| Imagine live fără rezultat facial | Verifică dacă Frigate urmărește persoane, dacă fața este vizibilă și dacă galeria conține imagini utilizabile. |
| Lipsește **Jurnal facial** | Deschide interfața prin Home Assistant. Verifică `mode: handover`, `intel_primary: true` și mesajul de pornire Intel. Jurnalul vizual este disponibil doar în acest profil. |
| Aplicația rămâne oprită după repornire | În fila **Informații** verifică starea. Dacă apare **Pornește**, citește jurnalul, corectează eventualele erori, apoi pornește aplicația și verifică imaginea live. |

## 8. Cum revii la modelul anterior

Dezactivează mai întâi automatizarea de acces. Pentru modelul nativ în Custom, păstrează `handover`, setează `intel_primary: false` și repornește Custom. Verifică `CUSTOM native control, Intel diagnostics only`. Restabilește separat filtrele și pragurile native din automatizare înainte de reactivare.

Pentru revenirea completă la Frigate original, oprește întâi Custom, pornește originalul și restabilește adresa integrării. Verifică fluxul video, evenimentele, snapshoturile și mesajele faciale înainte să reactivezi accesul. Păstrează datele celor două instanțe separat.
