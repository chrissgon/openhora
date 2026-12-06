from brightwick.emails import reminder_email
from brightwick.web import handle
from sample import make_data_dir


def test_reminder_text(tmp_path):
    data_dir = make_data_dir(tmp_path)
    text = reminder_email(data_dir, 2)
    assert "To: ines.moreau@mail.example" in text
    assert "Subject: Reminder: invoice 2 is due on 2027-05-01" in text
    assert "invoice 2 for 38.50 is due on 2027-05-01" in text


def test_teacher_invoice_list(tmp_path):
    data_dir = make_data_dir(tmp_path)
    status, body = handle(data_dir, "/teacher/invoices", {})
    assert status == 200 and body.decode("utf-8").splitlines()[0] == "1  Lindqvist"


def test_unknown_route(tmp_path):
    data_dir = make_data_dir(tmp_path)
    assert handle(data_dir, "/nowhere", {}) == (404, b"")
