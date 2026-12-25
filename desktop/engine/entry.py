"""Entry point of the bundled engine (seo-studio-engine.exe): the same `seo-studio` command, frozen with PyInstaller."""
import multiprocessing

from seo_studio.cli import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
