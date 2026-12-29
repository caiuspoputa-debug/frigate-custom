# Frigate Diagnostic Multi-Model

Comparație experimentală pentru amd64, cu Frigate Custom Autonomous din acest depozit pornit. Sursa este exclusiv API-ul intern al Custom Autonomous pe portul 5000. Nu sunt necesare parole, acces Supervisor, porturi publicate sau MQTT. Citește imaginile camerei din API-ul intern Custom. Directorul media este accesibil doar pentru citire. Configurează camera folosind cheia exactă din Custom Autonomous înainte de pornire. Setarea implicită camera_test este un marcaj și blochează pornirea până la înlocuire.

## YuNet și Intel 0095

Modul implicit benchmark: yunet_intel compară, în ordine rotativă pe același JPEG, rezoluția integrală cu un fir OpenCV (base), integrală cu două fire (parallel), lățimi maxime de 896 și 640 px cu două fire (w896, w640). Se păstrează proporțiile, pragul 0,7 și filtrul de arie în pixeli originali. Se proiectează dreptunghiul și reperele în imaginea originală înaintea alinierii pentru Intel. Încărcarea folosește infrastructura comună a celor patru modele. Numai Intel clasifică în acest test.

YUNET detect_ms arată costul detectorului inclusiv redimensionarea. YUNET sample și JSONL includ box [x,y,lățime,înălțime], cos, margin și total_ms pentru fețele găsite. Totalul include detecția, alinierea și compararea, exclude transferul și intervalul între cereri. Sumarul exclude duplicatele. Pe fiecare profil, hits numără suprapunerile IoU de minimum 0,5 cu base, miss absențele, other_box suprapunerile mai mici, extra detecțiile când base nu vede față, disagree diferențele de candidat pe fețe suprapuse. Timpii din sumar folosesc hits. Un profil poate rata fețe mici chiar dacă mediana este bună. Verifică separat fețele sub 40 px lățime, necunoscuții și cazurile de lumină slabă. Acordul cu base nu demonstrează identitatea. Dacă toate variantele ratează o față, este necesar un reper independent.

Pentru comparația anterioară alege benchmark: four_models.

## Utilizare

1. Confirmă că Frigate Custom Autonomous primește cadre, că există cel puțin două persoane înscrise în galeria locală standard și că ai permisiunea să folosești imaginile pentru acest test.
2. În Configurare completează camera și durata în minute. Pornește manual. Oprește alte comparații pe durata probei pentru a reduce concurența pe CPU. Urmărește CPU, RAM și cadrele sărite ale instanței principale. Procesele au prioritate redusă, dar consumul de resurse nu este zero.
3. Prima pornire descarcă aproximativ 454 MB din sursele originale și verifică amprentele fișierelor. Aplicația citește în memorie imaginile înscrise în /media/frigate/clips/faces, ignoră train și calculează separat cele patru galerii. Verifică MULTI GALLERY și MULTI READY în jurnal. Durata începe după pregătire.
4. Aplicația cere un cadru la fiecare active_seconds (implicit 3 secunde), indiferent de evenimente. idle_seconds rămâne opțional pentru compatibilitate și este ignorat. Dacă analiza întârzie, rămâne în așteptare doar ultimul cadru. Jurnalul MULTI ACTIVE indică intervalul recent în milisecunde (gap_ms), cadrele înlocuite (dropped), cererile ratate (missed) și erorile.
5. Se analizează cea mai mare față eligibilă de minimum 750 px² din fiecare cadru. Modelele rulează succesiv, în ordine rotativă. Rapoartele multi-*.json și multi-*.jsonl se găsesc în configurația proprie, cu ore UTC. Nu includ imagini sau vectori. duplicate marchează cadre identice cu captura anterioară. Exclude duplicatele din evaluările independente.
6. Jurnalul local și fișierul JSONL includ numele din galerie sub candidate pentru fiecare model, chiar și pentru o persoană necunoscută. Protejează jurnalele, rapoartele și copiile de siguranță. Prima alegere nu confirmă identitatea.

## Interpretare

YuNet detectează fața o singură dată. Small și Large folosesc alinierea Frigate, SFace și Intel folosesc cele cinci puncte YuNet pe flux și reperele faciale din galerie. ms include alinierea și comparația. total_ms adaugă detectarea comună, fără transport, așteptarea cadrului sau acționări. Este o estimare pentru fiecare model separat. Coloanele w, h, area, light și sharpness permit gruparea după dimensiune și calitatea imaginii. Distanța în metri necesită calibrare.

cos este similaritatea cosinus cu prima alegere. margin este diferența față de a doua alegere. same_top indică acordul între modele, inclusiv pentru fețe necunoscute. Doar Small și Large primesc și scorul calculat cu funcția Frigate. Nu transfera praguri între modele. Pentru a evalua precizia trebuie să existe identități verificate și probe cu necunoscuți. Aplicația nu autorizează accesul.

## Surse

- [Frigate](https://github.com/blakeblackshear/frigate/tree/v0.18.4) și [modelele native](https://github.com/NickM-27/facenet-onnx/releases/tag/v1.0).
- [OpenCV SFace FP32](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) și [Intel 0095 FP32](https://github.com/openvinotoolkit/open_model_zoo/tree/master/models/intel/face-reidentification-retail-0095).

Modelele sunt descărcate separat și își păstrează licențele proprii.
