from io import BytesIO
from pathlib import Path

from docx import Document
from streamlit.testing.v1 import AppTest


def test_csv_upload_renders_holders_and_preserves_list_edits():
    template = BytesIO()
    document = Document()
    document.add_paragraph("Certificate for [NAME]")
    document.save(template)

    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run()
    app.file_uploader[0].upload("template.docx", template.getvalue()).run()
    app.radio(key="data_input_mode").set_value("CSV Upload (backup)").run()

    app.file_uploader(key="csv_uploader").upload(
        "people.csv",
        b"15,,Example,Jan,,1990-02-14\n16,,Example,Marie,,1991-03-15\n",
        "text/csv",
    ).run()

    assert not app.exception
    assert [heading.value for heading in app.subheader][-3:] == [
        "3. Certificate Holders List",
        "4. Generate Certificates",
        "5. Download",
    ]
    assert app.session_state["starting_counter"] == 15

    app.button(key="del_0").click().run()
    assert [person["name"] for person in app.session_state["people_list"]] == [
        "Marie Example"
    ]

    clear_button = next(button for button in app.button if "Clear People List" in button.label)
    clear_button.click().run()
    assert app.session_state["people_list"] == []

    app.file_uploader(key="csv_uploader").upload(
        "people.csv", b"42,,Example,Petr,,1992-04-16\n", "text/csv"
    ).run()

    assert not app.exception
    assert [person["name"] for person in app.session_state["people_list"]] == [
        "Petr Example"
    ]
    assert app.session_state["starting_counter"] == 42
