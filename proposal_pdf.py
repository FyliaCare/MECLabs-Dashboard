# proposal_pdf.py
import os, datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.units import mm

def _para(txt, style):
    return Paragraph(txt.replace("\n","<br/>"), style)

def generate_proposal_pdf(conn, quote_id: int, out_dir="reports"):
    os.makedirs(out_dir, exist_ok=True)
    cur = conn.cursor()

    cur.execute("""SELECT q.*, c.company_name, c.contact_name, c.address, c.city, c.email AS client_email, c.phone AS client_phone
                   FROM quotes q JOIN clients c ON c.id=q.client_id WHERE q.id=?""", (quote_id,))
    q = cur.fetchone()
    if not q:
        raise ValueError("Quote not found")

    cur.execute("SELECT * FROM company_settings WHERE id=1")
    st = cur.fetchone()
    cur.execute("SELECT * FROM proposal_blocks WHERE id=1")
    blocks = cur.fetchone()

    cur.execute("SELECT name, description, quantity, unit_price, line_total FROM quote_items WHERE quote_id=?",(quote_id,))
    items = cur.fetchall()

    filename = f"{q['quote_no']}.pdf"
    out_path = os.path.join(out_dir, filename)

    doc = SimpleDocTemplate(out_path, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=18*mm, bottomMargin=18*mm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=16, spaceAfter=8, textColor=colors.black)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12, spaceAfter=6)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10, leading=14)

    flow = []

    # Header
    header_cells = []
    logo_path = st["logo_path"]
    if logo_path and os.path.exists(logo_path):
        try:
            header_cells.append(Image(logo_path, width=60*mm, height=24*mm))
        except Exception:
            header_cells.append(Paragraph(st["company_name"] or "MECLabs Global", h1))
    else:
        header_cells.append(Paragraph(st["company_name"] or "MECLabs Global", h1))

    address = "<br/>".join(filter(None, [
        st["address_line1"], st["address_line2"], f"{st['email']} | Tel: {st['phone']}"
    ]))
    header_cells.append(Paragraph(address, body))

    header_tbl = Table([header_cells], colWidths=[80*mm, None])
    header_tbl.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP")]))
    flow += [header_tbl, Spacer(1,8)]

    # Recipient + meta
    left = "<br/>".join(filter(None, [
        q["company_name"],
        q["attention"] and f"{st['attention_label']}: {q['attention']}",
        q["city"] or q["address"] or "",
    ]))
    right = "<br/>".join([
        f"Date: {q['date']}",
        f"Subject: {q['subject'] or st['default_subject']}",
        f"{st['default_client_reference_label']}: {q['client_reference'] or ''}",
        f"C&MS proposal No.: {q['quote_no']}",
        f"Validity: {q['valid_until']}",
    ])
    meta_tbl = Table([[Paragraph(left, body), Paragraph(right, body)]], colWidths=[90*mm, None])
    flow += [meta_tbl, Spacer(1,10)]

    flow += [_para("<b>Scope of Work — SSL Sales</b>", h2)]
    flow += [_para(blocks["scope_sales"], body), Spacer(1,6)]
    flow += [_para("<b>Tailored to Your Needs</b>", h2)]
    flow += [_para(blocks["tailored_needs"], body), Spacer(1,6)]
    flow += [_para("<b>Method — Innovative Approach</b>", h2)]
    flow += [_para(blocks["methods_innovative"], body), Spacer(1,4)]
    flow += [_para("<b>Utilizing Advanced Tools</b>", h2)]
    flow += [_para(blocks["methods_tools"], body), Spacer(1,6)]
    flow += [_para("<b>Personnel</b>", h2)]
    flow += [_para(blocks["personnel_experts"], body)]
    flow += [_para(blocks["personnel_workforce"], body), Spacer(1,6)]
    flow += [_para("<b>Reporting</b>", h2)]
    flow += [_para(blocks["reporting_transparency"], body)]
    flow += [_para(blocks["reporting_decisions"], body), Spacer(1,10)]

    # Prices table
    items_rows = [["Service / Product", "Type/Qty", "Description", "Unit Cost", "No. Off", "Total"]]
    for it in items:
        items_rows.append([
            it["name"],
            "",
            it["description"] or "",
            f"{st['currency']} {it['unit_price']:,.2f}",
            f"{it['quantity']:g}",
            f"{st['currency']} {it['line_total']:,.2f}",
        ])
    items_tbl = Table(items_rows, repeatRows=1, colWidths=[45*mm, 22*mm, None, 28*mm, 20*mm, 28*mm])
    items_tbl.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0), colors.Color(1,0.96,0.75)),
        ("GRID",(0,0),(-1,-1), 0.25, colors.grey),
        ("VALIGN",(0,0),(-1,-1), "TOP"),
        ("FONTSIZE",(0,0),(-1,-1), 9),
    ]))
    flow += [_para("<b>Prices</b>", h2), items_tbl, Spacer(1,6)]

    # Totals
    totals_rows = [
        ["SUBTOTAL", f"{st['currency']} {q['subtotal']:,.2f}"],
        [f"VAT ({q['vat_percent']:.0f}%)", f"{st['currency']} {q['vat_amount']:,.2f}"],
        [f"COVID Levy ({q['covid_percent']:.0f}%)", f"{st['currency']} {q['covid_amount']:,.2f}"],
        ["GRAND TOTAL", f"{st['currency']} {q['total']:,.2f}"],
    ]
    totals_tbl = Table(totals_rows, colWidths=[100*mm, None], hAlign="RIGHT")
    totals_tbl.setStyle(TableStyle([
        ("GRID",(0,0),(-1,-1), 0.25, colors.grey),
        ("BACKGROUND",(0,-1),(-1,-1), colors.Color(1,0.96,0.75)),
        ("FONTSIZE",(0,0),(-1,-1), 10),
    ]))
    flow += [totals_tbl, Spacer(1,10)]

    # Terms
    flow += [_para("<b>Payment Terms & Validity</b>", h2)]
    flow += [_para(blocks["payment_terms"], body), Spacer(1,6)]
    flow += [_para("<b>Terms and Conditions</b>", h2)]
    flow += [_para(blocks["terms_conditions"], body), Spacer(1,6)]
    flow += [_para(blocks["footer_note"], body)]

    doc.build(flow)
    return out_path
