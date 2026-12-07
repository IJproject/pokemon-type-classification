"""Save PokeAPI artwork and type labels; reruns reuse cached API responses."""

import argparse
import csv
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Callable, TextIO

from pokeapi_client import PokeApiClient


LABEL_FIELDS = ("id", "name", "species_id", "type1", "type2")
SKIPPED_FIELDS = ("id", "name", "reason")


def _id_from_url(url: str) -> int:
    return int(url.rstrip("/").rsplit("/", 1)[-1])


def build_types(client: PokeApiClient) -> list[dict]:
    """Build the full type master from the type list and detail endpoints."""
    types = []
    for item in client.fetch_type_list()["results"]:
        type_id = _id_from_url(item["url"])
        detail = client.fetch_type(type_id)
        translated_names = {
            entry["language"]["name"]: entry["name"] for entry in detail["names"]
        }
        types.append(
            {
                "id": type_id,
                "name": detail["name"],
                "name_ja": translated_names.get(
                    "ja-hrkt", translated_names.get("ja")
                ),
                "has_pokemon": bool(detail["pokemon"]),
            }
        )
    return sorted(types, key=lambda item: item["id"])


def build_label_row(pokemon: dict) -> dict:
    """Extract one label from a Pokemon response without network access."""
    type_names = [
        item["type"]["name"]
        for item in sorted(pokemon["types"], key=lambda item: item["slot"])
    ]
    return {
        "id": pokemon["id"],
        "name": pokemon["name"],
        "species_id": _id_from_url(pokemon["species"]["url"]),
        "type1": type_names[0],
        "type2": type_names[1] if len(type_names) > 1 else "",
    }


def _write_atomic(path: Path, writer: Callable[[TextIO], None]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as file:
            temporary_path = Path(file.name)
            writer(file)
        # A completed temporary file replaces the destination in one operation.
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _write_json(path: Path, data: list[dict]) -> None:
    _write_atomic(path, lambda file: json.dump(data, file, ensure_ascii=False, indent=2))


def _write_csv(path: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    def write(file: TextIO) -> None:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    _write_atomic(path, write)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download Pokemon artwork and type labels")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data",
        help="output directory (default: repository data/)",
    )
    parser.add_argument(
        "--limit", type=int, help="process National Pokedex numbers 1 through LIMIT"
    )
    parser.add_argument(
        "--request-interval-sec", type=float, default=0.2,
        help="minimum interval between HTTP requests in seconds (default: 0.2)",
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")

    client = PokeApiClient(
        cache_dir=args.data_dir / "raw",
        request_interval_sec=args.request_interval_sec,
    )
    types = build_types(client)
    type_names = {item["name"] for item in types}
    count = client.fetch_pokemon_species_list()["count"]
    total = min(count, args.limit) if args.limit is not None else count

    labels = []
    skipped = []
    for number in range(1, total + 1):
        pokemon = client.fetch_pokemon(number)
        row = build_label_row(pokemon)
        artwork_url = pokemon["sprites"]["other"]["official-artwork"]["front_default"]
        if not pokemon["is_default"]:
            reason = "not_default_form"
        elif artwork_url is None:
            reason = "no_artwork"
        else:
            for type_name in (row["type1"], row["type2"]):
                if type_name and type_name not in type_names:
                    raise ValueError(f"Unknown type {type_name!r} for Pokemon {row['id']}")
            client.download_file(artwork_url, args.data_dir / "images" / f"{row['id']}.png")
            labels.append(row)
            reason = None

        if reason is not None:
            skipped.append({"id": row["id"], "name": row["name"], "reason": reason})
        if number % 50 == 0:
            print(f"[{number}/{total}]")

    _write_json(args.data_dir / "types.json", types)
    _write_csv(args.data_dir / "labels.csv", LABEL_FIELDS, labels)
    _write_csv(args.data_dir / "skipped.csv", SKIPPED_FIELDS, skipped)

    active_type_count = sum(item["has_pokemon"] for item in types)
    print(f"Processed: {total}, labels: {len(labels)}, skipped: {len(skipped)}")
    print(f"Types with Pokemon: {active_type_count}")
    if active_type_count != 18:
        print(f"Warning: expected 18 types with Pokemon, found {active_type_count}")
    type_counts = Counter(
        type_name
        for row in labels
        for type_name in (row["type1"], row["type2"])
        if type_name
    )
    for item in types:
        print(f"{item['name']}: {type_counts[item['name']]}")


if __name__ == "__main__":
    main()
