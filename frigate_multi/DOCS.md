# Frigate Diagnostic Multi-Model

Comparație experimentală pentru amd64, cu Frigate Custom Lab din acest depozit pornit. Sursa este exclusiv API-ul intern al laboratorului pe portul 5000. Nu sunt necesare parole, acces Supervisor, porturi publicate sau MQTT. Nu există conexiune directă la camere sau la API-ul Frigate de producție. Directorul media este accesibil doar pentru citire. Configurează camera folosind cheia exactă din laborator înainte de pornire. Setarea implicită camera_test este un marcaj și blochează pornirea până la înlocuire.

## Utilizare

1. Confirmă că Frigate Custom Lab primește cadre, că există cel puțin două persoane înscrise în galeria locală standard și că ai permisiunea să folosești imaginile pentru acest test.
2. În Configurare completează camera și durata în minute. Pornește manual. Oprește alte comparații pe durata probei pentru a reduce concurența pe CPU. Urmărește CPU, RAM și cadrele sărite ale instanței principale. Procesele au prioritate redusă, dar consumul de resurse nu este zero.
3. Prima pornire descarcă aproximativ 454 MB din sursele originale și verifică amprentele fișierelor. Aplicația citește în memorie imaginile înscrise în /media/frigate/clips/faces, ignoră train și calculează separat cele patru galerii. Verifică MULTI GALLERY și MULTI READY în jurnal. Durata începe după pregătire.
4. Aplicația verifică evenimentele la active_seconds și ia cadre la idle_seconds în repaus. Evaluează cea mai mare față eligibilă de minimum 750 px² pe fiecare cadru distinct eșantionat. Nu păstrează o coadă de cadre. Modelele rulează succesiv, în ordine rotativă. Rapoartele multi-*.json și multi-*.jsonl se găsesc în configurația proprie, cu ore UTC. Nu includ imagini, vectori sau nume.

## Interpretare

YuNet detectează fața o singură dată. Small și Large folosesc alinierea Frigate, SFace și Intel folosesc cele cinci puncte YuNet pe flux și reperele faciale din galerie. ms include alinierea și comparația. total_ms adaugă detectarea comună, fără transport, așteptarea cadrului sau acționări. Este o estimare pentru fiecare model separat. Coloanele w, h, area, light și sharpness permit gruparea după dimensiune și calitatea imaginii. Distanța în metri necesită calibrare.

cos este similaritatea cosinus cu prima alegere. margin este diferența față de a doua alegere. same_top indică acordul între modele, inclusiv pentru fețe necunoscute. Doar Small și Large primesc și scorul calculat cu funcția Frigate. Nu transfera praguri între modele. Pentru a evalua precizia trebuie să existe identități verificate și probe cu necunoscuți. Aplicația nu autorizează accesul.

## Surse

- [Frigate](https://github.com/blakeblackshear/frigate/tree/v0.18.4) și [modelele native](https://github.com/NickM-27/facenet-onnx/releases/tag/v1.0).
- [OpenCV SFace FP32](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) și [Intel 0095 FP32](https://github.com/openvinotoolkit/open_model_zoo/tree/master/models/intel/face-reidentification-retail-0095).

Modelele sunt descărcate separat și își păstrează licențele proprii.
