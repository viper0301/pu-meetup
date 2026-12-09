import streamlit as st
import requests
import math
import folium
from streamlit_folium import st_folium
from streamlit_geolocation import streamlit_geolocation

# ================= 頁面基本設定 =================
st.set_page_config(
    page_title="靜宜沙鹿校園生活揪團網",
    page_icon="🎓",
    layout="wide"
)

# 預設中心點：靜宜大學 / 沙鹿北勢東路商圈
MAP_START = [24.2258, 120.5772]

CATEGORIES = [
    "📚 專題討論／期中期末讀書會",
    "🏸 體育館羽球／籃球約戰",
    "🛵 沙鹿／台中市區共乘拼車",
    "📦 校園二手物／教科書面交"
]

# 讀取 Secrets
try:
    GAS_URL = st.secrets["GAS_WEB_APP_URL"]
    GAS_TOKEN = st.secrets["GAS_API_TOKEN"]
except Exception:
    st.error("⚠️ 尚未設定 `GAS_WEB_APP_URL` 或 `GAS_API_TOKEN`，請檢查 `.streamlit/secrets.toml` 或雲端 Secrets 設定。")
    st.stop()

# ================= 工具函式 =================
def haversine(lat1, lon1, lat2, lon2):
    """計算兩組經緯度之間的直線距離（公里）"""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

@st.cache_data(ttl=15)
def fetch_events():
    try:
        res = requests.get(
            GAS_URL,
            params={"action": "listEvents", "token": GAS_TOKEN},
            timeout=10
        )
        data = res.json()
        if data.get("status") == "ok":
            return data.get("data", [])
        else:
            st.error(f"API 錯誤：{data.get('message')}")
            return []
    except Exception as e:
        st.error(f"連線至後端失敗：{e}")
        return []

# ================= 側邊欄：定位與篩選設定 =================
with st.sidebar:
    st.header("📍 你的出發位置")
    loc_mode = st.radio("定位方式", ["瀏覽器自動定位", "手動輸入座標"], horizontal=True)
    
    user_lat, user_lng = MAP_START[0], MAP_START[1]
    
    if loc_mode == "瀏覽器自動定位":
        st.caption("點擊下方按鈕授權取得目前位置：")
        loc = streamlit_geolocation()
        if loc and loc.get("latitude") is not None:
            user_lat = loc["latitude"]
            user_lng = loc["longitude"]
            st.success(f"已取得位置：{user_lat:.4f}, {user_lng:.4f}")
        else:
            st.info(f"尚未授權定位，暫以靜宜大學為預設基準點。")
    else:
        user_lat = st.number_input("緯度 (Latitude)", value=MAP_START[0], format="%.5f")
        user_lng = st.number_input("經度 (Longitude)", value=MAP_START[1], format="%.5f")

    st.divider()
    st.header("🔍 活動篩選條件")
    selected_cat = st.selectbox("活動類別", ["全部類別"] + CATEGORIES)
    max_dist = st.slider("距離上限（公里）", min_value=0.5, max_value=30.0, value=10.0, step=0.5)
    
    # 加分題 A：關鍵字搜尋與額滿隱藏
    keyword = st.text_input("🔎 搜尋活動名稱或地標", placeholder="輸入關鍵字，例如：圖書館、羽球...")
    hide_full = st.checkbox("🙈 隱藏已額滿活動", value=False)

    if st.button("🔄 重新整理最新資料", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ================= 主畫面標題 =================
st.title("🎓 靜宜沙鹿校園生活揪團網")
st.markdown("專為靜宜同學與沙鹿生活圈打造的即時揪團平台——找讀書夥伴、約打球、共乘分攤油錢一站搞定！")

tab1, tab2 = st.tabs(["📋 探索附近揪團", "➕ 發起新揪團（地圖選點）"])

# ================= 分頁一：探索附近揪團 =================
with tab1:
    events = fetch_events()
    
    # 計算距離並套用篩選
    filtered_events = []
    for ev in events:
        dist = haversine(user_lat, user_lng, ev["lat"], ev["lng"])
        ev["distance"] = dist
        
        if selected_cat != "全部類別" and ev["category"] != selected_cat:
            continue
        if dist > max_dist:
            continue
        if hide_full and ev["current_people"] >= ev["max_people"]:
            continue
        if keyword.strip():
            kw = keyword.strip().lower()
            if kw not in ev["title"].lower() and kw not in ev["location_name"].lower():
                continue
        filtered_events.append(ev)

    # 依距離由近到遠排序
    filtered_events.sort(key=lambda x: x["distance"])

    col_list, col_map = st.columns([1.15, 1])

    with col_list:
        st.subheader(f"找到 {len(filtered_events)} 個符合條件的活動")
        if not filtered_events:
            st.warning("目前沒有符合條件的揪團，試著放寬距離限制，或切換到「發起新揪團」自己開一團吧！")
        
        for ev in filtered_events:
            is_full = ev["current_people"] >= ev["max_people"]
            status_badge = "🔴 已額滿" if is_full else f"🟢 尚餘 {ev['max_people'] - ev['current_people']} 名額"
            
            with st.container(border=True):
                st.markdown(f"### {ev['title']}")
                st.caption(f"{ev['category']} ｜ 主揪：**{ev['host_name']}** ｜ 距離你約 **{ev['distance']:.2f} km**")
                
                c1, c2 = st.columns(2)
                c1.write(f"📍 地點：**{ev['location_name']}**")
                c2.write(f"🕒 時間：**{ev['event_time']}**")
                
                st.write(f"👥 人數進度：**{ev['current_people']} / {ev['max_people']} 人**（{status_badge}）")
                if ev.get("description"):
                    st.info(ev["description"])

                # Google Maps 外部導航連結
                gmap_url = f"https://www.google.com/maps/dir/?api=1&origin={user_lat},{user_lng}&destination={ev['lat']},{ev['lng']}"
                st.link_button("🗺️ 開啟 Google Maps 路線導航", gmap_url)

                # 加分題 B：名單檢視功能與報名表單
                with st.expander("👀 查看已報名名單 / 我要報名"):
                    participants = ev.get("participants", [])
                    st.write("**目前成員名單：** " + ("、".join(participants) if participants else "尚無人報名"))
                    
                    if is_full:
                        st.error("此活動名額已滿，無法再報名。")
                    else:
                        with st.form(key=f"join_form_{ev['event_id']}"):
                            j_name = st.text_input("你的暱稱（必填）", placeholder="例如：資管小溫")
                            j_contact = st.text_input("聯絡方式（LINE ID 或 IG，選填）")
                            submitted = st.form_submit_button("✅ 確認報名此活動")
                            
                            if submitted:
                                if not j_name.strip():
                                    st.warning("請輸入你的暱稱！")
                                else:
                                    payload = {
                                        "action": "joinEvent",
                                        "token": GAS_TOKEN,
                                        "event_id": ev["event_id"],
                                        "user_name": j_name.strip(),
                                        "contact": j_contact.strip()
                                    }
                                    r = requests.post(GAS_URL, json=payload, timeout=10).json()
                                    if r.get("status") == "ok":
                                        st.success(r.get("message"))
                                        st.cache_data.clear()
                                        st.rerun()
                                    else:
                                        st.error(r.get("message"))

    with col_map:
        st.subheader("🗺️ 活動分布地圖")
        m = folium.Map(location=[user_lat, user_lng], zoom_start=14)
        
        # 標記使用者位置
        folium.Marker(
            [user_lat, user_lng],
            popup="你的目前位置",
            tooltip="你在這裡",
            icon=folium.Icon(color="red", icon="user", prefix="fa")
        ).add_to(m)

        # 標記各活動位置
        for ev in filtered_events:
            folium.Marker(
                [ev["lat"], ev["lng"]],
                popup=f"<b>{ev['title']}</b><br>{ev['location_name']}<br>時間：{ev['event_time']}",
                tooltip=f"{ev['title']} ({ev['distance']:.1f}km)",
                icon=folium.Icon(color="blue", icon="info-sign")
            ).add_to(m)

        st_folium(m, width="100%", height=550, key="view_map")

# ================= 分頁二：發起新揪團 =================
with tab2:
    st.subheader("📌 步驟一：在地圖上點擊聚會地點")
    st.caption("請直接點擊下方地圖中的集合位置，系統會自動抓取經緯度座標（未選點將無法送出）。")

    pick_map = folium.Map(location=MAP_START, zoom_start=15)
    pick_map.add_child(folium.LatLngPopup())
    map_output = st_folium(pick_map, width="100%", height=400, key="pick_map")

    picked_lat, picked_lng = None, None
    if map_output and map_output.get("last_clicked"):
        picked_lat = map_output["last_clicked"]["lat"]
        picked_lng = map_output["last_clicked"]["lng"]
        st.success(f"✅ 已鎖定聚會座標：緯度 `{picked_lat:.6f}`，經度 `{picked_lng:.6f}`")
    else:
        st.warning("⚠️ 尚未點擊地圖選擇聚會地點！")

    st.subheader("📝 步驟二：填寫揪團資訊")
    with st.form("create_event_form"):
        title = st.text_input("活動標題（必填）", placeholder="例如：蓋夏圖書館 3F 資料庫正規化期中衝刺")
        category = st.selectbox("活動類別", CATEGORIES)
        location_name = st.text_input("聚會地標名稱（必填）", placeholder="例如：靜宜大學蓋夏圖書館一樓大廳")
        
        c1, c2, c3 = st.columns(3)
        event_time = c1.text_input("活動時間（必填）", placeholder="例如：12/12 (六) 14:00")
        max_people = c2.number_input("需求總人數（含主揪）", min_value=2, max_value=30, value=4)
        host_name = c3.text_input("主揪暱稱（必填）", placeholder="例如：資管4B桓瑄")
        
        description = st.text_area("活動說明與備註", placeholder="說明攜帶物品、費用分攤方式或聯絡資訊...")
        
        create_btn = st.form_submit_button("🚀 發布揪團活動")
        
        if create_btn:
            if picked_lat is None or picked_lng is None:
                st.error("❌ 請先在上方地圖點擊聚會地點，取得經緯度後才能送出！")
            elif not title.strip() or not location_name.strip() or not event_time.strip() or not host_name.strip():
                st.error("❌ 請完整填寫所有必填欄位（標題、地標、時間、主揪暱稱）！")
            else:
                payload = {
                    "action": "createEvent",
                    "token": GAS_TOKEN,
                    "title": title.strip(),
                    "category": category,
                    "location_name": location_name.strip(),
                    "lat": round(picked_lat, 6),
                    "lng": round(picked_lng, 6),
                    "event_time": event_time.strip(),
                    "max_people": int(max_people),
                    "host_name": host_name.strip(),
                    "description": description.strip()
                }
                with st.spinner("正在寫入雲端資料庫..."):
                    res = requests.post(GAS_URL, json=payload, timeout=10).json()
                    if res.get("status") == "ok":
                        st.success("🎉 揪團發布成功！請切換至「探索附近揪團」查看。")
                        st.cache_data.clear()
                    else:
                        st.error(f"發布失敗：{res.get('message')}")
