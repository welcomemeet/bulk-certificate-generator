import argparse
import csv
import json
from pathlib import Path
from openpyxl import load_workbook


def read_rows(path: Path):
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    values = list(sheet.iter_rows(values_only=True))
    if not values:
        return []
    headers = [str(value).strip().lower() if value is not None else "" for value in values[0]]
    return [dict(zip(headers, row)) for row in values[1:] if any(row)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    seen = set()
    valid, invalid, duplicates = [], [], []
    for index, row in enumerate(read_rows(Path(args.input)), start=2):
        normalized = {str(key).strip().lower().replace(" ", "_"): value for key, value in row.items()}
        name = str(normalized.get("name") or normalized.get("recipient_name") or "").strip()
        email = str(normalized.get("email") or "").strip()
        course = str(normalized.get("course_name") or normalized.get("course") or "").strip()
        errors = []
        if len(name) < 2:
            errors.append("Missing or invalid name")
        if "@" not in email or "." not in email:
            errors.append("Invalid email")
        if len(course) < 2:
            errors.append("Missing course name")
        item = {"row": index, "name": name, "email": email, "course_name": course}
        if errors:
            invalid.append({**item, "errors": errors})
        elif email.lower() in seen:
            duplicates.append(item)
        else:
            seen.add(email.lower())
            valid.append(item)

    report = {"valid": valid, "invalid": invalid, "duplicates": duplicates}
    output = Path(args.output)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"success": len(valid), "invalid": len(invalid), "duplicates": len(duplicates)}))


if __name__ == "__main__":
    main()
