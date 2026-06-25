"""System introspection endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from src.db.models import MODEL_CONTEXT

router = APIRouter(prefix="/api/system", tags=["system"])

# SQLAlchemy type-object → JSON-schema scalar name
_SA_TYPE_MAP: dict[str, str] = {
    "INTEGER": "integer",
    "BIGINT": "integer",
    "SMALLINT": "integer",
    "FLOAT": "number",
    "REAL": "number",
    "NUMERIC": "number",
    "DECIMAL": "number",
    "BOOLEAN": "boolean",
    "BOOL": "boolean",
    "VARCHAR": "string",
    "CHAR": "string",
    "TEXT": "string",
    "STRING": "string",
    "DATETIME": "string",
    "DATE": "string",
    "TIME": "string",
    "JSON": "object",
}


def _col_type(col) -> str:
    type_name = type(col.type).__name__.upper()
    return _SA_TYPE_MAP.get(type_name, "string")


@router.get("/schema")
def get_schema() -> dict:
    """Return queryable model schemas available inside dynamic tool code.

    Each entry describes a SQLAlchemy model from ``MODEL_CONTEXT``: its table
    name, every column name with its JSON-schema type and whether it is the
    primary key.  The UI uses this to show an inline reference panel so users
    know what they can query without reading the source code.
    """
    models = []
    for alias, cls in MODEL_CONTEXT.items():
        table = cls.__table__
        columns = [
            {
                "name": col.name,
                "type": _col_type(col),
                "primary_key": col.primary_key,
                "nullable": col.nullable,
                "foreign_key": bool(col.foreign_keys),
            }
            for col in table.columns
        ]
        models.append({
            "alias": alias,          # name available in tool code, e.g. "Product"
            "table": table.name,     # actual DB table name, e.g. "products"
            "columns": columns,
        })

    return {"models": models}
