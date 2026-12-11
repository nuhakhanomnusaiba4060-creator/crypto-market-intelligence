
"""Create the initial Crypto Market Intelligence project structure."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PYTHON_PACKAGES = [
    "app",
    "app/dashboard",
    "app/pages",
    "src",
    "src/collectors",
    "src/providers",
    "src/normalization",
    "src/validation",
    "src/database",
    "src/research",
    "src/research/stablecoin",
    "src/research/btc_eth",
    "src/research/defi",
    "src/research/exchange",
    "src/research/macro",
    "src/research/etf",
    "src/research/regulation",
    "src/research/pqc",
    "src/research/crime",
    "src/research/cycle",
    "src/research/cbbi",
    "src/research/psychology",
    "src/research/news",
    "src/risk_engine",
    "src/signal_engine",
    "src/reporting",
    "src/telegram",
    "src/utils",
    "config",
    "tests",
    "scripts",
]

OTHER_DIRECTORIES = [
    "migrations",
    ".github/workflows",
]

def main() -> None:
    created_directories = 0
    created_files = 0

    for relative_path in PYTHON_PACKAGES + OTHER_DIRECTORIES:
        directory = ROOT / relative_path

        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
            created_directories += 1

        if relative_path in PYTHON_PACKAGES:
            init_file = directory / "__init__.py"

            if not init_file.exists():
                init_file.write_text(
                    '"""Package for Crypto Market Intelligence."""\n',
                    encoding="utf-8",
                )
                created_files += 1
        else:
            keep_file = directory / ".gitkeep"

            if not any(directory.iterdir()):
                keep_file.touch()
                created_files += 1

    print("Project structure bootstrap completed.")
    print(f"Directories created: {created_directories}")
    print(f"Files created: {created_files}")
    print("Existing files were preserved.")


if __name__ == "__main__":
    main()
