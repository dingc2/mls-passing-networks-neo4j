"""Cache the StatsBomb sample and count completed passes per match."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/data"
CACHE = Path(__file__).resolve().parents[1] / "data" / "raw"


def read_source(relative_path):
    path = CACHE / relative_path
    if path.exists():
        return json.loads(path.read_bytes())

    with urlopen(f"{BASE}/{relative_path}", timeout=60) as response:
        raw = response.read()
    records = json.loads(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(raw)
    Path(temporary.name).replace(path)
    return records


def is_completed_pass(event):
    return (
        event["type"]["name"] == "Pass"
        and event["pass"].get("recipient", {}).get("id") is not None
        and "outcome" not in event["pass"]
    )


def main():
    matches = read_source("matches/44/107.json")
    total = nashville_game = nashville_passes = 0
    for match in sorted(matches, key=lambda row: row["match_date"]):
        home = match["home_team"]["home_team_name"]
        away = match["away_team"]["away_team_name"]
        events = read_source(f"events/{match['match_id']}.json")
        passes = [event for event in events if is_completed_pass(event)]
        total += len(passes)
        if "Nashville SC" in (home, away):
            nashville_game += len(passes)
            nashville_passes += sum(event["team"]["name"] == "Nashville SC" for event in passes)
        print(f"{match['match_date']}  {home} vs {away}: {len(passes)}")

    print(f"{len(matches)} matches, {total} completed passes; Nashville completed {nashville_passes}.")
    if (len(matches), total, nashville_game, nashville_passes) != (6, 5132, 950, 265):
        raise SystemExit("Source counts differ from the proposal. Review the sample before importing.")


if __name__ == "__main__":
    main()
