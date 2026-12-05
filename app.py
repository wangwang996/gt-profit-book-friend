import streamlit as st
import pandas as pd
from io import BytesIO
from datetime import datetime

st.set_page_config(page_title="Gametrade 出单利润台账", layout="wide")
st.title("📊 Gametrade 出单利润台账")

# 全局参数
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

    st.warning("免费 Streamlit 容器休眠重启会清空内存台账！务必定期导出 CSV 备份")
    if st.button("清空全部台账（不可恢复）", key="clear_all"):
        st.session_state["orders"] = pd.DataFrame(
            columns=["时间", "售出金额(日元)", "游戏名称", "淘宝进货价(元)", "垫款人", "备注", "到手人民币", "净利润"]
        )
        st.success("✅ 台账已清空！")

# 清洗函数：强制全部数值列转为 float64，NaN 填充 0.0
def clean_df(df_raw):
    df = df_raw.copy()
    numeric_cols = ["售出金额(日元)", "淘宝进货价(元)", "到手人民币", "净利润"]
    for c in numeric_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64").fillna(0.0)
    return df

# 初始化
if "orders" not in st.session_state:
    st.session_state["orders"] = pd.DataFrame(
        columns=["时间", "售出金额(日元)", "游戏名称", "淘宝进货价(元)", "垫款人", "备注", "到手人民币", "净利润"]
    )
else:
    st.session_state["orders"] = clean_df(st.session_state["orders"])

df = st.session_state["orders"].copy()

# ---------------- 导入 CSV ----------------
st.subheader("📥 导入CSV备份恢复台账")
upload_file = st.file_uploader("上传备份CSV文件恢复数据", type=["csv"], key="upload_csv")
if upload_file is not None:
    try:
        load_df = pd.read_csv(upload_file, encoding="utf-8-sig")
        load_df = clean_df(load_df)
        st.session_state["orders"] = load_df
        st.success("✅ 数据导入成功！")
        df = st.session_state["orders"].copy()
    except Exception as e:
        st.error(f"❌ 导入失败：{e}")

# ---------------- 导出函数 ----------------
def get_csv_bytes(dataframe):
    buf = BytesIO()
    dataframe.to_csv(buf, index=False, encoding="utf-8-sig")
    buf.seek(0)
    return buf.getvalue()

# ---------------- 快速试算 ----------------
st.subheader("⚡快速试算（临时预览，不写入台账）")
col1, col2 = st.columns(2)
sell_jpy = col1.number_input("试算：售价日元", value=0.0, step=100.0, key="test_sell")
buy_cny = col2.number_input("试算：淘宝进货价(元)", value=0.00, step=0.1, format="%.2f", key="test_buy")

if sell_jpy > 0:
    after_platform = sell_jpy * (1 - gt_fee_pct / 100)
    after_fixed = after_platform - gt_fixed_fee_jpy
    rmb_get = after_fixed * rate_jpy_cny * (1 - wise_fee_pct / 100)
    profit = rmb_get - buy_cny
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
        after_platform = sell_jpy_input * (1 - gt_fee_pct / 100)
        after_fixed = after_platform - gt_fixed_fee_jpy
        rmb_get = after_fixed * rate_jpy_cny * (1 - wise_fee_pct / 100)
        profit = rmb_get - buy_price_input
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        new_row = pd.DataFrame([{
            "时间": now_str,
            "售出金额(日元)": float(sell_jpy_input),
            "游戏名称": str(game_name),
            "淘宝进货价(元)": float(buy_price_input),
            "垫款人": str(payer),
            "备注": str(note),
            "到手人民币": round(rmb_get, 2),
            "净利润": round(profit, 2)
        }])
        st.session_state["orders"] = pd.concat([st.session_state["orders"], new_row], ignore_index=True)
        st.success("✅ 订单已加入台账！")
        df = st.session_state["orders"].copy()
    else:
        st.warning("售出金额不能为 0")

# ---------------- 编辑删除：安全取值 ----------------
st.subheader("✏️ 编辑 / 🗑️ 删除单条记录")
if not df.empty:
    idx_input = st.number_input("输入要操作的【原始序号】", min_value=0, max_value=len(df)-1, value=0, key="edit_idx")
    row = df.iloc[idx_input]

    # 安全取值兜底
    def safe_num(v):
        try:
            return float(v)
        except:
            return 0.0

    val_sell = safe_num(row["售出金额(日元)"])
    val_buy = safe_num(row["淘宝进货价(元)"])

    with st.form("edit_form"):
        edit_game = st.text_input("【编辑】游戏名称", value=str(row["游戏名称"]))
        edit_payer = st.text_input("【编辑】垫款人", value=str(row["垫款人"]))
        edit_note = st.text_input("【编辑】备注", value=str(row["备注"]))
        edit_sell = st.number_input("【编辑】售出金额（日元）", value=val_sell, step=100.0)
        edit_buy = st.number_input("【编辑】淘宝进货价（元）", value=val_buy, step=0.1, format="%.2f")

        sub_edit, sub_del = st.columns(2)
        save_btn = sub_edit.form_submit_button("保存修改")
        del_btn = sub_del.form_submit_button("删除这条记录")

        if save_btn:
            after_platform = edit_sell * (1 - gt_fee_pct / 100)
            after_fixed = after_platform - gt_fixed_fee_jpy
            rmb_get = after_fixed * rate_jpy_cny * (1 - wise_fee_pct / 100)
            profit = rmb_get - edit_buy
            df.at[idx_input, "游戏名称"] = edit_game
            df.at[idx_input, "垫款人"] = edit_payer
            df.at[idx_input, "备注"] = edit_note
            df.at[idx_input, "售出金额(日元)"] = float(edit_sell)
            df.at[idx_input, "淘宝进货价(元)"] = float(edit_buy)
            df.at[idx_input, "到手人民币"] = round(rmb_get, 2)
            df.at[idx_input, "净利润"] = round(profit, 2)
            st.session_state["orders"] = df
            st.success("✅ 修改完成！")

        if del_btn:
            df = df.drop(idx_input).reset_index(drop=True)
            st.session_state["orders"] = df
            st.success("✅ 记录已删除！")
            df = st.session_state["orders"].copy()
else:
    st.info("暂无订单，无法编辑删除")

# ---------------- 收益汇总统计 ----------------
st.subheader("📈 收益汇总统计")
today = datetime.now().date()
this_month = datetime.now().strftime("%Y-%m")

df_today = pd.DataFrame(columns=df.columns)
df_month = pd.DataFrame(columns=df.columns)
if not df.empty:
    df["时间"] = pd.to_datetime(df["时间"], errors="coerce")
    df_today = df[df["时间"].dt.date == today]
    df_month = df[df["时间"].dt.strftime("%Y-%m") == this_month]

col_today, col_month = st.columns(2)
with col_today:
    st.markdown("### 📅 今日统计")
    st.write(f"今日成交单数：{len(df_today)} 单")
    st.write(f"今日总到手人民币：{df_today['到手人民币'].sum():.2f} 元")
    st.write(f"今日总进货成本：{df_today['淘宝进货价(元)'].sum():.2f} 元")
    st.write(f"💰 今日净利润合计：{df_today['净利润'].sum():.2f} 元")

with col_month:
    st.markdown("### 📆 当月统计")
    st.write(f"当月成交单数：{len(df_month)} 单")
    st.write(f"当月总到手人民币：{df_month['到手人民币'].sum():.2f} 元")
    st.write(f"当月总进货成本：{df_month['淘宝进货价(元)'].sum():.2f} 元")
    st.write(f"💰 当月净利润合计：{df_month['净利润'].sum():.2f} 元")

# 全部台账汇总
st.markdown("### 📋 全部台账汇总")
if not df.empty:
    total_sell_jpy = df["售出金额(日元)"].sum()
    total_buy_cny = df["淘宝进货价(元)"].sum()
    total_get_cny = df["到手人民币"].sum()
    total_profit = df["净利润"].sum()
    cnt = len(df)
    st.write(f"订单总数：{cnt}｜总售出日元：{total_sell_jpy}")
    st.write(f"合计进货成本：{total_buy_cny:.2f} 元｜合计到手：{total_get_cny:.2f} 元｜合计净利润：{total_profit:.2f} 元")
    st.dataframe(df, use_container_width=True)
else:
    st.info("暂无订单")

# 导出按钮
st.download_button(
    "📥 导出CSV备份",
    data=get_csv_bytes(df),
    file_name="gt_profit_backup.csv",
    mime="text/csv",
    disabled=df.empty,
    key="btn_export"
)
