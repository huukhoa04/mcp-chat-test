"""Dev entrypoint: `uv run main.py` (or `python main.py`)."""

import uvicorn


def main() -> None:
    uvicorn.run("src.app:app", host="127.0.0.1", port=8001, reload=True)


if __name__ == "__main__":
    main()
