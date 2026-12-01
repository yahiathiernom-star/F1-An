#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
raw_dir="$repo_root/data/raw"
base_url="https://raw.githubusercontent.com/Arths17/f1-dataset/main/output"
mkdir -p "$raw_dir"

files=(
  circuits.csv constructor_results.csv constructor_standings.csv constructors.csv
  driver_standings.csv drivers.csv lap_times.csv pit_stops.csv practice_results.csv
  qualifying.csv races.csv results.csv seasons.csv sprint_results.csv status.csv
  tire_stints.csv weather.csv
)

for file in "${files[@]}"; do
  curl --fail --location --silent --show-error "$base_url/$file" --output "$raw_dir/$file"
done

echo "Downloaded ${#files[@]} CSV tables to data/raw/ (all ignored by Git)."
