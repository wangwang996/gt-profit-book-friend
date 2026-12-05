# -*- coding: utf-8 -*-
"""
Gametrade 出单利润台账（独立版，给朋友使用）
- 数据默认保存在同目录 ledger.csv，启动自动读取
- 快速试算不写台账；添加订单写入台账并落盘
- 北京时间自动记录
依赖: streamlit, pandas
运行: streamlit run app.py
"""

import os
import csv
import io
import datetime
from zoneinfo import ZoneInfo

import streamlit as st
import pandas as pd

# ---------- 常量 ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "ledger.csv")
CN_TZ = ZoneInfo("Asia/Shanghai")

ORDER_FIELDS = [
    "时间", "游戏名称", "售出金额(日元)", "淘宝进货价(元)",
    "平台扣费后(日元)", "到手人民币(元)", "净利润(元)", "利润率(%)",
    "垫款人", "备注",
]

# ---------- 页面配置 ----------
st.set_page_config(page_title="Gametrade 出单利润台账", layout="wide")


# ---------- 计算逻辑 ----------
def calc_order(sale_jpy, cost_rmb, fx_rate, platform_fee_pct, fixed_withdraw_jpy, wise_fee_pct):
    """返回该订单的拆分金额与利润（dict）。"""
    sale_jpy = float(sale_jpy or 0)
    cost_rmb = float(cost_rmb or 0)

    after_platform = sale_jpy * (1 - platform_fee_pct / 100.0)          # 扣平台佣金后日元
    after_fixed = after_platform - float(fixed_withdraw_jpy or 0)        # 扣提现固定费后日元
    after_fixed = max(after_fixed, 0.0)
    rmb_before_wise = after_fixed * fx_rate                              # 折人民币（扣 Wise 前）
    final_rmb = rmb_before_wise * (1 - wise_fee_pct / 100.0)            # 到手人民币
    profit = final_rmb - cost_rmb                                        # 净利润
    profit_rate = (profit / cost_rmb * 100.0) if cost_rmb > 0 else None  # 利润率

    return {
        "平台扣费后(日元)": round(after_platform, 2),
        "到手人民币(元)": round(final_rmb, 2),
        "净利润(元)": round(profit, 2),
        "利润率(%)": round(profit_rate, 2) if profit_rate is not None else "",
    }


def now_str():
    return datetime.datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")


# ---------- 本地 CSV 持久化 ----------
def load_orders():
    if not os.path.exists(CSV_PATH):
        return []
    rows = []
    try:
        with open(CSV_PATH, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append({k: row.get(k, "") for k in ORDER_FIELDS})
    except Exception as e:
        st.warning(f"读取台账文件失败：{e}")
    return rows


def save_orders(orders):
    with open(CSV_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=ORDER_FIELDS)
        writer.writeheader()
        for row in orders:
            writer.writerow({k: row.get(k, "") for k in ORDER_FIELDS})


def orders_to_csv_bytes(orders):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=ORDER_FIELDS)
    writer.writeheader()
    for row in orders:
        writer.writerow({k: row.get(k, "") for k in ORDER_FIELDS})
    return buf.getvalue().encode("utf-8-sig")


# ---------- 初始化 session_state ----------
if "orders" not in st.session_state:
    st.session_state.orders = load_orders()

# ---------- 侧边栏：全局参数 ----------
with st.sidebar:
    st.markdown("## ⚙️ 全局参数")

    fx_rate = st.number_input(
        "汇率 日元→人民币", min_value=0.0, value=0.0410, step=0.0001, format="%.4f"
    )
    platform_fee_pct = st.number_input(
        "Gametrade 平台费率(%)", min_value=0.0, max_value=100.0, value=8.80, step=0.1
    )
    fixed_withdraw_jpy = st.number_input(
        "GT 提现固定手续费(日元)", min_value=0.0, value=0.0, step=1.0
    )
    wise_fee_pct = st.number_input(
        "Wise 兑换费率(%)", min_value=0.0, max_value=100.0, value=0.00, step=0.1
    )

    st.markdown("---")
    st.warning("Streamlit 免费容器休眠重启会清空内存台账！请定期导出台账 CSV 备份。")

    backup_name = f"ledger_backup_{datetime.datetime.now(CN_TZ).strftime('%Y%m%d_%H%M%S')}.csv"
    st.download_button(
        "💾 一键备份到本地 CSV",
        data=orders_to_csv_bytes(st.session_state.orders) if st.session_state.orders else "",
        file_name=backup_name,
        mime="text/csv",
        disabled=not st.session_state.orders,
    )

    st.markdown("---")
    confirm_clear = st.checkbox("我确认要清空全部台账（不可恢复）")
    if st.button("🗑️ 清空全部台账", type="primary", disabled=not confirm_clear):
        st.session_state.orders = []
        save_orders([])
        st.rerun()

# ---------- 主标题 ----------
st.markdown("# 📊 Gametrade 出单利润台账 ｜ 独立版")

# ---------- 快速试算 ----------
st.markdown("## ⚡ 快速试算（临时预览，不写入台账）")
c1, c2 = st.columns(2)
with c1:
    quick_sale = st.number_input("试算：售价日元", min_value=0, value=0, step=100)
with c2:
    quick_cost = st.number_input("试算：淘宝进货价(元)", min_value=0.0, value=0.00, step=1.0)

if quick_sale > 0:
    quick = calc_order(quick_sale, quick_cost, fx_rate, platform_fee_pct, fixed_withdraw_jpy, wise_fee_pct)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("平台扣费后(日元)", f"{quick['平台扣费后(日元)']:,.2f}")
    k2.metric("到手人民币(元)", f"{quick['到手人民币(元)']:,.2f}")
    k3.metric("净利润(元)", f"{quick['净利润(元)']:,.2f}")
    k4.metric("利润率(%)", quick["利润率(%)"] if quick["利润率(%)"] != "" else "—")

st.markdown("---")

# ---------- 添加新订单 ----------
st.markdown("## ➕ 添加新订单（自动记录北京时间）")
with st.form("add_order_form", clear_on_submit=True):
    col_a, col_b = st.columns(2)
    with col_a:
        sale_jpy = st.number_input("售出金额（日元）", min_value=0, value=0, step=100)
        game_name = st.text_input("游戏名称", placeholder="例：ブルーロックPWC")
        cost_rmb = st.number_input("淘宝进货价（元）", min_value=0.0, value=0.00, step=1.0)
    with col_b:
        payer = st.text_input("垫款人", placeholder="例：A / 自己")
        remark = st.text_area("备注", placeholder="选填")
    add_flag = st.checkbox("添加订单到台账", value=True)
    submitted = st.form_submit_button("提交订单", type="primary")

if submitted:
    if sale_jpy <= 0:
        st.error("请输入有效的售出金额（日元）。")
    else:
        res = calc_order(sale_jpy, cost_rmb, fx_rate, platform_fee_pct, fixed_withdraw_jpy, wise_fee_pct)
        row = {
            "时间": now_str(),
            "游戏名称": game_name.strip(),
            "售出金额(日元)": sale_jpy,
            "淘宝进货价(元)": round(cost_rmb, 2),
            "平台扣费后(日元)": res["平台扣费后(日元)"],
            "到手人民币(元)": res["到手人民币(元)"],
            "净利润(元)": res["净利润(元)"],
            "利润率(%)": res["利润率(%)"],
            "垫款人": payer.strip(),
            "备注": remark.strip(),
        }
        if add_flag:
            st.session_state.orders.append(row)
            save_orders(st.session_state.orders)
            st.success(f"已入账：净利润 ¥{row['净利润(元)']:,.2f}")
        else:
            st.info("已按“不写入台账”处理，仅本地预览本条结果。")
        st.dataframe(pd.DataFrame([row]), use_container_width=True, hide_index=True)

st.markdown("---")

# ---------- 台账汇总 ----------
st.markdown("## 📒 台账明细")
orders = st.session_state.orders

if not orders:
    st.info("暂无订单，先在上方添加第一笔。")
else:
    df = pd.DataFrame(orders)
    for col in ["售出金额(日元)", "淘宝进货价(元)", "到手人民币(元)", "净利润(元)"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    total_count = len(df)
    total_sale_jpy = df["售出金额(日元)"].sum()
    total_cost = df["淘宝进货价(元)"].sum()
    total_final_rmb = df["到手人民币(元)"].sum()
    total_profit = df["净利润(元)"].sum()
    avg_rate = (total_profit / total_cost * 100) if total_cost > 0 else None

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("订单数", total_count)
    m2.metric("总售出(日元)", f"{total_sale_jpy:,.0f}")
    m3.metric("总进货(元)", f"{total_cost:,.2f}")
    m4.metric("总到手(元)", f"{total_final_rmb:,.2f}")
    m5.metric("总净利润(元)", f"{total_profit:,.2f}")
    m6.metric("平均利润率(%)", f"{avg_rate:.2f}" if avg_rate is not None else "—")

    st.dataframe(df, use_container_width=True, hide_index=True)

    # 按游戏汇总
    st.markdown("### 🎮 按游戏汇总")
    by_game = (
        df.groupby("游戏名称", dropna=False)
        .agg(
            订单数=("售出金额(日元)", "count"),
            售出日元=("售出金额(日元)", "sum"),
            进货元=("淘宝进货价(元)", "sum"),
            净利润元=("净利润(元)", "sum"),
        )
        .reset_index()
    )
    st.dataframe(by_game, use_container_width=True, hide_index=True)
#（注：内容由AI生成）
