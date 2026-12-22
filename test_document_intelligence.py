import unittest, tempfile
from pathlib import Path
from document_intelligence import *
from fidelity import audit, html_records, pdf_records
class Tests(unittest.TestCase):
    def test_invoice(self):
        r=run("invoice.html")
        self.assertEqual(r["status"],"VERIFIED")
        self.assertEqual(r["fields"]["total"]["value"],"USD 1,250.00")
        self.assertFalse(any("Portal" in s["text"] for s in r["spans"]))
    def test_conflict(self):
        r=run("agreement.txt")
        self.assertEqual(r["status"],"REVIEW")
        self.assertIsNone(r["fields"]["notice_period"]["value"])
    def test_judgment(self):
        r=run("source.html")
        self.assertEqual(r["document_type"],"judgment")
        self.assertEqual(r["fields"]["case_number"]["value"],"001")
    def test_pdf_evidence(self):
        r=run("source.pdf")
        self.assertTrue(all(s["page"] and s["bbox"] for s in r["spans"]))
        self.assertEqual(r["document_type"],"judgment")
    def test_empty_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"blank.pdf"
            with fitz.open() as doc: doc.new_page(); doc.save(p)
            self.assertEqual(run(p)["status"],"REVIEW")
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.txt"; p.write_text("Invoice No: INV-1\nTotal due: USD 1.00")
            self.assertEqual(run(p)["fields"]["date"]["status"],"review")
    def test_invented_evidence(self):
        span=Span("x","Invoice No: INV-1")
        fields,review=verify([span],{"invoice":{"status":"proposed","candidates":[{"span_id":"x","quote":"Invoice No: INV-1","value":"INV-2"}]}})
        self.assertIsNone(fields["invoice"]["value"])
        self.assertTrue(review)
    def test_unsupported(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.csv"; p.write_text("x")
            with self.assertRaises(ValueError): run(p)
    def test_fidelity(self):
        ground=json.loads(Path("expected.json").read_text())
        for actual in [html_records("source.html"),pdf_records("source.pdf")]:
            self.assertEqual(audit(ground,actual)["status"],"PASS")
        changed=[{**r} for r in ground]; changed[0]["text"]="other"
        self.assertEqual(audit(ground,changed)["status"],"REVIEW")
if __name__=="__main__": unittest.main()
