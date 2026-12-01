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

save("01_data_audit.ipynb", [
    md("""
    # 01 — Initial data audit and exploration

    This notebook inspects all 17 downloaded CSV files without changing the raw files. The analysis scope uses Grand Prix results joined to the race date and season in `races.csv`. `sprint_results.csv` is inventoried but never joined to the main results.
    """),
    code(common_root + """
    import pandas as pd
    import numpy as np
    files = sorted(RAW.glob('*.csv'))
    assert len(files) == 17, f"Expected 17 CSV files, found {len(files)}"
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
    ## Schema and quality of relevant variables

    The source documentation defines `position` as the final classified position (blank if unclassified), `positionText` as the textual result code, `positionOrder` as a sorting order that includes unclassified results after classified ones, and `grid` as the actual starting grid position. Missing timing fields are not used in our indicators.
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
    **Audit finding:** the relevant joined table exceeds the course threshold. It contains categorical and numeric fields, and race dates are present. `position` and several timing fields contain documented missing values; they will not be replaced with zero. The many-to-one join succeeds without losing or multiplying rows.

    The consulted schema documentation is available in the [creator's repository](https://github.com/Arths17/f1-dataset/blob/main/output/SCHEMA.md). Sprint results are stored in a separate table and are excluded.
    """),
])

save("02_data_cleaning.ipynb", [
    md("""
    # 02 — Data diagnosis and preparation

    The cleaning step preserves the source data. We filter seasons 2000–2025 using `races.year`, join tables with cardinality checks, and add classification and starter indicators. Incomplete records remain visible.
    """),
    code(common_root + """
    import pandas as pd
    from src.f1_analysis import load_tables, build_analysis_table, START_EXCLUSIONS
    tables = load_tables()
    analysis, join_counts = build_analysis_table(tables)
    display(pd.Series(join_counts, name='rows / checks').to_frame())
    """),
    md("""
    ## Cleaning decision log

    | Issue | Measured amount | Decision | Rationale and effect |
    |---|---:|---|---|
    | `\\N` and blank CSV values | Read as missing; raw files unchanged | Keep missing values | Timing and session fields are not needed for the four questions; blank `position` represents an unclassified result in the source schema. |
    | Missing `position` in 2000–2025 | Counted below | Keep and mark unclassified | Excluded from place-change calculations; retained as non-classification for Q3. |
    | Results without a usable grid position | `grid <= 0`, counted below | Do not calculate place change | A zero grid value does not mean a start from first place; the starting place is not usable for the requested difference. |
    | Repeated `(raceId, driverId)` pairs | None in scope; 91 in pre-2000 history | Keep results; do not deduplicate | Historical shared-car entries explain some repeats; `resultId` remains unique. |
    | Non-starters | Explicit pre-race statuses | Exclude only from Q3 denominator | The non-classification rate is among drivers who started. These rows remain in the prepared table. |
    """),
    code("""
    cleaning_log = pd.DataFrame([
        ['missing position', int(analysis['position'].isna().sum()), 'Retained; marked unclassified', 'No usable finishing position; preserves the Q3 signal'],
        ['grid <= 0', int(analysis['grid'].le(0).sum()), 'Retained; no place change calculated', 'No positive grid position to subtract'],
        ['status excluded from starter denominator', int((~analysis['started']).sum()), 'Retained; excluded from Q3 starters', ', '.join(sorted(START_EXCLUSIONS))],
        ['missing date in scope', int(analysis['date'].isna().sum()), 'No rows excluded', 'Every result in scope has a date'],
        ['duplicate driver-race pair in scope', int(analysis.duplicated(['raceId','driverId']).sum()), 'No rows removed', 'No duplicates found'],
    ], columns=['problem', 'rows_or_values', 'decision', 'reason_and_effect'])
    display(cleaning_log)
    """),
    code("""
    # Quantify final-position and start-grid usability separately; the counts can overlap.
    q2_exclusions = pd.DataFrame({
        'rows': [analysis['position'].isna().sum(), (analysis['grid'].le(0) & analysis['position'].notna()).sum()],
    }, index=['unclassified finishing position', 'classified position but grid <= 0'])
    display(q2_exclusions)
    print('Status counts for non-starters:')
    display(analysis.loc[~analysis['started'], 'status'].value_counts().rename('rows').to_frame())
    """),
    md("""
    `positionOrder` contains a numeric order even for unclassified results; the schema says it sorts those after the classified finishers. It is therefore not used as the finishing position for Q2. For Q3, `position.notna()` follows the source definition of a classified position; `+1 Lap`, `+2 Laps`, and similar statuses remain classified when a position is present. Retirement statuses are not grouped as mechanical failures because historical labels do not support a consistent taxonomy.
    """),
    code("""
    processed_dir = ROOT / 'data' / 'processed'
    processed_dir.mkdir(parents=True, exist_ok=True)
    analysis.to_csv(processed_dir / 'race_results_2000_2025.csv', index=False)
    print(f'{len(analysis):,} rows prepared; derived CSV saved locally to {processed_dir.relative_to(ROOT)} (ignored by Git).')
    """),
])

save("03_f1_analysis.ipynb", [
    md("""
    # 03 — Has Formula 1 become more predictable between 2000 and 2025?

    ## Business questions

    1. **Does starting from pole position really give a driver an advantage in winning a Grand Prix?**
    2. **Have major race comebacks become less common?**
    3. **Do drivers finish Grands Prix more often than before?**
    4. **Are Grand Prix wins becoming more concentrated among a few constructors?**

    The population is drivers and constructors in Grands Prix from 2000 through 2025 inclusive. Sprint races are excluded: only `results.csv` is used, never `sprint_results.csv`. Comparisons are descriptive and do not establish causation.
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
    ## Scope and join checks

    `raceId` is the primary key for races and `resultId` for results. Lookup tables join on their IDs (`driverId`, `constructorId`, `statusId`) with validated many-to-one cardinality. Row counts are checked after each join. One result per driver and Grand Prix is expected in this scope.
    """),
    code("""
    assert join_counts['results_before'] == join_counts['after_race_join'] == join_counts['after_driver_join'] == join_counts['after_constructor_join'] == join_counts['after_status_join']
    assert join_counts['unmatched_races'] == join_counts['unmatched_driver'] == join_counts['unmatched_constructor'] == join_counts['unmatched_status'] == 0
    assert join_counts['scope_rows'] >= 5000 and join_counts['scope_duplicate_race_driver'] == 0
    display(analysis.groupby('year').agg(grands_prix=('raceId','nunique'), entries=('resultId','size')).head())
    display(pd.crosstab(analysis['period'] if 'period' in analysis else analysis['year'].map(lambda y: f'{y//5*5}–{y//5*5+4}' if y < 2025 else '2025'), analysis['classified'], normalize='index').rename(columns={False:'non-classified share', True:'classified share'}))
    """),
    md("""
    ## Q1 — The pole-position advantage

    Pole position is defined by `grid == 1`, the actual starting grid after penalties. A conversion is counted when the same driver has `position == 1`. Percentages are shown with pole starts and wins; the Grand Prix count is also displayed.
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
    **Q1 conclusion.** The line chart shows the seasonal rate and annotates the `pole_wins / pole_starts` counts at the endpoints; the period table provides the full counts. Conversion varies across periods: pole position is a measurable advantage, but its conversion rate alone does not show a steady trend in predictability.
    """),
    md("""
    ## Q2 — Race comebacks

    `places_gained = grid - position`; a positive value means places gained. Only drivers with a positive grid position and a classified finish enter this calculation. Unclassified results and unusable grid positions are counted separately. The main measure is the count and share of classified finishes gaining at least five places; a second measure scales places gained to field size, using a relative threshold of 20% of possible positions.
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
    **Q2 conclusion.** Rates are compared using the number of eligible classified finishes as the denominator. The share of comebacks of at least five places falls from the earliest period to 2020–2024; the field-relative measure checks that this pattern is not only due to changes in grid size. 2025 is a single season and should be read separately.
    """),
    md("""
    ## Q3 — Reliability and finishes

    A driver is counted as a starter unless the status explicitly indicates a pre-race non-start (`Did not start`, `Did not qualify`, `Did not prequalify`, `107% Rule`, `Withdrew`). A classified finish follows the source definition: `position` is present. Drivers classified one or more laps down therefore remain classified. Mechanical and accident categories are not aggregated because ambiguous historical statuses do not support a reliable, consistent classification.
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
    **Q3 conclusion.** The non-classification rate is calculated among actual starters, not all entries. It is lower in 2020–2024 than in 2000–2004. This descriptive change does not establish a specific technical cause; regulations, calendars, circuits, and classification procedures have changed.
    """),
    md("""
    ## Q4 — Concentration of constructor wins

    A win is `position == 1`; points are not used because the points system has changed. Constructor names and IDs are retained as provided by the source. A renamed team is not merged with its predecessor. The HHI is the sum of squared constructor win shares (from 1/N to 1); a higher value means wins are more concentrated.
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
    **Q4 conclusion.** The number of winning constructors and the leading constructor's share vary substantially across periods. Concentration is high when a few teams dominate, but the series does not move steadily toward ever-higher concentration. Team labels remain separate according to the source IDs.
    """),
    md("""
    ## Summary comparison by period

    These indicators describe different aspects of competition; together they do not form a single predictability score. The 2025 figures cover one season, while the other periods cover five seasons each.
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
    **Answer to the central question.** The measures do not show a uniform change: large classified comebacks are less common and non-classification among starters has declined, while pole conversion has no clear monotonic trend and constructor win concentration fluctuates in cycles of dominance. These observations suggest greater predictability on some recent indicators, but do not support a claim that F1 has become more predictable overall and continuously from 2000 to 2025.

    **Limitations.** The dataset is a secondary source derived from Ergast/Jolpica and may contain errors or differing historical conventions. The number of Grands Prix, formats, circuits, regulations, grid sizes, and teams change over time. The `position` field follows the schema definition; status categories were not forced into mechanical-failure categories. Five-year periods do not make seasons homogeneous, and 2025 is a single season. Results are descriptive and do not establish causation.
    """),
])

print(f"Wrote notebooks to {OUT.relative_to(ROOT)}")
