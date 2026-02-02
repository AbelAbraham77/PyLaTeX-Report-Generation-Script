"""
Engineering report generator using PyLaTeX.

Generates professional engineering PDF reports with vector-based plots using TikZ/pgfplots.
"""

import argparse
from datetime import date
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd
from pylatex import Command, Document, Figure, NoEscape, Package, Section, Subsection, Table, Tabular
from pylatex.utils import bold

PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"
OUTPUT_DIR = PROJECT_ROOT / "output"
BEAM_IMAGE = ASSETS_DIR / "Simply Supported Beam.png"


@dataclass(frozen=True)
class ReportMetadata:
    """High-level report metadata configurable from CLI."""

    title: str
    subtitle: str
    author: str
    institution: str
    project_name: str
    date_text: str


@dataclass(frozen=True)
class Units:
    """Units used in tables and plot labels."""

    x: str = "m"
    shear_force: str = "kN"
    bending_moment: str = "kN*m"


def validate_and_extract_force_data(
    df: pd.DataFrame,
) -> Tuple[List[float], List[float], List[float], List[str]]:
    """Validate and return x, shear_force, bending_moment with data-quality notes."""
    required_columns = ["x", "Shear force", "Bending Moment"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}. "
            f"Available columns: {list(df.columns)}"
        )

    numeric_df = df[required_columns].apply(pd.to_numeric, errors="coerce")
    invalid_mask = numeric_df.isna().any(axis=1)
    if invalid_mask.any():
        invalid_rows = (numeric_df[invalid_mask].index + 2).tolist()
        raise ValueError(
            f"Non-numeric or missing values found in Excel rows: {invalid_rows}. "
            "Please clean the input table before report generation."
        )

    x = numeric_df["x"].astype(float).tolist()
    shear_force = numeric_df["Shear force"].astype(float).tolist()
    bending_moment = numeric_df["Bending Moment"].astype(float).tolist()

    if len(x) < 2:
        raise ValueError("At least two rows are required to generate engineering plots.")

    x_diff = np.diff(x)
    if np.any(x_diff <= 0):
        raise ValueError("Column 'x' must be strictly increasing for valid beam diagrams.")

    quality_notes: List[str] = []
    sf_diff = np.abs(np.diff(shear_force))
    if sf_diff.size > 0:
        non_zero_sf_diff = sf_diff[sf_diff > 0]
        sf_baseline = np.median(non_zero_sf_diff) if non_zero_sf_diff.size else 0.0
        sf_threshold = (3.0 * sf_baseline) if sf_baseline > 0 else float("inf")
        abrupt_sf_idx = np.where(sf_diff > sf_threshold)[0]
        if abrupt_sf_idx.size > 0:
            positions = ", ".join(f"{x[idx + 1]:.2f} m" for idx in abrupt_sf_idx)
            quality_notes.append(
                f"Abrupt shear-force changes detected near: {positions}. "
                "These may indicate concentrated loads or data-entry issues."
            )

    return x, shear_force, bending_moment, quality_notes


def read_force_data(filepath: str) -> Tuple[List[float], List[float], List[float], List[str]]:
    """Read and validate force data from Excel."""
    try:
        df = pd.read_excel(filepath)
    except FileNotFoundError as exc:
        raise ValueError(f"Excel file not found: {filepath}") from exc
    except Exception as exc:
        raise ValueError(f"Error reading Excel file '{filepath}': {str(exc)}") from exc

    return validate_and_extract_force_data(df)


def create_document() -> Document:
    """Create PyLaTeX document with engineering-style layout."""
    doc = Document(documentclass="article", document_options=["12pt"])

    doc.packages.append(Package("geometry", options="margin=25mm"))
    for pkg in ["graphicx", "pgfplots", "tikz", "float"]:
        doc.packages.append(Package(pkg))
    doc.preamble.append(Command("pgfplotsset", "compat=newest"))

    doc.preamble.append(NoEscape(r"\setlength{\parskip}{6pt}"))
    doc.preamble.append(NoEscape(r"\setlength{\parindent}{0pt}"))
    doc.preamble.append(NoEscape(r"\renewcommand{\figurename}{Figure}"))
    doc.preamble.append(NoEscape(r"\renewcommand{\tablename}{Table}"))
    doc.preamble.append(NoEscape(r"\setlength{\abovecaptionskip}{8pt}"))
    doc.preamble.append(NoEscape(r"\setlength{\belowcaptionskip}{4pt}"))
    doc.preamble.append(NoEscape(r"\makeatletter"))
    doc.preamble.append(
        NoEscape(r"\renewcommand\section{\@startsection{section}{1}{0mm}{12pt}{6pt}{\Large\bfseries}}")
    )
    doc.preamble.append(
        NoEscape(r"\renewcommand\subsection{\@startsection{subsection}{2}{0mm}{10pt}{4pt}{\large\bfseries}}")
    )
    doc.preamble.append(NoEscape(r"\makeatother"))

    return doc


def add_title_page(
    doc: Document,
    title: str,
    subtitle: str,
    author: str,
    institution: str,
    project_name: str,
    date_text: str,
) -> None:
    """Add professional cover page with centered title and metadata block."""
    doc.append(NoEscape(r"\begin{titlepage}"))
    doc.append(NoEscape(r"\centering"))

    doc.append(NoEscape(r"\vspace*{2.5cm}"))
    doc.append(NoEscape(r"{\LARGE\bfseries " + title + r"\\[14pt]}"))
    doc.append(NoEscape(r"{\large " + subtitle + r"\\}"))
    doc.append(NoEscape(r"\vspace{36pt}"))

    doc.append(NoEscape(r"\begin{minipage}{0.7\textwidth}"))
    doc.append(NoEscape(r"\centering"))
    doc.append(NoEscape(r"\rule{0.68\textwidth}{0.5pt}\\[16pt]"))
    doc.append(NoEscape(r"{\normalsize \textbf{Author:}\ \ " + author + r"}\\[12pt]"))
    doc.append(NoEscape(r"{\normalsize \textbf{Program:}\ \ " + institution + r"}\\[12pt]"))
    doc.append(NoEscape(r"{\normalsize \textbf{Project:}\ \ " + project_name + r"}\\[6pt]"))
    doc.append(NoEscape(r"\rule{0.68\textwidth}{0.5pt}"))
    doc.append(NoEscape(r"\end{minipage}"))

    doc.append(NoEscape(r"\vfill"))
    doc.append(NoEscape(r"{\normalsize \textbf{Date}\quad " + date_text + r"}"))
    doc.append(NoEscape(r"\end{titlepage}"))


def add_table_of_contents_page(doc: Document) -> None:
    """Insert table-of-contents page."""
    doc.append(NoEscape(r"\tableofcontents"))
    doc.append(Command("clearpage"))


def latex_safe_path(path: Path) -> str:
    """Return a LaTeX-safe path string that tolerates spaces."""
    return r"\detokenize{" + path.resolve().as_posix() + "}"


def add_introduction(doc: Document, excel_path: Path) -> None:
    """Add introduction section with beam overview and data source."""
    with doc.create(Section("Introduction")):
        doc.append(
            "This report summarizes the structural response of a simply supported beam. "
            "Shear force and bending moment diagrams are presented to illustrate internal "
            "actions and support design checks."
        )

        with doc.create(Subsection("Beam Description")):
            doc.append(
                "The member is a simply supported beam with support reactions and externally "
                "applied loads. Internal force response is evaluated along the span to identify "
                "critical shear and bending actions."
            )
            doc.append(NoEscape(r"\par\vspace{8pt}"))
            if BEAM_IMAGE.exists():
                with doc.create(Figure(position="htbp")) as beam_fig:
                    beam_fig.append(NoEscape(r"\centering"))
                    beam_fig.append(
                        NoEscape(
                            r"\includegraphics[width=0.85\textwidth]{"
                            + latex_safe_path(BEAM_IMAGE)
                            + r"}"
                        )
                    )
                    beam_fig.add_caption("Simply supported beam configuration")
                    beam_fig.append(Command("label", "fig:beam"))
            else:
                doc.append("Beam image not found in assets. Figure is omitted.")

        with doc.create(Subsection("Data Source")):
            doc.append(
                "Force details are read from the provided Excel file using pandas. "
                f"The current input file is: {excel_path.name}. "
                "The same values are recreated in LaTeX tabular form and used to generate "
                "the vector SFD and BMD plots."
            )


def add_force_table(
    doc: Document,
    x: List[float],
    shear_force: List[float],
    bending_moment: List[float],
    quality_notes: List[str],
    units: Units,
) -> None:
    """Add centered force-data table."""
    with doc.create(Section("Input Data")):
        doc.append(
            "The dataset below lists positions along the beam with corresponding shear forces "
            "and bending moments used for plotting."
        )
        doc.append(NoEscape(r"\par\vspace{10pt}"))

        with doc.create(Table(position="htbp")) as table:
            table.append(NoEscape(r"\centering"))
            with doc.create(Tabular("ccc")) as tabular:
                tabular.add_hline()
                tabular.add_row(
                    [
                        bold(f"x ({units.x})"),
                        bold(f"Shear force ({units.shear_force})"),
                        bold(f"Bending moment ({units.bending_moment})"),
                    ]
                )
                tabular.add_hline()

                for x_val, sf_val, bm_val in zip(x, shear_force, bending_moment):
                    tabular.add_row([f"{x_val:.2f}", f"{sf_val:.2f}", f"{bm_val:.2f}"])

                tabular.add_hline()

            table.add_caption("Force and moment data along the beam")
            table.append(Command("label", "tab:forcedata"))

        if quality_notes:
            doc.append(NoEscape(r"\par\vspace{6pt}"))
            doc.append(bold("Data Quality Notes:"))
            for note in quality_notes:
                doc.append(NoEscape(r"\par- " + note))


def generate_tikz_coordinates(x: List[float], y: List[float]) -> str:
    """Convert x and y values to pgfplots coordinate string."""
    if len(x) != len(y):
        raise ValueError("x and y must have the same length")

    def _fmt(value: float) -> str:
        if not np.isfinite(value):
            raise ValueError("Coordinate values must be finite numbers")
        return f"{value:.6g}".replace("E", "e")

    coordinates = [f"({_fmt(xi)},{_fmt(yi)})" for xi, yi in zip(x, y)]
    return " ".join(coordinates)


def find_zero_crossings(x: List[float], y: List[float]) -> List[float]:
    """Locate exact and interpolated zero crossings."""
    zeros: List[float] = []
    for i in range(len(y)):
        if abs(y[i]) < 1e-10:
            zeros.append(x[i])
        elif i < len(y) - 1 and y[i] * y[i + 1] < 0:
            x_zero = x[i] + (x[i + 1] - x[i]) * (-y[i]) / (y[i + 1] - y[i])
            zeros.append(x_zero)
    return zeros


def add_analysis_section(
    doc: Document,
    x: List[float],
    shear_force: List[float],
    bending_moment: List[float],
    units: Units,
) -> None:
    """Add analysis section with SFD and BMD plots."""
    if len(x) != len(shear_force) or len(x) != len(bending_moment):
        raise ValueError("x, shear_force, and bending_moment must have the same length")

    sfd_coords = generate_tikz_coordinates(x, shear_force)
    bmd_coords = generate_tikz_coordinates(x, bending_moment)

    sf_zeros = find_zero_crossings(x, shear_force)
    bm_zeros = find_zero_crossings(x, bending_moment)
    sf_zero_coords = " ".join(f"({z:.6g},0)" for z in sf_zeros)
    bm_zero_coords = " ".join(f"({z:.6g},0)" for z in bm_zeros)

    sf_max = max(shear_force)
    sf_min = min(shear_force)
    x_sf_max = x[shear_force.index(sf_max)]
    x_sf_min = x[shear_force.index(sf_min)]

    bm_max = max(bending_moment)
    x_bm_max = x[bending_moment.index(bm_max)]
    bm_span = max(bending_moment) - min(bending_moment)

    with doc.create(Section("Analysis")):
        doc.append(
            "Shear force describes the internal transverse action, while bending moment captures "
            "the internal rotational demand that drives curvature. The diagrams below are "
            "drawn directly in pgfplots as vector graphics."
        )
        doc.append(NoEscape(r"\par\vspace{12pt}"))

        with doc.create(Figure(position="htbp")) as fig:
            fig.append(NoEscape(r"\centering"))

            sfd_code = r"\begin{tikzpicture}" + "\n"
            sfd_code += r"\begin{axis}[" + "\n"
            sfd_code += r"  width=0.80\textwidth," + "\n"
            sfd_code += r"  height=0.42\textwidth," + "\n"
            sfd_code += r"  grid=both," + "\n"
            sfd_code += r"  grid style={line width=0.1pt, draw=gray!20}," + "\n"
            sfd_code += r"  major grid style={line width=0.2pt, draw=gray!40}," + "\n"
            sfd_code += r"  xlabel={$x$ (" + units.x + r")}," + "\n"
            sfd_code += r"  ylabel={Shear Force (" + units.shear_force + r")}," + "\n"
            sfd_code += r"  axis lines=left," + "\n"
            sfd_code += r"  axis background/.style={fill=blue!2}," + "\n"
            sfd_code += r"  clip=false," + "\n"
            sfd_code += r"  enlarge y limits={abs=5}," + "\n"
            sfd_code += (
                r"  legend style={at={(1.03,0.50)}, anchor=west, draw=gray!30, fill=white, font=\footnotesize},"
                + "\n"
            )
            sfd_code += r"  title={Shear Force Diagram (SFD)}" + "\n"
            sfd_code += r"]" + "\n"
            sfd_code += r"\addplot[black, thin, dashed] coordinates {(" + f"{x[0]:.6g},0) ({x[-1]:.6g},0" + r")};" + "\n"
            sfd_code += r"\addlegendentry{Zero line}" + "\n"
            sfd_code += r"\addplot[line width=7pt, draw=blue!18] coordinates {" + sfd_coords + r"};" + "\n"
            sfd_code += r"\addlegendentry{Force contour band}" + "\n"
            sfd_code += r"\addplot[very thick, blue!75!black] coordinates {" + sfd_coords + r"};" + "\n"
            sfd_code += r"\addlegendentry{SFD curve}" + "\n"
            if sf_zero_coords:
                sfd_code += r"\addplot[only marks, mark=*, mark size=2.2pt, black] coordinates {" + sf_zero_coords + r"};" + "\n"
                sfd_code += r"\addlegendentry{Zero crossings}" + "\n"
            sfd_code += (
                r"\node[fill=white, draw=black, inner sep=1.6pt, font=\footnotesize] at (axis cs:"
                + f"{x_sf_max:.6g},{sf_max:.6g}"
                + r") {Max: "
                + f"{sf_max:.2f}"
                + f" {units.shear_force}"
                + r"};"
                + "\n"
            )
            sfd_code += (
                r"\node[fill=white, draw=black, inner sep=1.6pt, font=\footnotesize] at (axis cs:"
                + f"{x_sf_min:.6g},{sf_min:.6g}"
                + r") {Min: "
                + f"{sf_min:.2f}"
                + f" {units.shear_force}"
                + r"};"
                + "\n"
            )
            sfd_code += r"\end{axis}" + "\n"
            sfd_code += r"\end{tikzpicture}"
            fig.append(NoEscape(sfd_code))
            fig.add_caption("Shear Force Diagram with contour-style profile and side legend")
            fig.append(Command("label", "fig:sfd"))

        doc.append(NoEscape(r"\vspace{16pt}"))

        with doc.create(Figure(position="htbp")) as fig:
            fig.append(NoEscape(r"\centering"))

            bmd_code = r"\begin{tikzpicture}" + "\n"
            bmd_code += r"\begin{axis}[" + "\n"
            bmd_code += r"  width=0.80\textwidth," + "\n"
            bmd_code += r"  height=0.42\textwidth," + "\n"
            bmd_code += r"  grid=both," + "\n"
            bmd_code += r"  grid style={line width=0.1pt, draw=gray!20}," + "\n"
            bmd_code += r"  major grid style={line width=0.2pt, draw=gray!40}," + "\n"
            bmd_code += r"  xlabel={$x$ (" + units.x + r")}," + "\n"
            bmd_code += r"  ylabel={Bending Moment (" + units.bending_moment + r")}," + "\n"
            bmd_code += r"  axis lines=left," + "\n"
            bmd_code += r"  axis background/.style={fill=red!2}," + "\n"
            bmd_code += r"  clip=false," + "\n"
            bmd_code += r"  enlarge y limits={abs=10}," + "\n"
            bmd_code += (
                r"  legend style={at={(1.03,0.50)}, anchor=west, draw=gray!30, fill=white, font=\footnotesize},"
                + "\n"
            )
            bmd_code += r"  title={Bending Moment Diagram (BMD)}" + "\n"
            bmd_code += r"]" + "\n"
            bmd_code += r"\addplot[black, thin, dashed] coordinates {(" + f"{x[0]:.6g},0) ({x[-1]:.6g},0" + r")};" + "\n"
            bmd_code += r"\addlegendentry{Zero line}" + "\n"
            bmd_code += r"\addplot[line width=7pt, draw=red!18] coordinates {" + bmd_coords + r"};" + "\n"
            bmd_code += r"\addlegendentry{Moment contour band}" + "\n"
            bmd_code += r"\addplot[very thick, red!75!black] coordinates {" + bmd_coords + r"};" + "\n"
            bmd_code += r"\addlegendentry{BMD curve}" + "\n"
            if bm_zero_coords:
                bmd_code += r"\addplot[only marks, mark=square*, mark size=2.1pt, black] coordinates {" + bm_zero_coords + r"};" + "\n"
                bmd_code += r"\addlegendentry{Zero crossings}" + "\n"
            bmd_code += r"\addplot[only marks, mark=*, mark size=3pt, red!90!black] coordinates {(" + f"{x_bm_max:.6g},{bm_max:.6g}" + r")};" + "\n"
            bmd_code += (
                r"\node[fill=white, draw=black, inner sep=2pt, font=\footnotesize] at (axis cs:"
                + f"{x_bm_max:.6g},{(bm_max + bm_span * 0.10):.6g}"
                + r") {Max: "
                + f"{bm_max:.2f}"
                + f" {units.bending_moment}"
                + r"};"
                + "\n"
            )
            bmd_code += r"\end{axis}" + "\n"
            bmd_code += r"\end{tikzpicture}"
            fig.append(NoEscape(bmd_code))
            fig.add_caption("Bending Moment Diagram with contour-style profile and side legend")
            fig.append(Command("label", "fig:bmd"))


def add_summary_section(doc: Document) -> None:
    """Add conceptual summary section requested in the task."""
    with doc.create(Section("Summary of Shear Force and Bending Moment")):
        doc.append(
            "A Shear Force Diagram (SFD) is a simple plot that shows how much sideways internal "
            "force (shear) exists at each point along a beam under the applied loads."
        )
        doc.append(NoEscape(r"\par\vspace{6pt}"))
        doc.append(
            "A Bending Moment Diagram (BMD) shows how much internal bending (moment) the beam "
            "experiences at each point, indicating where the beam tends to bend the most."
        )


def cleanup_latex_artifacts(output_stem: Path) -> None:
    """Remove common LaTeX intermediate files while keeping PDF and .tex."""
    for suffix in [
        ".aux",
        ".fdb_latexmk",
        ".fls",
        ".log",
        ".out",
        ".synctex.gz",
        ".toc",
    ]:
        artifact = Path(f"{output_stem}{suffix}")
        if artifact.exists():
            artifact.unlink()


def main(argv: Optional[List[str]] = None) -> None:
    """Main execution function with CLI support."""
    parser = argparse.ArgumentParser(description="Generate engineering report with PyLaTeX")
    parser.add_argument(
        "--input",
        default=str(DATA_DIR / "Force Table.xlsx"),
        help="Path to Excel input file with columns: x, Shear force, Bending Moment",
    )
    parser.add_argument(
        "--output",
        default=str(OUTPUT_DIR / "engineering_report.pdf"),
        help="Path to output PDF report (e.g., output/report.pdf)",
    )
    parser.add_argument("--title", default="Beam Analysis Report", help="Main report title")
    parser.add_argument(
        "--subtitle",
        default="Shear Force and Bending Moment Evaluation of a Simply Supported Beam",
        help="Report subtitle",
    )
    parser.add_argument("--author", default="Engineering Analysis Team", help="Author name")
    parser.add_argument("--institution", default="Structural Engineering", help="Institution/program")
    parser.add_argument("--project-name", default="OSDAG Screening Assignment", help="Project name")
    parser.add_argument(
        "--report-date",
        default=date.today().strftime("%d %B %Y"),
        help="Date text shown on title page",
    )
    parser.add_argument("--x-unit", default="m", help="Unit label for position x")
    parser.add_argument("--shear-unit", default="kN", help="Unit label for shear force")
    parser.add_argument("--moment-unit", default="kN*m", help="Unit label for bending moment")
    parser.add_argument(
        "--clean-temp",
        action="store_true",
        help="Delete LaTeX intermediate files after PDF generation",
    )
    args = parser.parse_args(argv)

    excel_path = Path(args.input)
    if not excel_path.is_absolute():
        excel_path = PROJECT_ROOT / excel_path

    output_pdf = Path(args.output)
    if not output_pdf.is_absolute():
        output_pdf = PROJECT_ROOT / output_pdf

    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    output_stem = output_pdf.with_suffix("")

    metadata = ReportMetadata(
        title=args.title,
        subtitle=args.subtitle,
        author=args.author,
        institution=args.institution,
        project_name=args.project_name,
        date_text=args.report_date,
    )
    units = Units(x=args.x_unit, shear_force=args.shear_unit, bending_moment=args.moment_unit)

    doc = create_document()

    print("Generating PDF report...")
    add_title_page(
        doc,
        metadata.title,
        metadata.subtitle,
        metadata.author,
        metadata.institution,
        metadata.project_name,
        metadata.date_text,
    )
    add_table_of_contents_page(doc)
    add_introduction(doc, excel_path)
    doc.append(Command("clearpage"))

    x = shear_force = bending_moment = quality_notes = None
    if excel_path.exists():
        x, shear_force, bending_moment, quality_notes = read_force_data(str(excel_path))
        print(f"Loaded data from {excel_path.name}")
        if quality_notes:
            print("Data quality notes:")
            for note in quality_notes:
                print(f" - {note}")
    else:
        print("No Excel file with data found")

    if (
        x is not None
        and shear_force is not None
        and bending_moment is not None
        and quality_notes is not None
    ):
        add_force_table(doc, x, shear_force, bending_moment, quality_notes, units)
        doc.append(Command("clearpage"))
        add_analysis_section(doc, x, shear_force, bending_moment, units)
        doc.append(Command("clearpage"))
        add_summary_section(doc)
    else:
        with doc.create(Section("Input Data")):
            doc.append("No Excel file with data found. Analysis tables and plots are omitted.")

    doc.generate_pdf(str(output_stem), clean_tex=False)
    if args.clean_temp:
        cleanup_latex_artifacts(output_stem)
    print(f"PDF generated successfully: {output_pdf}")


if __name__ == "__main__":
    main()
