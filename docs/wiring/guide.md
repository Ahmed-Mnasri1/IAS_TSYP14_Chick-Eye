# Guide de câblage : Smart Poultry Guardian

Pour câbler le contrôleur de l'enclos pilote quand les pièces arrivent, un sous-système à la fois, avec un test après chacun.

**État : aucun de ces montages n'a encore été câblé sur du vrai matériel.** Les croquis de test compilent pour l'ESP32, et le schéma Wokwi n'a pas pu être exécuté. Note ce qui diffère au fur et à mesure.

Ce guide suit le brochage de [`firmware/README.md`](../../firmware/README.md), l'interface matérielle `firmware/lib/spg_safety/src/hal.h` et la liste [`docs/shopping_list.md`](../shopping_list.md). Après le câblage, la validation complète est dans [`docs/bench_gate1.md`](../bench_gate1.md).

> **⚠ SÉCURITÉ : À LIRE AVANT DE COMMENCER**
>
> - **Ne touche jamais le côté 230 V.** Le câblage du 230 V et sa vérification sont faits par une personne qualifiée, secteur coupé, dans le boîtier fermé.
> - **Utilise le module de détection tout fait.** Ne fabrique pas ton propre circuit relié au secteur.
> - **Les broches de l'ESP32 acceptent 3,3 V au maximum.** Jamais de 5 V ni de 12 V sur une broche GPIO.
> - **Masse commune obligatoire** entre le 12 V et l'ESP32 : sans elle, le PWM et le tachymètre ne fonctionnent pas.
> - **N'alimente jamais le ventilateur depuis l'ESP32.** Il prend son 12 V sur l'alimentation, à travers le relais.
> - **Vérifie la polarité au multimètre avant chaque mise sous tension.**
> - **Fusible de 2 A sur la ligne 12 V**, juste après l'alimentation.
> - Coupe l'alimentation avant de modifier un branchement.
> - Batteries 18650 : respecte la polarité, ne les court-circuite jamais, charge-les sous surveillance.

## 1. Avant de commencer

**Pièces :** voir [`docs/shopping_list.md`](../shopping_list.md).

**Outils :** multimètre, tournevis fin (réglage des convertisseurs), pince à dénuder, plaque d'essai et fils Dupont, Wago 221 pour la masse commune.

**Logiciel :** PlatformIO est déjà dans `edge/.venv`. Pour envoyer un test à l'ESP32 et lire ce qu'il affiche :

```
edge/.venv/Scripts/pio run -d firmware/tests_bench -e i2c_scan -t upload
edge/.venv/Scripts/pio device monitor -b 115200
```

Remplace `i2c_scan` par le nom du test indiqué à chaque étape. Quitte le moniteur avec `Ctrl+C`.

**Règle pour toute la suite :** un seul sous-système à la fois. Si un test échoue, ne passe pas au suivant : va à la [section 5](#5-problèmes-fréquents).

## 2. Vue d'ensemble

![Vue d'ensemble du système](01_vue_ensemble.png)

## 3. Table des broches

| Composant | Broche du composant | Broche ESP32 | Couleur du fil | Note |
|---|---|---|---|---|
| SHT31 n°1 (s1) | VIN | 3V3 | Rose | |
| SHT31 n°1 (s1) | GND | GND | Noir | |
| SHT31 n°1 (s1) | SDA | GPIO21 | Bleu | I²C 100 kHz, câble de 1 m au plus |
| SHT31 n°1 (s1) | SCL | GPIO22 | Jaune | |
| SHT31 n°1 (s1) | ADR | GND | Noir | Adresse 0x44 |
| SHT31 n°2 (s2) | VIN | 3V3 | Rose | |
| SHT31 n°2 (s2) | GND | GND | Noir | |
| SHT31 n°2 (s2) | SDA | GPIO21 | Bleu | Même bus |
| SHT31 n°2 (s2) | SCL | GPIO22 | Jaune | Même bus |
| SHT31 n°2 (s2) | ADR | 3V3 (VIN) | Rose | Adresse 0x45 |
| DS18B20 | VCC | 3V3 | Rouge (fil de la sonde) | |
| DS18B20 | DATA | GPIO13 | Jaune (fil de la sonde) | 4,7 kΩ entre DATA et 3V3 |
| DS18B20 | GND | GND | Noir (fil de la sonde) | Indicateurs seulement |
| Relais | VCC | 5V (sortie MT3608) | Orange | |
| Relais | GND | GND | Noir | |
| Relais | IN1 | GPIO26 | Vert | Actif à l'état bas |
| Relais | COM | aucune : +12 V après le fusible | Rouge | |
| Relais | NO | aucune : +12 V du ventilateur | Rouge | |
| Ventilateur | +12 V (broche 2) | aucune : relais NO | Rouge | Jamais depuis l'ESP32 |
| Ventilateur | GND (broche 1) | GND commun | Noir | |
| Ventilateur | PWM (broche 4) | GPIO25 | Bleu | 25 kHz, 3,3 V |
| Ventilateur | TACH (broche 3) | GPIO34 | Jaune | 10 kΩ entre GPIO34 et 3V3 |
| Détection 230 V | VCC | 3V3 | Rose | Côté basse tension |
| Détection 230 V | OUT | GPIO33 | Violet | |
| Détection 230 V | GND | GND | Noir | |
| GSM | TXD | GPIO16 (RX2) | Vert | 9600 bauds |
| GSM | RXD | GPIO17 (TX2) | Bleu | |
| GSM | RST | GPIO18 | Gris | |
| GSM | VCC ou VBAT | aucune : TP4056 OUT+ | Marron | 1000 µF au plus près, jamais depuis l'ESP32 |
| GSM | GND | GND | Noir | |
| Batterie (mesure) | B+ | GPIO39 | Marron | 100 kΩ de B+ à GPIO39, 100 kΩ de GPIO39 à GND |
| MT3608 | OUT+ | 5V | Orange | Réglé à 5,0 V |
| Raspberry Pi | USB-A | Micro-USB | Câble USB | 115200 bauds |

Réservé à un second ventilateur : PWM GPIO32, tachymètre GPIO35, relais GPIO27. Les broches de démarrage (GPIO 0, 2, 5, 12, 15) restent libres. Repli facultatif : DHT22 sur GPIO4, avec 10 kΩ vers 3V3.

## 4. Câblage, étape par étape

### Étape 1 : l'ESP32 seul

Branche l'ESP32 au PC avec le câble USB, sans rien d'autre. Envoie le test `i2c_scan`.

**Test.** Le moniteur affiche `Scan I2C...` puis `0 appareil(s)`. Le PC voit donc la carte et l'envoi fonctionne.

### Étape 2 : les deux SHT31

Débranche l'USB. Câble les deux sondes. L'ESP32 reste alimenté par l'USB du PC.

![Câblage des SHT31](03_sht31.png)

**Test 1 : `i2c_scan`.** Attendu : `0x44 : OK, 0x45 : OK` et `RESULTAT : OK`.

**Test 2 : `sht31`.** Attendu : une température et une humidité plausibles pour chaque sonde, et un écart sous 2 °C. Souffle sur une sonde : ses valeurs doivent monter.

### Étape 3 : la sonde DS18B20

![Câblage du DS18B20](04_ds18b20.png)

**Test : `ds18b20`.** Attendu : `sondes trouvees : 1` et une température proche de celle des SHT31. Une valeur de 85,00 °C signale une mesure qui n'a pas eu lieu.

### Étape 4 : l'alimentation 12 V et le convertisseur

Débranche l'ESP32. Il ne doit pas être relié pendant cette étape.

> **⚠ 230 V.** La personne qualifiée câble l'arrivée (L, N, terre) sur le LRS-35-12, secteur coupé. Le boîtier reste fermé dès que le secteur est présent.

![Alimentation](02_alimentation.png)

Câble le fusible de 2 A sur V+, puis le convertisseur abaisseur (buck) après le fusible. Ne relie pas encore sa sortie au TP4056.

**Test.** Mesure au multimètre :

1. Sortie du LRS-35-12 : 12,0 V (règle V.ADJ au besoin).
2. Sortie du buck : tourne sa vis jusqu'à **5,0 V**. Il sort souvent une autre tension à la livraison, assez pour détruire la suite.
3. Coupe, puis vérifie qu'il n'y a pas de court-circuit entre OUT+ et OUT−.

### Étape 5 : la batterie de secours et le 5 V de l'ESP32

Toujours sans l'ESP32 :

1. Mesure la **continuité entre IN− et OUT−** du TP4056. Elles doivent être reliées. Si elles ne le sont pas, arrête-toi : la masse commune de ce guide ne convient pas à cette carte.
2. Mets les deux 18650 en parallèle, vérifie la polarité, relie-les à B+ et B−.
3. **Ne relie jamais B− à la masse commune.** Elle se prend sur OUT−.
4. Relie OUT+ à l'entrée du MT3608, puis règle sa sortie à **5,0 V**.
5. Relie la sortie du buck à IN+ et IN− du TP4056. Son voyant de charge s'allume.
6. Coupe tout, puis relie toutes les masses au bornier commun, comme sur le schéma.
7. Relie la sortie 5,0 V du MT3608 à la broche **5V** de l'ESP32.
8. Câble la mesure de batterie : 100 kΩ de B+ à GPIO39, et 100 kΩ de GPIO39 à GND.

**Test de la diode (obligatoire avant de brancher l'USB en même temps que le 5V).** ESP32 alimenté par sa broche 5V seulement, câble USB branché sur la carte mais pas sur le PC. Mesure entre les broches extrêmes de la prise USB-A (1 = 5 V, 4 = GND). Attendu : moins de 1 V. Si tu lis environ 5 V, ta carte n'a pas de diode de protection : débranche la broche 5V à chaque fois que tu branches l'USB, et n'utilise pas cette carte avec le Pi.

**Test : `battery`.** Attendu : une tension entre 3,0 et 4,2 V, proche de celle mesurée au multimètre sur les 18650. Coupe le secteur : l'ESP32 doit continuer à fonctionner.

### Étape 6 : le relais

Câble VCC, GND et IN1. Ne relie rien aux contacts pour l'instant.

**Test : `relay`.** Attendu : un clic toutes les 2 secondes, et la continuité entre COM et NO seulement quand le moniteur affiche `relais FERME`.

### Étape 7 : le ventilateur et son PWM

![Câblage du ventilateur](05_ventilateur.png)

> **⚠ Identifie les fils par leur place dans le connecteur** : broche 1 GND, 2 +12 V, 3 TACH, 4 PWM. Les couleurs varient selon les marques.

Câble d'abord le +12 V à travers le relais, le GND et le PWM. **Pas encore le fil TACH.**

**Avant de relier le PWM à l'ESP32 :** ventilateur alimenté en 12 V, fil PWM libre, mesure sa tension par rapport à GND. Jusqu'à 3,6 V, relie-le directement à GPIO25. Au-dessus, intercale **1 kΩ en série**.

**Test : `fan_pwm`.** Attendu : le ventilateur démarre à 20 %, puis accélère et ralentit nettement à chaque palier.

### Étape 8 : le tachymètre

Coupe. Câble le fil TACH sur GPIO34 et la résistance de 10 kΩ entre GPIO34 et **3V3**.

**Test : `tach`.** Attendu : une vitesse qui augmente de 20 % à 100 %, autour de 3000 tr/min à 100 % pour le modèle prévu, puis **0 tr/min quand le relais est ouvert**. Note les valeurs : elles servent à régler `rpm_per_pct` dans `config/safety.yaml`.

### Étape 9 : la détection du secteur

![Détection du secteur](06_detection_secteur.png)

La personne qualifiée câble le côté 230 V. Tu câbles seulement VCC, OUT et GND côté basse tension, secteur coupé.

**Test : `mains`.** Relève ce qu'affiche le moniteur, secteur présent puis coupé. Les deux états doivent être nettement différents : niveau haut ou bas, ou signal à 50 Hz. Note lequel : le pilote définitif devra le suivre.

### Étape 10 : le module GSM

À faire après la décision D10 (couverture à la ferme).

![Module GSM](07_gsm.png)

1. Hors tension : insère la SIM (sans code PIN, avec du crédit), visse l'antenne.
2. Alimente le module depuis **OUT+ du TP4056**, avec des fils courts et épais, et le condensateur de 1000 µF au plus près : (+) sur VBAT, (−) sur GND.
3. Câble TXD, RXD, RST et GND.

**Test : `gsm`.** Le croisement est normal : GPIO16 reçoit de TXD, GPIO17 envoie vers RXD.

| Commande | Réponse attendue |
|---|---|
| `AT` | `OK` |
| `AT+CPIN?` | `+CPIN: READY` |
| `AT+CSQ` | Premier nombre à 10 ou plus (99 = pas de signal) |
| `AT+CREG?` | Second nombre à 1 (réseau local) ou 5 (itinérance) |

Puis un SMS de test, à taper dans le moniteur avec ton numéro :

```
sms +216XXXXXXXX Test Smart Poultry
```

Attendu : `+CMGS:` puis `OK`, et le SMS reçu.

### Étape 11 : la liaison avec le Raspberry Pi

![Liaison USB](08_liaison_pi.png)

Envoie le firmware principal à l'ESP32 (`pio run -d firmware -e esp32dev -t upload`), puis branche un câble USB normal entre l'ESP32 et le Pi. **Ne coupe pas le fil 5 V du câble :** le pont USB s'en sert pour détecter la connexion.

**Test, sur le Pi :**

```
cd edge && .venv/bin/python ../firmware/tests_bench/pi_usb_check.py --port /dev/ttyUSB0
```

Attendu : des trames valides, `redemarrages vus : 0` et `RESULTAT : OK`. L'ouverture du port ne doit pas redémarrer l'ESP32.

Le firmware principal contient encore des pilotes factices : il indique une panne de capteurs tant que les vrais pilotes ne sont pas écrits (étape 12 de `ROADMAP.md`).

## 5. Problèmes fréquents

### Capteur introuvable (I²C ou DS18B20)

- SDA et SCL inversés : c'est l'erreur la plus courante.
- VIN sur 3V3 et GND bien reliés ? Mesure 3,3 V aux bornes du module.
- Une seule adresse trouvée : vérifie le fil ADR de chaque sonde. Les deux à la même adresse se gênent.
- Câble trop long : reste à 1 m au plus pour l'I²C.
- DS18B20 : résistance de 4,7 kΩ absente ou mal placée (entre DATA et 3V3). Lecture de -127 °C : fil coupé. Lecture de 85 °C : mesure non terminée.

### Le ventilateur ne tourne pas

- Fusible grillé, ou 12 V absent sur COM : mesure-le.
- Le relais ne clique pas : VCC doit recevoir 5 V, et GND être commun.
- Le relais reste toujours collé : avec une commande à 3,3 V, certains modules 5 V ne se relâchent pas. Essaie d'alimenter VCC en 3,3 V en gardant JD-VCC sur 5 V, si le module a ce cavalier.
- NO et NC inversés.
- PWM trop faible : beaucoup de ventilateurs ne démarrent pas sous 20 %. Essaie 50 %.
- Masse commune absente : le PWM n'est alors pas pris en compte, et le ventilateur tourne souvent à fond.

### Le tachymètre lit 0

- Résistance de 10 kΩ absente : GPIO34 n'a pas de résistance de tirage interne.
- Mauvais fil : vérifie la place dans le connecteur (broche 3).
- Masse commune absente.
- Mesure au multimètre sur GPIO34, ventilateur en marche : environ la moitié de 3,3 V, car le signal alterne. À 0 V ou 3,3 V fixes, le signal n'arrive pas.
- Vitesse irréaliste, le double ou beaucoup plus : parasites du PWM sur le fil. Éloigne TACH du fil PWM.

### Le GSM redémarre quand il envoie un SMS

C'est presque toujours l'alimentation : le module tire jusqu'à 2 A par pointes.

- Alimente-le directement depuis la batterie, jamais depuis le 3V3 ou le 5V de l'ESP32.
- Fils courts et de bonne section, pas de plaque d'essai ni de fils Dupont sur l'alimentation.
- Condensateur de 1000 µF au plus près du module, bien polarisé.
- Batteries chargées : mesure VBAT pendant l'envoi. Elle ne doit pas descendre sous 3,4 V.
- Antenne vissée : sans elle, la consommation et les erreurs augmentent.
- `AT+CSQ` à 99 ou `AT+CREG?` à 0 : réseau absent, ce qui rejoint la décision D10. Le SIM800L a besoin de la 2G.

### L'ESP32 redémarre tout seul

- Alimentation 5 V trop faible : mesure-la pendant que le relais commute.
- Le relais, le ventilateur et l'ESP32 sur des fils communs trop fins : ramène les masses au bornier.

## 6. Essayer d'abord dans Wokwi

Le dossier [`wokwi/`](wokwi/) contient le même brochage pour un essai virtuel. Sur [wokwi.com](https://wokwi.com), crée un projet ESP32, puis remplace `diagram.json` et `sketch.ino`, et ajoute `libraries.txt`.

Wokwi n'a pas toutes nos pièces. Ces substituts gardent les mêmes broches :

| Pièce réelle | Substitut dans Wokwi | Ce que tu vois |
|---|---|---|
| SHT31 × 2 (0x44, 0x45) | 2 × MPU6050 (0x68, 0x69) | Le scan trouve deux appareils. Le choix d'adresse se fait aussi par un fil |
| Ventilateur, PWM | LED sur GPIO25 | Luminosité selon le % |
| Tachymètre | Générateur d'horloge à 100 Hz sur GPIO34, avec le 10 kΩ | 3000 tr/min calculés |
| Relais, 12 V | Module relais, 3V3 et LED sur le contact NO | La LED suit le relais |
| Détection 230 V | Interrupteur à glissière sur GPIO33 | Secteur présent ou coupé |
| Module GSM | Analyseur logique sur GPIO17, GPIO16 et GPIO18 | Les octets envoyés, sans réseau |
| Batterie et diviseur | Potentiomètre sur GPIO39 | Tension calculée |

Les alimentations, le Raspberry Pi et le 230 V ne sont pas simulés.

## 7. Refaire les images et le PDF

```
pip install matplotlib markdown
python docs/wiring/make_diagrams.py
python docs/wiring/make_pdf.py
```
