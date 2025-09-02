# app.py
import os, io, datetime
import streamlit as st
import pandas as pd
from database import get_conn, create_schema, next_quote_no
from utils import money, to_excel, compute_totals, today_str, add_days_str
from proposal_pdf import generate_proposal_pdf

st.set_page_config(page_title="MECLabs — Smart Locks CRM", page_icon="🔐", layout="wide")
with open("assets/styles.css","r",encoding="utf-8") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ---------- Helpers ----------
def header():
    st.markdown('<div class="mecl-header"><h1>🔐 MECLabs Smart Locks — Sales & Marketing</h1><p>Local-first CRM, proposals, and dashboard</p></div>', unsafe_allow_html=True)

def kpi(label, value, help_txt=None):
    with st.container(border=True):
        st.markdown(f"### {label}")
        st.markdown(f"<div class='mecl-kpi'><h2 style='margin:0'>{value}</h2></div>", unsafe_allow_html=True)
        if help_txt: st.caption(help_txt)

def init_db():
    conn = get_conn()
    create_schema(conn)
    return conn

conn = init_db()

# ---------- Navigation ----------
PAGES = ["🏠 Dashboard","👥 Clients & Leads","🧰 Products","📄 Quotes / Proposals","✅ Activities","⚙️ Settings"]
page = st.sidebar.radio("Navigate", PAGES)

# ---------- DASHBOARD ----------
if page == "🏠 Dashboard":
    header()
    cur = conn.cursor()

    # KPIs
    cur.execute("SELECT COUNT(*) AS c FROM clients"); clients_count = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM leads"); leads_count = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM quotes WHERE status='Accepted'"); won_count = cur.fetchone()["c"]
    cur.execute("SELECT COALESCE(SUM(total),0) AS t FROM quotes WHERE status='Accepted'"); won_value = cur.fetchone()["t"]
    cur.execute("SELECT COALESCE(SUM(est_value * (probability/100.0)),0) AS f FROM leads"); forecast = cur.fetchone()["f"]

    col1,col2,col3,col4 = st.columns(4)
    kpi("Clients", f"{clients_count}")
    kpi("Open Leads", f"{leads_count}")
    kpi("Won Deals", f"{won_count}")
    kpi("Revenue Won", money(won_value))

    st.subheader("📊 Pipeline Overview")
    stages = ["New","Contacted","Qualified","Proposal Sent","Won","Lost"]
    counts = {}
    values = {}
    for s in stages:
        cur.execute("SELECT COUNT(*) AS c, COALESCE(SUM(est_value),0) AS v FROM leads WHERE stage=?", (s,))
        r = cur.fetchone(); counts[s]=r["c"]; values[s]=r["v"]
    df_pipe = pd.DataFrame({"Stage": stages, "Count": [counts[s] for s in stages], "Est. Value": [values[s] for s in stages]})
    st.dataframe(df_pipe, use_container_width=True)

    st.subheader("🧱 Top Products by Quoted Value")
    cur.execute("""SELECT qi.name, SUM(qi.line_total) AS total FROM quote_items qi
                   JOIN quotes q ON q.id=qi.quote_id GROUP BY qi.name ORDER BY total DESC LIMIT 10""")
    rows = cur.fetchall()
    if rows:
        df_top = pd.DataFrame([dict(r) for r in rows])
        st.bar_chart(df_top, x="name", y="total", use_container_width=True)
    else:
        st.info("No product quotes yet. Add products & create a proposal.")

    st.subheader("🕒 Recent Activities")
    cur.execute("SELECT subject, type, due_date, done FROM activities ORDER BY created_at DESC LIMIT 25")
    acts = cur.fetchall()
    st.dataframe(pd.DataFrame([dict(a) for a in acts]) if acts else pd.DataFrame([], columns=["subject","type","due_date","done"]), use_container_width=True)

# ---------- CLIENTS & LEADS ----------
elif page == "👥 Clients & Leads":
    header()
    tab1, tab2 = st.tabs(["Clients","Leads"])

    with tab1:
        st.markdown("### Add / Edit Client")
        with st.form("client_form", clear_on_submit=True):
            cid = st.text_input("Client ID (leave empty to create new)")
            company_name = st.text_input("Company Name*")
            contact_name = st.text_input("Contact Name")
            email = st.text_input("Email")
            phone = st.text_input("Phone")
            address = st.text_input("Address")
            city = st.text_input("City")
            notes = st.text_area("Notes")
            submitted = st.form_submit_button("Save Client")
        if submitted and company_name.strip():
            cur = conn.cursor()
            if cid.strip():
                cur.execute("""UPDATE clients SET company_name=?, contact_name=?, email=?, phone=?, address=?, city=?, notes=?
                               WHERE id=?""", (company_name, contact_name, email, phone, address, city, notes, int(cid)))
                conn.commit()
                st.success("Client updated.")
            else:
                cur.execute("""INSERT INTO clients (company_name, contact_name, email, phone, address, city, notes)
                               VALUES (?,?,?,?,?,?,?)""", (company_name, contact_name, email, phone, address, city, notes))
                conn.commit()
                st.success("Client added.")

        # list + actions
        st.markdown("### Client List")
        q = st.text_input("Search")
        cur = conn.cursor()
        if q.strip():
            cur.execute("""SELECT * FROM clients WHERE company_name LIKE ? OR contact_name LIKE ? OR email LIKE ? ORDER BY created_at DESC""",
                        (f"%{q}%", f"%{q}%", f"%{q}%"))
        else:
            cur.execute("SELECT * FROM clients ORDER BY created_at DESC")
        clients = cur.fetchall()
        df = pd.DataFrame([dict(r) for r in clients]) if clients else pd.DataFrame([], columns=["id","company_name","contact_name","email","phone","address","city","notes","created_at"])
        st.dataframe(df, use_container_width=True, hide_index=True)
        c1,c2,c3 = st.columns(3)
        with c1:
            if st.button("🗑️ Delete Selected by ID"):
                id_to_delete = st.text_input("Enter ID to delete", key="del_client_id")
                st.stop()
        with c2:
            if st.button("Export Clients to Excel"):
                if not df.empty:
                    path = to_excel(df, "clients.xlsx"); st.success(f"Saved: {path}")
                else:
                    st.info("No rows to export.")
        # safer delete widget
        del_id = st.text_input("Enter Client ID to delete (permanent)", key="del_client_id_box")
        if st.button("Confirm Delete Client"):
            try:
                conn.execute("DELETE FROM clients WHERE id=?", (int(del_id),)); conn.commit()
                st.success("Client deleted.")
            except Exception as e:
                st.error(f"Delete failed: {e}")

    with tab2:
        st.markdown("### Add / Edit Lead")
        with st.form("lead_form", clear_on_submit=True):
            lid = st.text_input("Lead ID (leave empty to create new)")
            # client select
            cur = conn.cursor()
            cur.execute("SELECT id, company_name FROM clients ORDER BY company_name ASC")
            client_opts = cur.fetchall()
            client_map = {f"{r['company_name']} (#{r['id']})": r["id"] for r in client_opts}
            client_choice = st.selectbox("Client (optional)", ["-- none --"] + list(client_map.keys()))
            lead_title = st.text_input("Lead Title*")
            stage = st.selectbox("Stage", ["New","Contacted","Qualified","Proposal Sent","Won","Lost"])
            source = st.text_input("Source")
            est_value = st.number_input("Estimated Value", min_value=0.0, step=100.0)
            probability = st.slider("Probability %", 0, 100, 0)
            next_action = st.text_input("Next Action")
            next_action_date = st.date_input("Next Action Date", value=datetime.date.today())
            notes = st.text_area("Notes")
            submitted2 = st.form_submit_button("Save Lead")
        if submitted2 and lead_title.strip():
            cur = conn.cursor()
            client_id = client_map.get(client_choice) if client_choice != "-- none --" else None
            if lid.strip():
                cur.execute("""UPDATE leads SET client_id=?, lead_title=?, stage=?, source=?, est_value=?, probability=?,
                               next_action=?, next_action_date=?, notes=? WHERE id=?""",
                           (client_id, lead_title, stage, source, est_value, probability,
                            next_action, next_action_date.isoformat(), notes, int(lid)))
                conn.commit()
                st.success("Lead updated.")
            else:
                cur.execute("""INSERT INTO leads (client_id, lead_title, stage, source, est_value, probability, next_action, next_action_date, notes)
                               VALUES (?,?,?,?,?,?,?,?,?)""",
                           (client_id, lead_title, stage, source, est_value, probability,
                            next_action, next_action_date.isoformat(), notes))
                conn.commit()
                st.success("Lead added.")

        # list + export + delete
        st.markdown("### Lead List")
        stage_filter = st.multiselect("Filter by Stage", ["New","Contacted","Qualified","Proposal Sent","Won","Lost"], default=[])
        sql = "SELECT * FROM leads"
        params = []
        if stage_filter:
            sql += " WHERE stage IN (%s)" % ",".join("?"*len(stage_filter))
            params += stage_filter
        sql += " ORDER BY created_at DESC"
        leads = conn.execute(sql, params).fetchall()
        df2 = pd.DataFrame([dict(r) for r in leads]) if leads else pd.DataFrame([], columns=["id","client_id","lead_title","stage","source","est_value","probability","next_action","next_action_date","notes","created_at"])
        st.dataframe(df2, use_container_width=True, hide_index=True)
        c1,c2 = st.columns(2)
        with c1:
            if st.button("Export Leads to Excel"):
                if not df2.empty:
                    path = to_excel(df2, "leads.xlsx"); st.success(f"Saved: {path}")
                else:
                    st.info("No rows to export.")
        with c2:
            del_lead_id = st.text_input("Enter Lead ID to delete (permanent)")
            if st.button("Confirm Delete Lead"):
                try:
                    conn.execute("DELETE FROM leads WHERE id=?", (int(del_lead_id),)); conn.commit()
                    st.success("Lead deleted.")
                except Exception as e:
                    st.error(f"Delete failed: {e}")

# ---------- PRODUCTS ----------
elif page == "🧰 Products":
    header()
    with st.form("prod_form", clear_on_submit=True):
        pid = st.text_input("Product ID (leave empty to create new)")
        sku = st.text_input("SKU")
        name = st.text_input("Name*")
        category = st.text_input("Category", value="Smart Door Locks")
        unit_price = st.number_input("Unit Price", min_value=0.0, step=50.0)
        description = st.text_area("Description", value="Smart Lock Sales")
        active = st.checkbox("Active", value=True)
        submitted = st.form_submit_button("Save Product")
    if submitted and name.strip():
        if pid.strip():
            conn.execute("""UPDATE products SET sku=?, name=?, category=?, unit_price=?, description=?, active=? WHERE id=?""",
                         (sku, name, category, unit_price, description, 1 if active else 0, int(pid)))
            conn.commit(); st.success("Product updated.")
        else:
            conn.execute("""INSERT INTO products (sku, name, category, unit_price, description, active)
                            VALUES (?,?,?,?,?,?)""", (sku, name, category, unit_price, description, 1 if active else 0))
            conn.commit(); st.success("Product added.")

    st.markdown("### Product Catalog")
    q = st.text_input("Search products")
    if q.strip():
        rows = conn.execute("""SELECT * FROM products WHERE name LIKE ? OR sku LIKE ? OR description LIKE ? ORDER BY created_at DESC""",
                            (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
    else:
        rows = conn.execute("SELECT * FROM products ORDER BY created_at DESC").fetchall()
    dfp = pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame([], columns=["id","sku","name","category","unit_price","description","active","created_at"])
    st.dataframe(dfp, use_container_width=True, hide_index=True)

    del_pid = st.text_input("Enter Product ID to delete (permanent)")
    if st.button("Confirm Delete Product"):
        try:
            conn.execute("DELETE FROM products WHERE id=?", (int(del_pid),)); conn.commit()
            st.success("Product deleted.")
        except Exception as e:
            st.error(f"Delete failed: {e}")

# ---------- QUOTES / PROPOSALS ----------
elif page == "📄 Quotes / Proposals":
    header()
    st.markdown("#### Create New Quote / Proposal")
    with st.form("quote_form", clear_on_submit=False):
        # client select
        cur = conn.cursor()
        cur.execute("SELECT id, company_name FROM clients ORDER BY company_name ASC")
        clients = cur.fetchall()
        if not clients:
            st.info("Add a client first in Clients & Leads.")
        client_map = {f"{r['company_name']} (#{r['id']})": r["id"] for r in clients}
        client_choice = st.selectbox("Client", list(client_map.keys()) if client_map else [])
        attention = st.text_input("Attention (e.g., Portia)")
        subject = st.text_input("Subject", value="Quotation Prices for Door Locks")
        client_reference = st.text_input("Client reference")
        qdate = st.date_input("Date", value=datetime.date.today())
        valid_days = conn.execute("SELECT valid_days FROM company_settings WHERE id=1").fetchone()["valid_days"]
        valid_until = st.date_input("Valid until", value=(qdate + datetime.timedelta(days=valid_days)))

        st.markdown("##### Items")
        # item builder
        cur.execute("SELECT id, name, unit_price, description FROM products WHERE active=1 ORDER BY name ASC")
        prod_rows = cur.fetchall()
        prod_map = {f"{r['name']} — {r['unit_price']:.2f}": (r["name"], r["unit_price"], r["description"]) for r in prod_rows}
        items = st.session_state.get("quote_items", [])
        prod_key = st.selectbox("Select product to add", ["-- choose --"] + list(prod_map.keys()))
        qty = st.number_input("Qty", min_value=1.0, value=1.0, step=1.0)
        if st.form_submit_button("➕ Add Item"):
            if prod_key != "-- choose --":
                name, price, desc = prod_map[prod_key]
                items.append({"name": name, "description": desc, "quantity": qty, "unit_price": price})
                st.session_state["quote_items"] = items

        # show items
        items = st.session_state.get("quote_items", [])
        if items:
            df_items = pd.DataFrame(items)
            df_items["line_total"] = df_items["quantity"] * df_items["unit_price"]
            st.dataframe(df_items, use_container_width=True, hide_index=True)
        else:
            st.info("No items added yet.")

        st.divider()
        st.markdown("##### Taxes")
        st_settings = conn.execute("SELECT currency, vat_percent, covid_percent FROM company_settings WHERE id=1").fetchone()
        vat_percent = st.number_input("VAT %", min_value=0.0, max_value=100.0, value=float(st_settings['vat_percent']))
        covid_percent = st.number_input("Covid Levy %", min_value=0.0, max_value=100.0, value=float(st_settings['covid_percent']))

        notes = st.text_area("Notes (optional)")

        submit_quote = st.form_submit_button("💾 Save Quote (Draft)")
    if submit_quote:
        if not items:
            st.error("Add at least one item."); st.stop()
        client_id = client_map[client_choice]
        subtotal, vat_amount, covid_amount, total = compute_totals(items, vat_percent, covid_percent)
        qno = next_quote_no(conn)
        conn.execute("""INSERT INTO quotes (quote_no, client_id, attention, subject, client_reference, date, valid_until, status,
                        notes, subtotal, vat_percent, vat_amount, covid_percent, covid_amount, total)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (qno, client_id, attention, subject, client_reference, qdate.isoformat(), valid_until.isoformat(),
                      "Draft", notes, subtotal, vat_percent, vat_amount, covid_percent, covid_amount, total))
        qid = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        for it in items:
            lt = it["quantity"] * it["unit_price"]
            conn.execute("""INSERT INTO quote_items (quote_id, name, description, quantity, unit_price, line_total)
                            VALUES (?,?,?,?,?,?)""", (qid, it["name"], it["description"], it["quantity"], it["unit_price"], lt))
        conn.commit()
        st.session_state["quote_items"] = []
        st.success(f"Quote saved as Draft — No.: {qno} (ID {qid})")

    st.divider()
    st.markdown("#### Quotes — List & Actions")
    status_filter = st.multiselect("Filter Status", ["Draft","Sent","Accepted","Declined"], default=[])
    sql = "SELECT q.id, q.quote_no, c.company_name, q.date, q.valid_until, q.status, q.total FROM quotes q JOIN clients c ON c.id=q.client_id"
    params = []
    if status_filter:
        sql += " WHERE q.status IN (%s)" % ",".join("?"*len(status_filter))
        params += status_filter
    sql += " ORDER BY q.date DESC"
    rows = conn.execute(sql, params).fetchall()
    dfq = pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame([], columns=["id","quote_no","company_name","date","valid_until","status","total"])
    st.dataframe(dfq, use_container_width=True, hide_index=True)

    c1,c2,c3,c4 = st.columns(4)
    with c1:
        qid_dl = st.text_input("Quote ID to PDF")
        if st.button("📄 Generate PDF"):
            try:
                path = generate_proposal_pdf(conn, int(qid_dl))
                st.success(f"PDF created: {path}")
            except Exception as e:
                st.error(str(e))
    with c2:
        qid_stat = st.text_input("Quote ID to set status")
        new_status = st.selectbox("New Status", ["Draft","Sent","Accepted","Declined"])
        if st.button("Update Status"):
            try:
                conn.execute("UPDATE quotes SET status=? WHERE id=?", (new_status, int(qid_stat))); conn.commit()
                st.success("Status updated.")
            except Exception as e:
                st.error(str(e))
    with c3:
        qid_del = st.text_input("Quote ID to delete (permanent)")
        if st.button("🗑️ Delete Quote"):
            try:
                conn.execute("DELETE FROM quotes WHERE id=?", (int(qid_del),)); conn.commit()
                st.success("Quote deleted.")
            except Exception as e:
                st.error(f"Delete failed: {e}")
    with c4:
        if st.button("Export Quotes to Excel"):
            if not dfq.empty:
                path = to_excel(dfq, "quotes.xlsx"); st.success(f"Saved: {path}")
            else:
                st.info("No rows to export.")

# ---------- ACTIVITIES ----------
elif page == "✅ Activities":
    header()
    with st.form("act_form", clear_on_submit=True):
        # optional client/lead links
        client_id = st.text_input("Client ID (optional)")
        lead_id = st.text_input("Lead ID (optional)")
        a_type = st.selectbox("Type", ["Call","Email","Meeting","Demo","Other"])
        subject = st.text_input("Subject*")
        due_date = st.date_input("Due Date", value=datetime.date.today())
        done = st.checkbox("Done?", value=False)
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Save Activity")
    if submitted and subject.strip():
        conn.execute("""INSERT INTO activities (client_id, lead_id, type, subject, due_date, done, notes)
                        VALUES (?,?,?,?,?,?,?)""",
                     (int(client_id) if client_id.strip() else None,
                      int(lead_id) if lead_id.strip() else None,
                      a_type, subject, due_date.isoformat(), 1 if done else 0, notes))
        conn.commit(); st.success("Activity saved.")

    # list
    cur = conn.cursor()
    cur.execute("SELECT * FROM activities ORDER BY due_date ASC")
    acts = cur.fetchall()
    dfa = pd.DataFrame([dict(a) for a in acts]) if acts else pd.DataFrame([], columns=["id","client_id","lead_id","type","subject","due_date","done","notes","created_at"])
    st.dataframe(dfa, use_container_width=True, hide_index=True)
    del_act = st.text_input("Activity ID to delete")
    if st.button("Delete Activity"):
        try:
            conn.execute("DELETE FROM activities WHERE id=?", (int(del_act),)); conn.commit()
            st.success("Activity deleted.")
        except Exception as e:
            st.error(f"Delete failed: {e}")

# ---------- SETTINGS ----------
elif page == "⚙️ Settings":
    header()
    st.subheader("Company Profile & Branding")
    cur = conn.cursor()
    st_row = cur.execute("SELECT * FROM company_settings WHERE id=1").fetchone()

    with st.form("settings_form"):
        company_name = st.text_input("Company Name", value=st_row["company_name"] or "")
        address1 = st.text_input("Address Line 1", value=st_row["address_line1"] or "")
        address2 = st.text_input("Address Line 2", value=st_row["address_line2"] or "")
        email = st.text_input("Email", value=st_row["email"] or "")
        phone = st.text_input("Phone", value=st_row["phone"] or "")
        logo_path = st.text_input("Logo Path (local file path)", value=st_row["logo_path"] or "")
        brand_primary = st.text_input("Brand Primary Color (hex)", value=st_row["brand_primary"] or "#FFD100")
        brand_text = st.text_input("Brand Text Color (hex)", value=st_row["brand_text"] or "#000000")
        currency = st.text_input("Currency", value=st_row["currency"] or "GHS")
        vat_percent = st.number_input("VAT %", min_value=0.0, max_value=100.0, value=float(st_row["vat_percent"] or 3.0))
        covid_percent = st.number_input("Covid Levy %", min_value=0.0, max_value=100.0, value=float(st_row["covid_percent"] or 1.0))
        valid_days = st.number_input("Quote Valid Days", min_value=1, max_value=365, value=int(st_row["valid_days"] or 30))
        attention_label = st.text_input("Attention Label", value=st_row["attention_label"] or "Attn")
        default_subject = st.text_input("Default Subject", value=st_row["default_subject"] or "")
        client_ref_label = st.text_input("Client Reference Label", value=st_row["default_client_reference_label"] or "Client reference")
        proposal_prefix = st.text_input("Quote Number Prefix", value=st_row["default_proposal_prefix"] or "MECSSL")
        submit = st.form_submit_button("Save Settings")
    if submit:
        conn.execute("""UPDATE company_settings SET company_name=?, address_line1=?, address_line2=?, email=?, phone=?,
                        logo_path=?, brand_primary=?, brand_text=?, currency=?, vat_percent=?, covid_percent=?, valid_days=?,
                        attention_label=?, default_subject=?, default_client_reference_label=?, default_proposal_prefix=?,
                        updated_at=CURRENT_TIMESTAMP WHERE id=1""",
                     (company_name, address1, address2, email, phone, logo_path, brand_primary, brand_text, currency, vat_percent, covid_percent,
                      valid_days, attention_label, default_subject, client_ref_label, proposal_prefix))
        conn.commit(); st.success("Settings saved.")

    st.subheader("Default Proposal Text Blocks")
    blocks = conn.execute("SELECT * FROM proposal_blocks WHERE id=1").fetchone()
    with st.form("blocks_form"):
        scope_sales = st.text_area("Scope — SSL Sales", value=blocks["scope_sales"] or "", height=120)
        tailored_needs = st.text_area("Tailored to Your Needs", value=blocks["tailored_needs"] or "", height=120)
        methods_innovative = st.text_area("Method — Innovative Approach", value=blocks["methods_innovative"] or "", height=120)
        methods_tools = st.text_area("Utilizing Advanced Tools", value=blocks["methods_tools"] or "", height=120)
        personnel_experts = st.text_area("Personnel — Expert Professionals", value=blocks["personnel_experts"] or "", height=120)
        personnel_workforce = st.text_area("Personnel — Dedicated Workforce", value=blocks["personnel_workforce"] or "", height=120)
        reporting_transparency = st.text_area("Reporting — Transparent Communication", value=blocks["reporting_transparency"] or "", height=120)
        reporting_decisions = st.text_area("Reporting — Informed Decision-Making", value=blocks["reporting_decisions"] or "", height=120)
        payment_terms = st.text_area("Payment Terms & Validity", value=blocks["payment_terms"] or "", height=120)
        terms_conditions = st.text_area("Terms & Conditions", value=blocks["terms_conditions"] or "", height=120)
        footer_note = st.text_area("Footer Note", value=blocks["footer_note"] or "", height=80)
        submit_blocks = st.form_submit_button("Save Blocks")
    if submit_blocks:
        conn.execute("""UPDATE proposal_blocks SET scope_sales=?, tailored_needs=?, methods_innovative=?, methods_tools=?,
                        personnel_experts=?, personnel_workforce=?, reporting_transparency=?, reporting_decisions=?,
                        payment_terms=?, terms_conditions=?, footer_note=? WHERE id=1""",
                     (scope_sales, tailored_needs, methods_innovative, methods_tools, personnel_experts, personnel_workforce,
                      reporting_transparency, reporting_decisions, payment_terms, terms_conditions, footer_note))
        conn.commit(); st.success("Blocks updated.")
