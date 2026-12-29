# Fotografia evenimentului, zoom și LIVE în Home Assistant

La primirea unei alerte, apasă notificarea ca să vezi fotografia fără contur în aplicația Companion. Mărește cu două degete sau cu **+**, deplasează imaginea și apasă procentul pentru a reveni la 100%. Butonul **LIVE** din pagină deschide camera de la intrare. Închide fereastra video pentru a reveni la fotografie. Dacă vrei direct transmisia, extinde notificarea și apasă **LIVE**.

**Testat pe Android, inclusiv pe date mobile cu Tailscale.** Pe telefonul de test au funcționat deschiderea panoului, zoomul și accesul LIVE. Exemplul public folosește valori fictive și mută configurarea camerei în YAML-ul panoului. Verifică separat fiecare telefon. Nu am testat iOS.

## Fișiere

Deschide fiecare fișier pe GitHub și folosește **Raw** pentru copiere sau descărcare. Păstrează extensiile originale.

| Fișier | Destinație |
| --- | --- |
| [poarta-zoom-v1.html](examples/poarta-zoom-v1.html) | Directorul `www` al Home Assistant. Conține pagina, stilurile și comenzile de zoom și LIVE. |
| [panou-fotografie.yaml](examples/panou-fotografie.yaml) | Editorul de configurare brut al unui tablou de bord nou. |
| [test-notificare.yaml](examples/test-notificare.yaml) | Instrumente → Acțiuni. Trimite un singur test pe un telefon. |
| [notificari-android.yaml](examples/notificari-android.yaml) | Editorul YAML al unei singure automatizări. Include două telefoane și canale de zi și noapte. |

Instalarea aplicației Frigate Custom nu copiază aceste fișiere în Home Assistant. Pentru o instalare existentă poți adăuga exemplul fără să reinstalezi Frigate.

## Înainte de instalare

- Verifică în [Frigate Custom](DOCS.md) că ai MQTT și capturi active pentru camera aleasă. În modul `preview` ambele sunt oprite. Exemplul folosește detecția unei persoane și nu acționează yala.
- Conectează integrarea MQTT și [integrarea Frigate](https://docs.frigate.video/integrations/home-assistant/) la instanța corectă. Confirmă că poți vedea camera live în Home Assistant și că există un eveniment recent cu fotografie. Exemplul presupune o singură instanță Frigate și ruta standard pentru notificări.
- În aplicația Companion, verifică accesul la același server și permite notificările. În **Instrumente → Acțiuni**, identifică serviciul de notificare al fiecărui telefon.
- Notează numele camerei din Frigate și entitatea camerei din Home Assistant. Ele pot fi diferite. Folosește aceeași entitate în toate cele trei fișiere YAML unde apare `camera.intrare_demo`.

## 1. Instalează pagina

În File editor, localizează directorul care conține `configuration.yaml`. Creează acolo directorul `www` dacă lipsește. Copiază fișierul HTML în `www/poarta-zoom-v1.html`. Dacă tocmai ai creat directorul `www` pentru prima dată, [repornește Home Assistant pentru a-l activa](https://www.home-assistant.io/integrations/http/#hosting-files).

Deschide pe serverul tău calea `/local/poarta-zoom-v1.html`. Ar trebui să vezi „Deschide fotografia din notificare”. Este normal ca LIVE să fie inactiv la deschiderea directă a fișierului. Funcționează în panoul de la pasul următor.

**Confidențialitate.** Home Assistant servește fișierele din `www` fără autentificare. Pune acolo numai pagina generică. Păstrează private fotografiile, linkurile cu ID de eveniment, datele de acces și fișierele YAML personalizate. Pagina nu scrie imagini pe disc și nu creează o arhivă suplimentară. Disponibilitatea fotografiei depinde de retenția Frigate și de accesul la ruta de notificări.

## 2. Creează panoul

1. Deschide **Configurare → Tablouri de bord → Adaugă tablou de bord → Tablou de bord nou de la zero**.
2. Alege titlul **Poartă – Fotografie** și setează URL-ul exact la `poarta-fotografie`, fără bara inițială. Poți ascunde panoul din bara laterală. Verifică dacă utilizatorii telefoanelor au acces la panou și la cameră.
3. Deschide **noul panou gol** și alege **Modifică panou → ⋮ → Editor de configurare brut**. Înlocuiește configurația implicită cu [panou-fotografie.yaml](examples/panou-fotografie.yaml). Nu suprascrie un tablou de bord folosit deja.
4. În parametrul `camera=` înlocuiește `camera.intrare_demo` cu entitatea camerei. Păstrează `path: poza`, calea relativă `/local/` și parametrul `v=2`. Salvează și încheie editarea.

[Cardul de tip iframe](https://www.home-assistant.io/dashboards/iframe/) încarcă pagina de pe același server. Pagina citește parametrul `eveniment` din adresa panoului. Butonul LIVE folosește evenimentul de interfață `hass-more-info` pentru a deschide entitatea indicată în card. Acest mecanism depinde de interfața Home Assistant și merită reverificat după actualizări.

## 3. Testează înainte de activare

1. Ia ID-ul unei detecții recente din `after.id` pe [topicul MQTT](https://docs.frigate.video/integrations/mqtt/) `frigate/events`. Dacă ai deja notificări, îl găsești și în **Urme**, în rezultatul unei acțiuni de notificare executate, între `/notifications/` și `/snapshot.jpg`. Folosește ID-ul complet al evenimentului, nu ID-ul unei alerte de revizuire.
2. Deschide **Instrumente → Acțiuni → Mod YAML**. Lipește [test-notificare.yaml](examples/test-notificare.yaml), înlocuiește telefonul, camera și ambele apariții ale `ID_EVENIMENT`. Verifică destinatarul și execută o singură dată. Acțiunea trimite o notificare reală, fără să ruleze automatizarea.
3. Pe Wi-Fi, verifică previzualizarea, deschiderea fotografiei, zoomul, deplasarea și ambele butoane LIVE. Pe date mobile, oprește Wi-Fi, conectează Tailscale și verifică întâi că aplicația Companion poate deschide același server. Repetă testul cu o notificare nouă.
4. Încearcă și o altă detecție. Fiecare notificare trebuie să deschidă fotografia propriului eveniment. O pagină lăsată deschisă păstrează evenimentul selectat până când deschizi alt link. Verificarea adresei la 800 ms nu descarcă fotografia în mod repetat.

## 4. Configurează automatizarea

În **Configurare → Automatizări și scene**, creează o automatizare goală și alege **⋮ → Editare ca YAML**. Lipește [notificari-android.yaml](examples/notificari-android.yaml) și adaptează valorile înainte de salvare.

| Câmp | Ce personalizezi |
| --- | --- |
| `frigate/events` | Prefixul MQTT dacă l-ai schimbat în Frigate. |
| `camera_frigate` | Numele din `after.camera`, fără prefixul `camera.`. |
| `camera_live` | Entitatea completă folosită și în cardul panoului. |
| `prag_persoana` | Exemplul acceptă mesaje `update` pentru `person` cu ID și `top_score` strict peste 0,75. Acesta este scorul detecției persoanei, independent de recunoașterea facială. |
| `notify.mobile_app_telefon_demo_1` | Primul telefon primește alerte pe canalul obișnuit la orice oră. |
| `notify.mobile_app_telefon_demo_2` | Înlocuiește ambele apariții pentru zi și noapte. Pentru un singur telefon, elimină blocul `choose` cu tot cu `default`. |
| `counter.alerte_demo` | Creează contorul sau elimină acțiunea `counter.increment` cu `target`. O eroare aici poate opri trimiterea. |
| `media_player.televizor_demo` și `notify.televizor_demo` | Pentru un televizor compatibil. Altfel elimină blocul final `if` cu `then` și păstrează `mode: single`. |

Pe al doilea telefon, între **22:00 și 09:00**, se folosește canalul **Intrare noapte**. După prima notificare pe acest canal, setează-l în Android pe **Silențios** și ajustează vibrațiile. Denumirea canalului singură nu schimbă sunetul.

În timpul unei detecții, `tag` folosește ID-ul evenimentului pentru a actualiza aceeași notificare. `alert_once` limitează repetarea sunetului cât timp aceasta rămâne afișată. Contorul numără execuțiile acceptate, inclusiv actualizările. Home Assistant actualizează o singură notificare persistentă. Dacă televizorul este pornit, primește mesajul și urmează o pauză de cinci secunde. În modul `single`, declanșările suprapuse sunt ignorate.

Pentru verificarea finală, așteaptă o detecție reală și consultă **Urme**. Butonul **Rulează acțiunile** nu furnizează mesajul MQTT necesar.

## Dacă ai deja exemplul anterior

Instalează întâi pagina și panoul și fă testul individual. În automatizarea veche, păstrează `image`, acțiunea LIVE, destinatarii și condițiile. Înlocuiește numai `clickAction` în **toate cele trei ramuri** cu linia de mai jos, la același nivel cu `image`.

```yaml
clickAction: "/poarta-fotografie/poza?eveniment={{ trigger.payload_json['after']['id'] }}"
```

Dacă ai folosit variabila `adresa_ha` doar pentru linkul extern, o poți elimina. Nu activa și o a doua copie a automatizării. [Companion deschide calea relativă pe serverul care a trimis notificarea](https://companion.home-assistant.io/docs/notifications/notifications-basic/). Previzualizarea folosește în continuare `snapshot.jpg?bbox=0&crop=0`, iar [acțiunea LIVE](https://companion.home-assistant.io/docs/notifications/actionable-notifications/) deschide separat camera.

## Depanare

| Simptom | Ce verifici |
| --- | --- |
| Pagina nu există | Verifică URL-ul tabloului, `path: poza` și numele fișierului din `www`. |
| Apare „Deschide fotografia din notificare” | Verifică parametrul `eveniment`. Exemplul acceptă forma uzuală Frigate cu secunde, fracțiune și sufix alfanumeric. |
| Fotografia nu este disponibilă | Încearcă un eveniment recent cu fotografie salvată. Verifică integrarea Frigate și calea pentru notificări. |
| LIVE apare inactiv sau deschide altă cameră | Verifică parametrul `camera=` din card, entitatea din YAML și accesul utilizatorului. Folosește panoul în Home Assistant. |
| Telefonul arată versiunea veche | După înlocuirea HTML-ului, mărește `v=2` la `v=3` în URL-ul cardului și redeschide panoul. |
| Pe date mobile aplicația nu se conectează | Verifică serverul selectat în Companion și conexiunea Tailscale a telefonului. Panoul folosește conexiunea existentă. Nu este necesar să publici portul Frigate pe internet. |
