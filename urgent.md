Salut Ahmed, j'ai fait un audit complet de main (docs/AUDIT_MAIN.md sur la branche ala). Tous les tests passent, mais voici ce qu'il te reste pour que la vision s'intègre avec mon agent :

1. Valider le contrat vision v1 (docs/vision-contract.md) et répondre à ses 8 points ouverts. On en parle en réunion.
2. Le publisher MQTT : un message par zone toutes les ~10 s sur zone/{z}/vision, selon vision.schema.json, avec boîtes, track ids et frame_wh. C'est le plus important.
3. Le flag image_quality.
4. Des tests pour ton code, retirer device=0 codé en dur dans video_test.py (ça ne marche que sur GPU NVIDIA), et ajouter lap dans requirements.txt.
5. Le benchmark sur le Pi 4B est fait (pi_benchmark.py, commit 513a971) : 1,12 image/s à 640 px avec suivi. C'est trop lent pour un suivi fiable des oiseaux. Prochaine étape : décider D4 ensemble, vision sur le laptop, ou tester une résolution plus basse ou un Pi 5. La caméra à acheter en dépend.
6. Les alertes santé : le flag « immobile 30 s » marque 6 oiseaux sur 8, il faut comparer chaque oiseau avec sa zone dans le temps, plus des clips de 10 s max.
7. Le halètement : dis-moi si tu peux le mesurer, sinon on le retire du pilote.
8. La nuit et la faible lumière : IR ou lampe allumée, à tester sur une vidéo sombre.
9. Passer les gros fichiers .mp4 et .pt (≈ 200 Mo) sur Git LFS ou en release.
10. Après l'installation de la caméra : annoter environ 200 images de Zaghouan, réentraîner, et calibrer la Gate 2 ensemble.

Les points 1, 2 et 5 sont prioritaires. Quand es-tu dispo pour la réunion ?
