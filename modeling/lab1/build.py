"""Recalculate variant 11 and compile its PDF using the current Python."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(command, build_dir, log_name):
    completed = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, encoding="utf-8",
                               errors="replace")
    log = build_dir / log_name
    log.write_text(completed.stdout, encoding="utf-8")
    if completed.returncode:
        print(completed.stdout[-5000:])
        error_log = ROOT / "build_error.log"
        shutil.copy2(log, error_log)
        raise SystemExit(f"Command failed; see {error_log}")


def main():
    latex = shutil.which("pdflatex")
    if latex is None:
        raise SystemExit("Install MiKTeX or TeX Live and add pdflatex to PATH.")
    # An old root-level TOC can shadow the fresh one in the build directory.
    for extension in (".aux", ".log", ".out", ".toc"):
        (ROOT / f"report_variant11{extension}").unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=ROOT) as temporary:
        build_dir = Path(temporary).resolve()
        if build_dir.parent != ROOT:
            raise RuntimeError("Build directory must stay inside the lab directory")
        run([sys.executable, "-B", "-X", "utf8", "analyze.py"],
            build_dir, "build_analysis.log")
        print("Calculations and figures: OK")
        for stage in (1, 2):
            run([latex, "-interaction=nonstopmode", "-halt-on-error",
                 f"-output-directory={build_dir}", "report_variant11.tex"],
                build_dir, f"build_latex{stage}.log")
        shutil.copy2(build_dir / "report_variant11.pdf", ROOT / "report_variant11.pdf")
    print("PDF: " + str(ROOT / "report_variant11.pdf"))


if __name__ == "__main__":
    main()
