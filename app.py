import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime

st.set_page_config(page_title="Gametrade 出单利润台账", layout="wide")
st.title("📊 Gametrade 出单利润台账【多人共享版】")

# ========== 数据库初始化 ==========
DB_PATH = "orders.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        time TEXT,
        sell_jpy REAL,
        game_name TEXT,
        buy_cny REAL,
        payer TEXT,
        note TEXT,
        get_cny REAL,
        profit REAL
    )
    ''')
    conn.commit()
    conn.close()

def load_all_data():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM orders ORDER BY time DESC", conn)
    conn.close()
    return df

def insert_row(time, sell_jpy, game_name, buy_cny, payer, note, get_cny, profit):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        INSERT INTO orders (time, sell_jpy, game_name, buy_cny, payer, note, get_cny, profit)
        VALUES (?,?,?,?,?,?,?,?)
    ''', (time, sell_jpy, game_name, buy_cny, payer, note, get_cny, profit))
    conn.commit()
    conn.close()

def update_row(row_id, sell_jpy, game_name, buy_cny, payer, note, get_cny, profit):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        UPDATE orders
        SET sell_jpy=?, game_name=?, buy_cny=?, payer=?, note=?, get_cny=?, profit=?
        WHERE id = ?
    ''', (sell_jpy, game_name, buy_cny, payer, note, get_cny, profit, row_id))
    conn.commit()
    conn.close()

def delete_row(row_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM orders WHERE id = ?", (row_id,))
    conn.commit()
    conn.close()

def clear_all():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM orders")
    conn.commit()
    conn.close()

init_db()
df = load_all_data()

# ========== 侧边栏全局参数 ==========
with st.sidebar:
    st.header("⚙️ 全局参数")
    rate_jpy_cny = st.number_input(
        "汇率 日元→人民币",
        value=0.0410,
        step=0.0001,
        format="%.4f",
        key="rate_input"
    )
    gt_fee_pct = st.number_input(
        "Gametrade 平台费率(%)",
        value=8.80,
        step=0.01,
        format="%.2f",
        key="gt_fee"
    )
    gt_fixed_fee_jpy = st.number_input(
        "GT提现固定手续费(日元)",
        value=0,
        step=100,
        key="gt_fixed"
    )
    wise_fee_pct = st.number_input(
        "Wise兑换费率(%)",
        value=0.00,
        step=0.01,
        format="%.2f",
        key="wise_fee"
    )

    st.warning("Streamlit免费云偶尔会清理文件，重要数据记得定期导出CSV！")
    if st.button("清空全部台账（不可恢复）", key="clear_all"):
        clear_all()
        st.success("✅ 全部台账清空！")
        st.rerun()

# 计算函数
def calc_profit(sell_jpy, buy_cny):
    after_platform = sell_jpy * (1 - gt_fee_pct / 100)
    after_fixed = after_platform - gt_fixed_fee_jpy
    rmb_get = after_fixed * rate_jpy_cny * (1 - wise_fee_pct / 100)
    profit = rmb_get - buy_cny
    return round(rmb_get, 2), round(profit, 2)

# ---------------- 导入 CSV 批量恢复 ----------------
st.subheader("📥 导入CSV备份恢复台账")
upload_file = st.file_uploader("上传备份CSV批量导入", type=["csv"], key="upload_csv")
if upload_file is not None:
    try:
        load_df = pd.read_csv(upload_file, encoding="utf-8-sig")
        for _, r in load_df.iterrows():
            get, prof = calc_profit(float(r["售出金额(日元)"]), float(r["淘宝进货价(元)"]))
            insert_row(
                str(r["时间"]),
                float(r["售出金额(日元)"]),
                str(r["游戏名称"]),
                float(r["淘宝进货价(元)"]),
                str(r["垫款人"]),
                str(r["备注"]),
                get,
                prof
            )
        st.success("✅ CSV批量导入完成！")
        st.rerun()
    except Exception as e:
        st.error(f"❌ 导入失败：{e}")

# ---------------- 快速试算 ----------------
st.subheader("⚡快速试算（临时预览，不写入台账）")
col1, col2 = st.columns(2)
sell_jpy = col1.number_input("试算：售价日元", value=0.0, step=100.0, key="test_sell")
buy_cny = col2.number_input("试算：淘宝进货价(元)", value=0.00, step=0.1, format="%.2f", key="test_buy")

if sell_jpy > 0:
    rmb_get, profit = calc_profit(sell_jpy, buy_cny)
    st.write(f"试算到手人民币：{rmb_get:.2f} 元｜试算净利润：{profit:.2f} 元")

# ---------------- 添加新订单 ----------------
st.subheader("➕ 添加新订单（自动记录北京时间）")
sell_jpy_input = st.number_input("售出金额（日元）", value=0.0, step=100.0, key="add_sell")
game_name = st.text_input("游戏名称", key="add_game")
buy_price_input = st.number_input("淘宝进货价（元）", value=0.00, step=0.1, format="%.2f", key="add_buy")
payer = st.text_input("垫款人", key="add_payer")
note = st.text_input("备注", key="add_note")

if st.button("✅ 添加订单到台账", key="btn_add"):
    if sell_jpy_input > 0:
        rmb_get, profit = calc_profit(sell_jpy_input, buy_price_input)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insert_row(now_str, sell_jpy_input, game_name, buy_price_input, payer, note, rmb_get, profit)
        st.success("✅ 订单已入库！所有人刷新页面就能看到")
        st.rerun()
    else:
        st.warning("售出金额不能为 0")

# ---------------- 编辑 / 删除 ----------------
st.subheader("✏️ 编辑 / 🗑️ 删除单条记录")
if not df.empty:
    id_list = df["id"].tolist()
    selected_id = st.selectbox("选择要操作记录ID", id_list)
    row = df[df["id"] == selected_id].iloc[0]

    def safe_num(v):
        try:
            return float(v)
        except:
            return 0.0

    val_sell = safe_num(row["sell_jpy"])
    val_buy = safe_num(row["buy_cny"])

    with st.form("edit_form"):
        edit_game = st.text_input("【编辑】游戏名称", value=str(row["game_name"]))
        edit_payer = st.text_input("【编辑】垫款人", value=str(row["payer"]))
        edit_note = st.text_input("【编辑】备注", value=str(row["note"]))
        edit_sell = st.number_input("【编辑】售出金额（日元）", value=val_sell, step=100.0)
        edit_buy = st.number_input("【编辑】淘宝进货价（元）", value=val_buy, step=0.1, format="%.2f")

        sub_edit, sub_del = st.columns(2)
        save_btn = sub_edit.form_submit_button("保存修改")
        del_btn = sub_del.form_submit_button("删除这条记录")

        if save_btn:
            rmb_get, profit = calc_profit(edit_sell, edit_buy)
            update_row(selected_id, edit_sell, edit_game, edit_buy, edit_payer, edit_note, rmb_get, profit)
            st.success("✅ 修改已保存，其他人刷新可见")
            st.rerun()

        if del_btn:
            delete_row(selected_id)
            st.success("✅ 记录已删除")
            st.rerun()
else:
    st.info("暂无订单，无法编辑删除")

# ---------------- 汇总统计 ----------------
st.subheader("📈 收益汇总统计")
if not df.empty:
    df["time"] = pd.to_datetime(df["time"], errors="coerce")
    today = datetime.now().date()
    this_month = datetime.now().strftime("%Y-%m")
    df_today = df[df["time"].dt.date == today]
    df_month = df[df["time"].dt.strftime("%Y-%m") == this_month]

    col_today, col_month = st.columns(2)
    with col_today:
        st.markdown("### 📅 今日统计")
        st.write(f"今日成交单数：{len(df_today)} 单")
        st.write(f"今日总到手人民币：{df_today['get_cny'].sum():.2f} 元")
        st.write(f"今日总进货成本：{df_today['buy_cny'].sum():.2f} 元")
        st.write(f"💰 今日净利润合计：{df_today['profit'].sum():.2f} 元")

    with col_month:
        st.markdown("### 📆 当月统计")
        st.write(f"当月成交单数：{len(df_month)} 单")
        st.write(f"当月总到手人民币：{df_month['get_cny'].sum():.2f} 元")
        st.write(f"当月总进货成本：{df_month['buy_cny'].sum():.2f} 元")
        st.write(f"💰 当月净利润合计：{df_month['profit'].sum():.2f} 元")

    st.markdown("### 📋 全部台账汇总")
    total_sell_jpy = df["sell_jpy"].sum()
    total_buy_cny = df["buy_cny"].sum()
    total_get_cny = df["get_cny"].sum()
    total_profit = df["profit"].sum()
    cnt = len(df)
    st.write(f"订单总数：{cnt}｜总售出日元：{total_sell_jpy}")
    st.write(f"合计进货成本：{total_buy_cny:.2f} 元｜合计到手：{total_get_cny:.2f} 元｜合计净利润：{total_profit:.2f} 元")

    show_df = df.rename(columns={
        "time": "时间",
        "sell_jpy": "售出金额(日元)",
        "game_name": "游戏名称",
        "buy_cny": "淘宝进货价(元)",
        "payer": "垫款人",
        "note": "备注",
        "get_cny": "到手人民币",
        "profit": "净利润"
    })[["时间", "售出金额(日元)", "游戏名称", "淘宝进货价(元)", "垫款人", "备注", "到手人民币", "净利润"]]
    st.dataframe(show_df, use_container_width=True)

    # 导出
    csv_buf = show_df.to_csv(index=False, encoding="utf-8-sig")
    st.download_button(
        "📥 导出CSV备份",
        data=csv_buf,
        file_name="gt_profit_shared_backup.csv",
        mime="text/csv",
        key="export_btn"
    )
else:
    st.info("暂无订单")
