"""Create the three numbered, Restart & Run All project notebooks."""

from pathlib import Path
import textwrap
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks"
OUT.mkdir(exist_ok=True)

def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip())

def code(text: str):
    return nbf.v4.new_code_cell(textwrap.dedent(text).strip())

def save(name: str, cells: list):
    notebook = nbf.v4.new_notebook(cells=cells, metadata={
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    })
    nbf.write(notebook, OUT / name)

common_root = """
    from pathlib import Path
    import sys
    ROOT = Path.cwd()
    if not (ROOT / 'src' / 'f1_analysis.py').exists():
        ROOT = ROOT.parent
    sys.path.insert(0, str(ROOT))
    RAW = ROOT / 'data' / 'raw'
"""

save("01_audit_exploration.ipynb", [
    md("""
    # 01 — Audit et exploration initiale

    Ce notebook inspecte les 17 CSV téléchargés sans modifier les fichiers bruts. Le périmètre d’analyse est constitué des résultats de Grands Prix, reliés à la date et à la saison de `races.csv`. `sprint_results.csv` est inventorié, mais jamais joint aux résultats principaux.
    """),
    code(common_root + """
    import pandas as pd
    import numpy as np
    files = sorted(RAW.glob('*.csv'))
    assert len(files) == 17, f"17 CSV attendus, {len(files)} trouvés"
    inventory = []
    frames = {}
    for path in files:
        data = pd.read_csv(path, na_values=[r'\\N'], low_memory=False)
        frames[path.stem] = data
        inventory.append({
            'table': path.name, 'rows': len(data), 'columns': len(data.columns),
            'missing_cells': int(data.isna().sum().sum()),
            'exact_duplicate_rows': int(data.duplicated().sum()),
            'column_names': ', '.join(data.columns),
        })
    inventory = pd.DataFrame(inventory).set_index('table')
    display(inventory)
    schema_rows = []
    for table_name, data in frames.items():
        for column in data.columns:
            schema_rows.append({'table': table_name, 'column': column, 'dtype': str(data[column].dtype), 'missing': int(data[column].isna().sum())})
    column_schema = pd.DataFrame(schema_rows)
    display(column_schema)
    """),
    md("""
    ## Schéma et qualité des variables utiles

    La documentation source précise que `position` est la position finale classée (vide si non classé), `positionText` conserve les codes de résultat, `positionOrder` sert à trier tous les résultats (classés d’abord), et `grid` est la position de départ réelle. Les colonnes de temps manquantes ne seront pas utilisées dans nos indicateurs.
    """),
    code("""
    results = frames['results']
    races = frames['races']
    print('results.csv schema and inferred pandas types')
    display(pd.DataFrame({'dtype': results.dtypes.astype(str), 'missing': results.isna().sum()}))
    print('races.csv schema and inferred pandas types')
    display(pd.DataFrame({'dtype': races.dtypes.astype(str), 'missing': races.isna().sum()}))
    """),
    code("""
    # Left-join cardinality and period coverage check. This join must preserve every result row.
    joined = results.merge(races[['raceId', 'year', 'date']], on='raceId', how='left', validate='many_to_one', indicator=True)
    scope = joined.loc[joined['year'].between(2000, 2025)].copy()
    audit = pd.Series({
        'result_rows_before_join': len(results), 'result_rows_after_join': len(joined),
        'unmatched_race_ids': int(joined['_merge'].ne('both').sum()),
        'rows_2000_2025': len(scope), 'columns_in_joined_scope': len(scope.columns) - 1,
        'scope_start_date': races.loc[races.year.between(2000, 2025), 'date'].min(),
        'scope_end_date': races.loc[races.year.between(2000, 2025), 'date'].max(),
        'scope_seasons': scope['year'].nunique(), 'missing_scope_dates': int(scope['date'].isna().sum()),
        'duplicate_race_driver_in_scope': int(scope.duplicated(['raceId', 'driverId']).sum()),
        'resultId_duplicates_all_years': int(results['resultId'].duplicated().sum()),
        'race_driver_duplicates_all_years': int(results.duplicated(['raceId', 'driverId']).sum()),
    })
    display(audit.to_frame('value'))
    assert len(joined) == len(results) and audit['unmatched_race_ids'] == 0
    assert audit['rows_2000_2025'] >= 5000 and audit['columns_in_joined_scope'] >= 8
    key_checks = pd.DataFrame([
        ['results.resultId primary key', int(results['resultId'].isna().sum()), int(results['resultId'].duplicated().sum())],
        ['races.raceId primary key', int(races['raceId'].isna().sum()), int(races['raceId'].duplicated().sum())],
        ['results (raceId, driverId) in scope', int(scope[['raceId','driverId']].isna().any(axis=1).sum()), int(scope.duplicated(['raceId','driverId']).sum())],
        ['results.raceId → races.raceId orphan rows', 0, int(results['raceId'].isin(races['raceId']).eq(False).sum())],
        ['results.driverId → drivers.driverId orphan rows', 0, int(results['driverId'].isin(frames['drivers']['driverId']).eq(False).sum())],
        ['results.constructorId → constructors.constructorId orphan rows', 0, int(results['constructorId'].isin(frames['constructors']['constructorId']).eq(False).sum())],
        ['results.statusId → status.statusId orphan rows', 0, int(results['statusId'].isin(frames['status']['statusId']).eq(False).sum())],
    ], columns=['key or relation', 'null rows', 'duplicate / orphan rows']).set_index('key or relation')
    display(key_checks)
    """),
    md("""
    **Constat d’audit :** la table jointe pertinente dépasse le seuil du cours. Les champs catégoriels et numériques sont présents, les dates sont renseignées. `position` et plusieurs temps contiennent des valeurs manquantes documentées : elles ne seront pas remplacées par zéro. Une jointure many-to-one réussit sans perte ni multiplication de lignes.

    La documentation du schéma consultée est disponible dans le [dépôt du créateur](https://github.com/Arths17/f1-dataset/blob/main/output/SCHEMA.md). Les sprints se trouvent dans une table séparée et sont exclus.
    """),
])

save("02_nettoyage.ipynb", [
    md("""
    # 02 — Diagnostic et préparation

    Le nettoyage conserve la source intacte. On filtre les saisons 2000–2025 à partir de `races.year`, relie les tables avec vérification des cardinalités et ajoute des indicateurs de classification et de prise du départ. Les enregistrements incomplets restent visibles.
    """),
    code(common_root + """
    import pandas as pd
    from src.f1_analysis import load_tables, build_analysis_table, START_EXCLUSIONS
    tables = load_tables()
    analysis, join_counts = build_analysis_table(tables)
    display(pd.Series(join_counts, name='rows / checks').to_frame())
    """),
    md("""
    ## Journal des décisions

    | Problème | Mesure observée | Décision | Justification et effet |
    |---|---:|---|---|
    | `\\N` et valeurs absentes dans les CSV | Lues comme valeurs manquantes; bruts inchangés | Garder les manquants | Les champs timing/sessions ne sont pas requis par les quatre questions; `position` vide décrit un résultat non classé selon le schéma. |
    | `position` manquant en 2000–2025 | Compté ci-dessous | Conserver, marquer non classé | Exclu du calcul des positions gagnées/perdues; conservé comme non-classement pour Q3. |
    | Résultats sans position de grille exploitable | `grid <= 0`, compté ci-dessous | Ne pas calculer le delta de places | Une grille nulle ne signifie pas un départ depuis la première place; la place de départ n’est pas exploitable pour la différence demandée. |
    | Répétitions `(raceId, driverId)` | Aucune dans le périmètre; 91 dans l’historique pré-2000 | Garder les résultats; ne pas dédupliquer | Les partages de voiture historiques expliquent certaines répétitions; `resultId` reste unique. |
    | Non-partants | Statuts explicitement pré-départ | Exclus du dénominateur Q3 seulement | Le taux de non-classement porte sur ceux qui ont pris le départ. Ces lignes restent dans la table préparée. |
    """),
    code("""
    cleaning_log = pd.DataFrame([
        ['position vide', int(analysis['position'].isna().sum()), 'Conservé; statut non classé', 'Pas de position de course exploitable; garde le signal Q3'],
        ['grid <= 0', int(analysis['grid'].le(0).sum()), 'Conservé; delta de places non calculé', 'Pas de place de grille positive à soustraire'],
        ['statut exclu du dénominateur de départ', int((~analysis['started']).sum()), 'Conservé; exclu de Q3 starters', ', '.join(sorted(START_EXCLUSIONS))],
        ['date manquante dans le périmètre', int(analysis['date'].isna().sum()), 'Aucune ligne exclue', 'Date présente pour chaque résultat du périmètre'],
        ['doublon pilote-course dans le périmètre', int(analysis.duplicated(['raceId','driverId']).sum()), 'Aucune suppression', 'Aucun doublon constaté'],
    ], columns=['problem', 'rows_or_values', 'decision', 'reason_and_effect'])
    display(cleaning_log)
    """),
    code("""
    # Quantify final-position and start-grid usability separately; the counts can overlap.
    q2_exclusions = pd.DataFrame({
        'rows': [analysis['position'].isna().sum(), (analysis['grid'].le(0) & analysis['position'].notna()).sum()],
    }, index=['position non classée', 'position classée mais grid <= 0'])
    display(q2_exclusions)
    print('Status distribution for non-starters:')
    display(analysis.loc[~analysis['started'], 'status'].value_counts().rename('rows').to_frame())
    """),
    md("""
    `positionOrder` contient bien un ordre numérique même pour des résultats non classés; le schéma précise qu’il sert au tri après les classés. Il ne sera donc pas utilisé comme position d’arrivée pour Q2. Pour Q3, `position.notna()` suit la définition source de position classée; les statuts `+1 Lap`, `+2 Laps`, etc. restent classés lorsqu’une position est renseignée. Les statuts d’abandon ne sont pas regroupés en pannes mécaniques, car les libellés historiques ne garantissent pas une taxonomie homogène.
    """),
    code("""
    processed_dir = ROOT / 'data' / 'processed'
    processed_dir.mkdir(parents=True, exist_ok=True)
    analysis.to_csv(processed_dir / 'race_results_2000_2025.csv', index=False)
    print(f'{len(analysis):,} lignes préparées; CSV dérivé écrit localement dans {processed_dir.relative_to(ROOT)} (ignoré par Git).')
    """),
])

save("03_analyse_f1.ipynb", [
    md("""
    # 03 — La Formule 1 est-elle devenue plus prévisible entre 2000 et 2025 ?

    ## Questions métier

    1. **Partir en pole position donne-t-il réellement un avantage pour gagner un Grand Prix ?**
    2. **Les grandes remontées en course sont-elles devenues plus rares ?**
    3. **Les pilotes terminent-ils plus souvent les Grands Prix qu’avant ?**
    4. **Les victoires sont-elles de plus en plus concentrées entre quelques constructeurs ?**

    La population est constituée des pilotes et constructeurs en Grand Prix. La période va de 2000 à 2025 inclus. Les sprints sont exclus : seul `results.csv` est utilisé, jamais `sprint_results.csv`. Les comparaisons sont descriptives; elles n’établissent pas de causalité.
    """),
    code(common_root + """
    import pandas as pd
    from src.f1_analysis import load_tables, build_analysis_table, calculate_metrics, make_figures
    from IPython.display import display, Image
    tables = load_tables()
    analysis, join_counts = build_analysis_table(tables)
    metrics = calculate_metrics(analysis)
    figure_paths = {path.name: path for path in make_figures(metrics)}
    display(pd.Series(join_counts, name='rows / checks').to_frame())
    """),
    md("""
    ## Contrôles de périmètre et de jointure

    `raceId` est la clé primaire des courses; `resultId` celle des résultats. Les dimensions s’attachent sur leurs IDs (`driverId`, `constructorId`, `statusId`) avec cardinalité many-to-one validée. On contrôle les lignes à chaque étape. Un seul résultat par pilote et Grand Prix est attendu dans le périmètre.
    """),
    code("""
    assert join_counts['results_before'] == join_counts['after_race_join'] == join_counts['after_driver_join'] == join_counts['after_constructor_join'] == join_counts['after_status_join']
    assert join_counts['unmatched_races'] == join_counts['unmatched_driver'] == join_counts['unmatched_constructor'] == join_counts['unmatched_status'] == 0
    assert join_counts['scope_rows'] >= 5000 and join_counts['scope_duplicate_race_driver'] == 0
    display(analysis.groupby('year').agg(grands_prix=('raceId','nunique'), entries=('resultId','size')).head())
    display(pd.crosstab(analysis['period'] if 'period' in analysis else analysis['year'].map(lambda y: f'{y//5*5}–{y//5*5+4}' if y < 2025 else '2025'), analysis['classified'], normalize='index').rename(columns={False:'non-classified share', True:'classified share'}))
    """),
    md("""
    ## Q1 — L’avantage de la pole position

    La pole est définie avec `grid == 1`, c’est-à-dire la vraie grille après pénalités. Une conversion est comptée lorsque le même pilote a `position == 1`. Les pourcentages sont accompagnés des victoires et des départs en pole; le dénominateur Grand Prix est également affiché.
    """),
    code("""
    display(metrics['q1_season'][['grand_prix_count','pole_starts','pole_wins','pole_to_win_rate']].style.format({'pole_to_win_rate':'{:.1%}'}))
    display(metrics['q1_period'].style.format({'pole_to_win_rate':'{:.1%}'}))
    q1_path = figure_paths['q1_pole_conversion.png']
    display(Image(filename=str(q1_path)))
    early, recent, last = metrics['q1_period'].iloc[0], metrics['q1_period'].loc['2020–2024'], metrics['q1_period'].loc['2025']
    print(f"2000–2004: {int(early.pole_wins)}/{int(early.pole_starts)} ({early.pole_to_win_rate:.1%}); 2020–2024: {int(recent.pole_wins)}/{int(recent.pole_starts)} ({recent.pole_to_win_rate:.1%}); 2025: {int(last.pole_wins)}/{int(last.pole_starts)} ({last.pole_to_win_rate:.1%}).")
    """),
    md("""
    **Conclusion Q1.** La courbe donne le taux saisonnier avec les effectifs `pole_wins / pole_starts` annotés aux extrêmes; le tableau par période donne les effectifs complets. La conversion varie selon les périodes : le départ en pole est un avantage mesurable, mais sa fréquence de conversion ne suffit pas à elle seule à caractériser une tendance monotone de prévisibilité.
    """),
    md("""
    ## Q2 — Les remontées en course

    `places_gagnees = grid - position`; une valeur positive correspond à des places gagnées. Seuls les pilotes avec une grille positive et une position classée entrent dans ce calcul. Les non-classés et les grilles non exploitables sont comptés séparément. La mesure principale est le nombre et la part des arrivées classées gagnant au moins cinq places; une seconde mesure rapporte les places gagnées à la taille du plateau, avec un seuil relatif de 20 % des positions possibles.
    """),
    code("""
    display(metrics['q2_season'][['eligible_finishes','comebacks_5_places','comeback_rate','field_relative_comebacks','field_relative_comeback_rate','avg_starters']].style.format({'comeback_rate':'{:.1%}','field_relative_comeback_rate':'{:.1%}','avg_starters':'{:.1f}'}))
    display(metrics['q2_period'].style.format({'comeback_rate':'{:.1%}','field_relative_comeback_rate':'{:.1%}','avg_starters':'{:.1f}'}))
    display(metrics['q2_exclusions'])
    q2_path = figure_paths['q2_comebacks.png']
    display(Image(filename=str(q2_path)))
    early, recent, last = metrics['q2_period'].iloc[0], metrics['q2_period'].loc['2020–2024'], metrics['q2_period'].loc['2025']
    print(f"At least five places: {int(early.comebacks_5_places)}/{int(early.eligible_finishes)} ({early.comeback_rate:.1%}) in 2000–2004; {int(recent.comebacks_5_places)}/{int(recent.eligible_finishes)} ({recent.comeback_rate:.1%}) in 2020–2024; {int(last.comebacks_5_places)}/{int(last.eligible_finishes)} ({last.comeback_rate:.1%}) in 2025. Field-relative rate: {early.field_relative_comeback_rate:.1%} → {recent.field_relative_comeback_rate:.1%} → {last.field_relative_comeback_rate:.1%}.")
    """),
    md("""
    **Conclusion Q2.** On compare les taux avec leur dénominateur d’arrivées classées exploitables. Le taux de remontées d’au moins cinq places baisse entre les premières périodes et 2020–2024; la mesure relative au plateau permet de vérifier que ce résultat ne tient pas uniquement à des grilles plus ou moins grandes. 2025 est une seule saison et doit se lire séparément.
    """),
    md("""
    ## Q3 — Fiabilité et arrivées

    Un départ est retenu sauf statut explicitement pré-course (`Did not start`, `Did not qualify`, `Did not prequalify`, `107% Rule`, `Withdrew`). Une arrivée classée suit la définition source : `position` renseignée. Les pilotes classés avec un ou plusieurs tours de retard restent donc classés. Les catégories mécaniques/accident ne sont pas agrégées, car les statuts ambigus et historiques ne permettent pas une classification fiable et homogène.
    """),
    code("""
    display(metrics['q3_season'].assign(non_classification_rate=lambda x: x.non_classification_rate.map('{:.1%}'.format)))
    display(metrics['q3_period'].assign(non_classification_rate=lambda x: x.non_classification_rate.map('{:.1%}'.format)))
    display(metrics['q3_excluded_statuses'])
    q3_path = figure_paths['q3_non_classification.png']
    display(Image(filename=str(q3_path)))
    early, recent, last = metrics['q3_period'].iloc[0], metrics['q3_period'].loc['2020–2024'], metrics['q3_period'].loc['2025']
    print(f"Non-classification among starters: {int(early.non_classified)}/{int(early.starters)} ({early.non_classification_rate:.1%}) in 2000–2004; {int(recent.non_classified)}/{int(recent.starters)} ({recent.non_classification_rate:.1%}) in 2020–2024; {int(last.non_classified)}/{int(last.starters)} ({last.non_classification_rate:.1%}) in 2025.")
    """),
    md("""
    **Conclusion Q3.** La part de non-classement se calcule parmi les départs effectifs, et non parmi tous les engagements. Elle est plus basse en 2020–2024 qu’en 2000–2004. Cette amélioration descriptive ne démontre pas à elle seule une cause technique précise; règlements, calendriers, circuits et procédures de classement ont évolué.
    """),
    md("""
    ## Q4 — Concentration des victoires entre constructeurs

    Une victoire correspond à `position == 1`; les points ne sont pas utilisés, car leur barème a changé. Les noms et IDs de constructeurs restent ceux de la source. Une équipe renommée n’est pas fusionnée avec son prédécesseur. L’indice HHI est la somme des carrés des parts de victoires (de 1/N à 1); plus il est élevé, plus la répartition des victoires est concentrée.
    """),
    code("""
    display(metrics['q4_season'][['constructors_with_win','dominant_constructor','dominant_wins','total_wins','dominant_win_share','win_share_hhi']].style.format({'dominant_win_share':'{:.1%}','win_share_hhi':'{:.3f}'}))
    display(metrics['q4_period'].style.format({'dominant_win_share':'{:.1%}','win_share_hhi':'{:.3f}'}))
    q4_path = figure_paths['q4_constructor_concentration.png']
    display(Image(filename=str(q4_path)))
    early, recent, last = metrics['q4_period'].iloc[0], metrics['q4_period'].loc['2020–2024'], metrics['q4_period'].loc['2025']
    print(f"Winning constructors / dominant-team share: {early.constructors_with_win}, {early.dominant_win_share:.1%} in 2000–2004; {recent.constructors_with_win}, {recent.dominant_win_share:.1%} in 2020–2024; {last.constructors_with_win}, {last.dominant_win_share:.1%} in 2025.")
    """),
    md("""
    **Conclusion Q4.** Le nombre de constructeurs gagnants et la part du constructeur dominant fluctuent fortement entre périodes. Une concentration élevée apparaît notamment lorsque quelques équipes dominent, mais la série ne progresse pas de façon régulière vers une concentration toujours plus forte. Les libellés d’équipe restent distincts selon les IDs de la source.
    """),
    md("""
    ## Comparaison synthétique par périodes

    Ces indicateurs décrivent des aspects différents de la compétition; ils ne forment pas un score unique de « prévisibilité ». Les chiffres de 2025 sont une saison unique, contre cinq saisons dans les autres périodes.
    """),
    code("""
    summary_path = figure_paths['summary_five_year_indicators.png']
    display(Image(filename=str(summary_path)))
    summary = metrics['q1_period'][['pole_wins','pole_starts','pole_to_win_rate']].join(
        metrics['q2_period'][['comebacks_5_places','eligible_finishes','comeback_rate','field_relative_comeback_rate']]
    ).join(metrics['q3_period'][['non_classified','starters','non_classification_rate']]).join(
        metrics['q4_period'][['constructors_with_win','dominant_constructor','dominant_win_share','win_share_hhi']]
    )
    display(summary.style.format({'pole_to_win_rate':'{:.1%}','comeback_rate':'{:.1%}','field_relative_comeback_rate':'{:.1%}','non_classification_rate':'{:.1%}','dominant_win_share':'{:.1%}','win_share_hhi':'{:.3f}'}))
    """),
    md("""
    **Réponse à la question centrale.** Les mesures ne racontent pas une évolution uniforme : les grosses remontées classées sont moins fréquentes et le taux de non-classement parmi les partants a baissé, tandis que la conversion de la pole varie sans tendance monotone nette et que la concentration des victoires entre constructeurs fluctue par cycles de domination. Ces observations suggèrent une compétition plus prévisible sur certains indicateurs récents, mais ne permettent pas d’affirmer que la F1 est devenue globalement et continûment plus prévisible entre 2000 et 2025.

    **Limites.** Le dataset est une source secondaire dérivée d’Ergast/Jolpica, susceptible d’erreurs et de conventions historiques différentes. Le nombre de Grands Prix, les formats, les circuits, les règlements, la taille des grilles et les équipes changent. Le champ `position` est utilisé selon la définition du schéma; les catégories de statut n’ont pas été forcées en catégories mécaniques. La période de cinq ans ne rend pas les saisons homogènes, et 2025 est une seule saison. Les résultats sont descriptifs et n’établissent aucune causalité.
    """),
])

print(f"Wrote notebooks to {OUT.relative_to(ROOT)}")
