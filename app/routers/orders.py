import json
import threading
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from ..security import require_api_key
from ..store import DATA_DIR, read_json

router = APIRouter(prefix="/orders", tags=["orders"], dependencies=[Depends(require_api_key)])

ORDERS_FILE = DATA_DIR / "orders.json"
LOCK = threading.Lock()
DATE = r"^\d{6}$"


class OrderLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slip_type_line: str = "A1"
    item_code: str
    capacity: str | None = None
    quantity: float = Field(gt=0)
    amount: float | None = None
    delivery_date: str | None = Field(default=None, pattern=DATE)
    shipping_instruction: str | None = None
    shipping_source: str | None = None


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid")
    received_fax_no: str | None = None
    activity_code: str
    sales_type: str | None = None
    final_delivery_date: str = Field(pattern=DATE)
    outsourcing_type: str = "0"
    requested_ls_code: str | None = None
    customer_code: str
    exchange_rate: float = 0
    vessel_code: str
    order_ref_no: str | None = None
    destination_code: str
    shipping_type_code: str = "1"
    final_delivery_code: str | None = None
    agent_code: str | None = None
    header_remarks: str | None = None
    warehouse_memo: str | None = None
    tax_rate: str | None = None
    lines: list[OrderLine] = Field(min_length=1)


class ApiError(Exception):
    def __init__(self, status: int, messages: list[str]):
        self.status = status
        self.messages = messages


def find(filename: str, field: str, value: str | None) -> dict | None:
    if not value:
        return None
    wanted = value.strip().lstrip("0") if field == "vessel_code" else value.strip()
    for record in read_json(filename):
        current = str(record.get(field, "")).strip()
        if (current.lstrip("0") if field == "vessel_code" else current) == wanted:
            return record
    return None


def load_orders() -> list[dict]:
    if not ORDERS_FILE.exists():
        return []
    return json.loads(ORDERS_FILE.read_text(encoding="utf-8"))


def save_orders(orders: list[dict]):
    ORDERS_FILE.write_text(json.dumps(orders, ensure_ascii=False, indent=2), encoding="utf-8")


@router.post("", status_code=201)
def create_order(order: Order):
    activity = find("activity_units.json", "activity_unit_code", order.activity_code)
    customer = find("customers.json", "customer_code_np_encore", order.customer_code)
    vessel = find("vessels.json", "vessel_code", order.vessel_code)
    destination = find("ship_to.json", "ship_to_code", order.destination_code)
    final_destination = find("ship_to.json", "ship_to_code", order.final_delivery_code or order.destination_code)
    agent = find("agents.json", "agent_code", order.agent_code)
    products = [find("products.json", "product_code", line.item_code) for line in order.lines]

    errors = [
        f"{field} '{value}' not found"
        for ok, field, value in [
            (activity, "activity_code", order.activity_code),
            (customer, "customer_code", order.customer_code),
            (vessel, "vessel_code", order.vessel_code),
            (destination, "destination_code", order.destination_code),
            (final_destination, "final_delivery_code", order.final_delivery_code),
            (agent or not order.agent_code, "agent_code", order.agent_code),
        ]
        if not ok
    ]
    errors += [f"lines[{index}].item_code '{line.item_code}' not found" for index, (line, product) in enumerate(zip(order.lines, products)) if not product]
    if errors:
        raise ApiError(422, errors)

    with LOCK:
        orders = load_orders()
        sequence = len(orders) + 1
        entry_no = f"{360000 + sequence:010d}"
        lines = [
            {
                **line.model_dump(),
                "detail_no": f"{index:02d}",
                "order_no": f"{sequence * 100 + index:09d}-01",
                "item_name": product.get("product_name"),
                "delivery_date": line.delivery_date or order.final_delivery_date,
                "arrangement_status": "未",
            }
            for index, (line, product) in enumerate(zip(order.lines, products), start=1)
        ]
        record = {
            **order.model_dump(exclude={"lines"}),
            "entry_no": entry_no,
            "activity_name": activity.get("activity_unit_name"),
            "customer_name": " ".join(part for part in [customer.get("company_name"), customer.get("branch_name")] if part),
            "currency_code": customer.get("currency_code"),
            "consumer_code": vessel.get("end_user_code"),
            "consumer_name": vessel.get("end_user_name"),
            "vessel_name": vessel.get("vessel_name_display"),
            "destination_name": destination.get("ship_to_name"),
            "delivery_address": destination.get("ship_to_address"),
            "delivery_phone": destination.get("ship_to_phone_no"),
            "final_delivery_code": final_destination.get("ship_to_code"),
            "final_delivery_name": final_destination.get("ship_to_name"),
            "agent_name": agent.get("agent_name") if agent else None,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "lines": lines,
        }
        orders.append(record)
        save_orders(orders)

    return {"entry_no": entry_no, "lines": [{"detail_no": line["detail_no"], "order_no": line["order_no"]} for line in lines]}


@router.get("")
def list_orders():
    return load_orders()


@router.get("/{entry_no}")
def get_order(entry_no: str):
    order = next((item for item in load_orders() if item["entry_no"] == entry_no), None)
    if order is None:
        raise ApiError(404, [f"entry_no '{entry_no}' not found"])
    return order
