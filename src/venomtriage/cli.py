"""CLI entry point."""

from venomtriage import __version__


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--version":
        print(f"venomtriage {__version__}")
        sys.exit(0)
    print("Usage: venomtriage [--version] <command>")
    sys.exit(1)


if __name__ == "__main__":
    main()
