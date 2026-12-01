"""Inventory the locally downloaded source CSVs without changing them."""

from pathlib import Path
import json
import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

def inspect_csv(path: Path) -> dict:
    frame = pd.read_csv(path, na_values=[r"\N"], keep_default_na=True, low_memory=False)
    return {
        "file": path.name,
        "rows": len(frame),
        "columns_count": len(frame.columns),
        "columns": list(frame.columns),
        "dtypes": {col: str(dtype) for col, dtype in frame.dtypes.items()},
        "missing": {col: int(n) for col, n in frame.isna().sum().items() if n},
        "duplicate_full_rows": int(frame.duplicated().sum()),
        "duplicate_keys": {
            key: int(frame.duplicated(key).sum())
            for key in (["raceId", "driverId"] if {"raceId", "driverId"}.issubset(frame.columns)
                        else ["raceId"] if "raceId" in frame.columns and path.name == "races.csv"
                        else ["resultId"] if "resultId" in frame.columns
                        else [])
        },
    }

def main() -> None:
    files = sorted(RAW.glob("*.csv"))
    report = [inspect_csv(path) for path in files]
    results = pd.read_csv(RAW / "results.csv", na_values=[r"\N"], low_memory=False)
    races = pd.read_csv(RAW / "races.csv", na_values=[r"\N"], low_memory=False)
    joined = results.merge(races[["raceId", "year", "date"]], on="raceId", how="left", validate="many_to_one", indicator=True)
    scope = joined.loc[joined["year"].between(2000, 2025)]
    print("\nSCOPE", json.dumps({
        "results_rows_all": len(results), "races_rows_all": len(races),
        "results_after_race_join": len(joined), "unmatched_results": int(joined["_merge"].ne("both").sum()),
        "scope_rows": len(scope), "scope_years": sorted(scope["year"].dropna().astype(int).unique().tolist()),
        "scope_columns": len(scope.columns) - 1, "scope_date_nonmissing": int(scope["date"].notna().sum()),
        "scope_duplicate_race_driver": int(scope.duplicated(["raceId", "driverId"]).sum()),
        "scope_grid_missing": int(scope["grid"].isna().sum()),
        "scope_position_missing": int(scope["position"].isna().sum()),
        "scope_positionOrder_missing": int(scope["positionOrder"].isna().sum()),
        "scope_starts_flagged_did_not_start": int(scope["statusId"].isin(pd.read_csv(RAW / "status.csv").query("status == 'Did not start'")["statusId"]).sum()) if "statusId" in scope else None,
    }, ensure_ascii=False))
    print("\nCSV INVENTORY")
    for item in report:
        missing_cells = sum(item["missing"].values())
        print(f"{item['file']}: {item['rows']:,} rows × {item['columns_count']} cols; missing cells={missing_cells:,}; exact duplicate rows={item['duplicate_full_rows']:,}")
    report_path = RAW.parent.parent / "audit_report.json"
    report_path.write_text(json.dumps({"tables": report, "scope": {
        "results_rows_all": len(results), "races_rows_all": len(races),
        "results_after_race_join": len(joined), "unmatched_results": int(joined["_merge"].ne("both").sum()),
        "scope_rows": len(scope), "scope_years": sorted(scope["year"].dropna().astype(int).unique().tolist()),
        "scope_columns": len(scope.columns) - 1, "scope_date_nonmissing": int(scope["date"].notna().sum()),
        "scope_duplicate_race_driver": int(scope.duplicated(["raceId", "driverId"]).sum()),
        "scope_grid_missing": int(scope["grid"].isna().sum()), "scope_position_missing": int(scope["position"].isna().sum()),
        "scope_positionOrder_missing": int(scope["positionOrder"].isna().sum()),
    }}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {report_path.relative_to(report_path.parents[1])}")

if __name__ == "__main__":
    main()
