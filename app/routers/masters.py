import re
import unicodedata

from fastapi import APIRouter, Depends, Query

from ..security import require_api_key
from ..store import read_json

router = APIRouter(dependencies=[Depends(require_api_key)])

MASTERS = {
    "customers": "customers.json",
    "vessels": "vessels.json",
    "ship-to": "ship_to.json",
    "products": "products.json",
    "activity-units": "activity_units.json",
    "agents": "agents.json",
    "ls": "ls.json",
    "order-history": "order_history.json",
}


def add_route(name: str, filename: str):
    def get_master(skip: int = Query(0, ge=0), limit: int = Query(1000, ge=1, le=5000)):
        return read_json(filename)[skip: skip + limit]

    router.add_api_route(f"/{name}", get_master, methods=["GET"], tags=[name], name=f"get_{name.replace('-', '_')}")


LEGAL_FORMS = re.compile(r"株式会社|有限会社|\(株\)|\(有\)|㈱|㈲|\s")


def normalize(value: str | None) -> str:
    text = unicodedata.normalize("NFKC", value or "")
    return "" if "空欄" in text or "未取得" in text else LEGAL_FORMS.sub("", text)


def similar(a: str, b: str) -> bool:
    return len(a) >= 2 and len(b) >= 2 and (a in b or b in a)


@router.get("/customers", tags=["customers"], name="get_customers")
def get_customers(
    skip: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=5000),
    company_name: str | None = None,
    ship_to_name: str | None = None,
):
    customers = read_json("customers.json")
    if not company_name and not ship_to_name:
        return customers[skip: skip + limit]
    company = normalize(company_name)
    named = [c for c in customers if similar(company, normalize(c.get("company_name")))] if company else []
    ship_to = normalize(ship_to_name)
    codes = {h["customer_code"] for h in read_json("order_history.json") if ship_to and similar(ship_to, normalize(h.get("ship_to_name")))}
    pool = named or customers
    past = [c for c in pool if c.get("customer_code_np_encore") in codes]
    return past or named or customers


HIRAGANA = {c: c + 0x60 for c in range(0x3041, 0x3097)}
SMALL_KANA = str.maketrans("ァィゥェォッャュョヮ", "アイウエオツヤユヨワ")


def kana_key(value: str | None) -> str:
    text = unicodedata.normalize("NFKC", value or "").upper()
    text = unicodedata.normalize("NFD", text.translate(HIRAGANA).translate(SMALL_KANA))
    return re.sub(r"[\s゙゚゛゜ﾞﾟ]", "", text)


def bigrams(text: str) -> set[str]:
    return {text[i: i + 2] for i in range(len(text) - 1)}


@router.get("/products", tags=["products"], name="get_products")
def get_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=5000),
    product_name: str | None = None,
    top: int = Query(20, ge=1, le=200),
):
    products = read_json("products.json")
    query = bigrams(kana_key(product_name))
    if not query:
        return products[skip: skip + limit]
    scored = [(len(query & bigrams(kana_key(p.get("product_name")))) / len(query), p) for p in products]
    ranked = sorted((s for s in scored if s[0] > 0), key=lambda s: s[0], reverse=True)
    return [p for _, p in ranked[:top]]


for _name, _file in MASTERS.items():
    if _name not in ("customers", "products"):
        add_route(_name, _file)
