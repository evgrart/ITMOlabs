"""Compile the study guide without recalculating or changing the lab report."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build" / "theory"
NAME = "theory_lab2_variant11_12_09"


def main():
    latex = shutil.which("pdflatex")
    if latex is None:
        raise SystemExit("pdflatex not found in PATH")
    BUILD.mkdir(parents=True, exist_ok=True)
    for stage in (1, 2, 3):
        result = subprocess.run(
            [latex, "-interaction=nonstopmode", "-halt-on-error",
             f"-output-directory={BUILD}", NAME + ".tex"],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = result.stdout.decode("utf-8", errors="replace")
        (BUILD / f"latex{stage}.log").write_text(log, encoding="utf-8")
        if result.returncode:
            print(log[-7000:])
            raise SystemExit(result.returncode)
        rerun = any(term in log for term in (
            "Rerun to get", "Label(s) may have changed", "Rerun LaTeX"))
        if stage >= 2 and not rerun:
            break
    shutil.copy2(BUILD / (NAME + ".pdf"), ROOT / (NAME + ".pdf"))
    for line in log.splitlines():
        if any(key in line for key in ("Warning", "Overfull", "Output written", "undefined")):
            print(line)
    print("PDF:", ROOT / (NAME + ".pdf"))


if __name__ == "__main__":
    main()
