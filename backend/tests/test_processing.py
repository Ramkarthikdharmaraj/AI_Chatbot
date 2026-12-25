import io

from docx import Document as DocxDocument
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.services.processing import chunks, extract, validate_file


def test_pdf_address_is_searchable_content_with_correct_section_and_page():
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    plain = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}))
    bold = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica-Bold")}))
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):
        DictionaryObject({NameObject("/F1"): plain, NameObject("/F2"): bold})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F2 12 Tf 72 720 Td (2. Hospital overview) Tj "
                    b"0 -20 Td /F1 12 Tf (Location:) Tj "
                    b"0 -20 Td (24 Wellness Avenue, Mumbai 400053) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO(); writer.write(output)

    parts = chunks(extract(output.getvalue(), "pdf"), 1200, 150)
    assert len(parts) == 1
    assert "24 Wellness Avenue" in parts[0].text
    assert parts[0].section == "2. Hospital overview"
    assert parts[0].page_number == 1


def test_docx_tables_preserve_cell_text_and_heading():
    document = DocxDocument()
    document.add_heading("Admissions", level=1)
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Ward"
    table.cell(0, 1).text = "Hours"
    table.cell(1, 0).text = "General"
    table.cell(1, 1).text = "11 AM to 1 PM"
    output = io.BytesIO(); document.save(output)

    parts = extract(output.getvalue(), "docx")
    assert any("General | 11 AM to 1 PM" in part.text and part.section == "Admissions" for part in parts)


def test_markdown_preserves_heading_code_and_table():
    content = b"# API guide\n## Requests\n```python\nif ready:\n    send()\n```\n\n| Method | Status |\n| --- | --- |\n| GET | 200 |"
    assert validate_file("guide.markdown", content) == "md"
    parts = extract(content, "md")
    assert parts[-1].section == "API guide / Requests"
    assert "    send()" in parts[-1].text
    assert "| GET | 200 |" in parts[-1].text
