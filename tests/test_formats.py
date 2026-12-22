import io, pytest
from docx import Document
from pypdf import PdfWriter
from backend.app.ingestion import chunks


def test_parsing():
    assert [x["text"] for x in chunks("a.txt", b"a b c d e", 3, 1)] == [
        "a b c",
        "c d e",
    ]
    assert chunks("a.csv", b"item,count\nbook,3")[0]["text"] == "item: book | count: 3"
    f = io.BytesIO()
    d = Document()
    d.add_paragraph("Policy")
    d.save(f)
    assert chunks("x.docx", f.getvalue())[0]["location"] == "paragraph 1"
    p = PdfWriter()
    p.add_blank_page(100, 100)
    f = io.BytesIO()
    p.write(f)
    with pytest.raises(ValueError, match="OCR"):
        chunks("a.pdf", f.getvalue())
    with pytest.raises(ValueError):
        chunks("a.exe", b"abc")


def test_pdf_page_numbers():
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

    writer = PdfWriter()
    for word in ("First", "Second"):
        page = writer.add_blank_page(300, 300)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 50 Td ({word}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = io.BytesIO()
    writer.write(buffer)
    assert chunks("doc.pdf", buffer.getvalue())[1] == dict(
        text="Second", location="page 2"
    )
