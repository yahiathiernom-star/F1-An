"""Loading, scope controls, descriptive metrics and figures for the F1 study."""

from __future__ import annotations

from pathlib import Path
import os
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

RAW = ROOT / "data" / "raw"
FIGURES = ROOT / "figures"
START_EXCLUSIONS = {"Did not start", "Did not qualify", "Did not prequalify", "107% Rule", "Withdrew"}
PERIOD_LABELS = ["2000–2004", "2005–2009", "2010–2014", "2015–2019", "2020–2024", "2025"]

sns.set_theme(style="whitegrid", context="notebook")


def load_tables(raw_dir: Path = RAW) -> dict[str, pd.DataFrame]:
    names = ["results", "races", "drivers", "constructors", "status"]
    return {name: pd.read_csv(raw_dir / f"{name}.csv", na_values=[r"\N"], low_memory=False) for name in names}


def build_analysis_table(tables: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict[str, int]]:
    """Join only the Grand Prix result table to its lookups, with cardinality checks."""
    results = tables["results"].copy()
    races = tables["races"].copy()
    counts = {"results_before": len(results), "races": len(races)}
    race_columns = ["raceId", "year", "round", "name", "date"]
    frame = results.merge(races[race_columns], on="raceId", how="left", validate="many_to_one", indicator="race_merge")
    counts["unmatched_races"] = int(frame["race_merge"].ne("both").sum())
    frame = frame.drop(columns="race_merge")
    counts["after_race_join"] = len(frame)
    for lookup, key, label in [("drivers", "driverId", "driver"), ("constructors", "constructorId", "constructor"), ("status", "statusId", "status")]:
        dimension = tables[lookup]
        value_col = {"drivers": "surname", "constructors": "name", "status": "status"}[lookup]
        dimension = dimension[[key, value_col]].rename(columns={value_col: label})
        frame = frame.merge(dimension, on=key, how="left", validate="many_to_one", indicator=f"{label}_merge")
        counts[f"unmatched_{label}"] = int(frame[f"{label}_merge"].ne("both").sum())
        frame = frame.drop(columns=f"{label}_merge")
        counts[f"after_{label}_join"] = len(frame)
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame = frame.loc[frame["year"].between(2000, 2025)].copy()
    if frame.duplicated(["raceId", "driverId"]).any():
        raise ValueError("Duplicate driver entries within a Grand Prix in the analysis period.")
    frame["started"] = ~frame["status"].isin(START_EXCLUSIONS)
    frame["classified"] = frame["position"].notna()
    frame["places_gained"] = (frame["grid"] - frame["position"]).where(frame["grid"].gt(0) & frame["position"].notna())
    counts["scope_rows"] = len(frame)
    counts["scope_races"] = int(frame["raceId"].nunique())
    counts["scope_missing_date"] = int(frame["date"].isna().sum())
    counts["scope_duplicate_race_driver"] = int(frame.duplicated(["raceId", "driverId"]).sum())
    return frame, counts


def five_year_period(year: pd.Series) -> pd.Series:
    start = year.astype(int).floordiv(5).mul(5)
    end = start + 4
    labels = start.astype(str) + "–" + end.astype(str)
    return labels.where(start < 2025, "2025")


def calculate_metrics(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    seasons = sorted(frame["year"].unique())
    race_counts = frame.groupby("year")["raceId"].nunique().rename("grand_prix_count")

    # Q1: pole is the real starting grid (grid == 1); a win is classified position == 1.
    poles = frame.loc[frame["grid"].eq(1)].groupby(["raceId", "year"], as_index=False).agg(
        pole_driver=("driverId", "first"), pole_entries=("driverId", "size")
    )
    winners = frame.loc[frame["position"].eq(1), ["raceId", "driverId"]].rename(columns={"driverId": "winner_driver"})
    pole_races = poles.merge(winners, on="raceId", how="left", validate="one_to_one")
    pole_races["pole_win"] = pole_races["pole_driver"].eq(pole_races["winner_driver"])
    pole_season = pole_races.groupby("year").agg(pole_starts=("raceId", "nunique"), pole_wins=("pole_win", "sum"))
    q1 = race_counts.to_frame().join(pole_season).reindex(seasons).fillna(0).astype(int)
    q1["pole_to_win_rate"] = q1["pole_wins"].div(q1["pole_starts"].replace(0, pd.NA))
    q1["period"] = five_year_period(q1.index.to_series()).to_numpy()
    q1_period = q1.groupby("period", sort=False).agg(grand_prix_count=("grand_prix_count", "sum"), pole_starts=("pole_starts", "sum"), pole_wins=("pole_wins", "sum"))
    q1_period["pole_to_win_rate"] = q1_period["pole_wins"].div(q1_period["pole_starts"])

    # Q2: only numeric, positive grid positions and classified finish positions support a place delta.
    eligible = frame.loc[frame["grid"].gt(0) & frame["position"].notna()].copy()
    field_sizes = frame.loc[frame["started"]].groupby("raceId")["driverId"].nunique().rename("field_size")
    eligible = eligible.join(field_sizes, on="raceId")
    eligible["fraction_of_field_positions_gained"] = eligible["places_gained"].div((eligible["field_size"] - 1).replace(0, pd.NA))
    eligible["big_comeback"] = eligible["places_gained"].ge(5)
    eligible["field_relative_comeback"] = eligible["fraction_of_field_positions_gained"].ge(0.20)
    q2 = eligible.groupby("year").agg(
        eligible_finishes=("driverId", "size"), comebacks_5_places=("big_comeback", "sum"),
        comeback_rate=("big_comeback", "mean"), field_relative_comebacks=("field_relative_comeback", "sum"),
        field_relative_comeback_rate=("field_relative_comeback", "mean"), avg_starters=("field_size", "mean"),
        median_places_gained=("places_gained", "median"),
    ).reindex(seasons)
    q2["period"] = five_year_period(q2.index.to_series()).to_numpy()
    q2_period = eligible.assign(period=five_year_period(eligible["year"])).groupby("period", sort=False).agg(
        eligible_finishes=("driverId", "size"), comebacks_5_places=("big_comeback", "sum"), comeback_rate=("big_comeback", "mean"),
        field_relative_comebacks=("field_relative_comeback", "sum"), field_relative_comeback_rate=("field_relative_comeback", "mean"),
        avg_starters=("field_size", "mean"), median_places_gained=("places_gained", "median"),
    ).reindex(PERIOD_LABELS)
    q2_exclusions = pd.DataFrame({
        "rows": [int(frame["position"].isna().sum()), int((frame["grid"].le(0) & frame["position"].notna()).sum())]},
        index=["No classified finishing position", "Classified position but no positive grid place"],
    )

    # Q3: source schema calls position the final classified finishing position. Lapped statuses remain classified.
    starters = frame.loc[frame["started"]].copy()
    q3 = starters.groupby("year").agg(starters=("driverId", "size"), non_classified=("classified", lambda s: int((~s).sum())))
    q3["non_classification_rate"] = q3["non_classified"].div(q3["starters"])
    q3["period"] = five_year_period(q3.index.to_series()).to_numpy()
    q3_period = starters.assign(non_classified=~starters["classified"], period=five_year_period(starters["year"])).groupby("period", sort=False).agg(
        starters=("driverId", "size"), non_classified=("non_classified", "sum")
    )
    q3_period = q3_period.reindex(PERIOD_LABELS)
    q3_period["non_classification_rate"] = q3_period["non_classified"].div(q3_period["starters"])
    q3_excluded = frame.loc[~frame["started"]].groupby(["year", "status"]).size().rename("rows").reset_index()

    # Q4: use the team name attached to each race result; retain source identities and count wins.
    winning_rows = frame.loc[frame["position"].eq(1), ["year", "raceId", "constructorId", "constructor"]].copy()
    constructor_wins = winning_rows.groupby(["year", "constructorId", "constructor"]).size().rename("wins").reset_index()
    q4 = constructor_wins.groupby("year").agg(
        constructors_with_win=("constructorId", "nunique"), total_wins=("wins", "sum"), dominant_wins=("wins", "max")
    ).reindex(seasons)
    q4["dominant_constructor"] = constructor_wins.sort_values(["year", "wins", "constructor"], ascending=[True, False, True]).drop_duplicates("year").set_index("year")["constructor"].reindex(seasons)
    q4["dominant_win_share"] = q4["dominant_wins"].div(q4["total_wins"])
    shares = constructor_wins.assign(share=lambda x: x["wins"] / x.groupby("year")["wins"].transform("sum"))
    hhi = shares.assign(square=lambda x: x["share"] ** 2).groupby("year")["square"].sum().rename("win_share_hhi")
    q4 = q4.join(hhi)
    q4["period"] = five_year_period(q4.index.to_series()).to_numpy()
    q4_period = constructor_wins.assign(period=five_year_period(constructor_wins["year"])).groupby(["period", "constructorId", "constructor"], as_index=False)["wins"].sum()
    q4_period_summary = q4_period.groupby("period").agg(
        constructors_with_win=("constructorId", "nunique"), total_wins=("wins", "sum"), dominant_wins=("wins", "max")
    )
    q4_period_summary["dominant_win_share"] = q4_period_summary["dominant_wins"].div(q4_period_summary["total_wins"])
    q4_period_summary["win_share_hhi"] = q4_period.assign(square=lambda x: (x["wins"] / x.groupby("period")["wins"].transform("sum")) ** 2).groupby("period")["square"].sum()
    q4_period_summary["dominant_constructor"] = q4_period.sort_values(["period", "wins", "constructor"], ascending=[True, False, True]).drop_duplicates("period").set_index("period")["constructor"].reindex(q4_period_summary.index)
    q4_period_summary = q4_period_summary.reindex(PERIOD_LABELS)

    return {
        "q1_season": q1, "q1_period": q1_period, "q2_season": q2, "q2_period": q2_period, "q2_exclusions": q2_exclusions,
        "q3_season": q3, "q3_period": q3_period, "q3_excluded_statuses": q3_excluded,
        "q4_season": q4, "q4_period": q4_period_summary, "constructor_wins": constructor_wins,
    }


def make_figures(metrics: dict[str, pd.DataFrame], output_dir: Path = FIGURES) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    def save(fig: plt.Figure, filename: str) -> None:
        path = output_dir / filename
        fig.tight_layout()
        fig.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(fig)
        saved.append(path)

    q1 = metrics["q1_season"]
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(q1.index, q1["pole_to_win_rate"] * 100, marker="o", linewidth=1.6, color="#c0392b")
    ax.set(title="Pole-to-win conversion by season", xlabel="Season", ylabel="Pole starters who won (%)")
    ax.set_xticks(q1.index[::2]); ax.set_ylim(0, 100)
    for year, row in q1.iloc[[0, -1]].iterrows():
        ax.annotate(f"{int(row.pole_wins)}/{int(row.pole_starts)}", (year, row.pole_to_win_rate * 100), xytext=(0, 9), textcoords="offset points", ha="center")
    save(fig, "q1_pole_conversion.png")

    q2 = metrics["q2_season"]
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.bar(q2.index, q2["comeback_rate"] * 100, color="#2471a3")
    ax.set(title="Drivers gaining at least five places among usable classified finishes", xlabel="Season", ylabel="Eligible classified finishes gaining ≥5 places (%)")
    ax.set_xticks(q2.index[::2])
    save(fig, "q2_comebacks.png")

    q3 = metrics["q3_season"]
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(q3.index, q3["non_classification_rate"] * 100, marker="o", color="#8e44ad")
    ax.set(title="Non-classification among drivers who started", xlabel="Season", ylabel="Starters without a classified position (%)")
    ax.set_xticks(q3.index[::2])
    save(fig, "q3_non_classification.png")

    q4 = metrics["q4_season"]
    fig, axes = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    axes[0].bar(q4.index, q4["constructors_with_win"], color="#148f77")
    axes[0].set_ylabel("Different winning constructors")
    axes[0].set_title("Constructor win distribution by season")
    axes[1].plot(q4.index, q4["dominant_win_share"] * 100, marker="o", color="#d35400")
    axes[1].set(xlabel="Season", ylabel="Dominant constructor's wins (%)")
    axes[1].set_xticks(q4.index[::2])
    save(fig, "q4_constructor_concentration.png")

    periods = metrics
    q1p, q2p, q3p, q4p = (periods[k] for k in ["q1_period", "q2_period", "q3_period", "q4_period"])
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    axes[0, 0].bar(q1p.index, q1p.pole_to_win_rate * 100, color="#c0392b"); axes[0, 0].set_title("Pole conversion"); axes[0, 0].set_ylabel("Pole starters winning (%)")
    axes[0, 1].bar(q2p.index, q2p.comeback_rate * 100, color="#2471a3"); axes[0, 1].set_title("≥5-place comebacks"); axes[0, 1].set_ylabel("Eligible classified finishes (%)")
    axes[1, 0].bar(q3p.index, q3p.non_classification_rate * 100, color="#8e44ad"); axes[1, 0].set_title("Non-classification"); axes[1, 0].set_ylabel("Actual starters (%)")
    axes[1, 1].bar(q4p.index, q4p.dominant_win_share * 100, color="#d35400"); axes[1, 1].set_title("Dominant constructor share"); axes[1, 1].set_ylabel("Wins of season's top constructor (%)")
    for ax in axes.flat:
        ax.tick_params(axis="x", rotation=35)
    fig.suptitle("Four descriptive indicators across five-year periods", y=1.02)
    save(fig, "summary_five_year_indicators.png")
    return saved
