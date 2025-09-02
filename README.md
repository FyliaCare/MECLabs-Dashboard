# MECLabs Smart Locks — Sales & Marketing CRM/Dashboard

A single-machine, local-first CRM + proposal generator built with **Streamlit + SQLite**.
No fake data; your database starts empty. Configure company settings, add products/clients,
create quotes/proposals (PDF), track leads & activities, and view a beautiful dashboard.

## Features
- **Dashboard**: KPIs, funnel, pipeline value, top products, forecast, recent activity.
- **Clients & Leads**: Add/edit/delete, filter/search, export to Excel.
- **Products**: Manage catalog (e.g., Alpha X1 SDL, Nova Z1 SDL, Titan V1 SDL).
- **Quotes/Proposals**: Create items, auto-tax, generate branded PDF to `reports/`,
  status tracking (Draft/Sent/Accepted/Declined), share or print.
- **Activities/Tasks**: Log calls/emails/meetings; upcoming reminders.
- **Settings**: Company profile, taxes (e.g., VAT & Covid levy), default proposal text blocks,
  brand color + logo upload. Quote numbering style like `MECSSL0010825`.
- **Local-first**: SQLite database at `data/meclabs.db`. No internet required.
- **Exports**: Download tables as Excel (xlsx).

## Quick Start
1. Install Python 3.10+
2. Create a virtual env (recommended):
   ```bash
   python -m venv .venv && . .venv/bin/activate  # Windows: .venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the app:
   ```bash
   streamlit run app.py
   ```
5. First run auto-creates the database & schema. Go to **⚙️ Settings** to set taxes & company details.

### Notes
- Generated PDFs saved in `reports/`.
- To change theme colors, edit `.streamlit/config.toml` or `assets/styles.css`.
- All calculations are configurable under **Settings** (avoid hard-coded tax percentages).

## License
MIT — You are free to modify for your business.
