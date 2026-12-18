"""Builds the Purchase Order as a real .docx using the same pad.pdf artwork as
the on-screen/PDF version: header + footer images live in the Word page
header/footer (so they repeat on every page), the signature stamp sits above
the Authorised Signature line."""
import io
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

GREETING = ("I hope this finds you well. As per our agreed terms, please find attached "
            "our new purchase order for the requested goods.")
# Keep in sync with PO_TERMS in static/app.js.
TERMS = [
    "1) Payment Terms: Payment shall be made within 10 (ten) days following successful delivery.",
    "2) Quality Assurance & Rejection: The quality of the stone chips must meet required standards. If rejected at the unloading point due to poor quality or size mixing, the supplier must take back the rejected material and bear all associated costs and liabilities.",
    "3) Delivery Schedule: Delivery must be completed strictly within the agreed timeframe.",
    "4) Size Consistency: Stone chips must be delivered in specified sizes without any mixing of different sizes.",
    "5) Measurement & Quantity Verification: The final quantity of stone chips will be determined strictly by the scale or CFT measurement at the unloading point. This measurement shall be considered final and binding, and the supplier cannot raise any objections or disputes regarding the recorded quantity.",
]
PAGE_W = 8.5  # inches, US Letter like the pad


def _run(par, text, bold=False, size=10, color=None):
    r = par.add_run(text)
    r.bold = bold
    r.font.size = Pt(size)
    r.font.name = "Calibri"
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    return r


def _para(container, text="", bold=False, size=10, align=None, after=4, color=None):
    p = container.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(0)
    if align:
        p.alignment = align
    if text:
        _run(p, text, bold, size, color)
    return p


def build_po_docx(data, static_dir):
    img = lambda n: os.path.join(static_dir, n)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(PAGE_W), Inches(11)
    sec.left_margin = sec.right_margin = Inches(0.8)
    sec.top_margin, sec.bottom_margin = Inches(1.7), Inches(0.9)
    sec.header_distance = sec.footer_distance = Inches(0)

    # Full-bleed artwork: header/footer paragraphs have no indent, so pull them
    # out to the page edges with a negative indent equal to the side margin.
    for part, name in ((sec.header, "po_pad_header.png"), (sec.footer, "po_pad_footer.png")):
        p = part.paragraphs[0]
        p.paragraph_format.left_indent = Inches(-0.8)
        p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(0)
        p.add_run().add_picture(img(name), width=Inches(PAGE_W))

    meta = doc.add_table(rows=1, cols=2)
    meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    left, right = meta.rows[0].cells
    left.paragraphs[0].text = ""
    _run(left.paragraphs[0], "TO (SUPPLIER):", True, 8, "64748B")
    _para(left, data.get("supplier_name") or "-", True, 13, after=0)
    if data.get("mobile_number"):
        _para(left, f"Phone: {data['mobile_number']}", size=9, after=0)
    if data.get("delivery_address"):
        _para(left, f"Delivery: {data['delivery_address']}", size=9, after=0)
    right.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(right.paragraphs[0], "PURCHASE ORDER", True, 13, "4338CA")
    for label, val in (("PO No: ", data.get("purchase_order_no")), ("Date: ", data.get("po_date"))):
        p = _para(right, align=WD_ALIGN_PARAGRAPH.RIGHT, after=0)
        _run(p, label, size=9)
        _run(p, val or "-", True, 9)

    _para(doc, "", after=2)
    _para(doc, GREETING, size=10, after=8)

    items = data.get("items") or []
    t = doc.add_table(rows=1, cols=6)
    t.style = "Table Grid"
    for c, h in zip(t.rows[0].cells, ("SL", "DESCRIPTION", "SIZE", "QTY", "UNIT PRICE", "AMOUNT (BDT)")):
        c.paragraphs[0].text = ""
        _run(c.paragraphs[0], h, True, 9)
    for i, it in enumerate(items, 1):
        qty, price = float(it.get("quantity") or 0), float(it.get("unit_price") or 0)
        cells = t.add_row().cells
        for c, v, b in zip(cells, (str(i), it.get("product_type") or "-", it.get("size") or "-",
                                    f"{qty:g}", f"{price:.2f}", f"{qty * price:.2f}"),
                           (False, True, False, False, False, True)):
            c.paragraphs[0].text = ""
            _run(c.paragraphs[0], v, b, 9)
    for row in t.rows:
        for idx in (3, 4, 5):
            row.cells[idx].paragraphs[0].alignment = (
                WD_ALIGN_PARAGRAPH.CENTER if idx == 3 else WD_ALIGN_PARAGRAPH.RIGHT)

    p = _para(doc, align=WD_ALIGN_PARAGRAPH.RIGHT, after=6)
    p.paragraph_format.space_before = Pt(6)
    _run(p, f"Grand Total: BDT {float(data.get('grand_total') or 0):.2f}", True, 12)
    p = _para(doc, after=8)
    _run(p, "CONTACT PERSON: ", True, 8, "64748B")
    _run(p, "Mr. Saidul Islam (Mobile: 01830983633)", size=9)

    _para(doc, "TERMS & CONDITIONS", True, 8, after=3, color="64748B")
    for term in TERMS:
        _para(doc, term, size=9.5, after=3)

    # Signature row: authorised (with stamp) on the left, supplier on the right.
    sig = doc.add_table(rows=1, cols=2)
    a, b = sig.rows[0].cells
    a.paragraphs[0].add_run().add_picture(img("po_signature.png"), width=Inches(1.3))
    _para(a, "_______________________", after=0)
    _para(a, "Authorised Signature", size=9, after=0)
    b.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _para(b, "", after=22)
    _para(b, "_______________________", align=WD_ALIGN_PARAGRAPH.RIGHT, after=0)
    _para(b, "Supplier Acknowledgement", size=9, align=WD_ALIGN_PARAGRAPH.RIGHT, after=0)

    note = (data.get("letterhead") or {}).get("footer_note") or "Thank you for doing business with Jahan Trading!"
    _para(doc, note, size=8, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, color="6B7280").paragraph_format.space_before = Pt(10)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
