"""Render the five editable architecture diagrams locally with PlantUML."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import pymupdf

DIAGRAM_DIR = Path(__file__).resolve().parents[1] / "coursework" / "diagrams"
DIAGRAMS = (
    "04_c1_context",
    "04_c2_containers",
    "04_c3_api_components",
    "04_uml_classes",
    "04_uml_moderation_sequence",
)


def build(jar: Path) -> None:
    if not jar.is_file():
        raise FileNotFoundError(jar)
    with TemporaryDirectory(prefix="sad-plantuml-") as temp:
        subprocess.run(
            [
                "java", "-jar", str(jar.resolve()), "-failfast2", "-charset", "UTF-8",
                "-tsvg", "-o", temp,
                *(str(DIAGRAM_DIR / (name + ".puml")) for name in DIAGRAMS),
            ],
            check=True,
        )
        for name in DIAGRAMS:
            svg = Path(temp) / (name + ".svg")
            with pymupdf.open(svg) as vector:
                pdf_bytes = vector.convert_to_pdf()
            (DIAGRAM_DIR / (name + ".pdf")).write_bytes(pdf_bytes)
            with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
                page = pdf[0]
                scale = 2000 / max(page.rect.width, page.rect.height)
                page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(
                    DIAGRAM_DIR / (name + ".png")
                )
                print(f"{name}: {page.rect.width:.0f} × {page.rect.height:.0f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path, help="Local PlantUML JAR")
    build(parser.parse_args().jar)
