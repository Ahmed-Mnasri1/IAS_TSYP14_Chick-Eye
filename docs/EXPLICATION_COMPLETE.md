   # Smart Poultry Guardian : l'explication complète pour débutant

   Ce document explique tout le projet à quelqu'un qui connaît les bases de la programmation, mais rien à l'IoT, à MQTT, à Firebase ou à Flutter. Si un mot te bloque, il est dans le [glossaire](#10-glossaire).

   **État décrit : le dépôt au 9 novembre 2026.** Les chiffres viennent du code, de la configuration et des résultats de tests. Les valeurs de simulation de la section 7 viennent d'un passage de tous les scénarios sur le code actuel.

   **La règle la plus importante à retenir :** presque tout a été testé en simulation. Aucun poussin réel, aucun capteur réel et aucun ESP32 réel n'ont encore été utilisés. La [section 9](#9-ce-qui-est-réel-simulé-ou-manquant) dit exactement ce qui est réel.

   ---

   ## 1. Le projet en 10 lignes

   1. **Le problème.** Dans un poulailler, le climat est réglé par un thermostat qui ne regarde jamais les poulets.
   2. Les poussins souffrent vite de la chaleur, du froid ou d'un ventilateur en panne, souvent la nuit, quand personne ne les voit.
   3. **L'idée.** Des capteurs mesurent l'air, un ventilateur est piloté automatiquement, et l'éleveur est prévenu sur son téléphone.
   4. Une caméra observera le comportement des poussins (halètement, regroupement) pour confirmer ce que disent les capteurs.
   5. **Le pilote prévu.** Un enclos de 80 × 60 cm avec 5 poussins, à Zaghouan. Ce chiffre est provisoire.
   6. **Le principe de sécurité.** Une petite carte, l'ESP32, garde toujours le dernier mot, même si tout le reste tombe en panne.
   7. **Ta partie (Ala).** Le contrôle du climat, le programme de sécurité, l'agent intelligent, le serveur local, le lien avec le cloud et l'application mobile.
   8. **La partie d'Ahmed.** La vision par ordinateur : détecter et suivre les poulets dans la vidéo (dossier `cv-feasibility/`).
   9. **Le lien entre les deux.** Un format de message appelé « contrat vision v1 ». Il est encore provisoire, car Ahmed ne l'a pas validé.
   10. **Où on en est.** Le logiciel fonctionne en simulation et l'application a reçu de vraies notifications sur un vrai téléphone. Le matériel n'est pas encore acheté.

   Le chemin complet d'une information ressemble à ceci :

   ```
   Capteurs ──> ESP32 ──USB──> Raspberry Pi ──internet──> Firebase ──> Téléphone
   Ventilateur <── ESP32 <── Agent sur le Pi <── (commandes de l'éleveur)
   Caméra ──> Vision d'Ahmed ──> Raspberry Pi
   SMS d'urgence : directement depuis l'ESP32, sans internet
   ```

   ---

   ## 2. L'arborescence du dépôt

   Légende : **[code]** code réel qui tournera à la ferme, **[simu]** simulation, **[test]**, **[config]**, **[doc]**.

   ```
   tsyp/
   ├── ROADMAP.md                         [doc]    Plan de travail, décisions, état et résultats
   ├── design_system.md                   [doc]    Conception détaillée (matériel, logique, interface)
   ├── architecture.md                    [doc]    Architecture générale
   ├── overview.md, problem.md            [doc]    Présentation du projet et du problème
   ├── anomaly-detection-plan.md          [doc]    Plan de la détection d'anomalies (Ahmed)
   │
   ├── config/                            [config] Tous les réglages, sans recompiler
   │   ├── farm.yaml                      [config] Ferme, enclos, délais, réglages cloud
   │   ├── age_curve.yaml                 [config] Température cible selon l'âge des poussins
   │   ├── agent.yaml                     [config] Réglages de l'agent L1, L2, L3 et de la vision
   │   ├── safety.yaml                    [config] Limites de sécurité, SMS, surveillance du ventilateur
   │   └── alarms.yaml                    [config] Priorité de chaque alarme, anti-inondation
   │
   ├── shared/schemas/                    [config] Les 11 formats de messages (JSON Schema)
   │
   ├── edge/                                       Le logiciel du Raspberry Pi, en Python
   │   ├── spg/config.py                  [code]   Charge les fichiers YAML
   │   ├── spg/climate.py                 [code]   Indice de stress, calculs d'humidité
   │   ├── spg/schemas.py                 [code]   Vérifie les messages
   │   ├── spg/events.py                  [code]   Gestionnaire d'événements
   │   ├── spg/kpi.py                     [code]   Indicateurs de performance
   │   ├── spg/controller/hal.py          [code]   Interfaces vers le matériel
   │   ├── spg/controller/safety.py       [code]   Référence Python du contrôleur de sécurité
   │   ├── spg/agent/rules.py             [code]   Agent L1 (règles)
   │   ├── spg/agent/l2.py, l2_model.py   [code]   Agent L2 (prédiction)
   │   ├── spg/agent/l3.py                [code]   Agent L3 (comportement)
   │   ├── spg/agent/monitor.py           [code]   Surveillance chaleur, froid, humidité
   │   ├── spg/agent/scheduler.py         [code]   Calendrier de la comparaison A/C
   │   ├── spg/agent/vision_ingest.py     [code]   Calcule les indices à partir de la vision
   │   ├── spg/runtime/topics.py          [code]   Noms des sujets MQTT
   │   ├── spg/runtime/bus.py             [code]   Connexion MQTT, ou bus en mémoire pour les tests
   │   ├── spg/runtime/edge_main.py       [code]   Programme principal du Pi
   │   ├── spg/runtime/serial_link.py     [code]   Pont entre le câble USB et MQTT
   │   ├── spg/runtime/vision_csv_adapter.py [code] Rejoue un enregistrement d'Ahmed
   │   ├── spg/runtime/esp32_sim_main.py  [simu]   Faux monde : enclos + ESP32 + caméra + éleveur
   │   ├── spg/runtime/replay.py          [simu]   Rejoue un scénario à travers MQTT
   │   ├── spg/sim/                       [simu]   Physique de l'enclos, poussins, pannes
   │   ├── scenarios/*.yaml               [simu]   14 scénarios
   │   ├── mosquitto/mosquitto.conf, acl  [config] Réglages et droits du serveur MQTT
   │   ├── tools/                         [code]   Génère la config et les vecteurs du firmware
   │   └── tests/                         [test]   279 tests Python
   │
   ├── backend/
   │   ├── edge_api/                      [code]   Base SQLite et API FastAPI sur le Pi
   │   ├── bridge/                        [code]   Pont vers Firebase
   │   └── tests/                         [test]   60 tests, et deux bancs d'essai complets
   │
   ├── firebase/
   │   ├── firestore.rules                [code]   Règles de sécurité de la base cloud
   │   ├── firebase.json, .firebaserc     [config] Émulateur et projet par défaut (demo-spg)
   │   └── tests/                         [test]   Tests des règles et lanceurs de tests complets
   │
   ├── app/                                        L'application mobile Flutter
   │   ├── lib/screens/                   [code]   Les écrans
   │   ├── lib/services/                  [code]   Accès à Firebase, état de la connexion
   │   ├── lib/models/                    [code]   Données (état, alerte, historique)
   │   ├── lib/widgets/, lib/theme/       [code]   Composants visuels et thème
   │   ├── assets/fonts/                  [code]   Police Manrope
   │   ├── test/                          [test]   95 tests
   │   ├── integration_test/              [test]   Test complet dans Chrome, captures d'écran
   │   └── tool/screenshots.ps1           [test]   Produit les captures d'écran
   │
   ├── firmware/                                   Le programme de l'ESP32, en C++
   │   ├── lib/spg_safety/src/            [code]   Sécurité, HAL, liaison série, nœud
   │   ├── src/main.cpp                   [code]   Point d'entrée (pilotes encore factices)
   │   ├── include/spg_config_json.h      [config] Configuration générée, ne pas modifier à la main
   │   ├── test/                          [test]   36 tests sur PC
   │   ├── tests_bench/                   [test]   Petits programmes pour tester le câblage
   │   └── README.md                      [doc]    Brochage
   │
   ├── docs/
   │   ├── shopping_list.md               [doc]    Liste des pièces
   │   ├── bench_gate1.md                 [doc]    Procédure de validation sur banc
   │   ├── vision-contract.md             [doc]    Contrat avec Ahmed
   │   └── wiring/                        [doc]    Guide de câblage, schémas, PDF, projet Wokwi
   │
   ├── cv-feasibility/                    [code]   Le travail d'Ahmed (modèles, scripts, résultats)
   └── poster/                            [doc]    Le poster du projet
   ```

   Certains dossiers ne sont pas dans Git et doivent le rester : `secrets/` (clé privée Firebase), `runs/` (sorties de simulation), `app/build/`. Le dossier `IAS_TSYP14/` est une copie parasite, jamais ajoutée au dépôt.

   ---

   ## 3. Chaque composant

   ### 3.1 Les fichiers de configuration

   - **Ce que ça fait.** Ils contiennent tous les nombres réglables : température cible, délais, limites.
   - **Pourquoi.** On change un réglage sans toucher au code. Un agronome peut les relire.
   - **Entrées et sorties.** Entrée : le texte YAML. Sortie : des objets Python chargés par `spg/config.py`.
   - **Fichiers.** `config/*.yaml`.
   - **Technologie.** YAML, car il se lit facilement et accepte les commentaires, contrairement à JSON.

   Valeurs à connaître :

   | Réglage | Valeur | Fichier |
   |---|---|---|
   | Boucle de sécurité de l'ESP32 | 5 s | `farm.yaml` |
   | Télémétrie envoyée | 10 s | `farm.yaml` |
   | Décision de l'agent | 30 s | `farm.yaml` |
   | Une commande de l'agent reste valable | 120 s | `farm.yaml` |
   | Vision trop vieille au-delà de | 60 s | `farm.yaml` |
   | Température cible au jour 0 | 30 °C | `age_curve.yaml` |
   | Température cible au jour 21 | 22 °C | `age_curve.yaml` |
   | Ventilation minimale à tout âge | 20 % | `age_curve.yaml` |
   | Ventilateur maximal au jour 0 | 30 % | `age_curve.yaml` |
   | Bande d'humidité au jour 21 | 50 à 70 % | `age_curve.yaml` |

   **Attention :** les valeurs de `age_curve.yaml` sont marquées comme provisoires. Elles suivent la forme du guide Aviagen Ross, mais doivent être confirmées avec le partenaire de la ferme.

   Entre deux lignes du tableau, la valeur est calculée par interpolation linéaire. Par exemple, le jour 25 donne une cible de 20,5 °C environ.

   Le firmware de l'ESP32 ne lit pas le YAML. L'outil `edge/tools/export_firmware_config.py` le transforme en `firmware/include/spg_config_json.h`. Un test échoue si ce fichier n'est plus à jour.

   ### 3.2 Les schémas de messages

   - **Ce que ça fait.** Ils décrivent la forme exacte de chaque message : champs obligatoires, types, limites.
   - **Pourquoi.** Chaque programme vérifie ce qu'il reçoit. Un message mal formé est détecté au lieu de provoquer un bug plus tard.
   - **Entrées et sorties.** Entrée : un message JSON. Sortie : la liste des erreurs, vide si tout va bien.
   - **Fichiers.** `shared/schemas/*.schema.json` (11 fichiers) et `edge/spg/schemas.py`.
   - **Technologie.** JSON Schema, un standard reconnu dans tous les langages. C'est important car le projet mélange Python, C++ et Dart.

   Les 11 schémas : `common`, `telemetry`, `alarm`, `alarm_ack`, `agent_command`, `manual_command`, `decision`, `edge_heartbeat`, `event`, `event_feedback`, `vision`.

   ### 3.3 L'indice de stress (la « température ressentie »)

   - **Ce que ça fait.** Il transforme la température et l'humidité en une seule valeur : la température que ressentent les poussins.
   - **Pourquoi.** Un air chaud et humide est plus dur à supporter, car les poulets se refroidissent en haletant, et cela marche mal dans l'air humide.
   - **Entrées.** Température de l'air, humidité, température cible.
   - **Sorties.** L'indice, et l'erreur en °C par rapport à la cible.
   - **Fichier.** `edge/spg/climate.py`, classe `StressIndex`.
   - **Technologie.** Python pur. Deux méthodes sont disponibles : `rh_adjusted` (utilisée) et `thi_broiler`.

   La formule utilisée est :

   ```
   ressenti = T + 0,22 × (HR − 60)
   erreur   = ressenti − température cible
   ```

   **Exemple.** Cible 22 °C, air à 23 °C, humidité 70 %. Le ressenti vaut 23 + 0,22 × 10 = 25,2 °C. L'erreur vaut +3,2 °C.

   Deux détails :

   - L'humidité est limitée entre 30 et 90 % dans le calcul.
   - L'air sec ne compte pas comme du froid (`apply_when_dry: false`). Un ventilateur ne peut ni chauffer ni humidifier : cela déclencherait des alarmes impossibles à résoudre.

   ### 3.4 La HAL (couche d'abstraction matérielle)

   - **Ce que ça fait.** Elle définit ce que le programme attend du matériel, sans dire quel matériel est utilisé. Par exemple : « donne-moi la vitesse du ventilateur ».
   - **Pourquoi.** Le même code de sécurité fonctionne avec des capteurs simulés aujourd'hui et de vrais capteurs demain.
   - **Interfaces.** `THSensor` (température et humidité), `Actuator` (ventilateur), `Tachometer` (vitesse), `PowerMonitor` (secteur), `SmsModem`, `TempProbe` (sonde de référence).
   - **Fichiers.** `edge/spg/controller/hal.py`, `firmware/lib/spg_safety/src/hal.h`, simulation dans `edge/spg/sim/hal_sim.py`.
   - **Technologie.** `Protocol` en Python, classes virtuelles en C++. C'est de la programmation orientée objet classique.

   Seul le type d'actionneur `fan` est accepté. Un autre type est refusé tant que ses règles de sécurité n'existent pas.

   ### 3.5 Le contrôleur de sécurité (la logique de l'ESP32)

   C'est la partie la plus importante. **Il a toujours le dernier mot.** Il fonctionne sans Raspberry Pi, sans agent et sans internet.

   - **Entrées.** Deux capteurs SHT31, tachymètre, état du secteur, commandes de l'agent, commandes de l'éleveur, signal de vie du Pi.
   - **Sorties.** Le pourcentage du ventilateur, la télémétrie, les alarmes, les SMS.
   - **Fichiers.** `edge/spg/controller/safety.py` (référence Python) et `firmware/lib/spg_safety/src/safety.cpp` (version réelle).
   - **Technologie.** Python pour tester facilement, C++ pour l'ESP32. Les deux doivent donner exactement le même résultat.

   Toutes les 5 secondes, il fait ces cinq étapes :

   1. **Vérifier les capteurs.** Une mesure est rejetée si elle est hors plage (−10 à 60 °C), si elle saute de plus de 3 °C par minute, ou si elle n'a pas changé depuis 15 minutes. Si les deux capteurs diffèrent de plus de 2 °C, l'état devient `degraded`. La valeur utilisée est la moyenne des capteurs valides.
   2. **Choisir un pourcentage selon le mode.**
      - `AUTO` : la dernière commande de l'agent, si elle a moins de 120 s.
      - `MANUAL` : la valeur de l'éleveur.
      - `FALLBACK` : un thermostat simple, si l'agent se tait.
      - Sans capteur valide, il garde la dernière valeur, jamais sous la ventilation minimale.
   3. **Appliquer les limites.**
      - Rester entre la ventilation minimale et le maximum de l'âge.
      - **Verrou froid :** si l'air est à plus de 1 °C sous la cible, le ventilateur reste au minimum, même en mode manuel.
      - **Urgence chaleur :** au-dessus de cible + 5 °C, ou de 35 °C, le ventilateur passe à 100 %.
      - **Rampe :** au maximum 30 % de variation par minute, sauf en urgence chaleur.
   4. **Piloter et vérifier le ventilateur.** Il compare la vitesse lue à la vitesse attendue (30 tr/min par %). Sous 40 % de la vitesse attendue pendant 20 s, l'alarme `fan_stopped` se déclenche. Une coupure de courant masque cette alarme : une seule cause, une seule alarme.
   5. **Envoyer les SMS critiques.** Un SMS part si l'alarme critique n'est pas acquittée après 120 s, ou après 30 s si l'application est injoignable. Il est répété toutes les 30 minutes. Tous les destinataires sont prévenus en même temps.

   Au démarrage, il se met d'abord à la ventilation minimale, en mode `FALLBACK`. Il faut 2 commandes valides pour repasser en `AUTO`.

   ### 3.6 Le firmware

   - **Ce que ça fait.** C'est le programme qui tournera réellement sur l'ESP32. Il reprend ligne à ligne la logique Python.
   - **Pourquoi.** Python ne tourne pas sur un ESP32. Une carte à quelques euros, sans système d'exploitation, est simple et fiable.
   - **Entrées et sorties.** Les mêmes qu'en 3.5, plus les messages sur le câble USB.
   - **Fichiers.** `firmware/lib/spg_safety/src/` : `safety`, `spg_config`, `hal.h`, `link` (trames), `node` (organisation générale). Et `src/main.cpp`.
   - **Technologie.** C++17, framework Arduino, PlatformIO (outil de compilation), ArduinoJson.

   Une trame sur le câble ressemble à ceci, avec un code de contrôle à la fin pour détecter une corruption :

   ```
   {"t":"telemetry","m":{...}}*A1B2
   ```

   Il y a deux chiens de garde (watchdogs) : un matériel de 10 s, un logiciel de 30 s. Si le programme se bloque, la carte redémarre et remet la ventilation minimale.

   **Limite actuelle :** le firmware compile pour l'ESP32, mais `main.cpp` contient des pilotes factices. Il ne lit pas encore les vrais capteurs.

   ### 3.7 L'agent L1 (règles)

   - **Ce que ça fait.** Toutes les 30 s, il choisit un palier de ventilation à partir de la température ressentie, et explique sa décision en texte.
   - **Pourquoi.** Des règles simples sont compréhensibles, testables et servent de référence aux agents plus avancés.
   - **Entrée.** La télémétrie. **Sorties.** Une décision, et une commande si les capteurs sont valides.
   - **Fichier.** `edge/spg/agent/rules.py`.
   - **Technologie.** Python pur. Pas d'apprentissage automatique, car on manque de données et il faut pouvoir tout expliquer.

   Les paliers valent : minimum (20 %), 30 %, 45 %, 60 %, 80 %, 100 %.

   Les seuils de montée dépendent de la bande de l'âge : 0,2, 0,4, 0,6, 0,8 et 1,0 fois `band_high`. Le ventilateur atteint donc son maximum avant que les poussins sortent de la bande.

   Trois mécanismes évitent les oscillations :

   - **Hystérésis :** pour redescendre, l'erreur doit passer 0,4 °C sous le seuil.
   - **Temps minimal :** au moins 180 s entre deux changements.
   - **Un palier à la fois.**

   Côté froid, le ventilateur revient à la ventilation minimale immédiatement. L'humidité trop élevée ajoute un palier, mais jamais quand les poussins ont froid.

   ### 3.8 L'agent L2 (prédiction)

   - **Ce que ça fait.** Il utilise les mêmes règles que L1, mais sur l'erreur **prévue dans 7 minutes**, pour agir plus tôt.
   - **Pourquoi.** Anticiper devrait éviter de dépasser la bande.
   - **Entrées.** La télémétrie et l'historique SQLite des 48 dernières heures.
   - **Sortie.** La même que L1.
   - **Fichiers.** `edge/spg/agent/l2.py`, `l2_model.py`.
   - **Technologie.** Moindres carrés à deux paramètres en Python pur, sans bibliothèque. Le modèle est `dI/dt = (k0 + k1 × ventilateur) × (Ia − I)`.

   Il revient à L1 au moindre doute : pas de modèle, modèle de plus de 72 h, mode manuel, ou mauvaise qualité d'ajustement. La prédiction ne peut pas changer l'erreur de plus de 1 °C.

   **Résultat honnête : L2 n'a jamais battu L1 dans l'enclos.** Il reste désactivé (`level: L1`). Voir la section 7.

   ### 3.9 L'agent L3 (comportement)

   - **Ce que ça fait.** Il ajuste le palier d'au plus ±1 en fonction du comportement vu par la caméra.
   - **Pourquoi.** Les poussins montrent leur inconfort avant que les capteurs ne l'expliquent.
   - **Entrées.** La décision de base, la télémétrie, les indices de vision.
   - **Sorties.** Une correction éventuelle, ou un événement d'observation.
   - **Fichier.** `edge/spg/agent/l3.py`.
   - **Technologie.** Python pur, avec un score pondéré.

   ```
   score = 0,6 × max(s_T, 0) + 0,4 × s_C
   s_C   = 0,5 × halètement + 0,3 × dispersion + 0,2 × activité
   ```

   Une correction +1 demande un score d'au moins 0,6. Ses règles de sécurité sont strictes :

   - La caméra ne décide jamais seule. Il faut l'accord de la température.
   - Jamais de ventilation ajoutée côté froid.
   - Le comportement doit durer au moins 120 s (300 s pour le regroupement).
   - Sans confirmation par la température, il crée seulement un événement de basse priorité.

   Il est en mode `shadow` par défaut : il calcule et enregistre, mais n'agit pas.

   ### 3.10 Le moniteur climatique

   - **Ce que ça fait.** Il décide si les conditions méritent une alerte : `heat_stress`, `cold_stress`, `high_humidity`, `low_humidity`.
   - **Pourquoi.** Il est séparé de l'agent, pour signaler les problèmes de la même façon quel que soit le niveau d'agent.
   - **Entrée.** La télémétrie. **Sortie.** Des changements d'état, avec un diagnostic en texte.
   - **Fichier.** `edge/spg/agent/monitor.py`.
   - **Technologie.** Python, avec un filtre appelé anti-rebond.

   | Condition | Déclenchement | Délai d'activation | Délai de fin |
   |---|---|---|---|
   | `heat_stress` | Erreur > bande haute + 1 °C | 60 s | 300 s |
   | `cold_stress` | Erreur < −(bande basse + 0,5 °C) | 60 s | 300 s |
   | `high_humidity` | HR > maximum + 5 % | 600 s | 600 s |
   | `low_humidity` | HR < minimum − 10 % | 1800 s | 1800 s |

   Sans ces délais, une valeur proche du seuil enverrait des alarmes en boucle.

   ### 3.11 Le gestionnaire d'événements

   - **Ce que ça fait.** Il transforme les alarmes en « événements » suivis du début à la fin : détecté, envoyé, acquitté, résolu.
   - **Pourquoi.** Trop d'alarmes, et l'éleveur les ignore. Ce module applique les principes de la norme industrielle ISA-18.2.
   - **Entrées.** Alarmes, conditions, alertes vision, retours de l'éleveur.
   - **Sorties.** Les mises à jour d'événements et les notifications à envoyer.
   - **Fichier.** `edge/spg/events.py`.
   - **Technologie.** Python pur, et une machine à états.

   Les états sont : `ACTIVE_UNACK` → `ACTIVE_ACK` → `CLOSED`, ou `ACTIVE_UNACK` → `RTN_UNACK` → `CLOSED`.

   Les règles principales :

   - Une seule alarme active par zone, type et clé.
   - Une condition qui revient dans les 600 s rouvre le même événement.
   - Les priorités basses sont enregistrées, sans notification.
   - Au maximum 3 notifications par 10 minutes et par zone. Le surplus part en un résumé. **Les alarmes critiques ne sont jamais retenues.**
   - Un événement non résolu après 1800 s envoie une seconde notification, une seule fois.

   ### 3.12 Les KPI

   - **Ce que ça fait.** Ils mesurent la qualité du système : temps dans la bande, délai d'alerte, temps de marche du ventilateur.
   - **Pourquoi.** Pour prouver avec des chiffres que ça marche. Le même code servira pour la simulation et pour le vrai pilote.
   - **Entrées.** Les journaux : télémétrie, événements, SMS, décisions.
   - **Sortie.** Un dictionnaire de résultats, écrit dans `kpi.json`.
   - **Fichier.** `edge/spg/kpi.py`.
   - **Technologie.** Python et le module `statistics`.

   Objectifs : 90 % du temps dans la bande, et une alerte en moins de 2 minutes.

   Ce pilote ne peut pas prouver un effet sur la croissance ou la mortalité : 5 poussins, c'est trop peu.

   ### 3.13 Le simulateur et les scénarios

   - **Ce que ça fait.** Il imite un enclos, ses poussins, la météo et les pannes.
   - **Pourquoi.** On peut tester 24 heures de panne en quelques secondes, sans matériel et sans risque pour des animaux.
   - **Entrée.** Un fichier scénario. **Sortie.** Les journaux et les KPI dans `runs/`.
   - **Fichiers.** `edge/spg/sim/` (`house.py`, `birds.py`, `hal_sim.py`, `runner.py`, `run.py`) et `edge/scenarios/`.
   - **Technologie.** Python avec une horloge simulée. Avec la même graine aléatoire, le résultat est identique à chaque fois.

   Le modèle de l'enclos est un bilan de chaleur et d'humidité. Le volume est de 0,24 m³, le ventilateur fait 40 m³/h, la lampe 250 W. **Ces paramètres sont des hypothèses, non mesurées.**

   Les 14 scénarios :

   | Scénario | Ce qu'il teste |
   |---|---|
   | `winter_brooding` | Démarrage de jeunes poussins en hiver |
   | `warm_day_regulation` | Journée chaude, cas normal |
   | `heat_wave` | Canicule, test de résistance |
   | `fan_failure` | Panne du ventilateur |
   | `power_cut_offline` | Coupure de courant sans internet |
   | `sensor_faults` | Capteur bloqué, absent, ou aberrant |
   | `agent_crash` | Plantage de l'agent ou du Pi |
   | `manual_override` | Contrôle manuel |
   | `heater_failure_night` | Panne de chauffage de la ferme, la nuit |
   | `cold_no_heater` | Froid, sans chauffage |
   | `ac_comparison` | Comparaison des modes A et C |
   | `heat_panting` | Halètement confirmé par la chaleur |
   | `false_panting` | Halètement sans chaleur |
   | `huddle_cold` | Regroupement par le froid |

   ### 3.14 Le runtime MQTT et Mosquitto

   - **Ce que ça fait.** MQTT est le système de messagerie entre les programmes. Mosquitto est le serveur qui distribue ces messages.
   - **Pourquoi.** Chaque programme publie sans connaître ses destinataires. On peut donc redémarrer ou ajouter un programme sans toucher aux autres.
   - **Fichiers.** `edge/spg/runtime/` (`topics.py`, `bus.py`, `edge_main.py`, `serial_link.py`), `edge/mosquitto/`.
   - **Technologie.** Mosquitto et la bibliothèque paho-mqtt. MQTT est léger et standard en IoT, et fonctionne sans internet.

   Le serveur écoute seulement en local (`127.0.0.1:1883`) et refuse les connexions anonymes. Chaque appareil a son propre compte avec des droits précis. Par exemple, la caméra ne peut pas commander le ventilateur.

   | Compte | Peut publier | Rôle |
   |---|---|---|
   | `esp32-z1` | télémétrie, alarmes, statut | Le contrôleur |
   | `edge` | commandes agent, décisions, événements, notifications | L'agent |
   | `vision` | vision | La caméra d'Ahmed |
   | `bridge` | commandes manuelles, retours, statut cloud | Le pont Firebase |
   | `sim` | outils de simulation | Développement seulement |

   Le même code peut utiliser un bus en mémoire (`LocalBus`) pour des tests rapides, ou le vrai Mosquitto.

   ### 3.15 Le backend SQLite + FastAPI

   - **Ce que ça fait.** Il enregistre tous les messages sur le Pi et les rend disponibles par une API web locale.
   - **Pourquoi.** Les données restent à la ferme, même sans internet. Elles servent aussi à l'agent L2 et aux KPI.
   - **Entrées.** Tous les messages MQTT et les requêtes HTTP.
   - **Sorties.** Des réponses JSON, et des commandes sur MQTT.
   - **Fichiers.** `backend/edge_api/` : `db.py`, `ingest.py`, `api.py`, `main.py`.
   - **Technologie.** SQLite, une base dans un seul fichier, sans serveur, en mode WAL (lectures et écritures simultanées). FastAPI, car il est simple et génère sa documentation.

   Principales routes (port 8080). Toutes sauf `/health` exigent un jeton secret :

   | Route | Rôle |
   |---|---|
   | `GET /health` | État du service |
   | `GET /zones/{z}/state` | Dernier état |
   | `GET /zones/{z}/history` | Historique |
   | `GET /events` | Événements |
   | `POST /events/{id}/feedback` | Acquitter, confirmer, rejeter |
   | `POST /zones/{z}/manual` | Commande manuelle |
   | `GET /zones/{z}/kpis` | Indicateurs |

   ### 3.16 Le pont Firebase et les règles Firestore

   - **Ce que ça fait.** Il copie l'état de la ferme vers le cloud, envoie les notifications, et rapporte les commandes de l'éleveur vers la ferme.
   - **Pourquoi.** Le téléphone doit fonctionner partout, sans se connecter directement à la ferme.
   - **Fichiers.** `backend/bridge/` : `firebase_bridge.py`, `outbox.py`, `cloud.py`, `main.py`, et `firebase/firestore.rules`.
   - **Technologie.** Firebase offre gratuitement base de données, connexion des utilisateurs et notifications, sans serveur à gérer. On utilise le plan gratuit Spark, donc sans Cloud Functions.

   Comment il économise les écritures (limite gratuite : 20 000 par jour) :

   | Donnée | Fréquence | Écritures par jour |
   |---|---|---|
   | État actuel | Environ 1 par minute, et dès qu'une alarme ou le mode change | ~1 440 |
   | Historique | Moyennes de 5 minutes | 288 |
   | Total mesuré sur une journée simulée | | ~1 729 |

   Si internet tombe, les données attendent dans une « boîte d'envoi » SQLite et partent au retour de la connexion.

   Une commande de l'éleveur suit cet état : `pending` → `sent` → `applied` ou `clamped`. Elle peut aussi finir `rejected`, `expired` (plus de 60 s) ou `unconfirmed` (pas de confirmation en 30 s).

   **Une commande trop vieille n'est jamais appliquée.** Sinon, un ordre tapé pendant une coupure ferait bouger le ventilateur plus tard, sans prévenir.

   Les règles Firestore vérifient chaque accès côté serveur :

   | Rôle | Lire | Confirmer ou rejeter | Acquitter | Ventilateur manuel |
   |---|---|---|---|---|
   | `farmer` | oui | oui | oui | oui |
   | `team` | oui | oui | non | non |

   L'application ne peut écrire que ses jetons de notification et de nouvelles commandes, qu'elle ne peut plus modifier ensuite. Le pont vérifie le rôle une deuxième fois.

   ### 3.17 L'application Flutter

   - **Ce que ça fait.** Elle montre l'état de la ferme, les alertes, et permet le contrôle manuel.
   - **Pourquoi Flutter.** Un seul code pour Android et le web. Les tests dans Chrome utilisent donc la vraie application.
   - **Entrées.** Les données Firestore, les notifications FCM, les actions de l'utilisateur.
   - **Sorties.** Des documents de commande dans Firestore.
   - **Fichiers.** `app/lib/screens/`, `services/farm_repository.dart`, `services/link_status.dart`, `models/`, `widgets/`, `theme/`.
   - **Technologie.** Flutter et Dart, `fl_chart` pour les courbes, la police Manrope intégrée pour qu'elle s'affiche sans internet.

   **Écrans :**

   | Écran | Fichier | Contenu |
   |---|---|---|
   | Connexion | `login_screen.dart` | E-mail et mot de passe |
   | Accueil | `home_screen.dart` | Les 4 onglets, le badge d'alertes, le bandeau hors ligne |
   | Live | `live_screen.dart` | Cadran de température ressentie, bande d'âge, air, humidité, ventilateur animé, mode, dernière décision de l'agent |
   | Alerts | `alerts_screen.dart` | Cartes par priorité, durée, état, acquittement, confirmation ou fausse alarme |
   | Control | `control_screen.dart` | Curseur, confirmation obligatoire, valeur demandée et appliquée, retour automatique |
   | History | `history_screen.dart` | Température, humidité, ventilateur sur 6 h, 24 h, 7 jours, avec la bande cible |

   Détails utiles :

   - La ferme est affichée hors ligne après 180 s sans mise à jour, soit 3 mises à jour manquées.
   - Les commandes passent par une transaction Firestore. Sans connexion, elles échouent immédiatement au lieu de partir plus tard.
   - L'interface est en anglais, comme les textes des alertes produits par le Pi.

   ### 3.18 L'adaptateur vision et le contrat avec Ahmed

   - **Ce que ça fait.** Le contrat définit le message qu'Ahmed doit envoyer. L'adaptateur convertit son enregistrement vidéo existant dans ce format.
   - **Pourquoi.** Tu as pu avancer sans attendre son programme de publication.
   - **Entrées.** Le fichier `cv-feasibility/results/video_test/timeseries.csv`.
   - **Sorties.** Des messages `vision`, 1 toutes les 10 s.
   - **Fichiers.** `docs/vision-contract.md`, `shared/schemas/vision.schema.json`, `edge/spg/agent/vision_ingest.py`, `edge/spg/runtime/vision_csv_adapter.py`.
   - **Technologie.** Le modèle YOLO11n et le suivi ByteTrack côté Ahmed. Python et JSON côté contrôle.

   Le principe : **Ahmed envoie des données brutes** (boîtes, comptage, activité), et le Pi calcule les indices. Ainsi, le modèle de vision reste indépendant de la logique de contrôle.

   Les indices sont ignorés si la donnée a plus de 60 s, si l'image est mauvaise, ou si le comptage s'écarte du troupeau de plus de 1 oiseau. Un indice absent signifie « pas d'information », jamais zéro.

   ---

   ## 4. Comment les parties se parlent

   Tous les sujets commencent par `farm/zaghouan-01/`. Le chemin réel est `farm/zaghouan-01/zone/1/telemetry`, par exemple.

   La colonne **QoS** indique la garantie de livraison : 0 = au mieux, 1 = au moins une fois.

   | Sujet (après `farm/zaghouan-01/`) | Envoyé par | Reçu par | QoS | Rôle |
   |---|---|---|---|---|
   | `zone/1/telemetry` | ESP32 | Agent, pont, base | 0 | État toutes les 10 s |
   | `zone/1/alarm` | ESP32 | Agent, base | 1 | Début ou fin d'une alarme |
   | `zone/1/status` | ESP32 | Personne pour l'instant (droits prévus pour l'agent et le pont) | 1, conservé | L'ESP32 est-il connecté ? |
   | `zone/1/cmd/agent` | Agent | ESP32, base | 1 | Pourcentage voulu |
   | `zone/1/cmd/manual` | Pont, API | ESP32, base | 1 | Ordre de l'éleveur |
   | `zone/1/alarm_ack` | Agent | ESP32 | 1 | L'éleveur a acquitté : arrêter les SMS |
   | `zone/1/agent/decision` | Agent | Pont, base | 0 | Décision et explication |
   | `zone/1/vision` | Vision d'Ahmed | Agent, base | 0 | Données de la caméra |
   | `edge/heartbeat` | Agent | ESP32 | 1, conservé | Le Pi est vivant, internet est-il joignable ? |
   | `events` | Agent | Pont, base | 1 | Mise à jour d'un événement |
   | `events/{id}/feedback` | Pont, API | Agent, base | 1 | Acquitter, confirmer, rejeter |
   | `notify` | Agent | Pont, base | 1 | Notification à envoyer |
   | `bridge/status` | Pont | Agent | 1, conservé | Le cloud est-il joignable ? |
   | `sim/clock`, `sim/clock_ack` | Simulateur, agent | Agent, simulateur | 1 | Horloge de simulation seulement |

   **Un message conservé** est remis tout de suite à un programme qui vient de démarrer. Si un programme disparaît sans prévenir, le serveur publie à sa place un message prévu d'avance (LWT).

   **Exemples de messages (simplifiés), tirés d'une vraie simulation :**

   `zone/1/telemetry`

   ```json
   {"ts": "2026-12-11T11:30:10Z", "zone": 1, "mode": "AUTO", "age_days": 25.479,
   "target_c": 20.51, "band_c": [18.76, 22.51], "rh_band_pct": [50.0, 70.0],
   "t_air_c": 24.46, "rh_pct": 48.6, "sensor_status": "ok",
   "sensors": [{"id": "s1", "t_c": 24.41, "rh_pct": 48.8, "valid": true, "fault": null}],
   "t_ref_c": null, "t_out_c": null, "fan_request_pct": 100, "fan_pct": 100.0,
   "fan_rpm": 2984, "fan_running": true, "mains_ok": true, "edge_link": true,
   "overrides": [], "active_alarms": []}
   ```

   `zone/1/alarm`

   ```json
   {"ts": "2026-12-11T12:00:20Z", "zone": 1, "type": "fan_stopped", "active": true,
   "detail": "fan commanded 100 % but tachometer reads 6 rpm"}
   ```

   `zone/1/cmd/agent`

   ```json
   {"ts": "2026-12-11T12:00:00Z", "zone": 1, "seq": 1441, "fan_pct": 100.0, "stage": 5,
   "ttl_s": 120, "decision_id": "d1-1796990400-1440"}
   ```

   `zone/1/cmd/manual`

   ```json
   {"ts": "2026-12-11T14:00:00Z", "zone": 1, "mode": "MANUAL", "fan_pct": 70, "user": "uid-de-l-eleveur"}
   ```

   `zone/1/alarm_ack`

   ```json
   {"ts": "2026-12-11T12:05:00Z", "zone": 1, "type": "fan_stopped", "user": "uid-de-l-eleveur"}
   ```

   `zone/1/agent/decision`

   ```json
   {"id": "d1-1796990400-1440", "level": "L1-rules", "index": 25.3, "error_c": 4.8, "stage": 5,
   "fan_pct": 100.0, "changed": false, "reasons": ["HOLD"],
   "explanation": "Age 25.5 d: target 20.5 C ... Stay at stage 5 (100 %): no stage change needed."}
   ```

   `zone/1/vision`

   ```json
   {"contract": "v1", "ts": "2026-12-11T11:59:30Z", "zone": 1, "model": "sim-flock", "bird_count": 4,
   "image_quality": {"ok": true, "reason": null}, "activity": 0.353, "frame_wh": [1296, 972],
   "detections": [{"box": [148.3, 114.4, 40, 40], "track_id": 1, "confidence": 0.9}],
   "panting_fraction": 0.948, "health_alerts": []}
   ```

   `edge/heartbeat`

   ```json
   {"ts": "2026-12-11T12:00:00Z", "alive": true, "cloud_ok": true, "agent_level": "L1"}
   ```

   `notify`

   ```json
   {"ts": "2026-12-11T03:40:30Z", "zone": 1, "kind": "alert", "event_ids": ["ev-1-1796960430-1"],
   "priority": "medium", "title": "Zone 1 MEDIUM: health alert",
   "body": "Bird inactive (confidence 0.80); check the clip."}
   ```

   `events/{id}/feedback`

   ```json
   {"ts": "2026-12-11T12:05:00Z", "event_id": "ev-1-1796960430-1", "action": "ack", "user": "uid-de-l-eleveur"}
   ```

   `bridge/status`

   ```json
   {"ts": "2026-12-11T12:05:00Z", "cloud_ok": true}
   ```

   `events` contient l'événement complet, avec ses dates, son diagnostic, son état et sa conclusion.

   **Le câble USB.** L'ESP32 ne parle pas directement à MQTT. Le programme `serial_link.py` sur le Pi fait le lien : il publie sur MQTT ce qui arrive par le câble, et inversement. Il se connecte avec le compte `esp32-z1`.

   ---

   ## 5. Trois histoires suivies dans le code

   ### Histoire 1 : un après-midi chaud

   Prenons le scénario `warm_day_regulation` : des poussins de 21 jours. La cible est 22 °C, et la bande va de 20,5 à 24 °C. Dehors, il fait plus chaud l'après-midi.

   1. **Lecture.** Toutes les 5 s, `SafetyController.tick` (`safety.py`) lit les deux capteurs et fait leur moyenne. Disons 23,0 °C et 60 % d'humidité.
   2. **Télémétrie.** Toutes les 10 s, l'ESP32 envoie `zone/1/telemetry`.
   3. **Réception.** Sur le Pi, `EdgeRuntime._handle` (`edge_main.py`) garde le dernier message.
   4. **Calcul de l'erreur.** Toutes les 30 s, `RuleAgent.step` (`rules.py`) calcule l'erreur. Le ressenti vaut 23,0 + 0,22 × 0 = 23,0 °C, donc l'erreur vaut +1,0 °C.
   5. **Choix du palier.** Avec `band_high` = 2,0 °C, les seuils valent 0,4, 0,8, 1,2, 1,6 et 2,0 °C. Une erreur de +1,0 demande le palier 2 (45 %).
   6. **Montée progressive.** L'agent ne monte que d'un palier à la fois. Il passe d'abord au palier 1, et attend au moins 180 s avant de passer au palier 2.
   7. **Vision.** `BehaviourLayer.step` (`l3.py`) ajoute les indices à la décision, sans changer la commande, car L3 est en mode `shadow`.
   8. **Envoi.** L'agent publie `agent/decision` et `cmd/agent`.
   9. **Application.** L'ESP32 reçoit la commande, garde le mode `AUTO`, et applique les limites de sécurité. Le maximum est 100 % à cet âge. La rampe limite le changement à 2,5 % par pas de 5 s.
   10. **Surveillance.** Le tachymètre confirme que le ventilateur tourne.
   11. **Téléphone.** Le pont écrit l'état environ une fois par minute dans Firestore. L'écran Live se met à jour tout seul.
   12. **Le soir.** La température baisse. L'erreur doit passer sous le seuil moins 0,4 °C pour redescendre d'un palier.

   **Résultat simulé :** 100 % du temps dans la bande, 0,29 changement de palier par heure, ventilateur à 29,1 % en moyenne, aucune alerte.

   Si la chaleur continuait, `heat_stress` se déclencherait quand l'erreur dépasse 3,0 °C pendant 60 s. L'urgence chaleur viendrait à 27 °C, ou à plus de 35 °C dans tous les cas : le ventilateur passerait à 100 %.

   **Limite physique :** un ventilateur ne peut pas refroidir l'enclos en dessous de la température de l'air qui entre. Dans le scénario de canicule, le ventilateur reste à 100 %, mais les poussins restent hors de la bande.

   ### Histoire 2 : un ventilateur qui s'arrête

   Scénario `fan_failure` : à 12 h 00, le ventilateur casse, sur des poussins de 25 jours.

   1. **12:00:00.** Le ventilateur s'arrête. Il était commandé à 100 %.
   2. **Détection.** À chaque tick, `_supervise_fan` (`safety.py`) compare la vitesse lue à la vitesse attendue : 30 × 100 = 3000 tr/min. La vitesse lue devient quasi nulle, sous le seuil de 40 %, soit 1200 tr/min.
   3. **Attente de 20 s.** Cela évite une fausse alarme lors d'un simple ralentissement.
   4. **12:00:20.** L'alarme `fan_stopped` part sur `zone/1/alarm`, avec le texte `fan commanded 100 % but tachometer reads 6 rpm`.
   5. **Événement.** `EdgeRuntime._on_alarm` appelle `EventManager.activate` (`events.py`). L'alarme est critique, donc jamais retenue.
   6. **Notification.** L'agent publie sur `events` et `notify`.
   7. **Cloud.** Le pont écrit l'événement dans Firestore et met l'état à jour immédiatement, car la liste d'alarmes a changé.
   8. **Téléphone.** `_push` envoie la notification avec FCM. Sur un vrai téléphone, on a mesuré une médiane de 1,14 s en Wi-Fi entre l'alerte et l'affichage.
   9. **12:01:15.** Sans ventilation, l'air chauffe. `heat_emergency` se déclenche à son tour.
   10. **12:02:20, le SMS.** Personne n'a acquitté pendant 120 s. L'ESP32 envoie lui-même : `SPG zone 1 CRITICAL fan_stopped: ... T=25.5C RH=49%`. Dans le scénario sans application joignable, ce délai est de 30 s.
   11. **Acquittement.** L'éleveur appuie sur Acknowledge. L'application crée une commande de type `feedback`.
   12. **Vérification.** Les règles Firestore puis le pont vérifient que c'est bien le rôle `farmer`.
   13. **Retour.** Le pont publie sur `events/{id}/feedback`. L'agent met à jour l'événement et publie `alarm_ack`.
   14. **Fin des SMS.** L'ESP32 marque l'alarme comme acquittée.
   15. **Réparation.** Quand le tachymètre retrouve une vitesse normale, l'alarme se termine.

   **Résultat simulé :** détection en 20 s, alerte téléphone en 25 s, SMS en 140 s. Dans le test de bout en bout, la carte est apparue 22,6 s après la panne.

   ### Histoire 3 : l'éleveur prend la main

   1. **Geste.** Sur l'écran Control, l'éleveur règle le curseur à 70 %, appuie sur « Set manual speed », puis confirme dans la fenêtre qui s'ouvre.
   2. **Création.** `FarmRepository` (`farm_repository.dart`) crée, dans une transaction, un document `farms/zaghouan-01/commands/{id}` avec `type: manual`, `status: pending`, `zone`, `mode: MANUAL`, `fan_pct: 70`.
   3. **Pas de connexion ?** La transaction échoue tout de suite. Rien ne partira plus tard.
   4. **Règles Firestore.** `validManual` vérifie que l'auteur est `farmer`, que l'heure est celle du serveur, et que la valeur est entre 0 et 100.
   5. **Pont.** `FirebaseBridge.handle_command` reçoit le document. Il refuse s'il a plus de 60 s, puis vérifie le rôle et le format.
   6. **MQTT.** Le pont publie sur `zone/1/cmd/manual` et marque la commande `sent`.
   7. **ESP32.** `on_manual_command` passe en mode `MANUAL` et lève l'événement de basse priorité `manual_override`.
   8. **Limites.** **Les limites s'appliquent toujours.** À 1 jour, 80 % demandés seraient ramenés à environ 32 %, le maximum de cet âge.
   9. **Confirmation.** La télémétrie montre le mode et la valeur. `_confirm` marque la commande `applied`, ou `clamped` si une limite est intervenue.
   10. **Affichage.** L'application montre la valeur demandée, la valeur appliquée, et la raison en mots.
   11. **Retour automatique.** L'éleveur appuie sur Back to AUTO. Il n'y a pas de retour automatique tout seul : le mode manuel dure jusqu'à cet ordre.

   **Résultat mesuré dans le test complet :** manuel appliqué 4,4 s après l'appui. Retour en automatique affiché 10,0 s après l'appui, confirmation incluse.

   Sans confirmation en 30 s, la commande passe à `unconfirmed`. L'application ne prétend jamais qu'un ordre a marché sans preuve.

   ---

   ## 6. Toutes les décisions

   **Provisoire** veut dire : à confirmer avec le partenaire ou avec Ahmed.

   | # | Décision | Choix actuel | Pourquoi | État |
   |---|---|---|---|---|
   | D1 | Taille du pilote | Enclos, 5 poussins, version A de la note | Petit, peu risqué | **Provisoire** |
   | D2 | Chauffage | Lampe ou éleveuse de la ferme, avec son propre thermostat | Notre système ne commande que le ventilateur. Pour le froid, il surveille et il alerte | **Provisoire** |
   | D3 | Ventilateur | 12 V, 4 fils, PWM, avec tachymètre, sans courant d'air direct | Vitesse réglable et mesurée, sans MOSFET | **Provisoire** |
   | D4 | Où tourne la vision | Sur un portable, l'agent sur le Pi | Le Pi seul risque d'être trop lent | **Provisoire** |
   | D5 | Liaison ESP32 ↔ Pi | Série à 115200 bauds, trames JSON avec CRC16, par le câble USB de l'ESP32 | Fiable, pas de Wi-Fi à gérer, et libère les broches pour le GSM | Décidé. Passé de GPIO 19/23 à USB le 9 novembre |
   | D6 | Cloud et rôles | Tests sur émulateur `demo-spg`. Projet réel `smart-poultry-guardian`, plan Spark. Rôles `farmer` et `team` | Gratuit, et les tests ne touchent jamais la production | Décidé |
   | D7 | Format vision | Contrat v1 : Ahmed envoie du brut, le Pi calcule les indices | La vision reste indépendante du contrôle | **Provisoire** |
   | D8 | Sondes en plus | Pas de sonde pour l'air autour de l'enclos. DS18B20 de référence à hauteur des poussins, pour les KPI seulement | La mesure de référence doit être indépendante de celle qui régule | Partiellement décidé, la DS18B20 reste **à confirmer** |
   | D9 | Seuils de la comparaison A/C | Voir ci-dessous | Fixés avant les essais, pour éviter d'arranger les résultats | Décidé |
   | D10 | Réseau GSM à la ferme | 2G (SIM800L) ou 4G (A7670E) | Il faut vérifier la couverture sur place | **Ouvert** |

   **D9 en détail.** Le mode A utilise les capteurs seuls. Le mode C ajoute la caméra.

   - Le temps dans la bande utilise la courbe d'âge et la sonde de référence.
   - C n'est pas inférieur si C ≥ A − 5 points de pourcentage.
   - Fausses alertes : C ≤ A, avec les nombres affichés.
   - Temps de marche du ventilateur : C au plus +10 % par rapport à A.
   - Résultats décrits sans test statistique, car 5 poussins ne le permettent pas.

   **Les autres choix :**

   | Sujet | Choix | Pourquoi |
   |---|---|---|
   | Actionneur | Un seul ventilateur. Ni chauffage, ni refroidissement | Limiter les risques pour le pilote |
   | SMS | Tous les destinataires en même temps : éleveur, aide à la ferme, membre de l'équipe | Un poussin souffre en 10 minutes environ, personne ne doit attendre |
   | Numéros de téléphone | Dans un fichier local jamais envoyé sur Git | Protection de la vie privée. **À faire avant le matériel** |
   | Nom du paquet Android | `tn.tsyp.spg_guardian` | Convention de domaine inversé (`tn` pour la Tunisie). Il ne change pas après publication |
   | Langue de l'application | Anglais | Comme les textes d'alertes du Pi |
   | Agent par défaut | L1 | L2 n'a pas fait mieux |
   | L3 par défaut | `shadow` | Pas assez de données réelles avant la porte 2 |
   | Détection de panne du ventilateur | Tachymètre, plus de capteur de courant | Un ventilateur de 0,09 A est trop faible pour un ACS712 |
   | Alimentation de la carte | Convertisseur 12 V → 5 V, puis batterie, puis 5 V | Découple l'ESP32 du Pi |
   | Pas de Cloud Functions | Le pont envoie les notifications | Plan gratuit |

   ---

   ## 7. Les tests et les résultats

   ### Les suites de tests

   | Suite | Nombre | Ce qu'elle prouve | Comment |
   |---|---|---|---|
   | Edge Python | **279** | Logique du Pi, simulateur, cohérence du câblage | `pytest`, 14 à 15 min |
   | Backend | **56 réussis, 4 ignorés** | API, pont Firebase | Les 4 demandent l'émulateur |
   | Pont sur émulateur | **4** | Le pont avec la vraie bibliothèque Firestore | `npm run test:bridge` |
   | Règles Firestore | **7** | Qui peut lire et écrire | `npm test` |
   | Application | **95** | Écrans, modèles, logique | `flutter test` |
   | Bout en bout | **1 parcours complet** | Vraie appli, vrai pont, ferme simulée | `npm run test:app`, 6 min |
   | Firmware sur PC | **36** | Le C++ se comporte comme le Python | `pio test -e native` |

   Détail des 279 tests Python :

   | Fichier | Tests | Sujet |
   |---|---|---|
   | `test_pen_model.py` | 48 | L'enclos respecte les limites de ventilation |
   | `test_wiring_docs.py` | 31 | Guide, broches et Wokwi concordent |
   | `test_safety.py` | 22 | Contrôleur de sécurité |
   | `test_l3.py` | 22 | Agent L3 |
   | `test_l2.py` | 21 | Agent L2 |
   | `test_runtime_local.py` | 21 | Runtime sur bus en mémoire |
   | `test_vision_ingest.py` | 19 | Vision |
   | `test_scenarios.py` | 15 | Scénarios complets |
   | `test_scheduler.py` | 13 | Calendrier A/C |
   | `test_serial_link.py` | 13 | Trames série |
   | `test_agent.py` | 12 | Agent L1 et moniteur |
   | `test_kpi_modes.py` | 11 | KPI par mode |
   | `test_mqtt_runtime.py` | 9 | Vrai Mosquitto et droits d'accès |
   | `test_climate_config.py` | 8 | Configuration et indice |
   | `test_events.py` | 7 | Événements |
   | `test_actuators.py` | 6 | Seul le ventilateur est autorisé |
   | `test_firmware_config.py` | 1 | La config du firmware est à jour |

   **Le test le plus fort du firmware.** `test_vectors` rejoue tous les scénarios, soit plus de 220 000 étapes. À chaque étape, le C++ doit donner exactement le même résultat que le Python. Une erreur volontaire de 0,1 °C, placée pour vérifier le test, a bien été détectée.

   ### KPI sur les 14 scénarios (simulation)

   | Scénario | Durée | Température ressentie dans la bande | Changements/h | Ventilateur moyen | SMS |
   |---|---|---|---|---|---|
   | `warm_day_regulation` | 48 h | 100 % | 0,29 | 29,1 % | 0 |
   | `winter_brooding` | 48 h | 100 % | 0,04 | 20,0 % | 0 |
   | `manual_override` | 12 h | 100 % | 0,17 | 21,4 % | 0 |
   | `sensor_faults` | 24 h | 100 % | 0,00 | 20,0 % | 1 |
   | `false_panting` | 8 h | 100 % | 0,00 | 20,0 % | 0 |
   | `ac_comparison` | 48 h | 86,9 % | 0,46 | 25,8 % | 0 |
   | `agent_crash` | 24 h | 65,3 % | 0,42 | 48,1 % | 1 |
   | `fan_failure` | 24 h | 59,3 % | 1,25 | 57,0 % | 2 |
   | `power_cut_offline` | 24 h | 59,3 % | 1,33 | 57,0 % | 2 |
   | `heater_failure_night` | 8 h | 56,0 % | 0,25 | 20,1 % | 7 |
   | `heat_panting` | 10 h | 24,0 % | 1,30 | 95,6 % | 0 |
   | `huddle_cold` | 6 h | 2,4 % | 0,33 | 20,1 % | 1 |
   | `cold_no_heater` | 6 h | 0,1 % | 0,00 | 20,0 % | 12 |
   | `heat_wave` | 24 h | 0,0 % | 0,21 | 100 % | 1 |

   Les faibles valeurs de la fin du tableau sont **normales** : ces scénarios sont faits pour que le système ne puisse pas gagner. Sans chauffage, ou en canicule, un ventilateur ne peut rien. Ce qu'on vérifie alors, c'est qu'il alerte et qu'il ne refroidit jamais des poussins qui ont froid.

   Dans les scénarios normaux, l'humidité reste souvent hors bande. Par exemple, `warm_day_regulation` est à 36,1 % du temps dans la bande d'humidité. Le ventilateur ne peut pas humidifier l'air sec.

   ### Délais de détection simulés

   | Panne | Détection | Alerte téléphone | SMS |
   |---|---|---|---|
   | Ventilateur en panne | 20 s | 25 s | 140 s |
   | Coupure de courant, sans internet | 5 s | au retour d'internet | 35 s |
   | Agent planté | 95 s | 100 s | aucun |
   | Chauffage de la ferme en panne | 210 s | 215 s | 505 s |
   | Capteur absent | 60 s | 65 s | 180 s |

   ### Latence réelle des notifications

   20 essais sur un vrai Xiaomi sous Android 13, avec le vrai Firebase, le 9 novembre 2026 :

   | | Wi-Fi | Données mobiles (LTE) |
   |---|---|---|
   | Reçues | 10 sur 10 | 10 sur 10 |
   | Médiane (min–max) | **1,14 s** (0,32–2,82) | **0,98 s** (0,36–3,07) |
   | Application en arrière-plan | 1,00 s | 0,90 s |
   | Application arrêtée | 1,21 s | 1,14 s |

   **Limites :** un seul téléphone, un seul lieu, un seul après-midi. Le téléphone était branché en USB, donc jamais en veille profonde. C'est le meilleur cas. Le côté ferme passait par le PC de développement, pas par la connexion réelle de la ferme.

   ### Le test de bout en bout (un seul passage, n = 1)

   | Mesure | Résultat |
   |---|---|
   | Alerte → carte à l'écran | 0,7 s |
   | Panne → carte à l'écran | 22,6 s |
   | Appui manuel → appliqué | 4,4 s |
   | Appui « retour auto » → AUTO affiché | 10,0 s |
   | Internet coupé 183,7 s | Ventilateur actif sur les 18 mesures |
   | Bandeau hors ligne | 183,7 s après la coupure (limite 180 s), disparu 1,5 s après le retour |

   Une commande envoyée sans connexion échoue, et reste absente du serveur après le retour de la connexion.

   ### Résultats des agents L2 et L3

   **L2 contre L1** (temps dans la bande, identique pour les deux) :

   | Cas | Dans la bande | Changements/h |
   |---|---|---|
   | Journée chaude | 100 % | 0,29 |
   | Comparaison A/C | 86,9 % | 0,46 |
   | Panne de ventilateur | 59,3 % | 1,25 |
   | Jeunes poussins, jours chauds | 58,1 % | 0,42 |

   **L2 n'a jamais fait mieux que L1**, même actif 39 % du temps. Pourquoi : au-dessus de la cible, la lampe de la ferme est éteinte et l'enclos suit l'air autour de lui. Agir plus tôt change donc très peu de chose. La mesure a aussi manqué d'une sonde pour l'air autour de l'enclos.

   **L3 :**

   - `heat_panting` : 24,0 % du temps dans la bande, contre 23,2 % en mode `shadow`, avec plus de changements (1,3 contre 0,5 par heure). Un palier de plus dans 119 décisions sur 1 201.
   - `false_panting` : aucune correction, une seule observation, aucune notification.
   - `huddle_cold` : n'ajoute jamais de ventilation.

   **Limite :** ces 0,8 point viennent de poussins simulés dont le comportement est inventé. **Ce n'est pas une preuve pour de vrais animaux.**

   ### Sur l'enregistrement d'Ahmed

   18 messages produits à partir de 180 s de vidéo (environ 245 oiseaux). Les deux événements d'éclairage, entre 100 et 120 s, sont bien écartés. En mode `shadow`, les commandes du ventilateur sont identiques à une exécution sans vision.

   Le modèle d'Ahmed atteint un mAP50 de 0,882 sur des images de poulets, et une erreur de comptage d'environ 19 %. Il tourne à 11–15 images par seconde. Sur un enclos réel, il faudra environ 200 images locales annotées.

   ---

   ## 8. Comment tout lancer

   Les commandes sont écrites pour PowerShell, à lancer depuis la racine `tsyp`. Remplace les `<...>` par tes propres mots de passe. **Ne les écris jamais dans un fichier suivi par Git.**

   ### Où tourne chaque partie

   | Partie | Aujourd'hui | À la ferme |
   |---|---|---|
   | Tests, simulateur | PC | PC |
   | Agent, Mosquitto, API, pont | PC | Raspberry Pi |
   | Firmware | Tests sur PC | ESP32 |
   | Émulateur Firebase | PC | Aucun (tests seulement) |
   | Firestore, Auth, FCM | Google (projet réel) | Google |
   | Application | Chrome ou téléphone Android | Téléphone |

   ### Les tests

   ```powershell
   # Python : logique du Pi (14 à 15 min)
   cd edge
   .venv/Scripts/python -m pytest -q
   cd ..

   # Backend
   cd backend
   ../edge/.venv/Scripts/python -m pytest -q
   cd ..

   # Firebase : émulateur, nécessite Java et npm install la première fois
   cd firebase
   npm test
   npm run test:bridge
   cd ..

   # Application
   cd app
   flutter test
   cd ..

   # Firmware : d'abord générer les vecteurs
   cd edge
   .venv/Scripts/python tools/export_vectors.py
   cd ../firmware
   $env:Path = "C:\msys64\ucrt64\bin;" + $env:Path
   ../edge/.venv/Scripts/pio test -e native
   cd ..

   # Test complet avec la vraie application dans Chrome (6 min)
   # CHROMEDRIVER doit correspondre à ta version de Chrome
   cd firebase
   $env:CHROMEDRIVER = "<chemin vers chromedriver.exe>"
   npm run test:app
   cd ..
   ```

   ### Le simulateur

   ```powershell
   cd edge
   .venv/Scripts/python -m spg.sim.run scenarios/fan_failure.yaml
   # Résultats dans ../runs/<scénario>-<date>/

   # Tous les scénarios, sans sauvegarde. PowerShell n'étend pas *.yaml tout seul :
   .venv/Scripts/python -m spg.sim.run (Get-ChildItem scenarios/*.yaml).FullName --no-save
   ```

   ### MQTT avec Mosquitto

   Une seule fois, crée le fichier de mots de passe. Mosquitto tourne déjà comme service Windows : ne l'arrête jamais par son nom de processus.

   ```powershell
   cd edge/mosquitto
   mosquitto_passwd -c -b passwd edge <mot de passe edge>
   mosquitto_passwd -b passwd esp32-z1 <mot de passe esp32>
   mosquitto_passwd -b passwd vision <mot de passe vision>
   mosquitto_passwd -b passwd bridge <mot de passe bridge>
   mosquitto_passwd -b passwd sim <mot de passe sim>
   ```

   Puis dans trois terminaux :

   ```powershell
   # Terminal 1
   cd edge/mosquitto
   mosquitto -c mosquitto.conf -v

   # Terminal 2
   cd edge
   .venv/Scripts/python -m spg.runtime.edge_main --sim-clock --password <mot de passe edge>

   # Terminal 3
   cd edge
   .venv/Scripts/python -m spg.runtime.esp32_sim_main scenarios/fan_failure.yaml --esp32-password <mot de passe esp32> --sim-password <mot de passe sim>
   ```

   ### Le backend

   ```powershell
   cd backend
   $env:SPG_API_TOKEN = "<jeton aléatoire d'au moins 16 caractères>"
   ../edge/.venv/Scripts/python -m edge_api.main --db data/spg.sqlite --edge-password <mot de passe edge> --bridge-password <mot de passe bridge>
   # Documentation interactive : http://127.0.0.1:8080/docs
   ```

   ### Le pont Firebase

   ```powershell
   # Sur l'émulateur, sans compte
   cd firebase
   npx firebase emulators:start --only firestore,auth --project demo-spg

   # Dans un autre terminal
   cd backend
   $env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8085"
   ../edge/.venv/Scripts/python -m bridge.main --password <mot de passe bridge>
   ```

   Sur le vrai projet, on utilise `--key` avec le chemin de la clé privée, sans jamais la copier ailleurs ni l'envoyer.

   ### L'application

   ```powershell
   cd app

   # Dans Chrome, sur l'émulateur
   flutter run -d chrome --dart-define=SPG_EMULATOR=true

   # Sur un téléphone connecté en USB, sur le vrai projet
   flutter run

   # Mettre à jour le téléphone sans perdre la connexion du compte
   flutter build apk --release
   adb -s <identifiant du téléphone> install -r build/app/outputs/flutter-apk/app-release.apk

   # Captures d'écran de tous les écrans, clair et sombre
   $env:CHROMEDRIVER = "<chemin vers chromedriver.exe>"
   ./tool/screenshots.ps1
   ```

   ### La démo

   **Il n'existe pas de script unique appelé « démo ».** Voici ce qui fonctionne aujourd'hui, du plus simple au plus complet :

   | Démo | Commande | Ce qu'on voit | Durée |
   |---|---|---|---|
   | 1. Captures d'écran | `app/tool/screenshots.ps1` | Tous les écrans avec des données de démonstration | 2 min |
   | 2. Panne simulée | `spg.sim.run scenarios/fan_failure.yaml` puis `runs/.../kpi.json` | Détection, alerte, SMS | Quelques secondes |
   | 3. Chaîne complète | `npm run test:app` | Vraie application, vrai pont, ferme simulée | 6 min, sans fenêtre visible |
   | 4. Notification réelle | Depuis `backend` : `python -m tests.real_push_rig --check`, puis avec `--serial` | Vraie notification sur un vrai téléphone | Plusieurs minutes |

   **Attention pour la démo 4 :** elle écrit de fausses données dans le **vrai** projet et envoie des notifications à tous les membres. Lance d'abord `--check`, et nettoie la ferme après.

   ---

   ## 9. Ce qui est réel, simulé ou manquant

   ### Réel, déjà prouvé

   - L'application sur un vrai téléphone, avec une vraie connexion.
   - De vraies notifications FCM : 20 sur 20 reçues.
   - Le vrai projet Firebase, avec ses règles déployées.
   - Mosquitto réel avec ses droits d'accès, en local.
   - Le code du contrôleur compile pour l'ESP32.

   ### Simulé

   - L'enclos, la météo, et les poussins.
   - Les capteurs, le ventilateur, le secteur et les SMS.
   - Le comportement des poussins vu par la caméra.
   - Les paramètres de l'enclos (volume, débit, lampe), qui sont des hypothèses.

   ### Manquant : matériel

   - Les pièces ne sont pas achetées.
   - Le module GSM attend la décision D10.
   - `firmware/src/main.cpp` contient des pilotes factices.
   - Aucun câblage n'a été testé. Le guide est dans `docs/wiring/guide.md`.
   - Les SMS réels n'ont jamais été envoyés.
   - Les numéros de téléphone doivent passer dans un fichier local, et ne plus être copiés dans l'en-tête généré du firmware.
   - La porte 1 (`docs/bench_gate1.md`) n'a pas été passée.
   - Le test 5 de cette porte attend un SMS quand le Pi se tait. Le code n'en envoie pas pour cette seule cause : il faudra choisir entre changer le code et changer le test.

   ### Manquant : intégration avec Ahmed

   - Ahmed n'a pas encore validé le contrat v1.
   - Son programme de publication sur MQTT n'existe pas.
   - Son enregistrement ne contient pas de boîtes : le regroupement et la position contre les parois n'ont jamais tourné sur ses vraies données.
   - Son modèle ne sait pas mesurer le halètement.
   - Les seuils de vision doivent être calibrés sur des vidéos annotées (porte 2).

   ### Manquant : pilote

   - La taille, le chauffage et le ventilateur sont à confirmer avec le partenaire.
   - **Les poussins ont besoin d'une source de chaleur avant d'arriver.** Notre système ne chauffe pas.
   - Les dates de la comparaison A/C ne sont pas fixées.
   - Le compte `farmer` n'a jamais été utilisé sur le vrai projet : acquittement et contrôle manuel n'y ont pas été exercés.
   - L'application remaniée n'a pas encore été vérifiée à la main sur le téléphone avec de vraies données.
   - Le pilote ne prouvera rien sur la croissance ou la mortalité.

   ---

   ## 10. Glossaire

   | Mot | Explication simple |
   |---|---|
   | **ACL** | Liste de droits : qui peut publier ou lire quoi |
   | **Acquittement (ack)** | L'éleveur confirme avoir vu l'alerte |
   | **Actionneur** | Ce qui agit sur le monde, ici le ventilateur |
   | **Agent** | Le programme qui décide du niveau de ventilation |
   | **Alarme** | Signal d'un problème technique ou climatique |
   | **Anti-rebond** | Exige qu'un état dure avant de le prendre en compte |
   | **API** | Ensemble de points d'entrée pour qu'un programme en utilise un autre |
   | **Arduino** | Ensemble d'outils simples pour programmer des cartes |
   | **Auth** | Service Firebase qui gère les connexions |
   | **Bande (band)** | Plage de température acceptable pour un âge donné |
   | **Banc (bench)** | Essai sur table, sans animaux |
   | **Baud** | Vitesse d'une liaison série |
   | **Broker** | Serveur qui distribue les messages MQTT, ici Mosquitto |
   | **Buck** | Convertisseur qui abaisse une tension, ici de 12 V à 5 V |
   | **Bus I²C** | Deux fils partagés pour parler à plusieurs composants |
   | **Bus (logiciel)** | Canal par lequel les programmes échangent des messages |
   | **Clamped** | Valeur limitée par une règle de sécurité |
   | **CRC** | Code de contrôle qui détecte un message abîmé |
   | **Debounce** | Voir anti-rebond |
   | **Dart** | Le langage de Flutter |
   | **DS18B20** | Sonde de température sur un seul fil |
   | **Edge** | L'ordinateur local à la ferme, ici le Raspberry Pi |
   | **Émulateur** | Faux service local qui imite le vrai |
   | **ESP32** | Petite carte programmable, peu chère, très fiable |
   | **FastAPI** | Bibliothèque Python pour créer une API web |
   | **FCM** | Firebase Cloud Messaging : service de notifications sur téléphone |
   | **Fallback** | Mode de secours avec un thermostat simple |
   | **Firebase** | Ensemble de services de Google pour applications |
   | **Firestore** | Base de données cloud de Firebase |
   | **Firmware** | Programme qui tourne sur une carte électronique |
   | **Flutter** | Outil pour créer des applications sur plusieurs plateformes |
   | **GPIO** | Broche programmable d'une carte |
   | **GSM** | Réseau mobile, utilisé pour les SMS |
   | **HAL** | Couche qui cache les détails du matériel |
   | **Heartbeat** | Message régulier qui dit « je suis vivant » |
   | **Hot reload** | Flutter recharge le code modifié dans l'appli sans la relancer |
   | **HR** | Humidité relative, en % |
   | **Hystérésis** | Seuils de montée et de descente différents, pour éviter les va-et-vient |
   | **Indice de stress** | La température ressentie par les poussins |
   | **ISA-18.2** | Norme industrielle pour bien gérer les alarmes |
   | **JSON** | Format de texte pour échanger des données |
   | **JSON Schema** | Description de la forme attendue d'un message JSON |
   | **KPI** | Indicateur chiffré de performance |
   | **L1, L2, L3** | Niveaux d'agent : règles, prédiction, comportement |
   | **LEDC** | Module de l'ESP32 qui produit le signal PWM |
   | **LWT** | Message publié par le broker si un appareil disparaît |
   | **mAP50** | Note de qualité d'un détecteur d'images, de 0 à 1 |
   | **Mosquitto** | Le serveur MQTT utilisé |
   | **MQTT** | Protocole léger de messages entre appareils |
   | **MT3608** | Convertisseur qui élève une tension, ici de la batterie à 5 V |
   | **Mode A** | Fonctionnement avec les capteurs seuls |
   | **Mode C** | Fonctionnement avec capteurs et caméra |
   | **NO (relais)** | Contact ouvert au repos, fermé quand le relais est activé |
   | **Outbox** | Boîte d'envoi : file d'attente quand internet est coupé |
   | **PC817** | Composant qui transmet un signal en isolant électriquement |
   | **Pilote (drivers)** | Code qui parle à un composant précis |
   | **PlatformIO** | Outil pour compiler et envoyer du code sur des cartes |
   | **Porte (Gate)** | Étape de validation obligatoire |
   | **Publication** | Envoi d'un message sur un sujet MQTT |
   | **Pull-up** | Résistance qui maintient une ligne à l'état haut |
   | **Push** | Notification qui arrive sur le téléphone |
   | **PWM** | Signal rapide marche/arrêt qui règle la vitesse du ventilateur |
   | **QoS** | Niveau de garantie de livraison MQTT |
   | **Raspberry Pi** | Petit ordinateur complet |
   | **Relais** | Interrupteur commandé électriquement |
   | **Retained** | Dernier message conservé par le broker pour les nouveaux abonnés |
   | **Rules (Firestore)** | Règles qui autorisent ou interdisent chaque accès à la base |
   | **Scénario** | Fichier qui décrit une situation à simuler |
   | **Série (liaison)** | Communication qui envoie les données bit par bit sur un fil |
   | **Shadow** | Mode où l'on calcule et enregistre sans agir |
   | **SHT31** | Capteur de température et d'humidité |
   | **SIM800L, A7670** | Modules GSM en 2G et en 4G |
   | **Slew** | Limite de vitesse de changement |
   | **Spark** | Le plan gratuit de Firebase |
   | **SQLite** | Base de données contenue dans un seul fichier |
   | **Stub** | Faux morceau de code qui remplace le vrai |
   | **Subscribe** | S'abonner à un sujet MQTT |
   | **Tachymètre** | Fil du ventilateur qui donne des impulsions, pour mesurer sa vitesse |
   | **Télémétrie** | Mesures envoyées régulièrement par un appareil |
   | **Tick** | Un tour de la boucle principale |
   | **Topic** | Sujet MQTT, un peu comme une adresse |
   | **TP4056** | Module qui charge une batterie lithium |
   | **Transaction** | Opération qui réussit entièrement, ou pas du tout |
   | **TTL** | Durée de validité d'un message |
   | **UART** | Liaison série matérielle d'une carte |
   | **UPS** | Alimentation de secours |
   | **Vecteurs de test** | Entrées et sorties enregistrées, à reproduire exactement |
   | **WAL** | Mode de SQLite qui permet de lire pendant une écriture |
   | **Watchdog** | Minuteur qui redémarre la carte si le programme se bloque |
   | **Wokwi** | Simulateur de montages électroniques en ligne |
   | **YAML** | Format de texte simple pour la configuration |
   | **YOLO11n** | Modèle de détection d'objets dans les images |

   ---

   ## 11. Les 15 questions les plus probables du jury

   **1. Quelle est l'innovation ?**
   Un système qui croise le comportement des poussins et les mesures de l'air, avec une couche de sécurité qui garde toujours le dernier mot. La caméra ne décide jamais seule.

   **2. Que se passe-t-il si internet tombe ?**
   Le ventilateur continue. Dans le test, internet a été coupé 183,7 s et le ventilateur tournait sur les 18 mesures. Les alarmes critiques partent par SMS depuis l'ESP32, et les données attendent dans une file.

   **3. Et si le Raspberry Pi tombe en panne ?**
   L'ESP32 ne reçoit plus de commandes. Après 120 s, il passe en thermostat simple. Si une alarme critique survient alors, le SMS part après 30 s. La panne du Pi seule n'envoie pas encore de SMS : elle crée une alarme `fallback_mode`, de priorité moyenne.

   **4. Et s'il y a une coupure de courant ?**
   Le ventilateur s'arrête, car la batterie ne l'alimente pas. L'ESP32 et le GSM restent alimentés et préviennent. En simulation, détection en 5 s et SMS en 35 s. C'est d'abord un risque de froid.

   **5. Comment êtes-vous sûrs que le ventilateur tourne vraiment ?**
   Le tachymètre mesure sa vitesse réelle. Un relais fermé ne prouve rien. Sous 40 % de la vitesse attendue pendant 20 s, l'alarme part.

   **6. Peut-on abîmer les poussins avec un mauvais ordre ?**
   Non : l'ESP32 applique les limites même au mode manuel. Par exemple, il bloque au minimum si l'air est à plus de 1 °C sous la cible. Un ordre de plus de 60 s n'est jamais appliqué.

   **7. Pourquoi ne pas utiliser l'IA partout ?**
   Pour un système de sécurité, des règles sont explicables et vérifiables. L2 n'a pas fait mieux que L1, donc L1 reste le choix par défaut. On n'ajoute de la complexité que si elle apporte un gain mesuré.

   **8. Votre agent intelligent L2 n'apporte rien ?**
   Dans cet enclos, non. Au-dessus de la cible, l'enclos suit l'air extérieur et le ventilateur a peu d'effet. C'est un résultat honnête. La suite serait une sonde de l'air extérieur et des conditions où le ventilateur a plus d'effet.

   **9. La caméra fonctionne-t-elle vraiment ?**
   La détection est validée sur un jeu de données de poulets : mAP50 de 0,882, avec environ 19 % d'erreur de comptage. Le halètement n'est pas encore mesuré, et l'intégration avec le contrôle reste à faire. Le modèle n'a pas vu notre enclos.

   **10. Qu'avez-vous réellement testé ?**
   Tout le logiciel en simulation : 279 tests Python, 95 pour l'application, 36 pour le firmware, plus le backend et les règles. Le C++ suit le Python sur plus de 220 000 étapes. De vraies notifications sont arrivées sur un vrai téléphone. Le matériel réel reste à tester.

   **11. Quelle est la latence d'une alerte ?**
   Sur un vrai téléphone : médiane de 1,14 s en Wi-Fi et de 0,98 s en LTE, sur 20 essais. C'est le meilleur cas, téléphone branché. La détection ajoute environ 20 s pour une panne de ventilateur.

   **12. Comment protégez-vous les données et l'accès ?**
   Connexion par compte, deux rôles, règles vérifiées côté serveur puis une seconde fois par le pont. MQTT refuse les anonymes, et la caméra ne peut pas commander le ventilateur. Les clés et les numéros ne sont jamais dans Git.

   **13. Combien ça coûte en cloud ?**
   Rien pour le pilote : environ 1 729 écritures par jour simulé, pour une limite gratuite de 20 000. On envoie des moyennes, jamais toutes les mesures.

   **14. Comment prouverez-vous que le mode caméra est meilleur ?**
   Comparaison A/C par demi-journée, avec l'ordre inversé chaque jour, et 30 minutes exclues après chaque changement. Les seuils sont fixés à l'avance : C ≥ A − 5 points, autant ou moins de fausses alertes, et au plus +10 % de marche du ventilateur. Avec 5 poussins, on décrit les résultats, sans statistiques.

   **15. Quelle est la principale limite aujourd'hui ?**
   Rien n'a été validé sur du vrai matériel ni sur de vrais poussins. Le modèle de l'enclos repose sur des hypothèses. Le matériel, l'intégration avec Ahmed et le pilote sont les prochaines étapes.
