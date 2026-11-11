# Audit de la branche `main` — Smart Poultry Guardian

**Date :** 2026-11-11. **Audité :** `main` à `bdc9231` (identique à `origin/main`).
**Méthode :** `main` a été extrait dans un worktree séparé (hors dépôt) pour ne pas toucher aux modifications non commitées d'`ala`. Toutes les suites ont été lancées sur ce worktree, avec le code de `main` (vérifié : `spg`, `edge_api` et `bridge` importés depuis le worktree). Aucun fichier de code n'a été modifié.

---

## 1. Synchronisation

- `git fetch origin` : réussi (1er essai coupé par le réseau, 2e essai OK). `main` local avancé de `c2f8a70` à `bdc9231` (fast-forward, 23 commits de retard rattrapés).
- **`main` et `ala` ne sont pas identiques.** Ils ont divergé depuis `f44574d` :

| Seulement sur `main` (Ahmed, 9–11 nov.) | Seulement sur `ala` (Ala, 9 nov.) |
|---|---|
| `bdc9231` Add Raspberry Pi 4B benchmark script and steps | `ffa95f5` Wiring guide, bench sketches, and fan supervision by tachometer |
| `0a7dd22` Add multi-source retraining results, demo videos and report | |
| `3ff7e84` redesigned the .mds | |
| `24c42be` retraining yolo on better larger more various dataset | |
| `dbc6683` Add TASKS.md | |

  - Les commits d'Ahmed ne touchent que `cv-feasibility/` et des `.md` racine (`ROADMAP.md`, `TASKS.md`, `architecture.md`, `design_system.md`, `overview.md`, `problem.md`, `comparing.md`, `anomaly-detection-plan.md`). Aucun code d'Ala n'a été modifié par lui.
  - **Conséquence : le tachymètre, le guide de câblage (`docs/wiring/`) et les sketches de banc (`firmware/tests_bench/`) ne sont PAS sur `main`.** Une fusion `ala` ↔ `main` donnera probablement un conflit sur `ROADMAP.md` et `design_system.md` (modifiés des deux côtés).
- Auteurs sur `main` : Ahmed-Mnasri1 28 commits, Ala Jouili 15 commits (dont 1 merge de PR).
- **Fichiers non commités dans `ala`** (hors `secrets/`, `runs/`, `app/build/`, `IAS_TSYP14/`) :
  - 12 fichiers modifiés : `ROADMAP.md`, `config/alarms.yaml`, `config/safety.yaml`, `design_system.md`, `edge/spg/controller/safety.py`, `edge/spg/kpi.py`, `edge/tests/test_safety.py`, `firmware/include/spg_config_json.h`, `firmware/lib/spg_safety/src/safety.{cpp,h}`, `firmware/test/test_safety_unit/test_main.cpp`, `shared/schemas/common.schema.json`. C'est la nouvelle alarme **`edge_silent`** (SMS après 90 s sans message du Pi, masquée pendant une coupure secteur), voir §5.4.
  - 1 fichier non suivi : `docs/EXPLICATION_COMPLETE.md`.

## 2. Sécurité

- **Aucun secret suivi sur `main`, ni dans l'historique (toutes branches).**
  - Aucun `secrets/`, `firebase-key*.json`, fichier de compte de service, `.pem`, `.p12`, keystore, `.env` ou `config/secrets.local.yaml` n'a jamais été ajouté (`git log --all --diff-filter=A`).
  - Aucune clé privée (`BEGIN PRIVATE KEY`, `private_key_id`) dans le contenu ni dans l'historique. Les seules occurrences de `private_key` sont le vérificateur `check_key.py` et une fausse valeur de test (`"SECRET-VALUE"`).
  - Aucun mot de passe en clair (seulement des noms de variables dans l'app et le bus MQTT). Le fichier de mots de passe Mosquitto est ignoré.
  - Numéros de téléphone : seulement le factice `+21600000000` (`config/safety.yaml`, en-tête firmware généré, tests). Aucun vrai numéro dans l'historique.
  - `.gitignore` couvre `secrets/`, `*service-account*.json`, `firebase-key*.json`, `config/secrets.local.yaml`.
- **À noter :** `app/android/app/google-services.json` est suivi. C'est la configuration client Firebase (clé API `AIza…` publique par conception, pas un secret). Recommandation : restreindre cette clé à l'app Android `tn.tsyp.spg_guardian` dans la console Google Cloud.
- **Gros fichiers (> 10 Mo) sur `main` : 11 fichiers, 197,8 Mo**, tous dans `cv-feasibility/` (Ahmed) :

| Taille | Fichier |
|---|---|
| 28,5 Mo | `results/multisource/video_091_…_after/annotated.mp4` |
| 28,1 Mo | `results/multisource/video_091_…_before/annotated.mp4` |
| 25,7 Mo | `results/video_demo/bigbroiler_086_…/annotated.mp4` |
| 18,3 Mo ×3 | `model/yolo11s_pio_30ep.pt`, `results/colab_30ep/y11s_30ep/weights/{best,last}.pt` (même contenu) |
| 13,7 Mo | `results/multisource/video_092_…_after/annotated.mp4` |
| 12,3 Mo | `results/video_test/demo_tracking.mp4` |
| 11,9 Mo | `results/multisource/video_092_…_before/annotated.mp4` |
| 11,8 Mo | `results/video_demo/bigbroiler_092_…/annotated.mp4` |
| 11,1 Mo | `results/colab_30ep/video_y11s_30ep/demo_tracking.mp4` |

  Total suivi sur `main` : 291,5 Mo en 473 fichiers ; `.git` local : 264 Mo. Sous la limite GitHub de 100 Mo par fichier, mais le dépôt grossit vite (c'est probablement ce qui a coupé le premier `fetch`). Recommandation : Git LFS ou une release GitHub pour les `.mp4` et `.pt`.

---

# PARTIE D'ALA

## 3. Tests (sur `main`, 2026-11-11)

| Suite | Commande | Résultat |
|---|---|---|
| Edge Python | `cd edge && pytest -q` | **244 passed**, 0 échec, 0 skip (15 min 45) |
| Backend | `cd backend && pytest -q` | **56 passed, 4 skipped** (3 min 55). Les 4 skips : `test_bridge_emulator.py`, « needs the Firestore emulator » — ils sont couverts par la ligne bridge ci-dessous |
| Règles Firestore | `cd firebase && npm test` | **7 passed**, 0 échec. Les `PERMISSION_DENIED` affichés sont les refus attendus |
| Bridge sur l'émulateur | `npm run test:bridge` | **4 passed** |
| App | `cd app && flutter test` | **95 passed** |
| Firmware natif | `export_vectors.py` puis `pio test -e native` | **35 test cases, 35 succeeded** (test_link, test_node, test_safety_unit, test_vectors : 14 scénarios identiques tick par tick à Python) |
| App bout en bout | `npm run test:app` (Chrome + émulateurs Firestore/Auth) | **All tests passed** (exit 0). Il a fallu télécharger un chromedriver 157.0.8103.39 dans un dossier temporaire : aucun n'était installé |
| En plus : cible ESP32 | `pio run -e esp32dev` | **SUCCESS** (RAM 6,7 %, Flash 27,3 %) |

**Rien n'échoue.** Seuls skips : les 4 tests backend qui exigent l'émulateur (passés via `test:bridge`). Non lancé : `SPG_MQTT_ALL=1` (les 11 rejeux complets sur Mosquitto, optionnels et longs, non relancés depuis le modèle d'enclos).

En plus, sur le répertoire de travail non commité d'`ala` : `test_safety.py` + `test_firmware_config.py` → **28 passed** (y compris les nouveaux tests `edge_silent`). La suite edge complète et les tests firmware natifs n'ont pas été relancés sur ces modifications non commitées.

## 4. ROADMAP : chaque étape vérifiée contre le code

Comptes de tests collectés sur `main` : actuators 6, agent 12, climate_config 8, events 7, firmware_config 1, kpi_modes 11, l2 21, l3 22, mqtt_runtime 9, pen_model 48, runtime_local 21, safety 18, scenarios 15, scheduler 13, serial_link 13, vision_ingest 19 (= 244) ; backend api 22, bridge 27, bridge_emulator 4, bridge_setup 7 (= 60).

| Étape | Case | Vérification | Verdict |
|---|---|---|---|
| 1. Couche actionneurs, ventilateur seul | ✅ | `test_actuators.py` 6 passent ; scénario `cold_no_heater` présent et passe | **Confirmé** |
| 2. Modèle de l'enclos pilote | ✅ | `test_pen_model.py` 48 passent. Paramètres D1/D2/D3 **provisoires** | **Confirmé** (sur hypothèses) |
| 3. Runtime MQTT | ✅ | `test_runtime_local` 21 + `test_mqtt_runtime` 9 passent (ACL, auth, rejeux par défaut) | **Confirmé** |
| 4. Stockage edge + API | ✅ | `test_api.py` 22 passent | **Confirmé** |
| 5. Planificateur A/C + KPI par mode | ✅ | `test_scheduler` 13, `test_kpi_modes` 11 passent. Dates d'essai en placeholder (`comparison.enabled: false`) | **Confirmé** |
| 6. Firmware ESP32 (natif) | ✅ | 35 cas natifs passent ; **la cible ESP32 compile** (la ROADMAP de `main` dit encore « never compiled » : elle est en retard). `main.cpp` garde des pilotes factices (prévu) | **Confirmé** |
| 7. Pont Firebase | ✅ | bridge 27 + émulateur 4 + règles 7 passent | **Confirmé** |
| 8. App Flutter | ✅ | 95 tests + E2E Chrome passent aujourd'hui. Réel : compte `team` seul (voir §5.6) | **Confirmé**, avec les réserves de §5.6–5.7 |
| 9. Agent L2 | ✅ | `test_l2.py` 21 passent ; L2 désactivé par défaut (aucun gain sur L1) | **Confirmé** |
| 10. Vision (shadow) | ✅ | `test_vision_ingest.py` 19 passent, sur la simulation et l'enregistrement d'Ahmed. **Sans publieur d'Ahmed** | **Confirmé côté Ala uniquement** |
| 11. Agent L3 | ✅ | `test_l3.py` 22 passent ; shadow par défaut | **Confirmé en simulation** ; seuils à calibrer (Gate 2) |
| 12. Matériel, Gate 1 | ⬜ | Préparé (liste d'achats, brochage, procédure). Les prérequis logiciels ne sont pas tous faits (§5) | **Non fait** |
| 13. RL (optionnel) | ⬜ | Rien dans `edge/spg/agent/rl/` | **Non fait** (optionnel) |

Petites incohérences de documentation sur `main` : tableau DONE « 32 native » contre 35 réels ; « ESP32 never compiled » alors qu'il compile ; `TASKS.md` liste encore « mettre à jour le pont pour `error_c` et `band_c` » alors que `backend/bridge/firebase_bridge.py` envoie déjà `felt_error_*` et `band_c` dans l'historique (commit `d4b92b0`) — seule la vérification sur données réelles manque.

## 5. Logiciel restant

| # | Sujet | Sur `main` | Sur `ala` | Verdict |
|---|---|---|---|---|
| 5.1 | Détection « ventilateur arrêté » par tachymètre | **Non** : encore par courant (`CurrentSensor`, ACS712, `fan_current_a`). Le README firmware marque le tachymètre « missing from the HAL » | **Oui**, commité dans `ffa95f5` : `Tachometer` dans la HAL Python et C++, `_supervise_fan` sur `rpm`, `fan_monitor` (`rpm_per_pct`, `min_rpm_ratio`, `min_rpm`, `stuck_on_rpm`) dans `config/safety.yaml`, `SimTachometer`, vecteurs exportés avec la vitesse, tests Python (`test_safety.py`) et firmware | **Fait sur `ala`, pas sur `main`.** Il manque la fusion. `rpm_per_pct = 30` est à calibrer au Gate 1 (test 9) |
| 5.2 | Pilotes factices dans `firmware/src/main.cpp` | `StubTH` (×2), `StubFan`, `StubCurrent`, `StubPower`, `StubSms` ; lien Pi en UART2 (GPIO19/23) | `StubTH` (×2), `StubFan`, `StubTach`, `StubPower`, `StubSms` ; lien Pi par USB (`Serial`) | **Tous les pilotes sont factices** : SHT31 ×2, ventilateur PWM + relais, tachymètre, détecteur secteur PC817, modem GSM. Absents même en factice : DS18B20 de référence, DHT22 de secours, niveau batterie (GPIO39). Seuls le lien série, le watchdog matériel et le watchdog de boucle sont réels. Les sketches de banc d'`ala` (`firmware/tests_bench/`) donnent le code de chaque pilote à reprendre |
| 5.3 | Numéros SMS dans un fichier local ignoré | **Non** : `recipients` vient de `config/safety.yaml` (placeholder) ; `export_firmware_config.py` copie toute la section `safety`, donc les numéros, dans `firmware/include/spg_config_json.h` (commité). Aucun code ne lit `config/secrets.local.yaml` | Idem | **Non fait.** Le fichier est déjà ignoré par git, rien ne le lit |
| 5.4 | Gate 1 test 5 (SMS quand le Pi se tait) | Le test attend « SMS once the edge has been silent 90 s ». Le code n'envoie **aucun SMS pour ce seul motif** : `edge_timeout_s` sert seulement à décider si le Pi peut relayer les SMS. Après 120 s, passage en FALLBACK, sans alarme SMS | Idem au commit `ffa95f5` | **C'est le code qui doit changer** (le test décrit le bon comportement : sans Pi, l'éleveur ne reçoit plus de push). **C'est en cours, non commité** dans `ala` : alarme `edge_silent` en Python et en C++, SMS immédiat (pas d'acquittement possible sans le Pi), masquée pendant une coupure secteur et relancée au retour du secteur pour laisser le Pi démarrer. 28 tests Python passent ; à commiter après la suite edge complète et `pio test -e native`. À mesurer au banc : le Pi doit redémarrer en moins de 90 s |
| 5.5 | Guide de câblage, brochage, liste d'achats, `bench_gate1.md` contre HAL et firmware | Pas de guide de câblage. Brochage README cohérent avec le code de `main` (UART GPIO19/23, ACS712 sur GPIO36), mais tachymètre « missing from the HAL » et `bench_gate1.md` mentionne encore le diviseur ACS712 | Guide FR (`docs/wiring/guide.md`, 8 schémas, PDF, Wokwi), `bench_pins.h`, README, liste d'achats (ACS712 et MOSFET retirés, buck ajouté) et `bench_gate1.md` concordent : SDA 21, SCL 22, 1-Wire 13, PWM 25, relais 26, secteur 33, tachy 34, batterie 39, GSM 16/17/18 ; `test_wiring_docs.py` (31 tests) vérifie la concordance | **Concordant sur `ala`, pas sur `main`** (le guide n'y existe pas). Petit écart sur `ala` : `bench_gate1.md` test 11 parle encore de « UART frames » alors que le lien est maintenant l'USB |
| 5.6 | Compte farmer : acquittement et commande manuelle sur le vrai projet | — | — | **Non testé.** Vérifié aujourd'hui en lecture seule (`real_push_rig --check`) : membre `team` avec 1 jeton, membre `farmer` avec **0 jeton** — le compte farmer ne s'est jamais connecté sur un téléphone |
| 5.7 | App remaniée vérifiée sur le téléphone | — | — | **Non.** Installée sur le Xiaomi, mais jamais vérifiée à la main (écrans avec vraies données, retours haptiques, info-bulles tactiles). Aucun commit d'app depuis le 9 nov. Le test E2E Chrome passe, mais ce n'est pas le téléphone |

Autres points d'Ala non faits (non matériels) : écran des alertes santé vision dans l'app (photo avec cadre rouge, clip à la demande, confirmer/rejeter — rien dans `app/lib`) ; mode et région de la base Firestore à vérifier dans la console ; décision sur `IAS_TSYP14/`.

---

# PARTIE D'AHMED

## 6. Contenu de `cv-feasibility/`

**Modèles** (`model/`) : `yolo11n_pio_epoch2.pt` (5,3 Mo, 2 époques, laptop), `yolo11n_pio_30ep.pt` (5,3 Mo, Colab), `yolo11s_pio_30ep.pt` (18,3 Mo), `yolo11n_multisource.pt` (5,4 Mo, le plus récent). Les poids Colab sont dupliqués dans `results/colab_30ep/*/weights/`.

**Scripts** (`scripts/`) : `train_pio.py` (entraînement, garde de température GPU), `evaluate.py` (mAP, erreur de comptage, latence), `video_test.py` (détection + ByteTrack + activité + immobilité), `video_demo.py` (idem, comparé aux étiquettes Big Broiler), `multisource_data.py` (construction du jeu multi-source), `bb_build_eval.py`, `bb_eval.py`, `bb_httpzip.py`, `dupcheck.py` (quasi-doublons train/val), `activity_speed.py` (flux optique), `pi_benchmark.py` (chronométrage sur Pi). Plus 3 notebooks Colab.

**Jeux de données** (aucun n'est dans le dépôt, tous téléchargés) : PIO (Zenodo 16686320, poulaillers commerciaux), ChickenDet / ChickenVerse (Zenodo 20672799, fermes US ; maison F4 en test), Big Broiler (imec, Belgique ; clips 091 en plongée et 092–101 en angle, tenus à part). **Aucune donnée de Zaghouan.**

**Résultats et métriques**

| Mesure | Valeur | Source |
|---|---|---|
| YOLO11n 2 époques, val PIO | mAP50 0,882, mAP50-95 0,528 ; erreur de comptage MAE 21,6 oiseaux (MAPE 19,1 %) sur ~163 oiseaux/image | `eval_results.json` |
| YOLO11n / 11s 30 époques, val PIO | mAP50 0,950 / 0,965 ; mAP50-95 0,643 / 0,693 ; 3,3 / 5,4 ms par image (GPU T4) | `experiments_summary.json` |
| Multi-source, avant → après | PIO 0,950 → 0,948 ; ChickenDet F4 (maison jamais vue) 0,963 → 0,970, mAP50-95 0,635 → **0,779** ; Big Broiler plongée 0,703 → 0,795 ; en angle 0,378 → **0,974** (mAP50) | `multisource_comparison.json` |
| Erreur de comptage par image (multi-source, conf 0,35) | F4 2,78 ; clip 091 1,99 ; en angle 0,58 | `conf_threshold_count_mae.json` |
| Vidéo, comptage | clip 091 : 2,14 → 1,66 oiseaux ; clip 092 : 9,4 → 0,31 | `summary.json` |
| Suivi | CCTV PIO ~245 oiseaux : 2 236 identifiants en 180 s, durée médiane 5,8 s. Clip 091 (~8 oiseaux) : 11 identifiants, durée médiane 180 s | `summary.json` |
| Vitesse | GPU laptop/Colab : 63–93 ms par image échantillonnée, plus rapide que le temps réel à 5 i/s ; flux optique 480 px : 41 i/s sur CPU. **Raspberry Pi 4B : jamais mesuré** (script et procédure seulement) | `summary.json`, `activity_index_speed.txt`, README |

**Concordance rapports ↔ fichiers : oui.** Tous les chiffres de `multisource-retraining-report.md` (tableaux mAP, comptage, suivi, facteur temps réel) sont identiques aux JSON. Les `results.csv` d'entraînement donnent les mêmes valeurs à 0,004 près (époque 30 : y11n 0,950/0,640, y11s 0,961/0,689 ; multi-source époque 25 : 0,957/0,685 sur la validation combinée). `training_log_summary.txt` se termine par une trace d'erreur OpenCV « Insufficient memory » (sans effet sur les métriques consignées).

**Les scripts tournent-ils ?** Testé dans un venv jetable (Python 3.12, `ultralytics==8.3.40`, `numpy==2.2.6`, CPU) :
- Les 11 scripts se compilent (`py_compile` OK).
- `video_demo.py --help` : OK. **Essai réel** : 5 s de vidéo avec `yolo11n_multisource.pt` sur CPU → fonctionne (159 ms par image, ~100 détections par image, 133 pistes ; résumé et CSV écrits).
- `video_test.py` : **plante sans GPU NVIDIA** (`device=0` codé en dur ligne 66).
- `pi_benchmark.py` : `import resource` → ne tourne que sous Linux (normal pour le Pi, mais pas de `--help` sous Windows).
- Il faut `lap` (le tracker), absent de `requirements.txt` (Ultralytics l'installe d'habitude à la volée).
- `evaluate.py`, `train_pio.py`, `bb_*.py` : non lancés (ils exigent les jeux de données téléchargés et/ou un GPU).

## 7. Ce dont la partie d'Ala a besoin (`docs/vision-contract.md`, contrat v1)

| Besoin | Verdict | Détail |
|---|---|---|
| Accord sur le contrat v1 (D7) | **Non fait** | Aucun commit d'Ahmed sur `docs/vision-contract.md` ni `vision.schema.json` ; les 8 points ouverts sont sans réponse ; `TASKS.md` (écrit par Ahmed) le liste en à faire |
| Publieur MQTT (`farm/{id}/zone/{z}/vision`, ~10 s, `vision.schema.json`) | **Non fait** | Aucun `mqtt`, `paho` ou `publish` dans `cv-feasibility/`. Seul l'adaptateur CSV d'Ala alimente l'edge |
| Boîtes par oiseau et identifiants de piste en sortie | **Non fait** | Le tracker produit boîtes et identifiants en interne (vidéos annotées), mais les sorties écrites (`timeseries.csv`) ne contiennent que comptes, comptes par zone et activité. Pas de `detections` ni de `frame_wh` |
| Indicateur de qualité d'image | **Non fait** | Le problème est identifié (événements d'éclairage, « data-quality gating is required ») mais aucun `image_quality` n'est calculé |
| Détection du halètement | **Non fait** | Aucune mention dans le code ni les rapports ; aucun jeu de données étiqueté pour le halètement |
| Alertes santé avec clips | **Non fait** | Seul un drapeau naïf « immobile > 30 s » existe ; il marque 6 oiseaux sur ~8 (les poulets se reposent) : inutilisable tel quel. Pas de règle relative, pas de `health_alerts`, pas d'extraction de clip |
| Machine choisie, à la cadence voulue | **Partiel** | Laptop GPU : temps réel confirmé à 5 i/s. Laptop CPU (ce PC) : ~6 i/s en détection seule. Pi 4B : **non mesuré**, donc D4 reste ouvert |
| Nuit / faible luminosité | **Non fait** | Rien de testé ; aucun jeu de nuit ni caméra IR prévue |
| Jeu de données local de Zaghouan + annotation (Gate 2) | **Non fait** | Aucune image locale ; prévu (« ~200 local frames », découpage par jour) |
| Tests de son code | **Non fait** | Aucun test (`pytest`, `unittest`) dans `cv-feasibility/` |

## 8. Matériel de sa partie

| Élément | Décidé | Manquant |
|---|---|---|
| Caméra | `design_system.md` : module **OV5647 5 MP (CSI)**, champ ~54° × 41° | **Contradiction non tranchée** : avec la vision sur le laptop (D4 provisoire), une caméra CSI ne peut pas s'y brancher ; `shopping_list.md` le signale (« a USB camera would plug into the laptop »). Modèle final non choisi. Aucune option nuit (OV5647 NoIR + LED IR, ou éclairage permanent par la lampe chauffante) |
| Montage | ~1 m au-dessus de l'enclos, support réglable, couvre ~1,0 × 0,75 m pour un enclos de 80 × 60 cm (proposé, « à vérifier ») | Support physique non acheté ni installé ; protection contre poussière et chaleur de la lampe |
| Connexion | Nappe CSI 50 cm vers le Pi 4 (si caméra sur le Pi) ; le README d'Ahmed prévoit aussi une caméra IP RTSP | USB, CSI ou RTSP : dépend de D4. Synchronisation d'horloge laptop ↔ Pi (messages à plus de 60 s ignorés) |
| Machine | Ahmed a maintenant un **Raspberry Pi 4B** ; procédure de benchmark écrite | Benchmark non lancé, donc D4 (laptop ou Pi) non décidé |

---

# VERDICT

**Ala : il ne reste que le matériel : NON**
**Ahmed : il ne reste que le matériel : NON**

### Ala : ce qui reste hors matériel, dans l'ordre

| # | Tâche | Estimation | Qui |
|---|---|---|---|
| 1 | Finir `edge_silent` (test 5 du Gate 1) : suite edge complète + `pio test -e native`, puis commit sur `ala` | 1 h (dont 15 min de tests) | Ala |
| 2 | Fusionner `ala` dans `main` par PR (tachymètre, guide de câblage, sketches de banc) ; résoudre les conflits avec les `.md` d'Ahmed ; relancer toutes les suites | 2 h | Ala (relecture : Ahmed) |
| 3 | Numéros SMS depuis `config/secrets.local.yaml` ; ne plus les écrire dans `spg_config_json.h` (les envoyer à l'ESP32 par le lien au démarrage, ou passer par un en-tête local ignoré) ; tests | 3–4 h | Ala |
| 4 | Compte farmer sur un téléphone : acquittement, commande manuelle, retour en auto, rapport `delivered` sur le vrai projet | 1 h | Ala (+ un 2e téléphone ou changer de compte) |
| 5 | Vérifier à la main l'app remaniée sur le Xiaomi avec de vraies données (haptique, info-bulles, ressenti et bande dans l'historique) | 1 h | Ala |
| 6 | Vérifier le mode et la région de la base Firestore dans la console ; décider du sort de `IAS_TSYP14/` | 15 min | Ala |
| 7 | Accord sur le contrat v1 (D7) et le déploiement (D4) avec Ahmed | 1–2 h de réunion | Ala + Ahmed |
| 8 | Écrire les vrais pilotes dans `main.cpp` (SHT31 ×2, PWM + relais, tachymètre, PC817, GSM, DS18B20) à partir des sketches de banc ; compiler. Le code peut s'écrire maintenant, la validation demande les pièces | 1–2 jours | Ala |
| 9 | Écran des alertes santé dans l'app (photo, cadre rouge, clip à la demande, confirmer/rejeter) et leur passage par le pont. Dépend du format `health_alerts` d'Ahmed et d'un stockage pour les clips (à choisir avec le plan Spark) | 2–3 jours | Ala |
| 10 | Premier essai bout en bout avec le vrai publieur d'Ahmed (publieur → broker du Pi → edge en shadow → app) | 0,5 jour | Ala + Ahmed (après l'étape 2 d'Ahmed) |

Hors logiciel mais bloquant avant le matériel : D1, D2 (source de chaleur des poussins), D3 avec le partenaire ; D10 (couverture GSM) avant la commande.

### Ahmed : ce qui reste hors matériel, dans l'ordre

| # | Tâche | Estimation | Qui |
|---|---|---|---|
| 1 | Relire et confirmer le contrat v1, répondre aux 8 points ouverts (dont l'unité et la pleine échelle d'`activity`, et `panting_fraction: null` pour l'instant) | 2–3 h (+ réunion avec Ala) | Ahmed (+ Ala) |
| 2 | Écrire le publieur MQTT : un message par zone toutes les ~10 s sur `farm/{id}/zone/{z}/vision`, utilisateur `vision`, conforme à `vision.schema.json`, avec `detections` (boîtes + identifiants de piste) et `frame_wh` | 2–3 jours | Ahmed |
| 3 | Indicateur `image_quality.ok` (sauts de luminosité, auto-exposition, image noire ou figée) dans le publieur | 0,5–1 jour | Ahmed |
| 4 | Tests de son code : validation des messages contre le schéma, publieur sur un broker de test, petite vidéo de référence ; corriger `video_test.py` (`device=0` en dur) et ajouter `lap` aux dépendances | 1 jour | Ahmed |
| 5 | Lancer `pi_benchmark.py` sur le Pi 4B, puis décider D4 avec Ala (et donc la caméra : CSI sur le Pi ou USB/RTSP sur le laptop) | 0,5 jour | Ahmed (+ Ala pour la décision) |
| 6 | Alertes santé : règle relative avec ligne de base (immobile alors que sa zone bouge, 10–30 min), confiance ≥ 0,7, au plus une alerte par piste et par heure, clips ≤ 10 s conservés côté laptop ou edge | 3–5 jours | Ahmed |
| 7 | Halètement : dire si et quand c'est mesurable (étude + petit jeu étiqueté), sinon le déclarer hors du pilote | 1–2 jours | Ahmed |
| 8 | Nuit / faible lumière : choisir la solution (IR, ou lampe toujours allumée) et la tester sur une vidéo sombre | 1–2 jours | Ahmed |
| 9 | Gros fichiers : sortir les `.mp4` et `.pt` du suivi normal (Git LFS ou release) pour les prochains ajouts | 1 h | Ahmed |
| 10 | Une fois la caméra posée : contour de l'enclos, mangeoires et abreuvoirs ; ~200 images de Zaghouan étiquetées, découpées par jour, ré-entraînement ; calibration Gate 2 avec Ala | 3–4 jours | Ahmed (+ Ala pour le Gate 2) |

Le point 10 dépend de l'installation de la caméra : il ne peut commencer qu'après le matériel, mais c'est du travail logiciel et d'annotation.
