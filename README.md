# La Formule 1 est-elle devenue plus prévisible entre 2000 et 2025 ?

Projet d’analyse descriptive et de datajournalisme sur les Grands Prix de Formule 1. Il étudie les saisons 2000 à 2025 incluses, les pilotes et les constructeurs. Les courses sprint sont exclues de toutes les analyses principales.

## Questions métier

1. Partir en pole position donne-t-il réellement un avantage pour gagner un Grand Prix ?
2. Les grandes remontées en course sont-elles devenues plus rares ?
3. Les pilotes terminent-ils plus souvent les Grands Prix qu’avant ?
4. Les victoires sont-elles de plus en plus concentrées entre quelques constructeurs ?

## Source, provenance et licence

- Dataset retenu : [Formula 1 World Championship (1950–2026), Atharv Ranjan sur Kaggle](https://www.kaggle.com/datasets/atharvranjan/formula-1-world-championship-1950-present).
- Dépôt et documentation du créateur : [Arths17/f1-dataset](https://github.com/Arths17/f1-dataset), avec les [descriptions des tables et colonnes](https://github.com/Arths17/f1-dataset/blob/main/output/SCHEMA.md).
- Données récupérées le **1 décembre 2026** depuis les 17 CSV publiés par le créateur dans `output/`. Le dépôt indique que la base historique vient d’Ergast, que les courses récentes sont ajoutées depuis Jolpica-F1 et que certaines données 2025–2026 viennent de FastF1.
- Le README du créateur annonce **CC0: Public Domain pour les données**. La licence **MIT du dépôt couvre le code du créateur**, pas les CSV. La page Kaggle ne rendait pas son panneau de licence lisible lors de l’audit; la déclaration CC0 du dépôt du créateur est donc la référence consultée pour la licence des données.
- L’audit initial est consigné dans [audit_report.md](audit_report.md). Il mesure les fichiers téléchargés et confirme le seuil demandé par le cours avant l’analyse.

Les données sources sont conservées intactes dans `data/raw/`. Aucun fichier brut ni traité n’est versionné par Git.

## Résultats principaux

- **Pole position :** les pilotes en pole remportent 40/85 Grands Prix (47,1 %) en 2000–2004 et 56/107 (52,3 %) en 2020–2024. Le chiffre de 2025 est de 16/24 (66,7 %), une seule saison. Les périodes précédentes fluctuent entre environ 47 % et 53 % : pas de hausse régulière.
- **Remontées d’au moins cinq places :** parmi les arrivées classées avec une grille positive, la part passe de 363/1 141 (31,8 %) en 2000–2004 à 275/1 821 (15,1 %) en 2020–2024. La mesure tenant compte du nombre de places possibles dans la taille du plateau baisse aussi, de 35,8 % à 21,4 %. En 2025, la mesure absolue est de 68/424 (16,0 %).
- **Non-classement parmi les départs :** le taux passe de 644/1 785 (36,1 %) en 2000–2004 à 266/2 133 (12,5 %) en 2020–2024, et atteint 52/476 (10,9 %) en 2025. Les positions classées incluent les pilotes avec un ou plusieurs tours de retard lorsque la source indique une position finale.
- **Concentration des victoires :** la part du constructeur le plus victorieux fluctue plutôt que d’augmenter régulièrement : 67,1 % en 2000–2004, 31,5 % en 2005–2009, 71,6 % en 2015–2019, 56,1 % en 2020–2024 et 58,3 % en 2025. Les IDs et noms de constructeur sont gardés tels que la source les fournit; aucune continuité d’équipe n’est fusionnée.

Ces indicateurs donnent une réponse nuancée : les grandes remontées sont moins fréquentes et les pilotes sont plus souvent classés dans les saisons récentes, tandis que la conversion de la pole ne suit pas une tendance régulière et que la domination des constructeurs varie par cycles. Ils suggèrent une évolution vers davantage de prévisibilité sur certains aspects, mais ne permettent pas de conclure à une hausse générale et continue.

## Figures

![Conversion de la pole par saison](figures/q1_pole_conversion.png)

![Remontées d'au moins cinq places par saison](figures/q2_comebacks.png)

![Non-classement parmi les pilotes au départ](figures/q3_non_classification.png)

![Victoires des constructeurs et part dominante](figures/q4_constructor_concentration.png)

![Indicateurs synthétiques par période de cinq ans](figures/summary_five_year_indicators.png)

Chaque figure est suivie d’une conclusion dans le notebook principal `03_analyse_f1.ipynb`.

## Installation et accès aux données

Python 3.12 est utilisé pour le développement. Créer un environnement, installer les versions épinglées et télécharger les CSV :

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash scripts/download_data.sh
```

Le téléchargement lit les CSV publics du dépôt du créateur et ne nécessite pas d’authentification Kaggle. Si tu préfères passer par Kaggle, utilise le CLI Kaggle avec une authentification locale; ne place jamais les identifiants dans le dépôt. `data/`, fichiers CSV, exports JSON, caches et artefacts Python sont ignorés par Git.

## Structure et ordre d’exécution

```text
.
├── audit_report.md
├── data/
│   ├── raw/                 # téléchargements locaux, non versionnés
│   └── processed/           # construit localement par le notebook 02
├── figures/                 # cinq PNG versionnés
├── notebooks/
│   ├── 01_audit_exploration.ipynb
│   ├── 02_nettoyage.ipynb
│   └── 03_analyse_f1.ipynb
├── scripts/
│   ├── audit_dataset.py
│   ├── build_notebooks.py
│   └── download_data.sh
├── src/f1_analysis.py
└── requirements.txt
```

Ouvrir les notebooks dans l’ordre et utiliser **Restart & Run All**. Ils peuvent aussi être exécutés sans interface :

```bash
python -m nbconvert --to notebook --execute --inplace notebooks/01_audit_exploration.ipynb
python -m nbconvert --to notebook --execute --inplace notebooks/02_nettoyage.ipynb
python -m nbconvert --to notebook --execute --inplace notebooks/03_analyse_f1.ipynb
```

Le notebook 02 écrit `data/processed/race_results_2000_2025.csv`; il est régénérable et ignoré par Git. Le notebook 03 régénère les PNG dans `figures/`. Pour refaire l’inventaire après téléchargement, lancer `python scripts/audit_dataset.py`.

## Méthodes et limites

- `results.csv` représente les résultats de Grands Prix; `sprint_results.csv` est séparé et exclu. La jointure des résultats avec les courses est many-to-one, conserve les 27 590 lignes source et ne laisse aucun résultat orphelin. Les dimensions pilotes, constructeurs et statuts sont aussi contrôlées sans multiplication de lignes.
- Pour Q1, `grid == 1` mesure la vraie première place de grille après pénalités; le vainqueur est le pilote avec `position == 1`.
- Pour Q2, `places_gagnees = grid - position`, positif si le pilote gagne des places. Les 2 196 positions finales manquantes et les 60 positions classées avec `grid <= 0` sont conservées mais ne contribuent pas au delta. Le dénominateur est le nombre d’arrivées classées avec grille exploitable; le taux relatif rapporte les places au nombre de positions possibles dans le plateau.
- Pour Q3, le dénominateur inclut les pilotes ayant pris le départ. Sont écartés de ce dénominateur uniquement les statuts pré-course explicites (`Did not start`, `Did not qualify`, `Did not prequalify`, `107% Rule`, `Withdrew`), qui restent présents dans les données. Une position de classement renseignée signifie classé; les arrivées à un ou plusieurs tours de retard comptent. Les abandons ne sont pas automatiquement attribués à une panne mécanique.
- Pour Q4, seules les victoires sont utilisées; le HHI présenté est la somme des carrés des parts de victoires par constructeur. Les noms d’équipe tels que dans la source ne sont pas regroupés à travers les changements de nom.
- Les saisons n’ont pas le même nombre de Grands Prix. Les taux et parts accompagnés d’effectifs sont donc privilégiés. La période 2025 est une seule saison, alors que les autres périodes regroupent cinq saisons.
- Les circuits, règlements, formats, nombres de voitures, calendriers, équipes et pratiques de classement évoluent. La source secondaire peut contenir des erreurs ou conventions historiques différentes. Une tendance descriptive ne prouve pas une cause.

## Git et remise

Les commits utilisent Conventional Commits en anglais et distinguent les étapes d’audit, d’analyse et de documentation. **Avant la remise finale, ajouter l’enseignant comme collaborateur du dépôt GitHub** si le cours demande un accès direct.
