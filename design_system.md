# 🐣 Conception du système : régulation intelligente du climat d'un poulailler (prototype version A)

Prototype version A : 5 poussins, enclos d'environ 80 × 60 cm (0,5 m²), 2 semaines, ferme partenaire de Zaghouan.

**📚 Sources**
- La note de projet *« Régulation intelligente du climat d'un poulailler : notre idée et notre projet »* (29 oct. 2026), appelée ci-dessous **« la note »**.
- La liste de matériel du prototype (`materiel_prototype_poulailler.pdf`). Ce fichier n'est pas dans le dépôt. J'ai repris la même liste, établie à partir de la note, **sans les trois lignes de chauffage** (lampe, régulateur, thermostat de secours), retirées après la correction de l'équipe : il n'y a pas de chauffage, seulement un ventilateur.

**Convention.** Tout ce qui ne vient pas de la note est marqué **(proposition)** et reste à valider par l'équipe ou le partenaire. Les valeurs numériques marquées ainsi (seuils, durées, poids, broches) sont des points de départ, pas des résultats.

**🛑 Trois règles non négociables (la note)**
1. La caméra ne décide jamais seule.
2. Le système ne prive jamais les poussins de chaleur. La ventilation ne contrarie jamais le chauffage.
3. Le contrôleur régule sans réseau. Une panne d'internet n'arrête jamais la ventilation.

> **Correction de l'équipe : pas de chauffage dans le prototype.** Le seul actionneur est le ventilateur. Le système ne fournit, ne commande et ne coupe aucune source de chaleur. Les poussins sont chauffés par les équipements de la ferme, hors de notre système, dont il reste à confirmer l'existence et le type avec le partenaire.
>
> **Écart avec la note.** La note demande, pour la version A, une source de chaleur régulée et un thermostat de secours indépendant, qu'elle juge « indispensables ». Puisque nous n'en fournissons pas, la règle 2 se traduit ici ainsi : par temps froid, la ventilation descend au minimum et une alerte est envoyée. Le système ne peut pas réchauffer les poussins. À valider avec le partenaire avant l'arrivée des poussins (point P9).

---

## 🗺️ 1. Vue d'ensemble

Le système mesure la température et l'humidité au niveau des poussins. Il observe leur comportement avec une caméra placée à environ 1 m au-dessus de l'enclos, calcule un score de stress et commande la vitesse de 1 à 2 ventilateurs 12 V en extraction. Les règles de sécurité bornent toujours cette commande.

**Répartition des rôles (proposition)**
- L'**ESP32** est le contrôleur de sécurité et de régulation. Il exécute seul le mode A, sans le Raspberry Pi ni internet. Il détecte les coupures et envoie les SMS sur batterie.
- Le **Raspberry Pi 4** fait l'analyse vidéo et le journal. Il fait le lien avec le cloud et l'application. En mode C, il n'envoie à l'ESP32 qu'une **correction bornée** (−1, 0 ou +1 palier) avec une durée de validité.
- Le **chauffage** ne fait pas partie du système. S'il existe, c'est celui de la ferme, avec son propre thermostat. Le système ne le commande pas : il mesure la température et alerte en cas de froid.
- L'**application mobile** montre les données, reçoit les alertes et permet la reprise en main. Elle passe par le cloud, qui ne fait que relayer.

```mermaid
flowchart LR
  subgraph ENCLOS["Enclos 80 × 60 cm · 5 poussins"]
    SHT1["SHT31 n°1<br/>(T/HR régulation)"]
    SHT2["SHT31 n°2<br/>(T/HR, contrôle croisé)"]
    DHT["DHT22<br/>(repli)"]
    CAM["Caméra 5 MP OV5647<br/>à ~1 m"]
    FAN["1 à 2 ventilateurs 12 V<br/>extraction, PWM + tachy"]
    REF["Thermomètre de référence<br/>Xiaomi LYWSD03MMC<br/>(KPI seulement)"]
  end

  HEAT["Chauffage de la ferme (s'il existe)<br/>hors système, aucun lien logiciel"]

  subgraph BOITIER["Boîtier IP65"]
    ESP["ESP32-DevKitC-32E<br/>régulation mode A · sécurité<br/>watchdog · journal local"]
    REL["Relais 2 canaux"]
    ACS["ACS712 5 A<br/>(courant ventilateurs)"]
    MAINS["Détection secteur PC817"]
    GSM["SIM800L (ou A7670E)"]
    BAT["2 × 18650 + TP4056 + MT3608"]
  end

  subgraph EDGE["Raspberry Pi 4 (2 Go)"]
    VIS["Vision : détection,<br/>halètement, regroupement, dispersion"]
    SCORE["Score de stress (mode C)<br/>correction bornée ±1"]
    MQTT["Mosquitto (local)"]
    LOG["Journal SQLite + clips vidéo"]
    BR["Passerelle cloud"]
  end

  CLOUD["Cloud (Firebase, proposition)<br/>relais : état, historique, alertes, commandes"]
  APP["Application mobile<br/>(version minimale)"]
  PHONE["Téléphone de l'éleveur (SMS)"]

  SHT1 & SHT2 -- I²C --> ESP
  DHT -- "1 fil" --> ESP
  ESP -- PWM --> FAN
  FAN -- tachy --> ESP
  ESP --> REL --> FAN
  ACS --> ESP
  MAINS --> ESP
  BAT --> ESP & GSM
  ESP -- UART --> GSM -- SMS --> PHONE

  CAM -- CSI --> VIS --> SCORE --> MQTT
  ESP <-- "UART JSON (proposition)" --> MQTT
  MQTT --> LOG
  MQTT <--> BR <--> CLOUD <--> APP

  HEAT -. "chaleur ambiante, mesurée par les SHT31" .-> ENCLOS
  REF -. "relevé manuel ou BLE (proposition)" .-> LOG
```

**Pourquoi ce découpage (proposition).** Le mode A tourne sur l'ESP32. Ainsi, une panne du Raspberry Pi, de la caméra, de l'IA ou du réseau fait au pire **revenir au mode A**, jamais à l'arrêt. La caméra n'agit que par une correction bornée, à durée limitée, que l'ESP32 contrôle. Elle ne peut donc jamais décider seule.

---

## 🔧 2. Matériel

Reprise de la liste du prototype. Aucune pièce nouvelle n'est ajoutée ici. Deux pièces hors liste sont signalées à part, à la fin de la section 3.

| # | Composant | Référence | Rôle |
|---|---|---|---|
| 1 | Ordinateur embarqué | Raspberry Pi 4 Model B, 2 Go | Vision, MQTT, journal, passerelle cloud |
| 2 | Microcontrôleur | ESP32-DevKitC-32E | Régulation mode A, sécurité, détection de coupure, SMS |
| 3 | Caméra | Module 5 MP OV5647 (CSI) | Observation continue de l'enclos |
| 4 | Nappe + support | Nappe CSI 50 cm + support réglable | Caméra à ~1 m au-dessus de l'enclos |
| 5 | Capteur T/HR (×2) | SHT31 (GY-SHT31-D) | Mesure à hauteur des poussins. Deux sondes pour le contrôle croisé |
| 6 | Capteur T/HR de repli | DHT22 / AM2302 | Secours si un SHT31 manque |
| 7 | Relais | Module 2 canaux 5 V optocouplé (SRD-05VDC-SL-C) | Coupure de l'alimentation 12 V de chaque ventilateur |
| 8 | MOSFET (alternative) | IRLZ44N ou module D4184 | PWM d'un ventilateur 2 fils (si pas de ventilateur 4 fils) |
| 9 | Ventilateurs (1 à 2) | 12 V DC 80 × 80 × 25 mm, 4 fils PWM | Extraction d'air, entrée d'air du côté opposé |
| 10 | Capteur de courant | ACS712 5 A | Vérifier que les ventilateurs consomment, donc tournent |
| 11 | Thermomètre de référence | Xiaomi Mijia LYWSD03MMC | Mesure indépendante pour les indicateurs |
| 12 | Alimentation Pi | Alimentation officielle 15 W USB-C | Alimenter le Raspberry Pi |
| 13 | Alimentation 12 V | Mean Well LRS-35-12 | Ventilateurs |
| 14 | Carte mémoire | SanDisk Ultra microSDHC 32 Go A1 | Système, journal, clips |
| 15 | Câblage | Dupont, câble 0,75 mm², Wago 221, plaque d'essai, gaine | Liaisons |
| 16 | Boîtier | ABS IP65 ~200 × 120 × 75 mm + presse-étoupes | Protection de l'électronique |
| 17 | Module GSM | SIM800L EVB (2G) ou A7670E (4G) | SMS d'alerte |
| 18 | Batterie (×2) | Li-ion 18650 Samsung INR18650-26J | Autonomie du module d'alerte |
| 19 | Charge et conversion | TP4056 (DW01) + MT3608 + condensateur 1000 µF | Charge, 5 V pour l'ESP32, pics de 2 A du GSM |
| 20 | Détection secteur | Module 220 V AC optocouplé PC817 | Détection instantanée de la coupure |
| 21 | Carte SIM | Prépayée Ooredoo, Orange ou Tunisie Telecom | SMS |
| 22 | Enclos | 80 × 60 cm, contreplaqué et grillage | Loger les 5 poussins |

**Champ de la caméra (proposition, à vérifier).** L'OV5647 a un angle de vue d'environ 54° × 41°. À 1 m de hauteur, il couvre environ 1,0 × 0,75 m, donc tout l'enclos de 80 × 60 cm.

---

## 🔌 3. Câblage

### 📋 3.1 Table des connexions (proposition)

Choix des broches ESP32. Les broches de démarrage (GPIO 0, 2, 5, 12, 15) sont évitées pour les entrées et sorties critiques. Les mesures analogiques utilisent l'ADC1, car l'ADC2 est inutilisable quand le Wi-Fi est actif. GPIO 34 à 39 sont des entrées seules, sans résistance de tirage interne.

| Composant | Broche composant | Broche ESP32 / Raspberry Pi | Tension | Protocole | Remarque |
|---|---|---|---|---|---|
| SHT31 n°1 | VIN / GND | 3V3 / GND (ESP32) | 3,3 V | — | ADR à GND → adresse 0x44 |
| SHT31 n°1 | SDA / SCL | GPIO21 / GPIO22 | 3,3 V | I²C 100 kHz | Résistances de tirage sur le module. Câble ≤ 1 m |
| SHT31 n°2 | VIN / GND | 3V3 / GND | 3,3 V | — | ADR à VIN → adresse 0x45 (même bus) |
| SHT31 n°2 | SDA / SCL | GPIO21 / GPIO22 | 3,3 V | I²C | Même bus que le n°1 |
| DHT22 (repli) | VCC / DATA / GND | 3V3 / GPIO4 / GND | 3,3 V | Bus 1 fil propriétaire | Résistance de tirage 10 kΩ si absente du module. Lecture ≥ 2 s |
| Ventilateur 1 | +12 V (rouge) | Contact NO du relais CH1, alimenté par le 12 V | 12 V | — | Via l'ACS712 (ligne commune) |
| Ventilateur 1 | GND (noir) | GND commun 12 V / ESP32 | 0 V | — | **Masse commune obligatoire** pour le PWM et le tachymètre |
| Ventilateur 1 | PWM (bleu) | GPIO25 | 3,3 V logique | PWM 25 kHz (LEDC) | Entrée à collecteur ouvert côté ventilateur. Vérifier qu'il accepte 3,3 V |
| Ventilateur 1 | TACH (jaune/vert) | GPIO34 + 10 kΩ vers 3V3 | 3,3 V | Impulsions (2/tour), interruption | Collecteur ouvert : ne jamais tirer vers 12 V |
| Ventilateur 2 | PWM / TACH | GPIO32 / GPIO35 + 10 kΩ vers 3V3 | 3,3 V | PWM 25 kHz / impulsions | Comme le ventilateur 1. Relais CH2 |
| Relais CH1 / CH2 | IN1 / IN2 | GPIO26 / GPIO27 | 3,3 V logique, bobine 5 V | GPIO | Module actif à l'état bas. Ventilateurs sur NO, voir la remarque ci-dessous |
| Relais | VCC / GND | 5 V (sortie MT3608) / GND | 5 V | — | Garder l'opto-isolation (cavalier JD-VCC) si le module l'a |
| MOSFET (alternative) | Grille | GPIO25, avec 100 Ω en série et 10 kΩ vers GND | 3,3 V | PWM | Seulement pour un ventilateur 2 fils. Diode de roue libre nécessaire avec un IRLZ44N nu |
| ACS712 | VCC / GND | 5 V (MT3608) / GND | 5 V | — | En série dans le +12 V commun des ventilateurs |
| ACS712 | OUT | GPIO36 (ADC1) via un pont 10 kΩ / 20 kΩ | 0 à 3,3 V après le pont | Analogique | Sortie à 2,5 V sans courant, 185 mV/A |
| Détection secteur PC817 | Côté AC (L/N) | 230 V en amont des alimentations | **230 V** | — | Bornes isolées dans le boîtier |
| Détection secteur PC817 | VCC / OUT / GND | 3V3 / GPIO33 / GND | 3,3 V | GPIO (interruption + anti-rebond) | Niveau actif selon le module, à vérifier |
| SIM800L EVB | VCC / GND | Sortie protégée du TP4056 (3,7 à 4,2 V) / GND | 3,4 à 4,4 V | — | 1000 µF au plus près. Pics de 2 A. **Ne jamais l'alimenter depuis le 3V3 de l'ESP32** |
| SIM800L EVB | TXD / RXD | GPIO16 (RX2) / GPIO17 (TX2) | 3,3 V logique | UART 9600 bauds | La carte EVB accepte une logique de 3,3 V. Vérifier le modèle exact |
| SIM800L EVB | RST | GPIO18 | 3,3 V | GPIO | Remise à zéro matérielle si le modem ne répond plus |
| Batterie (mesure) | B+ | GPIO39 (ADC1) via un pont 100 kΩ / 100 kΩ | ≤ 2,1 V à l'entrée | Analogique | Niveau de batterie dans la télémétrie |
| ESP32 | 5V (VIN) / GND | Sortie MT3608 réglée à 5,0 V | 5 V | — | Ne pas brancher l'USB de l'ESP32 en même temps, sauf pour flasher |
| ESP32 ↔ Raspberry Pi | GPIO23 (TX1) → GPIO15 / RXD (broche 10) | — | 3,3 V | UART 115200 bauds, JSON par ligne | Liaison filaire, sans Wi-Fi (proposition) |
| ESP32 ↔ Raspberry Pi | GPIO19 (RX1) ← GPIO14 / TXD (broche 8) | — | 3,3 V | UART | Désactiver la console série et le Bluetooth sur l'UART principal du Pi |
| ESP32 ↔ Raspberry Pi | GND | GND (broche 6) | 0 V | — | Masse commune de la liaison |
| Caméra OV5647 | Nappe 15 broches | Port CSI caméra du Pi 4 | 3,3 V (interne) | CSI-2 | Nappe de 50 cm. Contacts côté connecteur HDMI |
| Raspberry Pi 4 | USB-C | Alimentation officielle 15 W | 5,1 V / 3 A | — | — |
| TP4056 | Entrée USB | Un port USB-A du Raspberry Pi | 5 V | — | Recharge la batterie tant que le secteur est présent |
| Thermomètre Xiaomi | — | Aucune liaison, ou lecture BLE par le Pi (proposition) | Pile CR2032 | BLE | Indépendant de la sonde de régulation |

**Remarques de câblage (proposition)**
- **Ventilateurs sur le contact NO.** Un ventilateur 4 fils dont l'entrée PWM n'est pas pilotée tourne à 100 %. Au démarrage, l'ESP32 règle d'abord le PWM à la ventilation minimale, puis ferme les relais. Pendant le redémarrage de l'ESP32, le relais est ouvert et le ventilateur s'arrête quelques secondes. Ce comportement est voulu pour des poussins sensibles au froid. Le watchdog borne cette durée.
- **Lecture du tachymètre.** Le capteur de vitesse n'est lu de façon fiable qu'à un rapport cyclique supérieur à 0 %. Pour arrêter un ventilateur, on ouvre le relais.
- **Pièces hors liste, à valider.**
  - Une diode de roue libre (ex. 1N4007) si l'on utilise un IRLZ44N nu.
  - Un disjoncteur ou fusible de protection pour le 230 V, s'il n'existe pas déjà à la ferme.

### ⚡ 3.2 Schéma d'alimentation

```mermaid
flowchart TB
  MAINS["Secteur 230 V AC<br/>(protection de la ferme, à vérifier)"]

  MAINS --> LRS["Mean Well LRS-35-12<br/>12 V / 3 A"]
  LRS --> ACS["ACS712 (série)"] --> RELAY["Relais CH1 / CH2 (NO)"] --> FANS["Ventilateurs 12 V<br/>(~0,1 à 0,3 A chacun)"]

  MAINS --> PIPSU["Alim. officielle Pi<br/>5,1 V / 3 A"] --> PI["Raspberry Pi 4"]
  PI -- "USB-A 5 V" --> TP["TP4056 + DW01<br/>chargeur / protection"]
  TP <--> BATT["2 × 18650 en parallèle<br/>3,7 V · 5,2 Ah"]
  TP -- "3,7 à 4,2 V" --> SIM["SIM800L + 1000 µF"]
  TP -- "3,7 à 4,2 V" --> MT["MT3608 → 5,0 V"]
  MT --> ESP["ESP32 (VIN)"]
  MT --> REL5["Bobines relais 5 V"]
  MT --> ACS5["ACS712 5 V"]
  ESP -- "3V3" --> SENS["SHT31 ×2, DHT22,<br/>PC817 côté DC, tirages tachy"]

  MAINS -. "détection" .-> PC["PC817 230 V"] -. "GPIO33" .-> ESP
```

**Comment lire ce schéma :** le secteur part en trois branches. À gauche, le 12 V des ventilateurs (via le capteur de courant et les relais). Au centre, l'alimentation du Pi, qui charge aussi les deux 18650. Toute la partie basse (SIM800L, ESP32, relais, capteurs) est alimentée **par la batterie**, si bien qu'elle continue de fonctionner pendant une coupure. Les traits pleins portent l'énergie ; le pointillé ne porte qu'une information : l'optocoupleur PC817 dit à l'ESP32 si le 230 V est présent, ce qui lui permet de détecter la coupure et d'envoyer le SMS.

**🔋 En cas de coupure**
- Les ventilateurs et le Raspberry Pi s'arrêtent. L'alimentation de secours des ventilateurs est **hors périmètre** (la note).
- L'ESP32 et le SIM800L restent alimentés par les batteries. La détection secteur déclenche le SMS.
- Si la ferme chauffe les poussins à l'électricité, ce chauffage s'arrête aussi. Pour des poussins, la coupure est d'abord un **risque de froid** (la note). Le SMS le dit.

**Autonomie (proposition, à mesurer).** Avec une consommation moyenne d'environ 150 mA (ESP32 sans Wi-Fi + modem en veille + pertes du MT3608), 5,2 Ah donnent environ 30 h. C'est largement assez pour envoyer les alertes et les rappels.

**Point d'attention (proposition).** Le TP4056 n'est pas un vrai module à partage de charge. Charger et débiter en même temps fonctionne pour un prototype, mais il faut vérifier la fin de charge sur banc.

---

## 💾 4. Logiciel embarqué

### 🔲 4.1 ESP32 (C++, Arduino/PlatformIO sur FreeRTOS, proposition)

| Tâche | Période | Rôle |
|---|---|---|
| `capteurs` | 2 s | Lit les SHT31 n°1 et n°2 (et le DHT22 si un SHT31 manque). Contrôle la plage, la vitesse de variation, les valeurs figées ou périmées, et l'écart entre sondes (> 2 °C → `capteur_degrade`). Calcule la valeur fusionnée |
| `regulation` | 10 s | Exécute le mode A (section 5) et applique la correction du mode C si elle est valide. Applique ensuite les bornes de sécurité, puis règle le PWM |
| `pwm` | à chaque changement | LEDC 25 kHz, 10 bits, une voie par ventilateur. Rampe limitée (proposition : 10 %/s) pour éviter les à-coups |
| `tachy` | 1 s | Compte les impulsions par interruption sur GPIO34/35. tr/min = impulsions × 60 / 2 |
| `supervision` | 1 s | Ventilateur commandé à plus de 0 % mais à moins de 300 tr/min pendant 20 s → `ventilateur_arrete`. Le courant de l'ACS712 confirme. Secteur perdu (GPIO33 stable 500 ms) → `coupure_secteur`, qui masque `ventilateur_arrete`. Mesure aussi la batterie |
| `liaison_pi` | 10 s, + événements | Envoie la télémétrie en JSON par ligne. Reçoit les corrections du mode C, les commandes manuelles et les acquittements. Contrôle `seq`, la durée de validité (`ttl`) et le CRC |
| `sms` | sur événement | Commandes AT au SIM800L (`AT+CMGF=1`, `AT+CMGS`). File d'attente de 10 messages. 3 essais avec 30 s d'écart. Réinitialise le modem par RST si aucune réponse |
| `journal` | sur événement | Tampon circulaire dans la mémoire flash (LittleFS, ~1 Mo) des événements et de la télémétrie à 1 min quand le Pi est injoignable. Vidé vers le Pi au retour |
| Watchdog | — | Watchdog des tâches de 5 s sur `regulation`, `supervision` et `liaison_pi`, plus le watchdog matériel. La cause de chaque redémarrage est journalisée et remontée au Pi |

**Règles de démarrage (proposition)**
1. PWM à la ventilation minimale de l'âge, relais fermés.
2. Âge des poussins lu en mémoire non volatile (date de mise en place). Valeur conservative par défaut : jour 0, consigne la plus haute.
3. Mode A tant que le Pi n'a pas envoyé deux trames valides.

**Heure.** Le Raspberry Pi 4 n'a pas d'horloge temps réel. L'heure vient de NTP quand internet est disponible, sinon de l'heure du réseau GSM (`AT+CLTS=1`, `AT+CCLK?`). L'ESP32 et le Pi échangent cette heure. L'âge des poussins en dépend (proposition).

**Pseudo-code des boucles critiques**

```text
tâche supervision (1 s):
  si secteur_absent pendant 500 ms et non signalé:
      evenement(COUPURE_SECTEUR, critique)
      sms("COUPURE secteur enclos 1 - ventilation arretee - risque de FROID. T=..")
  si secteur_revenu: evenement(RETOUR_SECTEUR); sms("Secteur revenu ...")
  pour chaque ventilateur v:
      si cmd[v] > 0 et rpm[v] < 300 pendant 20 s et secteur_present:
          evenement(VENTILATEUR_ARRETE, critique)
  si t_bat < 3,5 V: evenement(BATTERIE_FAIBLE)
  nourrir_watchdog()
```

### 🍓 4.2 Raspberry Pi 4 (Python 3, Raspberry Pi OS Lite 64 bits, proposition)

| Service | Rôle |
|---|---|
| `capture` | `picamera2`. Flux principal en 1296 × 972 à 5 images/s pour l'analyse. Recadrages en 2592 × 1944 autour de chaque oiseau (1 image/s) pour le bec. Tampon vidéo circulaire de 60 s pour les clips |
| `vision` | Détection des poussins (YOLO11n, NCNN) et suivi des 5 individus (ByteTrack). Classifieur « bec ouvert / fermé » sur les recadrages. Calcul des indices (ci-dessous) toutes les 10 s, avec un indice de qualité d'image |
| `score` | Applique la fenêtre temporelle (section 5.3), calcule le score de stress et en déduit une correction bornée −1 / 0 / +1. **Mode ombre** (journalisé, non appliqué) jusqu'à la porte 2 |
| `liaison_esp32` | Pont UART ↔ MQTT : chaque ligne JSON de l'ESP32 est publiée sur le broker local, et l'inverse |
| `mosquitto` | Broker MQTT local, accessible seulement depuis la machine elle-même. Rien ne dépend d'internet |
| `journal` | Écrit tous les messages MQTT dans SQLite et un fichier JSONL quotidien. Enregistre les clips d'épisode (section 8) |
| `passerelle` | MQTT local ↔ cloud : état, historique agrégé, événements, notifications, commandes manuelles. File d'attente hors ligne |
| `planificateur_AC` | Alterne A et C par demi-journée et marque les périodes de transition (section 9) |

**Indices de comportement (proposition, calibrés à la porte 2)**

| Indice | Calcul | Sens |
|---|---|---|
| Halètement `P` | Part des poussins visibles en halètement **persistant** (fenêtre de la section 5.3) | Chaleur |
| Dispersion `D` | Distance moyenne de chaque poussin à la zone la plus chaude de l'enclos (repérée pendant l'observation), divisée par la distance maximale possible dans l'enclos, et part des poussins collés aux parois | Chaleur : ils s'écartent les uns des autres et de la zone chaude |
| Regroupement `H` | 1 − (distance moyenne au plus proche voisin / valeur de référence au confort), borné entre 0 et 1 | Froid : ils se serrent les uns contre les autres |
| Agitation `A` | Déplacement moyen par poussin et par minute, comparé à la référence de la phase d'observation | Inconfort (direction incertaine) |
| Qualité `Q` | Exposition, saut de luminosité, nombre de poussins détectés ≠ 5 | Si `Q` est mauvais, les indices sont ignorés |

**Limite de résolution (proposition, à vérifier sur image réelle).** À 1 m, en 2592 px pour environ 1 m de champ, un bec de poussin d'environ 1 cm fait environ 25 px. C'est juste assez pour un classifieur. En 1296 px, il n'en fait qu'environ 12. D'où les recadrages en pleine résolution.

**Puissance de calcul.** Le Raspberry Pi 4 (2 Go) n'a pas été évalué pour cette charge. Le chiffre de référence (≈ 11 images/s) concerne un Raspberry Pi 5. Si le Pi 4 ne suit pas, la note prévoit une variante : la vidéo est traitée sur un ordinateur portable, et l'ESP32 garde la commande.

### 🔁 4.3 Communication ESP32 ↔ Raspberry Pi (proposition)

**Choix**
- **Liaison** : UART filaire à 115200 bauds, une trame JSON par ligne (`\n`), avec un champ `crc` (CRC-16 du JSON sans ce champ).
- **Pourquoi** : la liaison filaire ne dépend d'aucun Wi-Fi ni point d'accès. Le Wi-Fi du Pi reste libre pour la connexion à internet.
- **Côté Pi** : `liaison_esp32` publie chaque trame sur MQTT, sous `spg/enclos1/<type>`.

| Sens | Type / sujet MQTT | Fréquence | QoS (côté MQTT) |
|---|---|---|---|
| ESP32 → Pi | `telemetrie` | 10 s | 0 |
| ESP32 → Pi | `evenement` | sur événement | 1, conservé jusqu'à l'acquittement |
| ESP32 → Pi | `ack` | réponse à chaque commande | 1 |
| Pi → ESP32 | `correction_c` | 10 s en mode C | 0, durée de validité 120 s |
| Pi → ESP32 | `commande` (manuel, auto, âge, heure) | sur action | 1 |
| Pi → ESP32 | `ack_evenement` | après journalisation | 1 |

**Exemples**

Télémétrie (ESP32 → Pi) :
```json
{"type":"telemetrie","ts":"2026-11-20T14:32:10+01:00","seq":18342,"age_j":4,
 "t":[29.4,29.6],"hr":[63.1,62.8],"t_dht":null,"t_fus":29.5,"hr_fus":62.9,
 "t_ress":30.1,"consigne":29.0,"palier":2,"ventilateurs":[{"pwm":45,"rpm":1820},{"pwm":45,"rpm":1790}],
 "i_vent_a":0.34,"secteur":true,"bat_v":4.08,"mode":"AUTO_C","source":"A+corr","corr_c":1,
 "etat_capteurs":"ok","fw":"0.3.0","crc":"9F1A"}
```

Correction du mode C (Pi → ESP32) :
```json
{"type":"correction_c","ts":"2026-11-20T14:32:05+01:00","seq":5521,"corr":1,"ttl_s":120,
 "score":0.68,"s_t":0.55,"s_c":0.81,"indices":{"P":0.6,"D":0.7,"H":0.0,"A":0.3,"Q":0.95},
 "fenetre_s":120,"episode":"EP-20261120-1430","crc":"3B07"}
```

Événement (ESP32 → Pi) :
```json
{"type":"evenement","ts":"2026-11-20T15:02:44+01:00","seq":18521,"id":"EV-000231",
 "code":"COUPURE_SECTEUR","niveau":"critique","t_fus":28.7,"mode":"AUTO_A",
 "sms":{"envoye":true,"essais":1,"delai_s":6},"crc":"C410"}
```

Commande manuelle (application → cloud → Pi → ESP32) :
```json
{"type":"commande","ts":"2026-11-20T15:10:00+01:00","seq":5530,"cmd":"MANUEL","pwm":60,
 "origine":"app:eleveur","expire_s":60,"crc":"77E2"}
```

Acquittement (ESP32 → Pi) :
```json
{"type":"ack","ref_seq":5530,"ok":true,"applique":{"pwm":60},"limite":null,
 "ts":"2026-11-20T15:10:01+01:00","crc":"0D9C"}
```

**Règles de réception côté ESP32**
- CRC faux ou `seq` déjà vu → trame ignorée.
- `correction_c` est ignorée si son `ttl` est dépassé, si le mode courant n'est pas C, ou si la valeur de `corr` n'est pas −1, 0 ou +1.
- Une commande manuelle plus vieille que `expire_s` est refusée. Elle n'est jamais rejouée.
- Si une valeur dépasse les limites de sécurité, l'ESP32 la borne et le dit dans `ack.limite`.

---

## 🧮 5. Algorithme de régulation

### 📅 5.1 Consigne d'âge (jour 0 à 14)

La note cite deux sources : le manuel Aviagen de 2007 (cité dans une étude) et le calendrier Kenchic. Elles diffèrent de 3 à 4 °C au démarrage. Ces valeurs sont **indicatives**, à remplacer par le guide de la souche élevée chez le partenaire.

| Jour | Aviagen (note) | Kenchic (note) | Consigne retenue (proposition) |
|---|---|---|---|
| 0 | — (30 °C reporté du jour 1, proposition) | **34** | 32,0 |
| 1 | **30** | **33** | 31,5 |
| 2 | 29 (interp.) | 32 (interp.) | 30,5 |
| 3 | **28** | **31** | 29,5 |
| 4 | 27,7 (interp.) | 30,5 (interp.) | 29,0 |
| 5 | 27,3 (interp.) | 30 (interp.) | 28,5 |
| 6 | **27** | 29,5 (interp.) | 28,0 |
| 7 | 26,7 (interp.) | **29** | 28,0 |
| 8 | 26,3 (interp.) | 28,3 (interp.) | 27,5 |
| 9 | **26** | 27,7 (interp.) | 27,0 |
| 10 | 25,7 (interp.) | **27** | 26,5 |
| 11 | 25,3 (interp.) | 26,5 (interp.) | 26,0 |
| 12 | **25** | **26** | 25,5 |
| 13 | 25 | **26** | 25,5 |
| 14 | 25 | **26** | 25,5 |

Les valeurs en gras viennent de la note. Les valeurs « interp. » sont des interpolations linéaires (proposition). La consigne retenue est la moyenne des deux sources, arrondie à 0,5 °C (proposition).

**Paramètres associés (proposition, à fixer avec le partenaire)**
- Tolérance de la plage cible : ± 1 °C. La note demande de fixer cette tolérance **avant** les essais.
- Plage de sécurité :
  - limite basse : consigne − 4 °C ;
  - limite haute : consigne + 5 °C, et jamais au-dessus de 35 °C.

**Température ressentie (proposition, reprise du code existant).** `T_ress = T_air + 0,22 × (HR − 60)` si HR > 60 %, sinon `T_ress = T_air`. Les ventilateurs ne peuvent ni chauffer ni humidifier, donc l'humidité ne fait qu'augmenter la ventilation. Le seuil de THI de 30,6 vient de poulets de plus de 29 jours et ne s'applique **pas** aux poussins (la note).

### 🌡️ 5.2 Mode A : température seule (ESP32)

**Paliers (proposition)**

| Palier | PWM (%) | Seuil de montée (écart `e = T_ress − consigne`) |
|---|---|---|
| 0 | `PWM_min` = 20 (ventilation minimale) | — |
| 1 | 35 | e ≥ +0,5 °C |
| 2 | 50 | e ≥ +1,0 °C |
| 3 | 65 | e ≥ +1,5 °C |
| 4 | 80 | e ≥ +2,0 °C |
| 5 | 100 | e ≥ +3,0 °C |

**Règles de changement de palier (proposition)**
- Hystérésis à la descente : 0,4 °C.
- Temps minimal de 180 s entre deux changements.
- Un seul palier à la fois.

**Sécurités prioritaires (dans l'ordre)**
1. **Froid** : si `T_air < consigne − 1 °C`, le système passe immédiatement au palier 0 (ventilation minimale). Cette règle vaut **aussi en mode manuel**. Si `T_air < consigne − 4 °C`, une alerte critique de froid est envoyée par l'application et par SMS. Le système ne peut rien faire de plus que réduire la ventilation : il n'a pas de chauffage. L'éleveur doit intervenir.
2. **Chaleur extrême** : si `T_air > consigne + 5 °C` ou `T_air > 35 °C`, le système passe immédiatement au palier 5 et envoie une alerte critique.
3. **Capteurs** : sans aucune sonde valide, le système garde la dernière commande, jamais en dessous de `PWM_min`, et envoie une alerte critique.

`PWM_min` est la ventilation minimale permanente (renouvellement d'air). Sa valeur doit être calibrée sur banc pour qu'il n'y ait **pas de courant d'air direct sur les poussins** (la note).

### 👁️ 5.3 Mode C : température + comportement (Pi → ESP32)

**Fenêtre temporelle du halètement (proposition).** La note explique pourquoi une fenêtre est nécessaire : des images fixes ne distinguent pas une ouverture brève du bec (picorer, boire, piauler) d'un vrai halètement.
- **Ouverture brève** : bec ouvert pendant moins de 3 s. Ignorée.
- **Halètement individuel persistant** : bec ouvert sur au moins 60 % des images d'une fenêtre glissante de 30 s, pour un poussin suivi, hors zone de l'abreuvoir.
- **Épisode de halètement** : au moins 2 poussins sur 5 (`P ≥ 0,4`) en halètement persistant pendant au moins 120 s.
- **Fin d'épisode** : `P < 0,2` pendant 300 s. Cette hystérésis évite les oscillations.

**Score de stress (proposition, poids à calibrer à la porte 2)**

```text
s_T = borne((T_ress − consigne) / 2,0 ; −1 ; +1)       # composante température
s_C = borne(0,5·P + 0,3·D + 0,2·A ; 0 ; 1)             # composante comportement, côté chaleur
s_F = H                                                # composante comportement, côté froid
S   = 0,6·max(s_T ; 0) + 0,4·s_C                       # score de stress thermique, de 0 à 1
```

**Correction appliquée par l'ESP32 au palier du mode A**

| Condition (toutes requises) | Correction |
|---|---|
| `S ≥ 0,6`, et épisode de halètement ou `D ≥ 0,6` depuis ≥ 120 s, et `e ≥ −0,5 °C` (la température confirme qu'il ne fait pas froid), et `Q` bon | **+1 palier** |
| `s_F ≥ 0,6` depuis ≥ 300 s, et `e ≤ +0,5 °C`, et `Q` bon | **−1 palier**, vers la ventilation minimale |
| Tout autre cas | 0 |

**Limites du mode C**
- La correction vaut au plus **±1 palier** autour du mode A. Elle n'est jamais appliquée en dessous de `PWM_min` ni au-delà du palier 5.
- Elle n'est **jamais** appliquée en +1 côté froid (`e < −0,5 °C`) : la ventilation ne refroidit jamais des poussins qui ont déjà froid.
- Le comportement seul, sans confirmation par la température, ne fait qu'**enregistrer un événement d'observation**. Il ne commande rien : la caméra ne décide jamais seule.
- Si une correction n'est pas renouvelée dans les 120 s, l'ESP32 revient au mode A pur.

**Limites connues (la note)**
- Les indices de comportement ne distinguent pas encore, en temps réel, un THI élevé d'un THI faible (Agung et al., 2025).
- OM-YOLO a été entraîné sur une seule ferme et une seule souche (Ma et al., 2025).
- Le halètement peut aussi venir d'une mauvaise qualité de l'air.
- 5 poussins ne permettent aucune statistique.
- Le regroupement et la dispersion se lisent bien sur 5 poussins, mais leurs seuils dépendent de la répartition de la chaleur dans l'enclos.

### 🧾 5.4 Pseudo-code

```text
# ---------- ESP32, toutes les 10 s ----------
fonction regulation():
    j        = age_en_jours(maintenant, date_mise_en_place)
    c        = CONSIGNE[j]                      # table 5.1
    (T, HR)  = mesure_fusionnee()               # rien si aucune sonde valide
    si T est absent:
        alerte(CAPTEUR_PANNE, critique)
        appliquer(max(pwm_actuel, PWM_MIN)); retourner

    T_ress = T + 0,22*(HR-60) si HR > 60 sinon T
    e      = T_ress - c

    si mode == MANUEL:
        pwm = pwm_manuel
        si T < c - 1: pwm = PWM_MIN; alerte(FROID_EN_MANUEL)
        appliquer(pwm); retourner

    # --- mode A : paliers avec hystérésis ---
    p = palier_A(e, palier_precedent, hysteresis=0,4, attente=180 s, pas_max=1)

    # --- mode C : correction bornée si valide ---
    si mode == AUTO_C et correction_valide(ttl=120 s):
        si correction == +1 et e >= -0,5: p = p + 1
        si correction == -1 et e <= +0,5: p = p - 1
    p = borne(p, 0, 5)

    # --- sécurités prioritaires, en dernier ---
    si T < c - 1:               p = 0                     # jamais refroidir des poussins qui ont froid
    si T < c - 4:               alerte(FROID_CRITIQUE)
    si T > c + 5 ou T > 35:     p = 5; alerte(CHALEUR_CRITIQUE)

    appliquer(PWM[p])           # rampe de 10 %/s, relais fermés, PWM >= PWM_MIN

# ---------- Raspberry Pi, toutes les 10 s, en mode C ----------
fonction correction_c():
    ind = indices_vision(fenetre=30 s)          # P, D, H, A, Q
    si ind.Q mauvais ou vision périmée (> 30 s): envoyer(corr=0); retourner
    episode_halet = P >= 0,4 pendant >= 120 s   # avec fin à P < 0,2 pendant 300 s
    tele = derniere_telemetrie()
    s_T = borne((tele.t_ress - tele.consigne)/2, -1, 1)
    s_C = borne(0,5*P + 0,3*D + 0,2*A, 0, 1)
    S   = 0,6*max(s_T,0) + 0,4*s_C
    e   = tele.t_ress - tele.consigne
    si S >= 0,6 et (episode_halet ou D >= 0,6 depuis 120 s) et e >= -0,5: corr = +1
    sinon si H >= 0,6 depuis 300 s et e <= +0,5:                          corr = -1
    sinon:                                                                  corr = 0
    si comportement anormal mais température non confirmée: journal(OBSERVATION)
    si mode_ombre: journal(corr); corr = 0      # jusqu'à la porte 2
    envoyer({type:"correction_c", corr, ttl_s:120, score:S, indices:ind})
```

---

## 🛡️ 6. Sécurité et mode dégradé

### 💥 6.1 Défaillances

| Défaillance | Détection | Réaction du système | Alerte |
|---|---|---|---|
| Caméra (image noire, figée, nappe débranchée) | Pas d'image depuis 30 s, ou `Q` mauvais | Le Pi envoie `corr = 0`. L'ESP32 reste en mode A (C → A) | Application : « vision indisponible ». Pas de SMS (proposition) |
| IA (service planté, détections aberrantes) | Pas d'indices depuis 30 s, ou nombre de poussins détectés ≠ 5 pendant plus de 5 min | Idem : retour au mode A. Redémarrage du service | Application |
| Raspberry Pi (planté, SD corrompue) | Pas de trame UART depuis 120 s | L'ESP32 reste en mode A. Il garde son journal en flash et envoie lui-même les SMS critiques | SMS « Pi injoignable » après 10 min (proposition) |
| Réseau ou internet | La passerelle ne joint plus le cloud | **Aucun effet sur la régulation.** Le journal reste local. Les données sont envoyées au retour | Côté application : bandeau « hors ligne depuis … ». SMS par GSM pour les alertes critiques |
| Électricité | PC817 (GPIO33), confirmé par le courant ACS712 nul | Ventilateurs et Pi s'arrêtent (et le chauffage de la ferme s'il est électrique). L'ESP32 sur batterie envoie le SMS et répète toutes les 30 min sans acquittement | SMS critique, avec le **risque de froid** |
| Ventilateur bloqué | PWM > 0 mais < 300 tr/min pendant 20 s, et courant ACS712 faible | Relance (relais ouvert puis fermé, une fois) puis autre ventilateur à 100 % s'il existe | SMS critique |
| Capteur T/HR | Plage, figé, périmé, écart > 2 °C entre sondes | Une seule sonde valide : on la garde, avec une alerte. Aucune : dernière commande conservée, jamais sous `PWM_min` | Application, puis SMS si aucune sonde |
| ESP32 (blocage logiciel) | Watchdog | Redémarrage en moins de 10 s, avec le PWM minimal d'abord | Cause du redémarrage journalisée |
| Module GSM | Pas de réponse aux commandes AT | Réinitialisation par RST. L'application reste un deuxième canal | Application |
| Chauffage de la ferme (absent ou en panne) | Température sous la consigne − 1 °C, puis − 4 °C | **Hors du système.** Ventilation au minimum, puis alerte : l'éleveur doit intervenir | Application, puis SMS critique |

### 🥇 6.2 Priorités

**Ordre de priorité (proposition)**
1. Sécurité matérielle : watchdog.
2. Règles de sécurité de l'ESP32 : froid → ventilation minimale, chaleur extrême → 100 %.
3. **Mode manuel** : il a priorité sur l'automatique (la note). Il reste borné par la règle du froid.
4. Mode A.
5. Correction du mode C.

**🖐️ Mode manuel**
- Il s'active depuis l'application, ou depuis une page locale du Pi (proposition).
- Il reste actif jusqu'à un retour explicite à l'automatique par l'éleveur.
- Un rappel est envoyé toutes les 2 h (proposition).

**Pas de chauffage dans le système.** Le seul actionneur est le ventilateur. Si les poussins ont froid, le système ne peut que réduire la ventilation au minimum et alerter l'éleveur. La note prévoyait un thermostat de chauffage de secours indépendant ; il n'existe pas dans ce prototype. Avant l'arrivée des poussins, il faut confirmer avec le partenaire comment ils sont chauffés (point P9).

**Critères d'arrêt (la note : à fixer avec le partenaire avant le début).** Le système revient immédiatement au thermostat classique et l'éleveur intervient si :
- la température au niveau des poussins sort de la plage de sécurité du guide de la souche (proposition par défaut : consigne − 4 °C ou consigne + 5 °C pendant plus de 10 min) ;
- ou la mortalité devient anormale.

Dans l'état ARRET, l'ESP32 reste en mode A sans correction et se comporte comme un thermostat classique. L'expérimentation est suspendue jusqu'à une décision humaine.

```mermaid
stateDiagram-v2
  [*] --> DEMARRAGE
  DEMARRAGE --> AUTO_A : PWM min appliqué, capteurs OK

  AUTO_A --> AUTO_C : planificateur demi-journée C\net vision OK (après porte 2)
  AUTO_C --> AUTO_A : planificateur demi-journée A
  AUTO_C --> AUTO_A : correction expirée (> 120 s)\ncaméra / IA / Pi en panne

  AUTO_A --> MANUEL : commande éleveur
  AUTO_C --> MANUEL : commande éleveur
  MANUEL --> AUTO_A : retour explicite à l'automatique

  AUTO_A --> CAPTEUR_DEGRADE : aucune sonde valide
  AUTO_C --> CAPTEUR_DEGRADE : aucune sonde valide
  CAPTEUR_DEGRADE --> AUTO_A : sonde valide 60 s

  AUTO_A --> COUPURE : secteur perdu
  AUTO_C --> COUPURE : secteur perdu
  MANUEL --> COUPURE : secteur perdu
  COUPURE --> DEMARRAGE : secteur revenu

  AUTO_A --> ARRET : critère d'arrêt
  AUTO_C --> ARRET : critère d'arrêt
  ARRET --> AUTO_A : décision humaine

  note right of COUPURE
    ESP32 sur batterie
    SMS immédiat + rappels 30 min
    ventilateurs arrêtés
    risque de froid signalé
  end note
  note right of MANUEL
    prioritaire sur A et C
    mais froid ⇒ ventilation minimale
  end note
  note right of ARRET
    thermostat classique (mode A sans correction)
    intervention humaine, essai suspendu
  end note
```

**Comment lire ce schéma :** chaque case est un état de l'ESP32, chaque flèche ce qui le fait changer. Le centre est **AUTO_A** : toutes les pannes (caméra, Pi, sonde, IA) y ramènent, jamais vers l'arrêt du ventilateur. Seuls trois états sortent du fonctionnement normal : **MANUEL** (choix de l'éleveur, quitté seulement sur son ordre), **COUPURE** (secteur perdu, redémarrage complet au retour) et **ARRET** (critère d'arrêt atteint, une personne doit décider).

---

## 📱 7. Application mobile (version minimale)

La note limite le prototype à une version minimale : mesures, alertes et reprise en main. Le développement et l'hébergement ne sont pas chiffrés. Pile technique (proposition, choix de l'équipe) : Flutter + Firebase (Firestore pour l'état et l'historique, FCM pour les notifications).

| Écran | Données affichées | Actions |
|---|---|---|
| **Temps réel** | T et HR (deux sondes), consigne d'âge, âge des poussins, mode (A, C, manuel, secours), palier, PWM, tr/min des ventilateurs, secteur, batterie, âge de la dernière donnée | — |
| **Comportements** | Indices P, D, H, A, qualité d'image, dernière image ou vignette (proposition), épisodes en cours | Confirmer ou rejeter un épisode (vérité terrain, proposition) |
| **Alertes** | Liste datée : niveau, cause, valeurs au moment de l'alerte, état d'acquittement, SMS envoyé ou non | Acquitter |
| **Suivi** | Courbes sur 24 h et 7 jours : T, HR, consigne, PWM, épisodes. Temps dans la plage par jour | — |
| **Intervention** | Mode actuel | Passer en manuel (PWM 20 à 100 %), revenir à l'automatique. Confirmation obligatoire |

**🚨 Alertes**

| Niveau | Exemples | Canal |
|---|---|---|
| Critique | Coupure secteur, ventilateur arrêté, froid ou chaleur critique, aucune sonde | Notification + **SMS** (par l'ESP32, indépendant d'internet) |
| Importante | Épisode de stress thermique confirmé (température + comportement), une sonde dégradée, Pi injoignable | Notification |
| Information | Observation de comportement non confirmée par la température, retour du secteur, changement de mode A/C | Historique seulement |

**📴 Perte de réseau**
- **Côté ferme** : la ventilation continue (la note). Le journal reste local. Les alertes critiques passent par SMS.
- **Côté application** :
  - Un bandeau « Données d'il y a X min, élevage hors ligne » s'affiche (proposition : au-delà de 60 s sans mise à jour).
  - Les commandes sont désactivées tant que la ferme est hors ligne.
  - Une commande manuelle non acquittée en 60 s est annulée et signalée « non appliquée ». Elle n'est jamais rejouée plus tard.

**Accès.** Commander un ventilateur à distance exige un accès protégé : compte authentifié, rôles « éleveur » et « équipe », règles côté cloud. La note cite IEC 62443 comme référence, à confirmer.

**📏 À mesurer (la note)**
- Le délai entre l'alerte du contrôleur et la notification sur le téléphone.
- La reprise en main : passage en mode manuel, puis retour à l'automatique.
- Le comportement quand le réseau est coupé : la ventilation doit continuer.

### 🎨 7.1 Interface visuelle

Implémentation : `app/lib/theme/app_theme.dart` et `app/lib/widgets/`. L'éleveur utilise l'application dans le poulailler : lumière variable, mains occupées ou gantées, réseau parfois absent.

**Principes**
- La **température ressentie par rapport à la bande d'âge** est l'information principale. Tout le reste passe après.
- Une couleur n'est jamais seule : elle s'accompagne toujours d'une icône ou d'un mot (« Au-dessus de la bande », « Critique »).
- Si l'application ne sait pas, elle le dit : « -- », « Aucune mesure », « Ferme hors ligne ». Jamais de valeur inventée.
- Une commande qu'on ne peut pas envoyer reste visible, grisée, avec sa raison.

**🎨 Couleurs**

| Rôle | Clair | Sombre | Sens |
|---|---|---|---|
| Marque | `#0F766E` (graine Material 3) | même graine | Vert sarcelle calme, actions principales |
| OK | `#15803D` | `#4ADE80` | Dans la bande, en marche |
| Avertissement | `#B45309` | `#FBBF24` | Hors bande de moins de 1,5 °C, priorité haute, mode secours |
| Critique | `#B91C1C` | `#F87171` | Hors bande de plus de 1,5 °C, priorité critique, hors ligne |
| Information | `#1D4ED8` | `#60A5FA` | Priorité moyenne, mode manuel |
| Neutre | `#52606D` | `#9AA7B2` | Priorité basse, commandes verrouillées |

Chaque couleur a un fond et un texte associés, avec un contraste d'au moins 4,5:1, vérifié par un test.

**Typographie.** Manrope (400 à 800), **embarquée dans l'application** et non chargée à l'exécution, car le poulailler peut être sans réseau. Chiffres à largeur fixe pour les mesures.

**Espacements et formes.** Échelle 4, 8, 12, 16, 24, 32 px. Rayons : puces 10, contrôles 14, cartes 18. Cartes plates, bordure fine, sans ombre. Zones tactiles principales de 56 px au moins.

**📲 Écrans**

| Écran | Contenu |
|---|---|
| Temps réel | Cadran de la température ressentie avec la bande d'âge (vert, puis ambre et rouge), cartes air, humidité, âge, consigne, ventilateur animé selon le %, puce de mode, dernière décision de l'agent. Sans décision récente, le cadran affiche la température de l'air et l'indique |
| Alertes | Cartes colorées selon la priorité, durée depuis le début, statut (active, acquittée, terminée). Acquitter : éleveur seulement. Confirmer ou fausse alerte : éleveur et équipe. Badge du nombre d'alertes actives |
| Intervention | Grand curseur, confirmation en feuille basse, demandé contre appliqué, chaque limite de sécurité expliquée en mots, retour à AUTO. Verrouillé et grisé avec la raison pour l'équipe ou hors ligne |
| Suivi | Température (bande d'âge ombrée), humidité, ventilateur sur 6 h, 24 h ou 7 jours, infobulles au toucher |

**Mouvement.** Animations discrètes, 250 à 600 ms. Tout mouvement continu (ventilateur, squelettes de chargement) s'arrête si le téléphone demande de réduire les animations, et le ventilateur s'arrête sur les onglets masqués.

**Coût Firestore (offre Spark).** La vue 7 jours lit un point toutes les 30 minutes (336 lectures au lieu de 2 016). Le suivi n'est lu qu'à l'ouverture de l'onglet.

---

## 🗂️ 8. Données et journal

**Ce qui est journalisé (proposition)**

| Flux | Contenu | Fréquence | Où |
|---|---|---|---|
| Télémétrie | Message `telemetrie` complet (4.3) | 10 s | SQLite (Pi), agrégats de 5 min dans le cloud |
| Indices vision | P, D, H, A, Q, nombre détecté, score, correction calculée (même en mode ombre) | 10 s | SQLite |
| Commandes et acquittements | Toutes les commandes (origine, valeur demandée et appliquée, bornage) | Sur événement | SQLite + cloud |
| Événements et alertes | Code, niveau, valeurs, SMS (envoyé, essais, délai), acquittement (qui, quand) | Sur événement | ESP32 (flash) → SQLite → cloud |
| Changements de mode | A/C (planificateur), manuel, secours, arrêt, avec la cause | Sur événement | SQLite + cloud |
| Redémarrages | Cause (watchdog, coupure, mise à jour), version du micrologiciel | Sur événement | SQLite |
| Clips vidéo | 30 s avant et 30 s après chaque épisode ou alerte (H.264 720p, environ 4 Mo par clip) | Sur événement | Carte SD (`/data/clips/AAAA-MM-JJ/`) |
| Vidéo continue (phase d'observation) | 720p, 5 images/s, ≈ 5 Go/jour, pour l'annotation (porte 2) | Continue | Copiée chaque jour hors de la carte SD (la carte de 32 Go ne suffit pas pour 14 jours) |
| Référence | Thermomètre Xiaomi : historique exporté chaque jour, ou lu en BLE par le Pi | 1 à 10 min | Table `reference` (KPI seulement, jamais pour la commande) |
| Contexte | Température extérieure à chaque période (la note), visites, observations de l'éleveur | Par demi-journée | Table `contexte` |
| Annotation | Épisodes annotés par deux personnes (début, fin, type, accord) | Après coup | Table `annotation` |

**Format.** Chaque message est stocké tel quel en JSON (colonne `json`), avec des colonnes indexées : `ts`, `type`, `seq`, `mode`, `episode`. Un fichier JSONL quotidien sert d'archive brute. Toutes les heures sont en ISO 8601 avec le fuseau horaire.

**Reconstituer un épisode (proposition)**
1. Prendre l'identifiant d'épisode (ex. `EP-20261120-1430`) ou l'alerte de départ.
2. Extraire de −15 min à +15 min autour de l'épisode :
   - la télémétrie et les indices ;
   - les corrections du mode C ;
   - les commandes et leurs acquittements ;
   - les événements, les SMS et les acquittements de l'éleveur ;
   - le mode A/C en cours et le marqueur de transition ;
   - la température de référence et la température extérieure.
3. Joindre le clip vidéo.
4. Vérifier qu'il ne manque rien : numéros `seq` continus, aucun trou de plus de 30 s.

L'indicateur « Journal » de la note est la part des épisodes reconstituables complètement.

**Conservation.** Les données restent locales pendant tout l'essai. L'export final (SQLite + clips) est archivé par l'équipe. Les images ne sont utilisées qu'avec l'accord du partenaire (la note).

---

## 🧪 9. Protocole de test

> Le schéma « calendrier de validation · 4 phases, 3 portes » de la note est une image que je n'ai pas pu lire automatiquement. Les phases 1 à 3 et les portes 1 et 2 viennent du texte de la note et des notes d'équipe. **La phase 4 et le contenu exact de la porte 3 sont à vérifier sur le schéma.** La note précise aussi que ce calendrier est une proposition à valider avec le partenaire ou un vétérinaire.

| Phase | Durée | Contenu | Porte à franchir avant la suite |
|---|---|---|---|
| **1. Essais sans animaux** | Avant l'arrivée des poussins | Banc, puis enclos vide. Coupures simulées (n essais), ventilateur bloqué, sonde débranchée, Pi débranché, internet coupé, mode manuel puis retour à l'automatique, calibration de `PWM_min` (pas de courant d'air direct) | **Porte 1 : sécurité validée.** Alerte de froid, alerte de coupure, SMS de ventilateur arrêté, retour au mode A à chaque panne |
| **2. Observation seule** | Jours 1 à 4 environ | Le thermostat classique (mode A) régule. Les poussins sont alors les plus fragiles. Vidéo continue, vision en mode ombre, annotation par deux personnes | **Porte 2 : indices calibrés** sur les vidéos annotées. Poids, seuils et fenêtre du mode C fixés. **Seuils de succès A/C fixés avant les essais** |
| **3. Boucle fermée A/C** | Jours 5 à 14 environ | Alternance A/C par demi-journée (ci-dessous) | **Porte 3 (à vérifier)** : essais terminés sans critère d'arrêt, données complètes |
| **4. Analyse (à vérifier)** | Après l'essai | Indicateurs par mode, transitions exclues, description sans test statistique | — |

**Alternance A/C (la note)**
- Les modes alternent par demi-journée, et l'ordre s'inverse chaque jour.
- La période de transition après chaque changement de mode est écartée (proposition : 30 min).
- On compare l'**écart à la consigne d'âge**, pas la température brute.
- La température extérieure est relevée à chaque période.

| Jour | 08:00 à 20:00 (proposition) | 20:00 à 08:00 |
|---|---|---|
| 5 | A | C |
| 6 | C | A |
| 7 | A | C |
| 8 | C | A |
| … | alternance | alternance |
| 14 | C | A |

**Indicateurs (la note)**

| Indicateur | Mesure | Objectif |
|---|---|---|
| Temps dans la plage cible | Part des minutes à la consigne ± tolérance, mesurée par le **thermomètre de référence** | C non inférieur à A, avec une marge fixée avant les essais |
| Écart moyen à la consigne | Moyenne de (T mesurée − consigne d'âge) | Aussi faible que possible |
| Fausses alertes et alertes manquées | Comparées à la référence et aux annotations de deux personnes | C avec moins de fausses alertes que A |
| Latence de détection | Minutes entre le début d'un épisode confirmé et l'alerte | Bien inférieure aux 2 à 6 h estimées aujourd'hui |
| Temps de marche des ventilateurs | Part du temps où ils tournent, ou énergie estimée, à lire avec le temps dans la plage | Pas de hausse inutile |
| Alerte de coupure | n coupures simulées, part détectée, délai | Toutes détectées, avec n indiqué. Borne haute du taux d'échec ≈ 3/n (30 % pour n = 10) |
| Interventions du mode de secours | Nombre de reprises par le thermostat et leur cause | Chaque reprise expliquée |
| Journal | Part des épisodes reconstituables | Traçabilité complète |
| Application | Délai alerte → notification, test de reprise en main, test de coupure réseau | Mesurés |

Avec 5 poussins sur une dizaine de jours, les résultats sont **décrits sans test statistique** (la note). Le nombre d'observations est indiqué à côté de chaque taux.

---

## ❓ 10. Points ouverts

**Avec le partenaire à Zaghouan (la note)**

| # | Décision | Impact sur la conception |
|---|---|---|
| P1 | Confirmer la version A (ou B) | Tout ce document suppose la version A |
| P2 | Souche élevée et son guide | Remplace la table de consignes 5.1 et la plage de sécurité |
| P3 | Équipements existants : capteurs, thermostat, brumisation, groupe électrogène | Comment les poussins sont chauffés (voir P9). Comportement en coupure |
| P4 | Valider le protocole animal : calendrier, suivi quotidien (week-ends compris), **critères d'arrêt**, tolérance de la plage cible | Section 6.2, section 9 |
| P5 | Accord pour filmer l'enclos et utiliser les images | Vidéo continue, clips, porte 2 |
| P6 | Horaires des 2 à 4 visites par jour. Un ou deux épisodes de chaleur récents. Délai de réaction réel (2 à 6 h estimés) | Référence AS-IS de la latence |
| P7 | Couverture réseau mobile (2G pour le SIM800L, ou 4G pour l'A7670E) et accès internet à la ferme | Choix du module GSM, passerelle cloud |
| P8 | Destinataires des SMS et délai d'acquittement attendu | Section 6, configuration de l'ESP32 |
| P9 | **Comment les poussins sont-ils chauffés ?** Le prototype n'a pas de chauffage, seulement un ventilateur, alors que la note juge une source de chaleur régulée « indispensable » en version A | Sans chauffage de la ferme, le système ne peut qu'alerter en cas de froid. Bloquant avant l'arrivée des poussins |

**Dans l'équipe (propositions à valider)**

| # | Décision | Options |
|---|---|---|
| E1 | Le Raspberry Pi 4 (2 Go) suffit-il pour la vision ? | Mesurer tôt. Sinon, variante de la note : vision sur un portable, ESP32 pour la commande |
| E2 | Liaison ESP32 ↔ Pi | UART filaire (proposé ici) ou MQTT par Wi-Fi |
| E3 | Ventilateurs 4 fils PWM ou 2 fils + MOSFET | Le 4 fils donne le tachymètre et le PWM sans MOSFET |
| E4 | Valeurs de `PWM_min`, des paliers, de l'hystérésis et du temps d'attente | Calibration sur banc (phase 1) |
| E5 | Poids et seuils du score du mode C, fenêtre du halètement | Calibration sur annotations (porte 2). À fixer avant les essais |
| E6 | Alimentation du TP4056 par un port USB du Pi | Ajouter un petit convertisseur 12 V → 5 V (pièce hors liste) pour découpler l'ESP32 du Pi |
| E7 | Lecture du thermomètre de référence | Export manuel quotidien ou lecture BLE par le Pi |
| E8 | Stockage vidéo pour 14 jours (la carte de 32 Go ne suffit pas) | Copie quotidienne sur disque, ou résolution réduite |
| E9 | Périmètre et coût de l'application : développement, hébergement, carte SIM | La note : non chiffrés |
| E10 | Contenu exact de la phase 4 et de la porte 3 | À relire sur le schéma de la note (page 9) |
| E11 | Protection du 230 V (disjoncteur, fusible) et câblage dans le boîtier | Sécurité électrique (IEC 60364 citée par la note, édition à confirmer) |
