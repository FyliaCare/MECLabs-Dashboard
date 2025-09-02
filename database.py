# database.py
import os, sqlite3, datetime

DB_PATH = os.path.join("data", "meclabs.db")

def get_conn():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def create_schema(conn=None):
    close_after = False
    if conn is None:
        conn = get_conn()
        close_after = True
    cur = conn.cursor()

    cur.execute("""CREATE TABLE IF NOT EXISTS company_settings (
        id INTEGER PRIMARY KEY CHECK (id=1),
        company_name TEXT DEFAULT 'MECLabs Global',
        address_line1 TEXT,
        address_line2 TEXT,
        email TEXT,
        phone TEXT,
        attention_label TEXT DEFAULT 'Attn',
        default_subject TEXT DEFAULT 'Quotation Prices for Door Locks',
        default_client_reference_label TEXT DEFAULT 'Client reference',
        default_proposal_prefix TEXT DEFAULT 'MECSSL',
        quote_sequence INTEGER DEFAULT 1,
        vat_percent REAL DEFAULT 3.0,
        covid_percent REAL DEFAULT 1.0,
        currency TEXT DEFAULT 'GHS',
        valid_days INTEGER DEFAULT 30,
        logo_path TEXT,
        brand_primary TEXT DEFAULT '#FFD100',
        brand_text TEXT DEFAULT '#000000',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY,
        sku TEXT UNIQUE,
        name TEXT NOT NULL,
        category TEXT,
        unit_price REAL NOT NULL,
        description TEXT,
        active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY,
        company_name TEXT NOT NULL,
        contact_name TEXT,
        email TEXT,
        phone TEXT,
        address TEXT,
        city TEXT,
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY,
        client_id INTEGER,
        lead_title TEXT NOT NULL,
        stage TEXT DEFAULT 'New',
        source TEXT,
        est_value REAL DEFAULT 0,
        probability INTEGER DEFAULT 0,
        next_action TEXT,
        next_action_date TEXT,
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS quotes (
        id INTEGER PRIMARY KEY,
        quote_no TEXT UNIQUE,
        client_id INTEGER NOT NULL,
        attention TEXT,
        subject TEXT,
        client_reference TEXT,
        date TEXT,
        valid_until TEXT,
        status TEXT DEFAULT 'Draft',
        notes TEXT,
        subtotal REAL DEFAULT 0,
        vat_percent REAL,
        vat_amount REAL DEFAULT 0,
        covid_percent REAL,
        covid_amount REAL DEFAULT 0,
        total REAL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS quote_items (
        id INTEGER PRIMARY KEY,
        quote_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        description TEXT,
        quantity REAL DEFAULT 1,
        unit_price REAL NOT NULL,
        line_total REAL NOT NULL,
        FOREIGN KEY(quote_id) REFERENCES quotes(id) ON DELETE CASCADE
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS activities (
        id INTEGER PRIMARY KEY,
        client_id INTEGER,
        lead_id INTEGER,
        type TEXT,
        subject TEXT,
        due_date TEXT,
        done INTEGER DEFAULT 0,
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL,
        FOREIGN KEY(lead_id) REFERENCES leads(id) ON DELETE SET NULL
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS proposal_blocks (
        id INTEGER PRIMARY KEY CHECK (id=1),
        scope_sales TEXT,
        tailored_needs TEXT,
        methods_innovative TEXT,
        methods_tools TEXT,
        personnel_experts TEXT,
        personnel_workforce TEXT,
        reporting_transparency TEXT,
        reporting_decisions TEXT,
        payment_terms TEXT,
        terms_conditions TEXT,
        footer_note TEXT
    )""")

    # Defaults (insert row 1 if empty)
    cur.execute("SELECT COUNT(*) AS c FROM company_settings")
    if cur.fetchone()["c"] == 0:
        cur.execute("""INSERT INTO company_settings (id, company_name, address_line1, address_line2, email, phone)
                       VALUES (1, 'MECLabs Global', 'Nana Damoah Avenue, Takoradi',
                               'P.O. Box MP 4073, Mamprobi – Accra', 'meclabsglobal@gmail.com', '(+233) 55 114 9981')""")

    cur.execute("SELECT COUNT(*) AS c FROM proposal_blocks")
    if cur.fetchone()["c"] == 0:
        cur.execute("""INSERT INTO proposal_blocks (
            id, scope_sales, tailored_needs, methods_innovative, methods_tools,
            personnel_experts, personnel_workforce, reporting_transparency, reporting_decisions,
            payment_terms, terms_conditions, footer_note
        ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
            'MECLabs Global offers a comprehensive range of services designed to enhance your business. '
            'Our scope encompasses cutting-edge tech equipment supply, seamless office setups, efficient tech support, '
            'and strategic consultations, empowering your business with diverse solutions.',
            'Recognizing the uniqueness of every project, we craft custom solutions aligned with your goals. '
            'From optimizing office spaces to standard lab installations, we ensure your specific requirements are met with precision.',
            'Efficiency, innovation, and excellence drive our methods. We employ the latest techniques to ensure '
            'each service is executed with precision and creativity. We keep up with technological advancements, staying ahead of the curve.',
            'Our skilled professionals leverage cutting-edge tools to execute services seamlessly. '
            'You benefit from the power of technology for efficient and effective solutions.',
            'Our teams consist of seasoned technicians, strategic thinkers, and industry experts. '
            'We bring together the best minds to ensure success on every project.',
            'From tech support to strategic consultancy, our personnel are dedicated to exceeding expectations — '
            'driven by a passion for excellence.',
            'We uphold transparency as a core value. Throughout each project, we maintain open lines of communication to keep you updated '
            'on developments, milestones, and outcomes, fostering trust and collaboration.',
            'Our reporting provides comprehensive insights for informed decision-making — clear visibility of progress and results.',
            'Payment is due 30 days from the date of quotation. This quotation is valid for 30 days.',
            'All prices are in Ghana Cedis (₵). Payment can be made via Bank, Cash, or Mobile Money. '
            'Any changes to the scope may affect the quoted price. MECLabs reserves the right to adjust prices '
            'in case of unforeseen circumstances.',
            'It is trusted that this proposal is acceptable; if you have any questions, please get in touch.'
        ))

    conn.commit()
    if close_after: conn.close()

def next_quote_no(conn):
    cur = conn.cursor()
    cur.execute("SELECT default_proposal_prefix AS pfx, quote_sequence AS seq FROM company_settings WHERE id=1")
    row = cur.fetchone()
    pfx = row["pfx"] or "MECSSL"
    seq = row["seq"] or 1
    now = datetime.datetime.now()
    code = f"{pfx}{seq:03d}{now:%m%y}"
    cur.execute("UPDATE company_settings SET quote_sequence = ? , updated_at=CURRENT_TIMESTAMP WHERE id=1", (seq+1,))
    conn.commit()
    return code
