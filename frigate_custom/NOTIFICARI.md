# Notificări Android cu fotografie, zoom și buton LIVE

La detectarea unei persoane, telefonul afișează o fotografie fără dreptunghiul de detecție. Apasă notificarea ca să deschizi fotografia în browser și mărește-o cu două degete. Pentru a vedea ce se întâmplă acum, extinde notificarea și apasă **LIVE**.

**[Deschide exemplul YAML complet](examples/notificari-android.yaml)** · [Înapoi la ghidul Frigate Custom](DOCS.md)

**Testat pe Android prin Wi-Fi și pe date mobile cu Tailscale.** Pe telefonul de test au funcționat atât mărirea fotografiei în browser, cât și butonul LIVE. Exemplul public folosește valori fictive și grupează setările comune în variabile. Testul a vizat comportamentul notificării pe un telefon. Nu am verificat iOS.

## Ce pregătești

1. Verifică dacă Frigate Custom publică evenimente MQTT și salvează fotografii pentru camera aleasă. În modul `preview`, MQTT și capturile sunt dezactivate. Pentru această alertă este suficientă detecția unei persoane. Automatizarea nu comandă yala.
2. În Home Assistant, verifică integrarea MQTT și integrarea Frigate conectată la instanța Custom. Deschide entitatea camerei și verifică imaginea live. Dacă folosești mai multe instanțe Frigate, verifică [adresa pentru notificări a instanței](https://docs.frigate.video/integrations/home-assistant/).
3. Conectează fiecare telefon la Home Assistant prin aplicația Companion și permite notificările. În **Instrumente → Actions**, caută acțiunea de notificare a fiecărui telefon.

## Cum adaptezi exemplul

În **Configurare → Automatizări și scene**, creează o automatizare goală. Din meniul **⋮**, alege **Editare ca YAML** și lipește întregul fișier. Înlocuiește valorile de mai jos înainte de salvare.

| Valoare din exemplu | Ce introduci |
| --- | --- |
| `frigate/events` | Topic MQTT. Dacă ai schimbat prefixul Frigate, păstrează sufixul `/events`. |
| `camera_frigate` | Numele exact din câmpul `after.camera` al mesajului MQTT, fără prefixul `camera.`. |
| `camera_live` | ID-ul complet al entității camerei din Home Assistant. Acesta poate diferi de numele din Frigate. |
| `adresa_ha` | Adresa de bază Home Assistant accesibilă în browserul telefonului, cu protocol și port dacă este necesar, fără bara finală. Domeniul `.invalid` este fictiv. |
| `notify.mobile_app_telefon_demo_1` | Acțiunea primului telefon, care primește alerte pe canalul obișnuit la orice oră. |
| `notify.mobile_app_telefon_demo_2` | Acțiunea celui de-al doilea telefon. Înlocuiește ambele apariții. Pentru un singur telefon șterge blocul `choose`, inclusiv `default`. |
| `counter.alerte_demo` | Un contor creat în Home Assistant. Dacă nu ai nevoie de el, elimină acțiunea `counter.increment` cu tot cu `target`. |
| `media_player.televizor_demo` și `notify.televizor_demo` | Entitatea și acțiunea de notificare ale televizorului. Dacă lipsesc, elimină ultimul bloc `if` cu tot cu `then`. Păstrează `mode: single`. |

Pe al doilea telefon, între **22:00 și 09:00**, se folosește canalul **Intrare noapte**. După prima notificare pe acest canal, setează-l în Android pe **Silențios** și dezactivează vibrațiile dacă dorești. Numele canalului singur nu oprește sunetul. Ziua se folosește canalul **Intrare**.

## Cum funcționează

- [Mesajul MQTT](https://docs.frigate.video/integrations/mqtt/) trebuie să fie de tip `update`, pentru camera selectată, cu eticheta `person`, ID de eveniment și `top_score` strict peste `0.75`. Pragul se referă la detecția persoanei. Identitatea facială nu intră în calcul.
- `image` folosește calea relativă către fotografia evenimentului. Parametrii `bbox=0&crop=0` cer cadrul fără contur și fără decupare. Frigate poate actualiza fotografia cât timp evenimentul este activ.
- `clickAction` adaugă `deep-link://` și adresa completă Home Assistant pentru deschiderea fotografiei în browser. În test, calea relativă folosită direct la apăsare a dus la o eroare de conectare în aplicație. [Butonul LIVE](https://companion.home-assistant.io/docs/notifications/actionable-notifications/) deschide separat entitatea camerei.
- [Opțiunile Android](https://companion.home-assistant.io/docs/notifications/notifications-basic/) `tag` și `alert_once` permit actualizarea notificării aceluiași eveniment fără repetarea sunetului cât timp notificarea este prezentă. Un eveniment nou primește alt ID.
- Contorul numără execuțiile acceptate, inclusiv actualizările aceluiași eveniment. Home Assistant actualizează o singură notificare persistentă. Dacă televizorul este pornit, primește mesajul, apoi automatizarea așteaptă cinci secunde. În modul `single`, declanșările care sosesc în timpul unei execuții sunt ignorate.

## Test pe Wi-Fi și pe date mobile

1. Pentru prima probă, păstrează doar telefonul tău și elimină acțiunile opționale. Salvează și așteaptă o detecție reală în condiții sigure. Butonul **Rulează acțiunile** nu furnizează mesajul MQTT necesar pentru `trigger.payload_json`.
2. Pe Wi-Fi, verifică fotografia, mărirea cu două degete și butonul LIVE. Dacă nu apare notificarea, verifică în **Urme** ce condiție a oprit execuția.
3. Oprește Wi-Fi, activează datele mobile și conectează Tailscale. Verifică în browserul telefonului că poți ajunge la `adresa_ha`. Dacă folosești o adresă din rețeaua locală, ai nevoie de [o rută Tailscale către acea rețea](https://tailscale.com/docs/features/subnet-routers) și de permisiunea de acces. Alternativ, folosește o adresă Tailscale a serverului accesibilă de pe ambele telefoane.
4. Verifică o notificare nouă pe date mobile. Dacă LIVE merge, dar fotografia nu se deschide, verifică separat adresa folosită de browser. Aplicația Companion poate folosi o altă adresă pentru același server. Repetă testul pe al doilea telefon după ce îl adaugi.

Păstrează private linkurile către fotografii. Nu include parole sau tokenuri în YAML și nu expune portul intern Frigate pe internet pentru acest exemplu.
