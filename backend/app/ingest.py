"""CLI helper to (re)index HR/IT policy documents into pgvector."""

import argparse
import logging

from app.rag import ingest_policies


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Ingest HR/IT markdown policies into pgvector.")
    parser.add_argument("--force", action="store_true", help="Clear and re-index all chunks.")
    args = parser.parse_args()
    result = ingest_policies(force=args.force)
    print(result)


if __name__ == "__main__":
    main()
