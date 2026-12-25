"""Command-line entry point for Tomato Live."""

from tomato_live.app import main
from tomato_live.storage.database import migrate

__all__ = ["main", "migrate"]

if __name__ == "__main__":
    main()
