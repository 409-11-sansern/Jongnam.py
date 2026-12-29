
import streamlit as st
import pandas as pd
from datetime import date
from supabase import create_client, Client

# ==========================================
# BASKETBALL BOOKING SYSTEM V2
# Shared Database: Supabase
# ==========================================

st.set_page_config(
    page_title="ระบบจองสนามบาสเก็ตบอล",
    page_icon="🏀",
    layout="wide"
)

POSITIONS = ["PG", "SG", "SF", "PF", "C"]
SKILL_LEVELS = ["มือใหม่", "ปานกลาง", "แข่งขัน"]

TIME_SLOTS = [
    "08:00 - 09:00 น.",
    "12:00 - 13:00 น.",
    "15:30 - 16:30 น.",
    "16:00 - 17:00 น.",
    "17:00 - 18:00 น."
]

FULL = "เต็มสนาม (Full Court)"
HALF = "ครึ่งสนาม (Half Court)"

# ==========================================
# SUPABASE CONNECTION
# ==========================================

@st.cache_resource
def get_supabase() -> Client:
    url = st.secrets["supabase"]["url"]
    key = st.secrets["supabase"]["anon_key"]
    return create_client(url, key)

try:
    supabase = get_supabase()
except Exception as e:
    st.error("เชื่อมต่อ Supabase ไม่สำเร็จ")
    st.error(str(e))
    st.stop()


# ==========================================
# SESSION
# ==========================================

def init_session():

    defaults = {
        "active_page": "ลงทะเบียนผู้เล่น",
        "current_player": {
            "full_name": "",
            "nickname": "",
            "student_id": "",
            "position": "PG",
            "skill_level": "ปานกลาง"
        },
        "active_room_code": None
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


def get_player():
    return st.session_state.current_player


def require_player():

    if not get_player().get("student_id"):
        st.warning("กรุณาลงทะเบียนผู้เล่นก่อน")
        return False

    return True


# ==========================================
# DATABASE FUNCTIONS
# ==========================================

def fetch_bookings():

    result = (
        supabase.table("bookings")
        .select("*")
        .order("booking_date")
        .order("time_slot")
        .execute()
    )

    return result.data or []


def fetch_rooms():

    result = (
        supabase.table("rooms")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )

    return result.data or []


def fetch_room_members(room_code):

    result = (
        supabase.table("room_members")
        .select("*")
        .eq("room_code", room_code)
        .order("team_side")
        .order("slot_index")
        .execute()
    )

    return result.data or []


def call_rpc(name, params):

    result = supabase.rpc(name, params).execute()

    data = result.data

    if isinstance(data, list) and data:
        return data[0]

    return data


def show_booking_table(bookings):

    if not bookings:
        st.info("ยังไม่มีรายการจอง")
        return

    df = pd.DataFrame(bookings)

    columns = [
        "room_code",
        "booking_date",
        "time_slot",
        "court_type",
        "booked_by_name",
        "mode"
    ]

    columns = [
        c for c in columns if c in df.columns
    ]

    st.dataframe(
        df[columns],
        use_container_width=True,
        hide_index=True
    )


# ==========================================
# INITIALIZE
# ==========================================

init_session()

player = get_player()


# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:

    st.title("🏀 เมนูหลัก")

    pages = [
        "ลงทะเบียนผู้เล่น",
        "ระบบจองสนาม",
        "ล็อบบี้เข้าร่วมทีม"
    ]

    current_page = st.session_state.active_page

    st.session_state.active_page = st.radio(
        "เลือกหน้า",
        pages,
        index=pages.index(current_page)
    )

    st.divider()

    if player.get("student_id"):

        st.markdown("### ผู้ใช้งาน")

        st.write("ชื่อ:", player["nickname"])
        st.write("รหัส:", player["student_id"])
        st.write("ตำแหน่ง:", player["position"])
        st.write("ระดับ:", player["skill_level"])

    else:

        st.caption("ยังไม่ได้ลงทะเบียน")

    if st.button(
        "🔄 รีเฟรชข้อมูลล่าสุด",
        use_container_width=True
    ):
        st.rerun()


# ==========================================
# PAGE 1: REGISTER PLAYER
# ==========================================

if st.session_state.active_page == "ลงทะเบียนผู้เล่น":

    st.title("🏀 ระบบจองสนามบาสเก็ตบอล")
    st.subheader("ลงทะเบียนผู้เล่น")

    with st.form("register_form"):

        full_name = st.text_input(
            "ชื่อ - นามสกุล",
            value=player["full_name"]
        )

        nickname = st.text_input(
            "ชื่อเล่น",
            value=player["nickname"]
        )

        student_id = st.text_input(
            "รหัสผู้เล่น",
            value=player["student_id"],
            help="ตั้งรหัสผู้เล่นที่ไม่ซ้ำกัน"
        )

        position = st.radio(
            "ตำแหน่งที่ถนัด",
            POSITIONS,
            index=POSITIONS.index(player["position"]),
            horizontal=True
        )

        skill_level = st.radio(
            "ระดับฝีมือ",
            SKILL_LEVELS,
            index=SKILL_LEVELS.index(player["skill_level"]),
            horizontal=True
        )

        submitted = st.form_submit_button(
            "บันทึกข้อมูล",
            use_container_width=True
        )

    if submitted:

        if not full_name.strip() or not student_id.strip():

            st.error("กรุณากรอกข้อมูลให้ครบ")

        else:

            st.session_state.current_player = {
                "full_name": full_name.strip(),
                "nickname": nickname.strip() or full_name.strip(),
                "student_id": student_id.strip(),
                "position": position,
                "skill_level": skill_level
            }

            st.success("ลงทะเบียนสำเร็จ")
            st.rerun()


# ==========================================
# PAGE 2: BOOKING
# ==========================================

elif st.session_state.active_page == "ระบบจองสนาม":

    st.title("📅 ระบบจองสนาม")

    if not require_player():
        st.stop()

    bookings = fetch_bookings()

    left, right = st.columns([1.2, 1])

    with left:

        selected_date = st.date_input(
            "วันที่ต้องการจอง",
            value=date.today(),
            min_value=date.today()
        )

        selected_slot = st.selectbox(
            "เลือกเวลาการเล่น",
            TIME_SLOTS
        )

        date_text = selected_date.isoformat()

        same_slot = [
            b for b in bookings
            if b["booking_date"] == date_text
            and b["time_slot"] == selected_slot
        ]

        has_full = any(
            b["court_type"] == FULL
            for b in same_slot
        )

        half_count = sum(
            1 for b in same_slot
            if b["court_type"] == HALF
        )

        full_available = (
            not has_full and half_count == 0
        )

        half_available = (
            not has_full and half_count < 2
        )

        st.markdown("### สถานะสนาม")

        c1, c2 = st.columns(2)

        with c1:

            st.markdown("#### 🏀 เต็มสนาม 5v5")

            st.write(
                "🟢 ว่าง" if full_available
                else "🔴 ไม่ว่าง"
            )

        with c2:

            st.markdown("#### 🏀 ครึ่งสนาม 3v3")

            st.write(
                "🟢 ว่าง" if half_available
                else "🔴 ไม่ว่าง"
            )

            st.caption(
                f"จองแล้ว {half_count}/2 ครึ่งสนาม"
            )

        choices = []

        if full_available:
            choices.append(FULL)

        if half_available:
            choices.append(HALF)

        if not choices:

            st.warning(
                "ช่วงเวลานี้ถูกจองเต็มแล้ว"
            )

        else:

            court_type = st.radio(
                "เลือกประเภทสนาม",
                choices
            )

            if st.button(
                "ยืนยันการจอง",
                type="primary",
                use_container_width=True
            ):

                mode = (
                    "5v5 เต็มสนาม"
                    if court_type == FULL
                    else "3v3 ครึ่งสนาม"
                )

                try:

                    result = call_rpc(
                        "create_booking",
                        {
                            "p_booking_date": date_text,
                            "p_time_slot": selected_slot,
                            "p_court_type": court_type,
                            "p_booked_by_id": player["student_id"],
                            "p_booked_by_name": player["nickname"],
                            "p_mode": mode
                        }
                    )

                    if result and result.get("ok"):

                        room_code = result["room_code"]

                        st.session_state.active_room_code = room_code

                        st.success(
                            f"จองสำเร็จ! รหัสห้อง {room_code}"
                        )

                        st.session_state.active_page = (
                            "ล็อบบี้เข้าร่วมทีม"
                        )

                        st.rerun()

                    else:

                        st.error(
                            (result or {}).get(
                                "message",
                                "ไม่สามารถจองสนามได้"
                            )
                        )

                except Exception as e:

                    st.error(f"เกิดข้อผิดพลาด: {e}")


    # MY BOOKINGS

    with right:

        st.markdown("### รายการจองของฉัน")

        my_bookings = [
            b for b in bookings
            if b["booked_by_id"] == player["student_id"]
        ]

        if not my_bookings:

            st.info("ยังไม่มีรายการจอง")

        for booking in my_bookings:

            with st.container(border=True):

                st.write(
                    f"📅 {booking['booking_date']}"
                )

                st.write(booking["time_slot"])

                st.write(booking["court_type"])

                st.code(booking["room_code"])

                if st.button(
                    "ยกเลิกการจอง",
                    key=f"cancel_{booking['booking_id']}",
                    use_container_width=True
                ):

                    try:

                        result = call_rpc(
                            "cancel_booking",
                            {
                                "p_booking_id": booking["booking_id"],
                                "p_booked_by_id": player["student_id"]
                            }
                        )

                        if result and result.get("ok"):

                            st.success("ยกเลิกการจองแล้ว")
                            st.rerun()

                        else:

                            st.error(
                                (result or {}).get(
                                    "message",
                                    "ยกเลิกไม่สำเร็จ"
                                )
                            )

                    except Exception as e:

                        st.error(str(e))


    st.divider()

    st.markdown("### 📋 ตารางการจองทั้งหมด")

    show_booking_table(bookings)


# ==========================================
# PAGE 3: TEAM LOBBY
# ==========================================

elif st.session_state.active_page == "ล็อบบี้เข้าร่วมทีม":

    st.title("👥 ล็อบบี้เข้าร่วมทีม")

    if not require_player():
        st.stop()

    rooms = fetch_rooms()

    if not rooms:

        st.info("ยังไม่มีห้องนัดหมาย")
        st.stop()

    room_codes = [
        r["room_code"] for r in rooms
    ]

    default_code = st.session_state.active_room_code

    default_index = (
        room_codes.index(default_code)
        if default_code in room_codes
        else 0
    )

    selected_room = st.selectbox(
        "เลือกห้องนัดหมาย",
        room_codes,
        index=default_index
    )

    st.session_state.active_room_code = selected_room

    room = next(
        r for r in rooms
        if r["room_code"] == selected_room
    )

    st.markdown(
        f"""
        **สนาม:** {room['court_type']}

        **วันที่:** {room['booking_date']}

        **เวลา:** {room['time_slot']}
        """
    )

    st.code(f"รหัสห้อง: {selected_room}")

    mode = room["mode"]

    capacity = (
        5 if mode == "5v5 เต็มสนาม" else 3
    )

    members = fetch_room_members(selected_room)

    team_a = [
        m for m in members
        if m["team_side"] == "A"
    ]

    team_b = [
        m for m in members
        if m["team_side"] == "B"
    ]

    ready_a = sum(m["ready"] for m in team_a)
    ready_b = sum(m["ready"] for m in team_b)

    st.info(
        f"ทีม A: {len(team_a)}/{capacity} คน | "
        f"ทีม B: {len(team_b)}/{capacity} คน"
    )

    if (
        len(team_a) == capacity
        and len(team_b) == capacity
        and ready_a == capacity
        and ready_b == capacity
    ):

        st.success("🎉 ผู้เล่นครบและพร้อมลงเล่นทุกคน!")

    left, right = st.columns(2)

    teams = [
        (left, "A", "ทีม A", team_a),
        (right, "B", "ทีม B", team_b)
    ]

    for col, side, title, team_members in teams:

        with col:

            st.markdown(
                f"### {title} ({len(team_members)}/{capacity})"
            )

            member_by_slot = {
                m["slot_index"]: m
                for m in team_members
            }

            for slot in range(capacity):

                member = member_by_slot.get(slot)

                if member:

                    status = (
                        "พร้อมแล้ว ✅"
                        if member["ready"]
                        else "รอพร้อม"
                    )

                    st.button(
                        f"{slot + 1}. {member['player_name']} "
                        f"({member['position']}) - {status}",
                        key=f"occupied_{side}_{slot}",
                        disabled=True,
                        use_container_width=True
                    )

                else:

                    if st.button(
                        f"+ เข้าร่วมช่อง {slot + 1}",
                        key=f"join_{side}_{slot}",
                        use_container_width=True
                    ):

                        try:

                            result = call_rpc(
                                "join_team",
                                {
                                    "p_room_code": selected_room,
                                    "p_team_side": side,
                                    "p_slot_index": slot,
                                    "p_student_id": player["student_id"],
                                    "p_player_name": player["nickname"],
                                    "p_full_name": player["full_name"],
                                    "p_position": player["position"],
                                    "p_skill_level": player["skill_level"]
                                }
                            )

                            if result and result.get("ok"):

                                st.success("เข้าร่วมทีมสำเร็จ")
                                st.rerun()

                            else:

                                st.error(
                                    (result or {}).get(
                                        "message",
                                        "เข้าร่วมทีมไม่สำเร็จ"
                                    )
                                )

                        except Exception as e:

                            st.error(str(e))


    st.divider()

    # READY BUTTON

    if st.button(
        "✅ พร้อมลงเล่น / ยกเลิกพร้อม",
        type="primary",
        use_container_width=True
    ):

        try:

            result = call_rpc(
                "toggle_ready",
                {
                    "p_room_code": selected_room,
                    "p_student_id": player["student_id"]
                }
            )

            if result and result.get("ok"):

                st.success("อัปเดตสถานะแล้ว")
                st.rerun()

            else:

                st.error(
                    (result or {}).get(
                        "message",
                        "ไม่สามารถเปลี่ยนสถานะได้"
                    )
                )

        except Exception as e:

            st.error(str(e))


    # SWITCH AND LEAVE

    c1, c2 = st.columns(2)

    with c1:

        if st.button(
            "🔄 สลับทีม A / B",
            use_container_width=True
        ):

            try:

                result = call_rpc(
                    "switch_team",
                    {
                        "p_room_code": selected_room,
                        "p_student_id": player["student_id"]
                    }
                )

                if result and result.get("ok"):

                    st.success("สลับทีมสำเร็จ")
                    st.rerun()

                else:

                    st.error(
                        (result or {}).get(
                            "message",
                            "สลับทีมไม่สำเร็จ"
                        )
                    )

            except Exception as e:

                st.error(str(e))


    with c2:

        if st.button(
            "ออกจากทีม",
            use_container_width=True
        ):

            try:

                result = call_rpc(
                    "leave_team",
                    {
                        "p_room_code": selected_room,
                        "p_student_id": player["student_id"]
                    }
                )

                if result and result.get("ok"):

                    st.success("ออกจากทีมแล้ว")
                    st.rerun()

                else:

                    st.error(
                        (result or {}).get(
                            "message",
                            "ออกจากทีมไม่สำเร็จ"
                        )
                    )

            except Exception as e:

                st.error(str(e))


    st.divider()

    st.caption(
        "กดปุ่มรีเฟรชข้อมูลล่าสุดด้านซ้าย "
        "เพื่อดูการเปลี่ยนแปลงของสมาชิกคนอื่น"
    )
