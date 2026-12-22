"""One command for every module: mte <module> [options]."""
import importlib
import sys

MODULES = {
    "fetch": ("mte_fetch.hf_fetch", "download openly licensed Parquet datasets"),
    "index": ("training_transformers.downloader", "download and filter the metadata index"),
    "combos": ("mte_combos.combos", "rank transformer settings for your GPU"),
}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in MODULES:
        print("usage: mte <module> [options]   (add --help for a module's options)")
        for name, (_, about) in MODULES.items():
            print(f"  {name:<8}{about}")
        return 0 if argv in ([], ["-h"], ["--help"]) else 2
    # Imported only when used, so combos runs without the download libraries.
    module = importlib.import_module(MODULES[argv[0]][0])
    saved = sys.argv
    sys.argv = [f"mte {argv[0]}", *argv[1:]]
    try:
        return module.main() or 0
    finally:
        sys.argv = saved


if __name__ == "__main__":
    sys.exit(main())
