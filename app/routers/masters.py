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
}


def add_route(name: str, filename: str):
    def get_master(skip: int = Query(0, ge=0), limit: int = Query(1000, ge=1, le=5000)):
        return read_json(filename)[skip: skip + limit]

    router.add_api_route(f"/{name}", get_master, methods=["GET"], tags=[name], name=f"get_{name.replace('-', '_')}")


for _name, _file in MASTERS.items():
    add_route(_name, _file)
