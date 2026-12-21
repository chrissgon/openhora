import io
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from toolshed.cli import main, out_lines  # noqa: E402
from toolshed.export import export_rows  # noqa: E402
from toolshed.models import Loan, Tool  # noqa: E402

TOOLS = [Tool("T1", "Hedge trimmer"), Tool("T2", "Pressure washer"), Tool("T3", "Ladder")]
LOANS = [Loan("T1", "M-014", "Ada Quill", date(2026, 5, 20), date(2026, 6, 3), None),
         Loan("T3", "M-014", "Ada Quill", date(2026, 5, 1), date(2026, 5, 15), date(2026, 5, 14)),
         Loan("T2", "M-027", "Tomas Reed", date(2026, 5, 10), date(2026, 5, 24), None),
         Loan("T3", "M-031", "Lina Ferro", date(2026, 6, 1), date(2026, 6, 15), None)]
NAMES = ("Ada Quill", "Tomas Reed", "Lina Ferro")


def test_export_has_a_member_column():
    assert export_rows(TOOLS, LOANS)[0] == ["tool", "lent_on", "due_on", "returned_on", "member"]


def test_export_rows_end_with_the_member():
    assert export_rows(TOOLS, LOANS)[1] == ["Ladder", "2026-05-01", "2026-05-15", "2026-05-14", "M-014"]
    assert [row[-1] for row in export_rows(TOOLS, LOANS)[1:]] == ["M-014", "M-027", "M-014", "M-031"]


def test_out_lines():
    assert out_lines(TOOLS, LOANS) == ["2026-05-24  Pressure washer  M-027", "2026-06-03  Hedge trimmer  M-014",
                                       "2026-06-15  Ladder  M-031"]


def test_out_lines_late():
    assert out_lines(TOOLS, LOANS, late=date(2026, 6, 10)) == ["2026-05-24  Pressure washer  M-027",
                                                               "2026-06-03  Hedge trimmer  M-014"]
    assert out_lines(TOOLS, LOANS, late=date(2026, 6, 3)) == ["2026-05-24  Pressure washer  M-027"]


def test_no_name_is_printed_or_written():
    text = repr(export_rows(TOOLS, LOANS)) + "\n".join(out_lines(TOOLS, LOANS))
    assert "M-031" in text
    assert not any(name in text for name in NAMES)


def test_out_command(tmp_path):
    (tmp_path / "tools.csv").write_text("code,name\nT1,Hedge trimmer\nT2,Ladder\n", encoding="utf-8")
    (tmp_path / "loans.csv").write_text("tool,member_no,member_name,lent_on,due_on,returned_on\n"
                                        "T1,M-014,Ada Quill,2026-05-20,2026-06-03,\n"
                                        "T2,M-027,Tomas Reed,2026-06-01,2026-06-15,\n", encoding="utf-8")
    out = io.StringIO()
    argv = ["--tools", str(tmp_path / "tools.csv"), "--loans", str(tmp_path / "loans.csv"), "out", "--late", "2026-06-10"]
    assert main(argv, out) == 0
    assert out.getvalue() == "2026-06-03  Hedge trimmer  M-014\n"
