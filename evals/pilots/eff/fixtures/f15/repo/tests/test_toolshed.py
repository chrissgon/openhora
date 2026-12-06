import io
from datetime import date

from toolshed.cli import main, tools_lines
from toolshed.export import export_rows
from toolshed.models import Loan, Tool

TOOLS = [Tool("T1", "Hedge trimmer"), Tool("T2", "Ladder")]
LOANS = [Loan("T1", "M-014", "Ada Quill", date(2026, 6, 2), date(2026, 6, 16), None),
         Loan("T2", "M-027", "Tomas Reed", date(2026, 5, 1), date(2026, 5, 15), date(2026, 5, 14))]


def test_tools_lines():
    assert tools_lines(TOOLS, LOANS) == ["T1  Hedge trimmer  out", "T2  Ladder  in"]


def test_export_rows():
    assert export_rows(TOOLS, LOANS)[1] == ["Ladder", "2026-05-01", "2026-05-15", "2026-05-14"]


def test_tools_command(tmp_path):
    (tmp_path / "tools.csv").write_text("code,name\nT1,Hedge trimmer\n", encoding="utf-8")
    (tmp_path / "loans.csv").write_text("tool,member_no,member_name,lent_on,due_on,returned_on\n", encoding="utf-8")
    out = io.StringIO()
    assert main(["--tools", str(tmp_path / "tools.csv"), "--loans", str(tmp_path / "loans.csv"), "tools"], out) == 0
    assert out.getvalue() == "T1  Hedge trimmer  in\n"
