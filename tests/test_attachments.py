import base64, io, sys, unittest, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from attachments import prepare
def item(name,raw): return {"name":name,"base64":base64.b64encode(raw).decode()}
class AttachmentTests(unittest.TestCase):
    def test_text(self):
        texts,images,names=prepare([item("hola.txt","árbol".encode())])
        self.assertIn("árbol",texts[0]);self.assertEqual(images,[]);self.assertEqual(names,["hola.txt"])
    def test_image(self):
        _,images,_=prepare([item("captura.png",b"\x89PNG\r\n\x1a\n"+b"test")])
        self.assertTrue(images[0]["image_url"]["url"].startswith("data:image/png;base64,"))
    def test_mismatch(self):
        with self.assertRaises(ValueError):prepare([item("foto.jpg",b"not an image")])
    def test_docx(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr("word/document.xml","<document><t>Hola</t></document>")
        self.assertIn("Hola",prepare([item("doc.docx",buf.getvalue())])[0][0])
    def test_traversal_name(self):
        with self.assertRaises(ValueError):prepare([item("../file.txt",b"test")])
    def test_installed_pdf_dependency(self):
        try:from pypdf import PdfWriter
        except ImportError:self.skipTest("Optional PDF dependency not installed")
        buf=io.BytesIO()
        writer=PdfWriter()
        writer.add_blank_page(width=100,height=100)
        writer.write(buf)
        with self.assertRaisesRegex(ValueError,"PDF sin texto"):
            prepare([item("blank.pdf",buf.getvalue())])
    def test_limit(self):
        with self.assertRaises(ValueError):prepare([item("a.txt",b"1")]*7)
if __name__=="__main__":unittest.main()
