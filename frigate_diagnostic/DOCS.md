# Frigate Diagnostic

Compară FaceNet Small cu ArcFace Large pe aceeași imagine aliniată. Este o aplicație separată de Frigate Custom Autonomous și de Frigate original. Nu o porni în paralel cu alt diagnostic identic.

## Înainte de pornire

Necesită Home Assistant amd64, acces la API-ul intern Frigate pe portul 5000 și o galerie în /media/frigate/clips/faces. Directorul media este montat doar pentru citire. Nu expune portul 5000 pe internet. Aplicația citește evenimentele și cadrele prin GET, fără MQTT, porturi publicate sau API Supervisor.

În fila Configurare completează frigate_host cu numele intern al instanței Frigate originale, fără protocol sau port. Setează camera la cheia exactă din Frigate. duration_minutes este durata de eșantionare după încărcarea galeriei, între 1 și 1440 de minute. active_interval_ms și idle_seconds controlează intervalele la prezență și în repaus. Pornește manual și urmărește jurnalul. O nouă pornire creează o sesiune nouă.

La prima pornire aplicația descarcă aproximativ 411 MB de modele din versiunea v1.0 NickM-27/facenet-onnx, sursa folosită de Frigate. Verifică dimensiunile, fără verificare criptografică suplimentară. Nu trimite imagini sau nume către acea sursă. Modelele au propriile condiții de utilizare. Pregătirea galeriei și rularea simultană a modelelor consumă CPU și RAM. Dacă instanța principală pierde cadre, oprește testul.

## Interpretare

LIVE READY indică modele pregătite. LIVE ACTIVE indică numărul de cadre distincte, perechi și erori. LIVE pair indică rezultatul la pragul 0,95, apoi scorul și timpul în milisecunde pentru Small și Large. Sunt analizate maximum două fețe pe cadru. Timpii includ calculul reprezentării și comparația cu galeria, fără detectarea și alinierea feței. Modelele concurează pentru resurse.

Rapoartele comparison-*.json și comparison-*.jsonl se găsesc în configurația proprie a aplicației. Primul conține totaluri orare UTC pentru pragurile 0,90 și 0,95. Al doilea apare la prima pereche. Nu se salvează fotografii sau numele persoanelor în rapoarte. agree înseamnă aceeași alegere peste prag, conflict indică alegeri diferite, small_only și large_only indică un singur model peste prag, iar neither înseamnă că niciunul nu a trecut pragul. Acordul nu confirmă identitatea reală.
