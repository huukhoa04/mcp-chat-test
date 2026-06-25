"""Initial seed: sample products and example MCP functions."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models import McpFunction, Product
from src.interfaces.base_seed import BaseSeed

# --------------------------------------------------------------------------- #
# Products
# --------------------------------------------------------------------------- #
PRODUCTS = [
    ("Mechanical Keyboard", "peripherals", 89.99, 25),
    ("Wireless Mouse", "peripherals", 39.50, 120),
    ('27" 4K Monitor', "displays", 329.00, 14),
    ("USB-C Hub", "accessories", 24.99, 0),
    ("Noise-cancelling Headphones", "audio", 199.00, 8),
    ("Webcam HD 1080p", "peripherals", 59.99, 0),
    ("Laptop Stand", "accessories", 34.00, 42),
    ("HDMI 2.1 Cable", "accessories", 12.50, 200),
    ("Gaming Headset", "audio", 79.99, 31),
    ('32" Ultrawide Monitor', "displays", 549.00, 5),
    ("Ergonomic Chair", "furniture", 399.00, 3),
    ("Standing Desk", "furniture", 649.00, 0),
    ("Desk Lamp LED", "lighting", 44.99, 17),
    ("USB Microphone", "audio", 119.00, 9),
    ("Portable SSD 1TB", "storage", 89.99, 0),
]

# --------------------------------------------------------------------------- #
# Example MCP functions
# --------------------------------------------------------------------------- #
MCP_FUNCTIONS = [
    {
        "name": "out_of_stock",
        "description": "List all products that are currently out of stock (stock = 0).",
        "parameters": {"type": "object", "properties": {}},
        "response_type": "table",
        "chart_type": None,
        "code": (
            "rows = db.scalars(select(Product).where(Product.stock == 0)).all()\n"
            "return [{'name': p.name, 'category': p.category, 'price': p.price} for p in rows]"
        ),
    },
    {
        "name": "avg_price_by_category",
        "description": "Return the average price per product category, sorted by category name.",
        "parameters": {"type": "object", "properties": {}},
        "response_type": "chart",
        "chart_type": "bar",
        "code": (
            "rows = db.scalars(select(Product)).all()\n"
            "totals = {}\n"
            "counts = {}\n"
            "for p in rows:\n"
            "    totals[p.category] = totals.get(p.category, 0.0) + p.price\n"
            "    counts[p.category] = counts.get(p.category, 0) + 1\n"
            "return [\n"
            "    {'category': c, 'avg_price': round(totals[c] / counts[c], 2)}\n"
            "    for c in sorted(totals)\n"
            "]"
        ),
    },
    {
        "name": "search_products",
        "description": "Search products by name substring (case-insensitive).",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Substring to search for in the product name.",
                }
            },
            "required": ["query"],
        },
        "response_type": "table",
        "chart_type": None,
        "code": (
            "q = str(args.get('query', '')).lower()\n"
            "rows = db.scalars(select(Product)).all()\n"
            "matches = [p for p in rows if q in p.name.lower()]\n"
            "return [{'id': p.id, 'name': p.name, 'category': p.category, 'price': p.price, 'stock': p.stock} for p in matches]"
        ),
    },
    {
        "name": "products_by_category",
        "description": "List all products in a specific category.",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "Category name, e.g. 'audio', 'peripherals', 'displays', 'accessories', 'furniture', 'lighting', 'storage'.",
                }
            },
            "required": ["category"],
        },
        "response_type": "table",
        "chart_type": None,
        "code": (
            "cat = args.get('category', '')\n"
            "rows = db.scalars(select(Product).where(Product.category == cat)).all()\n"
            "return [{'name': p.name, 'price': p.price, 'stock': p.stock} for p in rows]"
        ),
    },
    {
        "name": "low_stock_alert",
        "description": "List products whose stock is below a given threshold (default 10).",
        "parameters": {
            "type": "object",
            "properties": {
                "threshold": {
                    "type": "integer",
                    "description": "Stock level below which a product is considered low-stock. Defaults to 10.",
                }
            },
        },
        "response_type": "chart",
        "chart_type": "bar",
        "code": (
            "threshold = int(args.get('threshold', 10))\n"
            "rows = db.scalars(select(Product).where(Product.stock < threshold)).all()\n"
            "return [\n"
            "    {'name': p.name, 'category': p.category, 'stock': p.stock, 'price': p.price}\n"
            "    for p in sorted(rows, key=lambda p: p.stock)\n"
            "]"
        ),
    },
    {
        "name": "price_range",
        "description": "Find products whose price falls between min_price and max_price.",
        "parameters": {
            "type": "object",
            "properties": {
                "min_price": {"type": "number", "description": "Minimum price (inclusive)."},
                "max_price": {"type": "number", "description": "Maximum price (inclusive)."},
            },
            "required": ["min_price", "max_price"],
        },
        "response_type": "table",
        "chart_type": None,
        "code": (
            "lo = float(args.get('min_price', 0))\n"
            "hi = float(args.get('max_price', 9999))\n"
            "rows = db.scalars(\n"
            "    select(Product).where(Product.price >= lo, Product.price <= hi)\n"
            "    .order_by(Product.price)\n"
            ").all()\n"
            "return [{'name': p.name, 'price': p.price, 'stock': p.stock} for p in rows]"
        ),
    },
]


class InitSeed(BaseSeed):
    version = "001_init_seed"

    def run(self, db: Session) -> None:
        self._seed_products(db)
        self._seed_mcp_functions(db)

    @staticmethod
    def _seed_products(db: Session) -> None:
        existing = {p.name for p in db.scalars(select(Product)).all()}
        new_products = [
            Product(name=n, category=c, price=p, stock=s)
            for n, c, p, s in PRODUCTS
            if n not in existing
        ]
        if new_products:
            db.add_all(new_products)
            db.flush()

    @staticmethod
    def _seed_mcp_functions(db: Session) -> None:
        existing = {f.name for f in db.scalars(select(McpFunction)).all()}
        new_funcs = [
            McpFunction(
                name=fn["name"],
                description=fn["description"],
                parameters=json.dumps(fn["parameters"]),
                code=fn["code"],
                enabled=True,
                response_type=fn["response_type"],
                chart_type=fn["chart_type"],
            )
            for fn in MCP_FUNCTIONS
            if fn["name"] not in existing
        ]
        if new_funcs:
            db.add_all(new_funcs)
            db.flush()
