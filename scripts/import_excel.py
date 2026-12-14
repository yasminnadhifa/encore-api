import datetime
import json
import re
import sys
from pathlib import Path

import openpyxl

SHEETS = {
    "Customer": ("customers.json", 1, 3, None),
    "Vessel": ("vessels.json", 1, 3, None),
    "Ship-to Location Master": ("ship_to.json", 1, 3, None),
    "Product": ("products.json", 1, 3, None),
    "Activity Unit LS Branch Map": ("activity_units.json", 1, 3, "Activity Unit Code"),
    "Agent Master": ("agents.json", 1, 3, None),
    "LS List": ("ls.json", 4, 5, "LSコード"),
    "Order Reg History Master": ("order_history.json", 1, 3, "Customer Code"),
}

LS_KEYS = {
    "LSコード": "ls_code",
    "LS名称 (画面表記)": "ls_name",
    "営業所名 (名称から機械的に抽出)": "branch_name",
    "「Activity Unit LS Branch Map」での登録": "map_status",
    "活動体コード (対応表から自動表示)": "activity_unit_code",
    "備考": "note",
}

RENAMES = {"branch_name_matching_key": "branch_name", "ls_name_from_ls_list": "ls_name", "branch_name_in_customer_col_z": "customer_branch_name"}


def key(header: str) -> str:
    header = header.split("\n")[0].strip()
    if header in LS_KEYS:
        return LS_KEYS[header]
    header = header.split(" / ")[0]
    name = re.sub(r"[^a-z0-9]+", "_", header.lower()).strip("_")
    return RENAMES.get(name, name)


def text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat(sep=" ") if isinstance(value, datetime.datetime) else value.isoformat()
    return str(value).strip()


def main(xlsx: Path, out_dir: Path) -> None:
    wb = openpyxl.load_workbook(xlsx, data_only=True, read_only=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    for sheet, (filename, header_row, first_row, required) in SHEETS.items():
        rows = list(wb[sheet].iter_rows(values_only=True))
        headers = [key(text(h)) if h is not None else "" for h in rows[header_row - 1]]
        records = []
        for row in rows[first_row - 1:]:
            record = {h: text(v) for h, v in zip(headers, row) if h}
            if not any(record.values()):
                break
            if required and not record.get(key(required)):
                continue
            records.append(record)
        with (out_dir / filename).open("w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        print(f"{sheet}: {len(records)} rows -> {filename}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent.parent / "app" / "data")
