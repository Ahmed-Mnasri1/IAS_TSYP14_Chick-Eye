# Guide de câblage : Smart Poultry Guardian (pilote sur batterie)

Pour câbler le contrôleur de l'enclos pilote avec **les pièces achetées** ([`docs/hardware/`](../hardware/), carte de câblage corrigée [`docs/hardware/wiring_map.png`](../hardware/wiring_map.png), liste [`docs/hardware/parts_list.md`](../hardware/parts_list.md)), un sous-système à la fois, avec un test après chacun.

**État : aucun de ces montages n'a encore été câblé sur du vrai matériel.** Le firmware et tous les croquis de test compilent pour l'ESP32 (5 configurations, 10 croquis), le schéma Wokwi n'a pas été exécuté. Note ce qui diffère au fur et à mesure.

Ce guide suit le brochage de [`firmware/README.md`](../../firmware/README.md), l'interface matérielle `firmware/lib/spg_safety/src/hal.h`, les options de `firmware/include/spg_hardware.h` et la liste [`docs/hardware/shopping_list.md`](../hardware/shopping_list.md). Après le câblage, la validation complète est dans [`docs/bench_gate1.md`](../bench_gate1.md).

**Ce qui est câblé sur le pilote :** pack Li-ion 3S 12 V avec BMS, fusible, ventilateur 12 V PWM à 4 fils (sans relais), convertisseur 12 V → 5 V, ESP32-DevKitC, un SHT31 (I²C) et un DHT22, mesure de la tension du pack, Raspberry Pi 4 sur son power bank, liaison USB. **Pas de secteur, pas de relais, pas de DS18B20, pas de module GSM** : les SMS passent par le téléphone passerelle (D10). Les pièces facultatives sont en [annexe](#annexe-pièces-facultatives).

## 0. À corriger avant d'acheter ou de câbler

La carte de câblage d'origine avait ces problèmes. La carte corrigée et ce guide les règlent déjà ; vérifie-les sur ce que tu achètes.

| # | Problème sur la carte d'origine | Ce qu'il faut faire | Gravité |
|---|---|---|---|
| 1 | SHT31 et DHT22 sur le **rail 5 V** | Les alimenter en **3V3** de l'ESP32. Leurs modules ont des résistances de tirage vers leur VCC : à 5 V, SDA, SCL et DATA monteraient à 5 V sur des broches qui acceptent **3,6 V au plus** | **Destructif** |
| 2 | Fil PWM du ventilateur directement sur l'ESP32 | Entrée PWM tirée en interne vers 3,3 à 5 V selon le modèle. Passer par un **transistor NPN** (BC547 ou 2N2222, 1 kΩ en base, 10 kΩ de base vers 3V3) : il ne fait que tirer à la masse | **Destructif** possible |
| 3 | Tachymètre : tirage non précisé | **10 kΩ vers 3V3** seulement, jamais vers 5 V ou 12 V | **Destructif** |
| 4 | Le BMS compte comme « coupure basse tension 10,5-11 V » | Un BMS 3S coupe vers **2,5-3,0 V par cellule (7,5-9 V)**, sans prévenir, et tout s'arrête. L'ESP32 mesure donc le pack (pont 47 kΩ / 10 kΩ sur GPIO39) et alerte à 11,1 V puis par SMS à 10,5 V | Sécurité des poussins |
| 5 | **Aucun chargeur** | Acheter un chargeur **Li-ion 3S 12,6 V CC/CV** (1 à 2 A), branché sur P+ / P− du BMS. Jamais un chargeur de batterie plomb ni un simple bloc 12 V. BMS **à équilibrage** | Incendie |
| 6 | Fusible de **10 A** | Le fusible protège les fils : le ventilateur tire 0,1 à 0,3 A, le buck moins de 0,5 A. Mettre **3 A** (rapide, lame) au plus près du P+ | Incendie |
| 7 | 5 V du buck et 5 V du power bank (par l'USB du Pi) arrivent tous les deux sur l'ESP32 | Sur une **ESP32-DevKitC V4**, la diode D3 sépare l'USB de la broche 5V : c'est sûr. Sur un clone, vérifie cette diode (section 4, étape 3). Sans diode : firmware `esp32dev_uart2` et liaison par 3 fils (TX, RX, GND) | Matériel |
| 8 | SIM800L et son condensateur | **Retiré** : pas acheté, pas câblé. SMS par le téléphone passerelle (D10) | — |

**Autonomie, à mesurer au banc (test 10 de la Gate 1) :** pack 3S de 2 500 mAh ≈ 27 Wh, charge ≈ 1,5 W (ventilateur à 20 % + ESP32 + capteurs) : environ 15 h. Pi 4 ≈ 3 à 4 W sur un power bank de 20 000 mAh (≈ 74 Wh) : environ 15 à 20 h. **Il faut recharger les deux chaque jour**, ou laisser le pack sur son chargeur. Beaucoup de power banks coupent leur sortie un instant quand on les branche en charge : le Pi redémarre, et l'ESP32 le signale (`edge_silent`) s'il reste muet plus de 90 s.

> **⚠ SÉCURITÉ : À LIRE AVANT DE COMMENCER**
>
> - **Les broches de l'ESP32 acceptent 3,3 V au maximum.** Jamais de 5 V ni de 12 V sur une broche GPIO : capteurs, tirages et diviseur restent en 3V3.
> - **Masse commune obligatoire** : P− du BMS, buck, ventilateur et ESP32 sur le même bornier. Sans elle, le PWM et le tachymètre ne fonctionnent pas. **Jamais sur B−** : le BMS ne protégerait plus rien.
> - **N'alimente jamais le ventilateur depuis l'ESP32.** Il prend son 12 V après le fusible.
> - **Fusible de 3 A sur le P+**, au plus près du pack.
> - **Ne relie jamais le 5 V du buck au 5 V du power bank** : le Pi garde son alimentation à lui.
> - **Batteries Li-ion** : cellules de même modèle, même lot et même charge avant l'assemblage ; jamais de court-circuit ; charge sous surveillance, sur une surface qui ne brûle pas, avec le chargeur prévu.
> - **Vérifie la polarité au multimètre avant chaque mise sous tension.** Coupe l'alimentation avant de modifier un branchement.

## 1. Avant de commencer

**Pièces :** voir [`docs/hardware/shopping_list.md`](../hardware/shopping_list.md).

**Outils :** multimètre, tournevis fin (réglage du buck), pince à dénuder, plaque d'essai et fils Dupont, Wago 221 pour la masse commune.

**Logiciel :** PlatformIO est déjà dans `edge/.venv`. Pour envoyer un test à l'ESP32 et lire ce qu'il affiche :

```
edge/.venv/Scripts/pio run -d firmware/tests_bench -e i2c_scan -t upload
edge/.venv/Scripts/pio device monitor -b 115200
```

Remplace `i2c_scan` par le nom du test indiqué à chaque étape. Quitte le moniteur avec `Ctrl+C`.

**Règle pour toute la suite :** un seul sous-système à la fois. Si un test échoue, ne passe pas au suivant : va à la [section 5](#5-problèmes-fréquents).

## 2. Vue d'ensemble

Le circuit complet et chaque branche (alimentation et masse, sondes, ventilateur, mesure du pack, Pi) sur une seule page, avec la table des broches et l'ordre de montage : [`pilot_wiring.html`](pilot_wiring.html), à ouvrir dans un navigateur.

## 3. Table des broches

| Composant | Broche du composant | Broche ESP32 | Couleur du fil | Note |
|---|---|---|---|---|
| SHT31 (s1) | VIN | 3V3 | Rose | Jamais sur le 5 V |
| SHT31 (s1) | GND | GND | Noir | |
| SHT31 (s1) | SDA | GPIO21 | Bleu | I²C 100 kHz, câble de 1 m au plus |
| SHT31 (s1) | SCL | GPIO22 | Jaune | |
| SHT31 (s1) | ADR | GND | Noir | Adresse 0x44 |
| DHT22 (s2) | VCC | 3V3 | Rose | Jamais sur le 5 V |
| DHT22 (s2) | DATA | GPIO4 | Vert | 10 kΩ entre DATA et 3V3 (souvent déjà sur le module) |
| DHT22 (s2) | GND | GND | Noir | |
| Ventilateur | +12 V (broche 2) | aucune : +12 V après le fusible | Rouge | Pas de relais sur le pilote |
| Ventilateur | GND (broche 1) | GND commun | Noir | |
| Ventilateur | PWM (broche 4) | GPIO25 par le NPN | Bleu | Collecteur du NPN ; base : 1 kΩ vers GPIO25, 10 kΩ vers 3V3 ; émetteur à GND. 25 kHz, logique inversée |
| Ventilateur | TACH (broche 3) | GPIO34 | Jaune | 10 kΩ entre GPIO34 et 3V3 |
| Pack (mesure) | P+ après fusible | GPIO39 | Marron | 47 kΩ de P+ à GPIO39, 10 kΩ et 100 nF de GPIO39 à GND |
| Buck 12 V → 5 V | OUT+ | 5V | Orange | Réglé à 5,0 V avant de brancher |
| Raspberry Pi | USB-A | Micro-USB | Câble USB | 115200 bauds. Option : UART2 GPIO16/17 (section 4, étape 7) |

Les broches de démarrage (GPIO 0, 2, 5, 12, 15) restent libres. Les pièces facultatives ont leurs broches réservées : DS18B20 GPIO13, relais GPIO26, détection secteur GPIO33 ([annexe](#annexe-pièces-facultatives)). Réservé à un second ventilateur : PWM GPIO32, tachymètre GPIO35.

## 4. Câblage, étape par étape

### Étape 1 : l'ESP32 seul

Branche l'ESP32 au PC avec le câble USB, sans rien d'autre. Envoie le test `i2c_scan`.

**Test.** Le moniteur affiche `Scan I2C...` puis `0 appareil(s)`. Le PC voit donc la carte et l'envoi fonctionne.

### Étape 2 : les capteurs SHT31 et DHT22

Débranche l'USB. Câble les deux sondes **sur le 3V3**. L'ESP32 reste alimenté par l'USB du PC.

Image : [`pilot_wiring.html`](pilot_wiring.html), département 2 (sonde et écran).

**Test 1 : `i2c_scan`.** Attendu : `0x44 : OK` et `RESULTAT : OK`.

**Test 2 : `sht31`.** Attendu : une température et une humidité plausibles. Souffle sur la sonde : ses valeurs doivent monter.

**Test 3 : `dht22`.** Attendu : le DHT22 et le SHT31 à moins de 2 °C l'un de l'autre, et moins de 5 % d'échecs après 5 minutes. Avant, mesure au multimètre la broche DATA, DHT22 alimenté et ESP32 débranché : 3,3 V au plus.

### Étape 3 : le pack, le fusible, le buck et la masse commune

Débranche l'ESP32. Il ne doit pas être relié pendant cette étape.

Image : [`pilot_wiring.html`](pilot_wiring.html), département 1 (alimentation et masse commune).

1. Pack monté et équilibré (cellules de même modèle et même charge), BMS câblé B−, B1, B2, B+. Mesure P+ / P− : entre 11 et 12,6 V.
2. Fusible de **3 A** sur P+, au plus près du pack.
3. Buck après le fusible. **Tourne sa vis jusqu'à 5,0 V** à vide : il sort souvent une autre tension à la livraison, assez pour détruire la suite.
4. Coupe, puis vérifie qu'il n'y a pas de court-circuit entre OUT+ et OUT−, ni entre P+ et P−.
5. Relie toutes les masses au bornier commun, depuis **P−**, jamais B−.
6. Branche le chargeur 12,6 V sur P+ / P− : son voyant indique la charge, et la tension monte vers 12,6 V sans la dépasser.

**Test de la diode (avant de brancher l'USB en même temps que le 5V).** Relie la sortie 5,0 V du buck à la broche **5V** de l'ESP32. Câble USB branché sur la carte mais pas sur le PC : mesure entre les broches extrêmes de la prise USB-A (1 = 5 V, 4 = GND). Attendu : moins de 1 V. Si tu lis environ 5 V, ta carte n'a pas la diode D3 : utilise le firmware `esp32dev_uart2` et la liaison de l'étape 7 par trois fils, jamais le câble USB avec le Pi.

### Étape 4 : la mesure du pack

Image : [`pilot_wiring.html`](pilot_wiring.html), département 4 (mesure du pack).

Câble 47 kΩ de P+ (après le fusible) à GPIO39, 10 kΩ de GPIO39 à GND, et 100 nF en parallèle sur le 10 kΩ. **Avant de relier GPIO39**, mesure le point milieu : environ 2,2 V pack plein, jamais plus de 2,6 V.

**Test : `battery`.** Attendu : une tension à 0,1 V près de celle du multimètre sur P+ / P−. Sinon, note le rapport multimètre / lecture et compile le firmware avec `-DSPG_BATT_CAL=<rapport>`.

### Étape 5 : le ventilateur et son PWM

Image : [`pilot_wiring.html`](pilot_wiring.html), département 3 (ventilateur). Ventilateur à 2 fils : transistor sur son fil −, diode 1N4007, build `esp32dev_2wire`.

> **⚠ Identifie les fils par leur place dans le connecteur** : broche 1 GND, 2 +12 V, 3 TACH, 4 PWM. Les couleurs varient selon les marques.

1. Câble le transistor NPN : émetteur à GND, base à GPIO25 par 1 kΩ et à 3V3 par 10 kΩ, collecteur au fil PWM du ventilateur.
2. Câble le +12 V (après le fusible) et le GND du ventilateur. **Pas encore le fil TACH.**

**Test : `fan_pwm`.** Attendu : le ventilateur démarre à 20 %, puis accélère et ralentit nettement à chaque palier. À 0 %, sans relais, il peut continuer à tourner lentement : c'est normal, la sécurité ne descend jamais sous 20 %. **S'il fait l'inverse** (rapide à 20 %, lent à 100 %) : ton montage n'inverse pas, compile avec `-DSPG_HW_FAN_PWM_INVERTED=0`.

### Étape 6 : le tachymètre

Coupe. Câble le fil TACH sur GPIO34 et la résistance de 10 kΩ entre GPIO34 et **3V3**.

**Test : `tach`.** Attendu : une vitesse qui augmente de 20 % à 100 %, autour de 3000 tr/min à 100 % pour le modèle prévu. Note les valeurs : elles servent à régler `rpm_per_pct` dans `config/safety.yaml`.

### Étape 7 : la liaison avec le Raspberry Pi

Image : [`pilot_wiring.html`](pilot_wiring.html), département 5 (Raspberry Pi).

Envoie le firmware principal à l'ESP32 (`pio run -d firmware -e esp32dev -t upload`), puis branche un câble USB normal entre l'ESP32 et le Pi, le Pi sur son power bank. **Ne coupe pas le fil 5 V du câble :** le pont USB s'en sert pour détecter la connexion.

**Test, sur le Pi :**

```
cd edge && .venv/bin/python ../firmware/tests_bench/pi_usb_check.py --port /dev/ttyUSB0
```

Attendu : des trames valides, `redemarrages vus : 0` et `RESULTAT : OK`. L'ouverture du port ne doit pas redémarrer l'ESP32. Au démarrage, l'ESP32 écrit `HW: sensor1=2 sensor2=0 dht_pin=4 lcd=1 relay=0 mains=0 ds18b20=0 battery=1 ...` : c'est la configuration du pilote (DHT22 seul, écran LCD).

**Option UART2** (carte sans diode D3) : firmware `esp32dev_uart2`, puis trois fils : GPIO14 (TXD) du Pi vers GPIO16 de l'ESP32, GPIO15 (RXD) du Pi vers GPIO17, GND vers GND. Sur le Pi, active l'UART (`enable_uart=1`, sans console série) et lance `serial_link` (il prend `/dev/serial0` tout seul si aucun ESP32 n'est sur l'USB). L'USB reste libre pour flasher. Carte LilyGO du banc (firmware `esp32dev_lilygo_2wire`) : GPIO13 de l'ESP32 ← broche 8 du Pi, GPIO33 → broche 10, GND → broche 14 (testé le 2026-11-30 : 0 trame perdue, 9 ms aller-retour).

## 5. Problèmes fréquents

### Capteur introuvable

- SDA et SCL inversés : c'est l'erreur la plus courante.
- VIN sur 3V3 et GND bien reliés ? Mesure 3,3 V aux bornes du module.
- Câble trop long : reste à 1 m au plus pour l'I²C.
- DHT22 : toujours `ERREUR` → fil DATA sur une autre broche que GPIO4, ou pas de résistance de tirage du tout. Quelques échecs isolés sont normaux : le firmware garde la dernière valeur 10 s.

### Le ventilateur ne tourne pas, ou tourne toujours à fond

- Fusible grillé, ou 12 V absent : mesure-le.
- Toujours à fond : masse commune absente, ou fil PWM débranché (une entrée PWM en l'air donne 100 %), ou transistor monté à l'envers (vérifie E, B, C sur sa fiche).
- Toujours lent : logique inversée deux fois, voir l'étape 5.
- PWM trop faible : beaucoup de ventilateurs ne démarrent pas sous 20 %. Essaie 50 %, puis règle `min_vent_pct` au test 9 de la Gate 1.

### Le tachymètre lit 0

- Résistance de 10 kΩ absente : GPIO34 n'a pas de résistance de tirage interne.
- Mauvais fil : vérifie la place dans le connecteur (broche 3).
- Masse commune absente.
- Mesure au multimètre sur GPIO34, ventilateur en marche : environ la moitié de 3,3 V, car le signal alterne. À 0 V ou 3,3 V fixes, le signal n'arrive pas.
- Vitesse irréaliste, le double ou beaucoup plus : parasites du PWM sur le fil. Éloigne TACH du fil PWM.

### La tension du pack est fausse

- Lecture proche de 0 V : pont débranché. Le firmware le prend pour une coupure du 12 V (`power_loss`).
- Plus de 2,6 V au point milieu : résistances inversées. Coupe tout de suite.
- Écart constant avec le multimètre : règle `SPG_BATT_CAL`.

### L'ESP32 redémarre tout seul

- Buck trop faible ou mal réglé : mesure son 5 V quand le ventilateur démarre.
- Pack presque vide : le buck décroche sous environ 7 V d'entrée.
- Masses sur des fils trop fins : ramène-les au bornier.

## 6. Essayer d'abord dans Wokwi

Le dossier [`wokwi/`](wokwi/) contient le brochage du pilote pour un essai virtuel. Sur [wokwi.com](https://wokwi.com), crée un projet ESP32, puis remplace `diagram.json` et `sketch.ino`, et ajoute `libraries.txt`.

Wokwi n'a pas toutes nos pièces. Ces substituts gardent les mêmes broches :

| Pièce réelle | Substitut dans Wokwi | Ce que tu vois |
|---|---|---|
| SHT31 (0x44) | MPU6050 (0x68) | Le scan trouve un appareil |
| DHT22 | DHT22 | Température et humidité réglables |
| Ventilateur, PWM par le NPN | LED sur GPIO25 | Luminosité selon le % de la broche (inversé) |
| Tachymètre | Générateur d'horloge à 100 Hz sur GPIO34, avec le 10 kΩ | 3000 tr/min calculés |
| Pack et pont diviseur | Potentiomètre sur GPIO39 | Tension calculée (× 5,7) |

Le pack, le buck et le Raspberry Pi ne sont pas simulés.

## 7. Refaire la page de câblage

```
edge/.venv/Scripts/python docs/wiring/make_wiring_page.py
```

Texte de la page : `wiring_page_template.html`. Images : `wiring_scenes.py`.

## Annexe : pièces facultatives

Pas dans le pilote. Chacune a un interrupteur dans `firmware/include/spg_hardware.h`, et le build `esp32dev_full` les active toutes.

| Pièce | Broche | Sans elle | Avec elle |
|---|---|---|---|
| DS18B20 de référence | GPIO13, 4,7 kΩ vers 3V3 | `t_ref_c` vide : les indicateurs utilisent les sondes de régulation, et le disent | Température indépendante à hauteur des poussins, pour les indicateurs seulement |
| Relais sur le 12 V du ventilateur | GPIO26, actif à l'état bas | Le ventilateur ne peut pas être arrêté, seulement ralenti. Sans effet en usage normal (jamais sous 20 %), mais `fan_stuck_on` ne peut pas se déclencher et un ventilateur bloqué à fond ne peut pas être coupé | Arrêt complet possible |
| Détection secteur PC817 | GPIO33 | `mains_ok` vide, pas de `power_loss` venant du secteur. Sur batterie, la tension du pack donne `power_loss` (12 V perdu), `battery_low` et `battery_critical` | Coupure secteur détectée en 2 s (utile seulement si le pack reste sur un chargeur secteur) |
| Second SHT31 (0x45) | même bus, ADR à 3V3 | Le DHT22 sert de seconde sonde | Deux sondes plus précises (± 0,3 °C au lieu de ± 0,5 °C) |
