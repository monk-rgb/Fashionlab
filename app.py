import streamlit as st
import sqlite3
import pandas as pd
import json
import io
import re
from datetime import date, datetime, timedelta
from urllib.parse import quote
from PIL import Image, ImageDraw

# Tailor Measurement Keeper
# PWA / deployment note:
# Streamlit apps are web apps, not native APKs. Deploy this project to Streamlit
# Community Cloud (https://share.streamlit.io) to get a public HTTPS URL such as
# https://your-app-name.streamlit.app. On Android, open that URL in Chrome,
# tap the three-dot menu, then "Add to Home screen" (wording may vary).
# A true PWA manifest/service worker is not served by standard Streamlit alone;
# this app uses the browser's home-screen shortcut/install flow.

st.set_page_config(
    page_title="Tailor Measurement Keeper",
    page_icon=":material/content_cut:",
    layout="wide",
)

DB_PATH = "tailor_measurements.db"

MEASUREMENTS = {
    "Male / Agbada": ["Neck", "Shoulder", "Sleeve", "Chest", "Waist", "Trouser Length", "Thigh", "Knee", "Ankle", "Agbada Length"],
    "Female": ["Shoulder", "Sleeve", "Bust", "Waist", "Hip", "Dress Length", "Skirt Length", "Blouse Length"],
    "Child": ["Neck", "Shoulder", "Sleeve", "Chest", "Waist", "Trouser Length"],
}

FABRIC_SWATCHES = [
    {"name": "Ankara", "description": "Wax-print cotton", "base": "#D95372", "accent": "#F4D35E", "pattern": "wax"},
    {"name": "Denim", "description": "Classic twill", "base": "#315C82", "accent": "#91B5D1", "pattern": "denim"},
    {"name": "Cotton", "description": "Soft plain weave", "base": "#E7D9BD", "accent": "#C79A68", "pattern": "cotton"},
    {"name": "Satin", "description": "Smooth and glossy", "base": "#A84D79", "accent": "#E6A6C1", "pattern": "satin"},
    {"name": "Linen", "description": "Natural texture", "base": "#BFAF88", "accent": "#E8DDC3", "pattern": "linen"},
]

TAILOR_TOOLS = [
    ("Fabric scissors", ":material/content_cut:"),
    ("Tape measure / tape rule", ":material/straighten:"),
    ("Straight ruler", ":material/square_foot:"),
    ("French curve", ":material/gesture:"),
    ("Tailor's chalk", ":material/edit:"),
    ("Pins", ":material/push_pin:"),
    ("Seam ripper", ":material/build:"),
    ("Pattern paper", ":material/description:"),
]


def fabric_preview(fabric):
    image = Image.new("RGB", (320, 180), fabric["base"])
    draw = ImageDraw.Draw(image)
    pattern = fabric["pattern"]
    accent = fabric["accent"]

    if pattern == "wax":
        for y in range(-20, 200, 48):
            for x in range(-20, 340, 48):
                draw.polygon([(x, y + 16), (x + 16, y), (x + 32, y + 16), (x + 16, y + 32)], outline=accent, width=4)
                draw.ellipse((x + 12, y + 12, x + 20, y + 20), fill=accent)
    elif pattern == "denim":
        for offset in range(-180, 340, 16):
            draw.line((offset, 0, offset + 180, 180), fill=accent, width=2)
    elif pattern == "cotton":
        for x in range(0, 320, 24):
            draw.line((x, 0, x, 180), fill=accent, width=2)
    elif pattern == "satin":
        for x in range(0, 320, 16):
            draw.rectangle((x, 0, x + 5, 180), fill=accent)
    elif pattern == "linen":
        for x in range(0, 320, 14):
            draw.line((x, 0, x, 180), fill=accent, width=1)
        for y in range(0, 180, 14):
            draw.line((0, y, 320, y), fill=accent, width=1)
    return image

def connect():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT,
            gender TEXT NOT NULL, photo BLOB, measurements TEXT DEFAULT '{}', notes TEXT DEFAULT '',
            style_photo BLOB, fabric TEXT DEFAULT '', due_date TEXT, total_price REAL DEFAULT 0,
            deposit_paid REAL DEFAULT 0, status TEXT DEFAULT 'Pending',
            created_at TEXT NOT NULL
        )""")
        count = con.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        if count == 0:
            demos = [
                ("Musa - Agbada", "08030000001", "Male / Agbada", "Due Today", "Pending", date.today().isoformat()),
                ("Adaeze - Dress", "08030000002", "Female", "", "Pending", date.today().isoformat()),
                ("Chidi - Trouser", "08030000003", "Male / Agbada", "", "Ready", date.today().isoformat()),
            ]
            for name, phone, gender, _, status, due in demos:
                con.execute("""INSERT INTO customers
                    (name,phone,gender,measurements,due_date,status,created_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    (name, phone, gender, json.dumps({k: 0 for k in MEASUREMENTS[gender]}), due, status, datetime.now().isoformat()))

def get_customers():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()]

def get_customer(cid):
    with connect() as con:
        r = con.execute("SELECT * FROM customers WHERE id=?", (cid,)).fetchone()
        return dict(r) if r else None

def save_customer(data, cid=None):
    with connect() as con:
        if cid:
            fields = ["name","phone","gender","photo","measurements","notes","style_photo","fabric","due_date","total_price","deposit_paid","status"]
            vals = [data.get(k) for k in fields]
            con.execute("UPDATE customers SET " + ",".join(f"{k}=?" for k in fields) + " WHERE id=?", vals + [cid])
        else:
            fields = ["name","phone","gender","photo","measurements","notes","style_photo","fabric","due_date","total_price","deposit_paid","status","created_at"]
            vals = [data.get(k) for k in fields[:-1]] + [datetime.now().isoformat()]
            con.execute("INSERT INTO customers (" + ",".join(fields) + ") VALUES (" + ",".join("?" for _ in fields) + ")", vals)

def img_bytes(upload):
    return upload.getvalue() if upload is not None else None

def phone_digits(value):
    return re.sub(r"\D", "", value or "")

init_db()
if "customers" not in st.session_state:
    st.session_state.customers = get_customers()
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "page" not in st.session_state:
    st.session_state.page = "Login"
if "selected_id" not in st.session_state:
    st.session_state.selected_id = None
if "new_customer" not in st.session_state:
    st.session_state.new_customer = None

st.title(":material/content_cut: Tailor Measurement Keeper")
st.caption("Customer measurements and tailoring jobs, all in one place.")

with st.expander("📲 How to Install This App on Your Phone", expanded=False):
    st.markdown("""
    1. Open this app's shareable link in **Chrome** on your phone.
    2. Tap the **three dots** menu.
    3. Tap **Add to Home screen** (or **Install app**, if shown).
    4. The app shortcut will appear on your phone like WhatsApp.

    The app runs in your browser. Keep the deployed app link to open it again.
    """)

def refresh():
    st.session_state.customers = get_customers()

def status_badge(status):
    colors = {"Pending": "orange", "Sewing": "blue", "Ready": "green", "Collected": "gray"}
    return colors.get(status, "gray")

def customer_card(c):
    due = c.get("due_date") or "Not set"
    with st.container(border=True):
        name_col, status_col = st.columns([3, 1], vertical_alignment="center")
        name_col.markdown(f"**{c['name']}**")
        status_col.badge(c["status"], color=status_badge(c["status"]))
        st.caption(f"Phone: {c.get('phone') or 'Not provided'}  ·  Due: {due}")
        if st.button(
            "View customer",
            key=f"open_{c['id']}",
            icon=":material/arrow_forward:",
            width="stretch",
        ):
            st.session_state.selected_id = c["id"]
            st.session_state.page = "Customer Details"
            st.rerun()

def export_csv():
    rows = get_customers()
    out = []
    for c in rows:
        m = json.loads(c.get("measurements") or "{}")
        out.append({**{k:v for k,v in c.items() if k not in ("photo","style_photo","measurements")}, **m, "notes": c.get("notes","")})
    return pd.DataFrame(out).to_csv(index=False).encode("utf-8-sig")

def export_excel():
    rows = get_customers()
    out = []
    for c in rows:
        m = json.loads(c.get("measurements") or "{}")
        out.append({**{k:v for k,v in c.items() if k not in ("photo","style_photo","measurements")}, **m, "notes": c.get("notes","")})
    frame = pd.DataFrame(out)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="Customers")
    return buffer.getvalue()

def backup_bytes():
    rows = get_customers()
    safe = [{k:(v.hex() if isinstance(v, bytes) else v) for k,v in r.items()} for r in rows]
    return json.dumps({"backup_created": datetime.now().isoformat(), "customers": safe}, indent=2).encode("utf-8")

def login_page():
    _, center, _ = st.columns([1, 1.25, 1])
    with center:
        with st.container(border=True):
            st.subheader("Welcome back")
            st.write("Enter your phone number and 4-digit PIN to continue.")
            with st.form("login_form"):
                phone = st.text_input("Phone number", placeholder="e.g. 08012345678")
                pin = st.text_input("4-digit PIN", type="password", max_chars=4, placeholder="1234")
                ok = st.form_submit_button("Login", width="stretch", icon=":material/login:")
    if ok:
        if phone_digits(phone) and pin == "1234":
            st.session_state.logged_in = True
            st.session_state.login_phone = phone
            st.session_state.page = "Home"
            st.success("Welcome, Tailor")
            st.rerun()
        else:
            st.error("Enter a valid phone number and the default PIN 1234.")

def add_customer_page():
    st.subheader("Add customer")
    with st.form("add_customer_form", clear_on_submit=False):
        name = st.text_input("Customer name *")
        phone = st.text_input("Phone number")
        gender = st.selectbox("Gender", list(MEASUREMENTS.keys()), format_func=lambda x: {"Male / Agbada":"Male / Agbada","Female":"Female","Child":"Child"}[x])
        photo = st.file_uploader("Customer photo (optional)", type=["png","jpg","jpeg"])
        submitted = st.form_submit_button("Continue to measurements", width="stretch")
    if submitted:
        if not name.strip():
            st.error("Please enter the customer's name.")
        else:
            st.session_state.new_customer = {"name":name.strip(),"phone":phone.strip(),"gender":gender,"photo":img_bytes(photo)}
            st.session_state.page = "Measurements"
            st.rerun()

def measurements_page():
    draft = st.session_state.new_customer
    if not draft:
        st.warning("Start by adding a customer.")
        if st.button("Go to Add Customer"): st.session_state.page = "Add Customer"; st.rerun()
        return
    st.subheader(f"Measurements — {draft['name']}")
    values = {}
    with st.form("measurements_form"):
        cols = st.columns(2)
        for i, field in enumerate(MEASUREMENTS[draft["gender"]]):
            with cols[i % 2]:
                values[field] = st.number_input(f"{field}", min_value=0.0, value=0.0, step=0.25, format="%.2f")
        notes = st.text_area("Notes", placeholder="e.g. Tight fit, no pocket, wants long sleeve")
        save = st.form_submit_button("Save customer", width="stretch")
    if save:
        data = {**draft, "measurements":json.dumps(values), "notes":notes, "style_photo":None, "fabric":"", "due_date":None,
                "total_price":0.0, "deposit_paid":0.0, "status":"Pending"}
        save_customer(data)
        refresh()
        st.session_state.new_customer = None
        st.success("Customer and measurements saved successfully!")
        st.balloons()
        st.session_state.page = "Home"
        st.rerun()

def details_page():
    cid = st.session_state.selected_id
    c = get_customer(cid) if cid else None
    if not c:
        st.warning("Customer not found.")
        return
    st.subheader("Customer and job details")
    if c.get("photo"):
        st.image(c["photo"], width=180, caption="Customer photo", alt="Customer profile")
    name_col, status_col = st.columns([3, 1], vertical_alignment="center")
    name_col.subheader(c["name"])
    status_col.badge(c["status"], color=status_badge(c["status"]))
    st.caption(f"{c.get('phone') or 'No phone number'}  ·  {c['gender']}")
    measurements = json.loads(c.get("measurements") or "{}")
    st.markdown("#### Measurements")
    if measurements:
        st.dataframe(
            pd.DataFrame([{"Measurement": k, "Value": v} for k, v in measurements.items()]),
            hide_index=True,
            width="stretch",
            alt="Saved customer measurements",
        )
    else:
        st.info("No measurements saved.")
    st.markdown("#### Job information")
    style_photo = st.file_uploader("Style photo (optional)", type=["png","jpg","jpeg"], key=f"style_{cid}")
    if c.get("style_photo") and style_photo is None:
        st.image(c["style_photo"], width=180, caption="Saved style photo", alt="Saved clothing style")
    fabric = st.text_input("Fabric", value=c.get("fabric") or "", key=f"fabric_{cid}")
    due_default = date.fromisoformat(c["due_date"]) if c.get("due_date") else date.today()
    due_col, status_col = st.columns(2)
    due = due_col.date_input("Due date", value=due_default, key=f"due_date_{cid}")
    status_options = ["Pending", "Sewing", "Ready", "Collected"]
    status = status_col.selectbox(
        "Status",
        status_options,
        index=status_options.index(c.get("status", "Pending")),
        key=f"status_{cid}",
    )
    total_col, deposit_col = st.columns(2)
    total = total_col.number_input(
        "Total price",
        min_value=0.0,
        value=float(c.get("total_price") or 0),
        step=500.0,
        key=f"total_price_{cid}",
    )
    deposit = deposit_col.number_input(
        "Deposit paid",
        min_value=0.0,
        value=float(c.get("deposit_paid") or 0),
        step=500.0,
        key=f"deposit_paid_{cid}",
    )
    st.metric("Outstanding balance", f"₦{total - deposit:,.2f}", border=True)
    if deposit > total:
        st.warning("Deposit cannot be greater than total price.")
    save_job = st.button("Save job details", width="stretch")
    if save_job:
        if deposit > total:
            st.error("Deposit cannot be greater than total price.")
        else:
            data = {k:c.get(k) for k in ["name","phone","gender","photo","measurements","notes"]}
            data.update({"style_photo":img_bytes(style_photo) if style_photo else c.get("style_photo"),
                         "fabric":fabric,"due_date":due.isoformat(),"total_price":total,"deposit_paid":deposit,"status":status})
            previous = c.get("status")
            save_customer(data, cid)
            refresh()
            st.success("Job details updated.")
            if status == "Ready" and previous != "Ready": st.balloons()
            st.rerun()
    st.markdown("#### Contact customer")
    raw_phone = phone_digits(c.get("phone"))
    if raw_phone:
        wa_phone = raw_phone
        if wa_phone.startswith("0"): wa_phone = "234" + wa_phone[1:]
        msg = quote("Hello, your cloth is ready")
        a, b = st.columns(2)
        with a: st.link_button("Call customer", f"tel:{c.get('phone')}", icon=":material/call:", width="stretch")
        with b: st.link_button("WhatsApp", f"https://wa.me/{wa_phone}?text={msg}", icon=":material/chat:", width="stretch")
    else:
        st.caption("Add a phone number to enable Call and WhatsApp links.")
    if st.button("Back to home", icon=":material/arrow_back:", width="stretch"):
        st.session_state.page = "Home"; st.rerun()

def home_page():
    st.subheader("Your customers")
    search_col, action_col = st.columns([3, 1], vertical_alignment="bottom")
    with search_col:
        st.text_input(
            "Search customers",
            key="search_term",
            placeholder="Search by name or phone number",
            icon=":material/search:",
        )
    with action_col:
        if st.button("Add customer", key="home_add_customer", type="primary", icon=":material/person_add:", width="stretch"):
            st.session_state.page = "Add Customer"
            st.rerun()
    st.segmented_control(
        "Filter customers",
        options=["All", "Due today", "Pending", "Ready"],
        default="All",
        key="home_filter",
        label_visibility="collapsed",
        width="stretch",
    )
    customers = get_customers()
    query = st.session_state.get("search_term","").strip().lower()
    if query:
        customers = [c for c in customers if query in c["name"].lower() or query in (c.get("phone") or "").lower()]
    filt = st.session_state.home_filter
    if filt == "Due today": customers = [c for c in customers if c.get("due_date") == date.today().isoformat()]
    elif filt in ("Pending","Ready"): customers = [c for c in customers if c.get("status") == filt]
    st.caption(f"{len(customers)} customer(s) · Showing: {filt.lower()}")
    if customers:
        for c in customers: customer_card(c)
    else: st.info("No customers match this search.")

def dashboard_page():
    st.subheader("Studio overview")
    customers = get_customers()
    today = date.today().isoformat()
    due = [c for c in customers if c.get("due_date") == today and c.get("status") != "Collected"]
    pending = [c for c in customers if c.get("status") == "Pending"]
    ready = [c for c in customers if c.get("status") == "Ready"]
    sewing = [c for c in customers if c.get("status") == "Sewing"]
    a,b,c,d = st.columns(4)
    a.metric("Total customers", len(customers), border=True)
    b.metric("Due today", len(due), border=True)
    c.metric("Pending", len(pending), border=True)
    d.metric("Ready", len(ready), border=True)
    if sewing:
        st.caption(f"{len(sewing)} job(s) currently sewing")
    st.markdown("#### Due today")
    if due:
        st.dataframe(
            pd.DataFrame([{"Name": x["name"], "Phone": x.get("phone") or "—", "Due date": x["due_date"], "Status": x["status"]} for x in due]),
            width="stretch",
            hide_index=True,
            alt="Jobs due today",
        )
        for item in due:
            if st.button(f"Open {item['name']}", key=f"dash_{item['id']}", icon=":material/arrow_forward:"):
                st.session_state.selected_id=item["id"]; st.session_state.page="Customer Details"; st.rerun()
    else: st.success("No jobs are due today.")
    upcoming = []
    for customer in customers:
        if customer.get("status") == "Collected" or not customer.get("due_date"):
            continue
        due_date = date.fromisoformat(customer["due_date"])
        if today < due_date.isoformat() <= (date.today() + timedelta(days=7)).isoformat():
            upcoming.append(customer)
    st.markdown("#### Coming up this week")
    if upcoming:
        st.dataframe(
            pd.DataFrame([{"Name": x["name"], "Phone": x.get("phone") or "—", "Due date": x["due_date"], "Status": x["status"]} for x in upcoming]),
            width="stretch",
            hide_index=True,
            alt="Jobs due within the next seven days",
        )
    else:
        st.caption("No other jobs are due in the next seven days.")
    if customers:
        st.markdown("#### Job status")
        status_counts = {
            status: sum(customer.get("status") == status for customer in customers)
            for status in ["Pending", "Sewing", "Ready", "Collected"]
        }
        for column, status in zip(st.columns(4), status_counts):
            with column:
                st.metric(status, status_counts[status], border=True)

def workshop_page():
    if "workshop_materials" not in st.session_state:
        st.session_state.workshop_materials = []
    if "workshop_active_tool" not in st.session_state:
        st.session_state.workshop_active_tool = None
    if "workshop_next_material_id" not in st.session_state:
        st.session_state.workshop_next_material_id = 0

    st.subheader("Virtual workshop")
    st.caption("Choose a tool, then place fabrics on your cutting table to plan your next piece.")
    table_col, tools_col = st.columns([1.8, 1], gap="large")

    with table_col:
        title_col, clear_col = st.columns([3, 1], vertical_alignment="center")
        title_col.markdown("#### Cutting table")
        with clear_col:
            if st.session_state.workshop_materials and st.button(
                "Clear table",
                icon=":material/delete:",
                key="workshop_clear",
            ):
                st.session_state.workshop_materials = []
        with st.container(border=True):
            active_tool = st.session_state.workshop_active_tool
            if active_tool:
                tool_icons = dict(TAILOR_TOOLS)
                st.badge(
                    f"Selected tool: {active_tool}",
                    icon=tool_icons.get(active_tool, ":material/build:"),
                    color="green",
                )
            if not st.session_state.workshop_materials:
                st.info("Your table is clear. Choose a fabric from the library to place it here.")
            else:
                material_columns = st.columns(3)
                for index, material in enumerate(st.session_state.workshop_materials):
                    with material_columns[index % len(material_columns)]:
                        if material.get("image"):
                            st.image(material["image"], alt=f"Fabric on table: {material['name']}", width="stretch")
                        else:
                            st.image(
                                fabric_preview(material["fabric"]),
                                alt=f"{material['name']} fabric swatch on table",
                                width="stretch",
                            )
                        st.caption(material["name"])
                        if st.button(
                            "Remove",
                            key=f"workshop_remove_{material['id']}",
                            icon=":material/close:",
                            width="stretch",
                        ):
                            st.session_state.workshop_materials = [
                                item for item in st.session_state.workshop_materials
                                if item["id"] != material["id"]
                            ]
                            st.rerun()

    with tools_col:
        st.markdown("#### Tailoring tools")
        for index, (tool, icon) in enumerate(TAILOR_TOOLS):
            selected = st.button(
                tool,
                key=f"workshop_tool_{index}",
                icon=icon,
                type="primary" if st.session_state.workshop_active_tool == tool else "secondary",
                width="stretch",
            )
            if selected:
                st.session_state.workshop_active_tool = tool
                st.rerun()

        st.markdown("#### Fabric library")
        for fabric in FABRIC_SWATCHES:
            with st.container(border=True):
                st.image(fabric_preview(fabric), alt=f"{fabric['name']} fabric sample", width="stretch")
                st.caption(f"{fabric['name']} · {fabric['description']}")
                if st.button(
                    f"Place {fabric['name']}",
                    key=f"workshop_fabric_{fabric['pattern']}",
                    icon=":material/add:",
                    width="stretch",
                ):
                    st.session_state.workshop_next_material_id += 1
                    st.session_state.workshop_materials.append({
                        "id": st.session_state.workshop_next_material_id,
                        "name": fabric["name"],
                        "fabric": fabric,
                    })
                    st.rerun()

        with st.expander("Use your own fabric photo"):
            upload = st.file_uploader(
                "Choose a fabric image",
                type=["png", "jpg", "jpeg", "webp"],
                key="workshop_fabric_upload",
            )
            if upload:
                st.image(upload.getvalue(), alt="Uploaded fabric sample", width="stretch")
                if st.button(
                    "Place uploaded fabric",
                    key="workshop_place_upload",
                    icon=":material/add:",
                    width="stretch",
                ):
                    st.session_state.workshop_next_material_id += 1
                    st.session_state.workshop_materials.append({
                        "id": st.session_state.workshop_next_material_id,
                        "name": upload.name,
                        "image": upload.getvalue(),
                    })
                    st.rerun()

if not st.session_state.logged_in:
    login_page()
else:
    st.sidebar.title("Studio menu")
    st.sidebar.caption("Manage your customers and jobs")
    pages = ["Home", "Add Customer", "Dashboard", "Workshop"]
    current = st.sidebar.radio("Navigation", pages + (["Measurements"] if st.session_state.new_customer else []) + (["Customer Details"] if st.session_state.selected_id else []),
                               index=(pages + (["Measurements"] if st.session_state.new_customer else []) + (["Customer Details"] if st.session_state.selected_id else [])).index(st.session_state.page)
                               if st.session_state.page in pages + (["Measurements"] if st.session_state.new_customer else []) + (["Customer Details"] if st.session_state.selected_id else []) else 0)
    st.session_state.page = current
    if st.sidebar.button("Log out", icon=":material/logout:", width="stretch"):
        st.session_state.logged_in = False; st.session_state.page = "Login"; st.rerun()
    st.sidebar.markdown("#### Export data")
    st.sidebar.download_button("Download CSV", data=export_csv(), file_name="tailor_customers.csv", mime="text/csv", icon=":material/download:", width="stretch")
    st.sidebar.download_button("Download Excel", data=export_excel(), file_name="tailor_customers.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/table_view:", width="stretch")
    st.sidebar.download_button("Download backup", data=backup_bytes(), file_name="tailor_app_backup.json", mime="application/json", icon=":material/archive:", width="stretch")
    if st.session_state.page == "Home": home_page()
    elif st.session_state.page == "Add Customer": add_customer_page()
    elif st.session_state.page == "Measurements": measurements_page()
    elif st.session_state.page == "Customer Details": details_page()
    elif st.session_state.page == "Dashboard": dashboard_page()
    elif st.session_state.page == "Workshop": workshop_page()

st.caption("Tailor Measurement Keeper · Customer records are stored in the app's SQLite database.")
