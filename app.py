"""Ameer Stock inventory dashboard. Run with streamlit run ameerstock.py."""
import pandas as pd
import streamlit as st
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import stock_store as store

st.set_page_config(page_title="Ameer Stock", page_icon="📦", layout="wide")
demo_mode = globals().get("DEMO_MODE", False)
if demo_mode:
    if "demo_directory" not in st.session_state:
        from demo_data import seed_demo
        st.session_state.demo_directory = TemporaryDirectory(prefix="ameer-demo-")
        demo_path = Path(st.session_state.demo_directory.name) / "demo.db"
        store.initialize(demo_path)
        seed_demo(demo_path)
    db_path = Path(st.session_state.demo_directory.name) / "demo.db"
    st.sidebar.info("Demo workspace · Fictional data for this session.")
else:
    db_path = store.DB_PATH
store.initialize(db_path)
items = store.products(db_path)
events = store.history(db_path)
threshold = store.low_stock_threshold(db_path)

st.sidebar.title("Ameer Stock")
page = st.sidebar.radio("Navigation", ["Dashboard", "Products", "Stock Management", "Reports", "Settings"])
st.sidebar.caption("Inventory management")


def money(value):
    return f"₦{value:,.2f}"


def product_label(item):
    return f"{item['name']} (ID {item['id']})"


def inventory_table(records):
    return pd.DataFrame(records).rename(columns={
        "id": "ID", "name": "Product", "price": "Selling price (₦)", "unit_cost": "Average cost (₦)",
        "quantity": "Quantity", "category": "Category", "condition": "Condition",
        "available": "Available", "description": "Description",
    })


if page == "Dashboard":
    st.title("Dashboard")
    st.caption("Current inventory overview")
    low = [p for p in items if p["quantity"] <= threshold]
    columns = st.columns(4)
    columns[0].metric("Products", len(items))
    columns[1].metric("Stock units", sum(p["quantity"] for p in items))
    columns[2].metric("Low stock", len(low))
    columns[3].metric("Retail stock value", money(sum(p["price"] * p["quantity"] for p in items)))
    today_sales = [e for e in events if e["action_type"] == "Sale" and e["timestamp"][:10] == date.today().isoformat()]
    known_today = [e for e in today_sales if e["profit_amount"] is not None]
    daily = st.columns(2)
    daily[0].metric("Today's sales", money(sum(e["total_amount"] for e in today_sales)))
    daily[1].metric("Today's tracked gross profit", money(sum(e["profit_amount"] for e in known_today))
                    if known_today else "—")
    if len(known_today) < len(today_sales):
        st.caption("Some sales have no recorded cost and are excluded from profit.")
    st.subheader("Inventory")
    search = st.text_input("Search products")
    only_low = st.checkbox("Show low stock only")
    filtered = [p for p in items if search.casefold() in p["name"].casefold()
                and (not only_low or p["quantity"] <= threshold)]
    if filtered:
        st.dataframe(inventory_table(filtered), hide_index=True)
    else:
        st.info("No matching products.")
    if low:
        st.caption(f"Low stock means {threshold} units or fewer.")

elif page == "Products":
    st.title("Products")
    register, edit = st.tabs(["Register", "Edit product"])
    categories = ["Food", "Drinks", "Electronics", "Clothing", "Other"]
    conditions = ["New", "Used", "Damaged"]
    with register:
        with st.form("register_product", clear_on_submit=True):
            name = st.text_input("Product name")
            price = st.number_input("Selling price per unit (₦)", min_value=0.0, step=0.01)
            cost = st.number_input("Purchase cost per unit (₦)", min_value=0.0, value=None, step=0.01,
                                   help="Leave blank if unknown. Enter 0 only for free stock.")
            quantity = st.number_input("Initial quantity", min_value=0, step=1)
            category = st.selectbox("Category", categories)
            condition = st.radio("Condition", conditions, horizontal=True)
            available = st.checkbox("Available for sale", value=True)
            description = st.text_area("Description")
            submitted = st.form_submit_button("Register product")
        if submitted:
            try:
                store.add_product(name, price, quantity, category, condition, available, description, db_path, unit_cost=cost)
                st.success("Product registered.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    with edit:
        if not items:
            st.info("Register a product first.")
        else:
            item = st.selectbox("Product to edit", items, format_func=product_label)
            with st.form(f"edit_{item['id']}"):
                name = st.text_input("Product name", value=item["name"])
                price = st.number_input("Selling price per unit (₦)", min_value=0.0, value=float(item["price"]), step=0.01)
                has_cost = st.checkbox("Average purchase cost is known", value=item["unit_cost"] is not None)
                cost = st.number_input("Average purchase cost per unit (₦)", min_value=0.0,
                                       value=float(item["unit_cost"] or 0), step=0.01)
                category_options = list(dict.fromkeys(categories + [item["category"] or "Other"]))
                condition_options = list(dict.fromkeys(conditions + [item["condition"] or "New"]))
                category = st.selectbox("Category", category_options, index=category_options.index(item["category"] or "Other"))
                condition = st.radio("Condition", condition_options, index=condition_options.index(item["condition"] or "New"), horizontal=True)
                available = st.checkbox("Available for sale", value=bool(item["available"]))
                description = st.text_area("Description", value=item["description"] or "")
                saved = st.form_submit_button("Save changes")
            if saved:
                try:
                    store.edit_product(item["id"], name, price, category, condition, available, description, db_path,
                                       unit_cost=cost if has_cost else None)
                    st.success("Product updated.")
                except ValueError as exc:
                    st.error(str(exc))

elif page == "Stock Management":
    st.title("Stock management")
    if not items:
        st.info("Register a product first.")
    else:
        item = st.selectbox("Product", items, format_func=product_label)
        cost_label = money(item["unit_cost"]) if item["unit_cost"] is not None else "Unknown"
        st.write(f"Stock on hand **{item['quantity']}** · Selling price **{money(item['price'])}** · Average cost **{cost_label}**")
        action = st.radio("Action", ["Restock", "Sale"], horizontal=True)
        with st.form("stock_movement"):
            quantity = st.number_input("Quantity", min_value=1, step=1)
            if action == "Restock":
                has_cost = st.checkbox("Purchase cost is known", value=item["unit_cost"] is not None)
                cost = st.number_input("Purchase cost per new unit (₦)", min_value=0.0,
                                       value=float(item["unit_cost"] or 0), step=0.01)
            else:
                has_cost, cost = False, 0.0
            submitted = st.form_submit_button("Record movement")
        if submitted:
            try:
                balance = store.move_stock(item["id"], action, quantity, db_path, purchase_cost=cost if has_cost else None)
                st.success(f"{action} recorded. Remaining stock: {balance}.")
            except ValueError as exc:
                st.error(str(exc))
        with st.expander("Delete product"):
            st.warning("This permanently removes the product. Past transactions remain in reports.")
            confirmed = st.checkbox("Confirm deletion")
            if st.button("Delete product", disabled=not confirmed):
                try:
                    store.remove_product(item["id"], db_path)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

elif page == "Reports":
    st.title("Reports")
    sales = [event for event in events if event["action_type"] == "Sale"]
    columns = st.columns(4)
    columns[0].metric("Retail stock value", money(sum(p["price"] * p["quantity"] for p in items)))
    columns[1].metric("Sales revenue", money(sum(e["total_amount"] for e in sales)))
    columns[2].metric("Units sold", sum(e["quantity_changed"] for e in sales))
    tracked = [e for e in sales if e["profit_amount"] is not None]
    columns[3].metric("Tracked gross profit", money(sum(e["profit_amount"] for e in tracked)) if tracked else "—")
    if len(tracked) < len(sales):
        st.info(f"{len(sales) - len(tracked)} sales lack a recorded cost and are excluded from profit.")
    st.caption("Gross profit is sales revenue minus recorded purchase cost. Expenses are excluded.")
    activity, sale_tab, charts = st.tabs(["Activity history", "Sales history", "Charts"])
    for tab, records, filename in [(activity, events, "activity.csv"), (sale_tab, sales, "sales.csv")]:
        with tab:
            if records:
                frame = pd.DataFrame(records)
                st.dataframe(frame, hide_index=True)
                st.download_button("Download CSV", frame.to_csv(index=False).encode("utf-8-sig"),
                                   file_name=filename, mime="text/csv", key=filename)
            else:
                st.info("No records yet.")
    with charts:
        if items:
            st.subheader("Stock by product")
            maximum = max(p["quantity"] for p in items) or 1
            for product in sorted(items, key=lambda p: p["quantity"], reverse=True):
                st.progress(product["quantity"] / maximum,
                            text=f"{product_label(product)} · {product['quantity']} units")
        if sales:
            revenue = pd.DataFrame(sales)
            revenue["date"] = revenue["timestamp"].str[:10]
            st.subheader("Daily sales revenue")
            daily = revenue.groupby("date")["total_amount"].sum().sort_index()
            maximum = daily.max() or 1
            for date, amount in daily.items():
                st.progress(float(amount / maximum), text=f"{date} · {money(amount)}")
        if not items and not sales:
            st.info("Charts will appear when inventory or sales are recorded.")

elif page == "Settings":
    st.title("Settings")
    with st.form("settings"):
        value = st.number_input("Low stock threshold", min_value=0, value=threshold, step=1)
        saved = st.form_submit_button("Save settings")
    if saved:
        store.set_low_stock_threshold(value, db_path)
        st.success("Settings saved.")
