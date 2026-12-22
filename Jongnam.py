import threading
import uuid
from datetime import date
import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection
conn = st.connection("gsheets", type=GSheetsConnection)
st.set_page_config(
    page_title="ระบบจองคอร์ทบาสเก็ตบอลและจัดทีม 5v5 / 3v3",
    page_icon="🏀",
    layout="wide",
)

# ==========================================
# 1. ระบบจัดการข้อมูลกลาง & กันกดซ้อนพร้อมกัน
# ==========================================
_LOCK = threading.Lock()
POSITIONS = ["PG", "SG", "SF", "PF", "C"]
SKILL_LEVELS = ["มือใหม่", "ปานกลาง", "แข่งขัน"]
TIME_SLOTS = [
    "08:00 - 09:00 น.",
    "12:00 - 13:00 น.",
    "15:30 - 16:30 น.",
    "16:00 - 17:00 น.",
    "17:00 - 18:00 น.",
]


def get_team_capacity(mode: str) -> int:
    return 5 if mode == "5v5 เต็มสนาม" else 3


def create_empty_team_slots(mode: str) -> list[dict]:
    cap = get_team_capacity(mode)
    return [{"slot_index": i, "player": None, "ready": False} for i in range(cap)]


def ensure_room_exists(
    room_code: str,
    booking_date: str,
    time_slot: str,
    court_type: str,
    default_mode: str = "5v5 เต็มสนาม",
) -> None:
    rooms = st.session_state.db_rooms
    if room_code not in rooms:
        rooms[room_code] = {
            "room_code": room_code,
            "booking_date": booking_date,
            "time_slot": time_slot,
            "court_type": court_type,
            "mode": default_mode,
            "team_a": create_empty_team_slots(default_mode),
            "team_b": create_empty_team_slots(default_mode),
        }


def init_store() -> None:
    if "db_bookings" not in st.session_state:
        st.session_state.db_bookings = pd.DataFrame(
            columns=[
                "booking_id",
                "room_code",
                "booking_date",
                "time_slot",
                "court_type",
                "booked_by_id",
                "booked_by_name",
                "mode",
            ]
        )

    if "db_rooms" not in st.session_state:
        st.session_state.db_rooms = {}

    if "current_player" not in st.session_state:
        st.session_state.current_player = {
            "full_name": "",
            "nickname": "",
            "student_id": "",
            "position": "PG",
            "skill_level": "ปานกลาง",
        }

    if "active_page" not in st.session_state:
        st.session_state.active_page = "หน้า 1: ลงทะเบียนผู้เล่น"

    if "selected_court_type" not in st.session_state:
        st.session_state.selected_court_type = "เต็มสนาม (Full Court)"

    if "flash_msg" not in st.session_state:
        st.session_state.flash_msg = None


def set_flash(level: str, text: str) -> None:
    st.session_state.flash_msg = (level, text)


def show_flash() -> None:
    msg = st.session_state.flash_msg
    if msg:
        level, text = msg
        if level == "success":
            st.success(text)
        elif level == "warning":
            st.warning(text)
        else:
            st.info(text)
        st.session_state.flash_msg = None


def book_court(
    booking_date: date,
    time_slot: str,
    court_type: str,
    player: dict,
    mode: str = "5v5 เต็มสนาม",
) -> tuple[bool, str, str | None]:
    with _LOCK:
        df = st.session_state.db_bookings
        date_str = booking_date.strftime("%d %b %Y")

        same_slot = df[
            (df["booking_date"] == date_str) & (df["time_slot"] == time_slot)
        ]

        conflict = False
        if court_type == "เต็มสนาม (Full Court)":
            if not same_slot.empty:
                conflict = True
        else:
            full_booked = same_slot[same_slot["court_type"] == "เต็มสนาม (Full Court)"]
            half_booked = same_slot[same_slot["court_type"] == "ครึ่งสนาม (Half Court)"]
            if not full_booked.empty or len(half_booked) >= 2:
                conflict = True

        if conflict:
            return (
                False,
                "คิวนี้เพิ่งถูกผู้ใช้อื่นจองตัดหน้าไปแล้ว กรุณาเลือกช่วงเวลา/รูปแบบสนามใหม่ หรือลองใหม่อีกครั้งครับ",
                None,
            )

        booking_id = str(uuid.uuid4())[:8]
        room_code = f"ROOM-{str(uuid.uuid4())[:4].upper()}"

        new_row = pd.DataFrame(
            [
                {
                    "booking_id": booking_id,
                    "room_code": room_code,
                    "booking_date": date_str,
                    "time_slot": time_slot,
                    "court_type": court_type,
                    "booked_by_id": player.get("student_id", "-"),
                    "booked_by_name": player.get("nickname") or player.get("full_name") or "ผู้เล่น",
                    "mode": mode,
                }
            ]
        )

        st.session_state.db_bookings = pd.concat([df, new_row], ignore_index=True)
        ensure_room_exists(
            room_code=room_code,
            booking_date=date_str,
            time_slot=time_slot,
            court_type=court_type,
            default_mode=mode,
        )
        st.session_state.active_room_code = room_code
        return True, f"จองสนามสำเร็จ! สร้างห้องนัดหมาย {room_code} เรียบร้อยแล้ว", room_code


def cancel_booking(booking_id: str) -> None:
    with _LOCK:
        df = st.session_state.db_bookings
        target_rows = df[df["booking_id"] == booking_id]
        if not target_rows.empty:
            room_code = target_rows.iloc[0]["room_code"]
            st.session_state.db_bookings = df[df["booking_id"] != booking_id].reset_index(drop=True)
            st.session_state.db_rooms.pop(room_code, None)


def _remove_player_from_room(room: dict, student_key: str) -> None:
    for side in ("team_a", "team_b"):
        for slot in room[side]:
            p = slot["player"]
            if p and p.get("_key") == student_key:
                slot["player"] = None
                slot["ready"] = False


def join_team_slot(room_code: str, side: str, slot_index: int, player: dict) -> tuple[bool, str]:
    with _LOCK:
        room = st.session_state.db_rooms.get(room_code)
        if not room:
            return False, "ไม่พบห้องนัดหมายนี้ กรุณาลองใหม่อีกครั้งครับ"

        target_slot = room[side][slot_index]
        player_key = player.get("student_id") or player.get("nickname") or player.get("full_name")

        if target_slot["player"] is not None:
            existing_key = target_slot["player"].get("_key")
            if existing_key != player_key:
                return (
                    False,
                    "ช่องตำแหน่งนี้เพิ่งถูกผู้เล่นอื่นเลือกไปแล้ว กรุณาเลือกช่องว่างอื่นหรือลองใหม่อีกครั้งครับ",
                )

        _remove_player_from_room(room, player_key)

        display_name = player.get("nickname") or player.get("full_name") or "ผู้เล่น"
        target_slot["player"] = {
            "_key": player_key,
            "name": display_name,
            "full_name": player.get("full_name", ""),
            "student_id": player.get("student_id", ""),
            "position": player.get("position", "PG"),
            "skill_level": player.get("skill_level", "ปานกลาง"),
        }
        target_slot["ready"] = False
        side_label = "ทีม A (เจ้าบ้าน)" if side == "team_a" else "ทีม B (ผู้มาเยือน)"
        return True, f"เข้าร่วม {side_label} สำเร็จ"


def toggle_ready(room_code: str, player: dict) -> tuple[bool, str]:
    with _LOCK:
        room = st.session_state.db_rooms.get(room_code)
        if not room:
            return False, "ไม่พบห้องนัดหมายนี้ กรุณาลองใหม่อีกครั้งครับ"

        player_key = player.get("student_id") or player.get("nickname") or player.get("full_name")
        for side in ("team_a", "team_b"):
            for slot in room[side]:
                p = slot["player"]
                if p and p.get("_key") == player_key:
                    slot["ready"] = not slot["ready"]
                    status_txt = "พร้อมลงเล่น (Ready)" if slot["ready"] else "ยังไม่พร้อม"
                    return True, f"อัปเดตสถานะเป็น: {status_txt}"

        return False, "คุณยังไม่ได้เลือกฝั่ง/ช่องว่างในทีม กรุณาเลือกทีมก่อนกดพร้อมลงเล่นครับ"


def switch_team(room_code: str, player: dict) -> tuple[bool, str]:
    with _LOCK:
        room = st.session_state.db_rooms.get(room_code)
        if not room:
            return False, "ไม่พบห้องนัดหมายนี้ กรุณาลองใหม่อีกครั้งครับ"

        player_key = player.get("student_id") or player.get("nickname") or player.get("full_name")
        current_side = None
        current_data = None

        for side in ("team_a", "team_b"):
            for slot in room[side]:
                p = slot["player"]
                if p and p.get("_key") == player_key:
                    current_side = side
                    current_data = {"player": p, "ready": slot["ready"]}
                    slot["player"] = None
                    slot["ready"] = False
                    break
            if current_side:
                break

        if not current_side or not current_data:
            return False, "คุณยังไม่ได้อยู่ในทีมใด กรุณาเลือกช่องว่างในทีมก่อนครับ"

        target_side = "team_b" if current_side == "team_a" else "team_a"
        empty_slot = next((s for s in room[target_side] if s["player"] is None), None)

        if not empty_slot:
            for slot in room[current_side]:
                if slot["player"] is None:
                    slot["player"] = current_data["player"]
                    slot["ready"] = current_data["ready"]
                    break
            return False, "อีกฝั่งมีผู้เล่นเต็มแล้ว กรุณาลองใหม่อีกครั้งครับ"

        empty_slot["player"] = current_data["player"]
        empty_slot["ready"] = current_data["ready"]
        target_label = "ทีม B (ผู้มาเยือน)" if target_side == "team_b" else "ทีม A (เจ้าบ้าน)"
        return True, f"สลับไปอยู่ {target_label} เรียบร้อยแล้ว"


def leave_team(room_code: str, player: dict) -> tuple[bool, str]:
    with _LOCK:
        room = st.session_state.db_rooms.get(room_code)
        if not room:
            return False, "ไม่พบห้องนัดหมายนี้ กรุณาลองใหม่อีกครั้งครับ"

        player_key = player.get("student_id") or player.get("nickname") or player.get("full_name")
        _remove_player_from_room(room, player_key)
        return True, "ออกจากทีมเรียบร้อยแล้ว"


def change_room_mode(room_code: str, new_mode: str) -> None:
    with _LOCK:
        room = st.session_state.db_rooms.get(room_code)
        if not room or room["mode"] == new_mode:
            return

        existing_players = []
        for side in ("team_a", "team_b"):
            for slot in room[side]:
                if slot["player"] is not None:
                    existing_players.append((side, slot["player"], slot["ready"]))

        room["mode"] = new_mode
        room["team_a"] = create_empty_team_slots(new_mode)
        room["team_b"] = create_empty_team_slots(new_mode)

        cap = get_team_capacity(new_mode)
        count_a = 0
        count_b = 0
        for side, p_data, ready_flag in existing_players:
            if side == "team_a" and count_a < cap:
                room["team_a"][count_a]["player"] = p_data
                room["team_a"][count_a]["ready"] = ready_flag
                count_a += 1
            elif side == "team_b" and count_b < cap:
                room["team_b"][count_b]["player"] = p_data
                room["team_b"][count_b]["ready"] = ready_flag
                count_b += 1


# ==========================================
# 2. แถบนำทางหลัก (3 ระบบในไฟล์เดียว)
# ==========================================
init_store()

PAGE_OPTIONS = [
    "หน้า 1: ลงทะเบียนผู้เล่น",
    "หน้า 2: ระบบจองสนาม",
    "หน้า 3: ล็อบบี้เข้าร่วมทีม",
]

with st.sidebar:
    st.title("🏀 เมนูหลัก (3 ระบบ)")
    selected_page = st.radio(
        "เลือกหน้าใช้งาน:",
        options=PAGE_OPTIONS,
        index=PAGE_OPTIONS.index(st.session_state.active_page),
    )
    if selected_page != st.session_state.active_page:
        st.session_state.active_page = selected_page
        st.rerun()

    st.divider()
    cp = st.session_state.current_player
    if cp.get("student_id"):
        st.markdown("**ผู้ใช้งานปัจจุบัน**")
        st.write(f"ชื่อเล่น: **{cp.get('nickname')}**")
        st.write(f"รหัส: `{cp.get('student_id')}`")
        st.write(f"ตำแหน่ง: **{cp.get('position')}** | ระดับ: **{cp.get('skill_level')}**")
    else:
        st.caption("ยังไม่ได้ลงทะเบียนผู้เล่น")

    if st.button("รีเฟรชข้อมูลล่าสุด", use_container_width=True):
        st.rerun()

show_flash()
player = st.session_state.current_player

# ==========================================
# 3. หน้า 1: ลงทะเบียนผู้เล่น (Player Profile)
# ==========================================
if st.session_state.active_page == "หน้า 1: ลงทะเบียนผู้เล่น":
    st.title("🏀 ระบบจองคอร์ทบาสเก็ตบอลและจัดทีม")
    st.subheader("หน้าจอที่ 1: ลงทะเบียนผู้เล่น (Player Profile)")
    st.caption("กรอกข้อมูลผู้เล่นเพื่อใช้จองสนามและเข้าร่วมล็อบบี้ทีม 5v5 / 3v3")

    with st.form("player_profile_form"):
        full_name = st.text_input(
            "ชื่อ - นามสกุล",
            value=player.get("full_name", ""),
            placeholder="กรอกชื่อจริง - นามสกุล",
        )
        nickname = st.text_input(
            "ชื่อเล่น",
            value=player.get("nickname", ""),
            placeholder="กรอกชื่อเล่น",
        )
        student_id = st.text_input(
            "เลขประจำตัว / รหัสนักเรียน",
            value=player.get("student_id", ""),
            placeholder="กรอกเลขประจำตัว",
        )

        st.markdown("**ตำแหน่งที่ถนัด**")
        pos_idx = POSITIONS.index(player["position"]) if player.get("position") in POSITIONS else 0
        position = st.radio(
            "เลือกตำแหน่งที่ถนัด",
            options=POSITIONS,
            index=pos_idx,
            horizontal=True,
            label_visibility="collapsed",
        )

        st.markdown("**ระดับฝีมือ**")
        skill_idx = (
            SKILL_LEVELS.index(player["skill_level"])
            if player.get("skill_level") in SKILL_LEVELS
            else 1
        )
        skill_level = st.radio(
            "เลือกระดับฝีมือ",
            options=SKILL_LEVELS,
            index=skill_idx,
            horizontal=True,
            label_visibility="collapsed",
        )

        submitted = st.form_submit_button("บันทึกข้อมูลและเข้าสู่ระบบ", use_container_width=True)

    if submitted:
        if not full_name.strip() or not student_id.strip():
            st.warning("กรุณากรอก ชื่อ - นามสกุล และ เลขประจำตัว ให้ครบถ้วน แล้วลองใหม่อีกครั้งครับ")
        else:
            st.session_state.current_player = {
                "full_name": full_name.strip(),
                "nickname": nickname.strip() or full_name.strip().split(" ")[0],
                "student_id": student_id.strip(),
                "position": position,
                "skill_level": skill_level,
            }
            st.success(
                f"บันทึกข้อมูลของ **{st.session_state.current_player['nickname']}** "
                f"({position} | {skill_level}) เรียบร้อยแล้ว!"
            )

    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        if st.button("UI 1: จองสนาม", use_container_width=True):
            st.session_state.active_page = "หน้า 2: ระบบจองสนาม"
            st.rerun()
    with col2:
        if st.button("UI 2: เข้าร่วมทีม", use_container_width=True):
            st.session_state.active_page = "หน้า 3: ล็อบบี้เข้าร่วมทีม"
            st.rerun()

# ==========================================
# 4. หน้า 2: ระบบจองสนาม (Court Booking)
# ==========================================
elif st.session_state.active_page == "หน้า 2: ระบบจองสนาม":
    st.title("ระบบจองสนามบาสเก็ตบอล")
    st.caption("หน้าจอที่ 2: UI 1 ระบบจองสนาม (Court Booking)")

    if not player.get("student_id"):
        st.info("แนะนำให้กรอกข้อมูลผู้เล่นที่ **หน้า 1: ลงทะเบียนผู้เล่น** ก่อน เพื่อให้แสดงชื่อผู้จองชัดเจน")

    df = st.session_state.db_bookings
    col_left, col_right = st.columns([1.2, 1])

    with col_left:
        c_date, c_time = st.columns(2)
        with c_date:
            selected_date = st.date_input("วันที่:", value=date(2026, 12, 8))
        with c_time:
            selected_slot = st.selectbox("ช่วงเวลา:", options=TIME_SLOTS, index=3)

        st.markdown("### เลือกรูปแบบสนาม")
        court_col1, court_col2 = st.columns(2)

        date_str = selected_date.strftime("%d %b %Y")
        same_slot = df[(df["booking_date"] == date_str) & (df["time_slot"] == selected_slot)]
        has_full = not same_slot[same_slot["court_type"] == "เต็มสนาม (Full Court)"].empty
        half_count = len(same_slot[same_slot["court_type"] == "ครึ่งสนาม (Half Court)"])

        full_available = not has_full and half_count == 0
        half_available = not has_full and half_count < 2

        with court_col1:
            st.markdown("#### เต็มสนาม (Full Court)")
            st.write("เหมาะสำหรับ 5v5 / ทีมใหญ่")
            st.write(f"สถานะ: **{'ว่าง (Available)' if full_available else 'ไม่ว่าง / เต็ม'}**")
            if st.button("เลือกเต็มสนาม", key="btn_full_court", use_container_width=True):
                st.session_state.selected_court_type = "เต็มสนาม (Full Court)"

        with court_col2:
            st.markdown("#### ครึ่งสนาม (Half Court)")
            st.write(f"เหมาะสำหรับ 3v3 / ซ้อมกลุ่มเล็ก (ว่าง {max(0, 2 - half_count)}/2)")
            st.write(f"สถานะ: **{'ว่าง (Available)' if half_available else 'ไม่ว่าง / เต็ม'}**")
            if st.button("เลือกครึ่งสนาม", key="btn_half_court", use_container_width=True):
                st.session_state.selected_court_type = "ครึ่งสนาม (Half Court)"

        st.divider()
        st.markdown("### สรุปการจอง:")
        chosen_type = st.session_state.selected_court_type
        st.info(f"**{chosen_type}** | วันที่ **{date_str}** | เวลา **{selected_slot}**")

        btn_confirm, btn_create_room = st.columns(2)
        with btn_confirm:
            if st.button("ยืนยันการจองสนาม", type="primary", use_container_width=True):
                ok, msg, _ = book_court(
                    booking_date=selected_date,
                    time_slot=selected_slot,
                    court_type=chosen_type,
                    player=player,
                    mode="5v5 เต็มสนาม" if "เต็มสนาม" in chosen_type else "3v3 ครึ่งสนาม",
                )
                set_flash("success" if ok else "warning", msg)
                st.rerun()

        with btn_create_room:
            if st.button("+ สร้างห้องสำหรับจัดทีม 5v5 / 3v3", use_container_width=True):
                ok, msg, _ = book_court(
                    booking_date=selected_date,
                    time_slot=selected_slot,
                    court_type=chosen_type,
                    player=player,
                    mode="5v5 เต็มสนาม" if "เต็มสนาม" in chosen_type else "3v3 ครึ่งสนาม",
                )
                if ok:
                    set_flash("success", f"{msg} เข้าสู่หน้าล็อบบี้จัดทีมแล้ว")
                    st.session_state.active_page = "หน้า 3: ล็อบบี้เข้าร่วมทีม"
                    st.rerun()
                else:
                    set_flash("warning", msg)
                    st.rerun()

    with col_right:
        st.markdown("### รายการจองของคุณ:")
        my_id = player.get("student_id")
        my_bookings = df[df["booked_by_id"] == my_id] if my_id else df

        if my_bookings.empty:
            st.caption("ยังไม่มีรายการจองในระบบ")
        else:
            for _, row in my_bookings.iterrows():
                c1, c2 = st.columns([3, 1])
                with c1:
                    st.write(
                        f"**{row['time_slot']}** | {row['court_type']} "
                        f"({row['booking_date']}) — ห้อง `{row['room_code']}`"
                    )
                with c2:
                    if st.button("(ยกเลิก)", key=f"cancel_{row['booking_id']}"):
                        cancel_booking(row["booking_id"])
                        st.rerun()

        st.divider()
        st.markdown("### ตารางการจองทั้งหมดในระบบ")
        if df.empty:
            st.caption("ยังไม่มีคิวที่ถูกจอง")
        else:
            st.dataframe(
                df[["room_code", "booking_date", "time_slot", "court_type", "booked_by_name"]],
                use_container_width=True,
                hide_index=True,
            )

# ==========================================
# 5. หน้า 3: ล็อบบี้เข้าร่วมทีม (Team Lobby 5v5 / 3v3)
# ==========================================
else:
    st.title("ล็อบบี้เข้าร่วมทีม (Team Lobby)")
    st.caption("หน้าจอที่ 3: UI 2 เข้าร่วมทีม (Team Lobby 5v5 / 3v3)")

    rooms = st.session_state.db_rooms
    if not rooms:
        ensure_room_exists(
            room_code="ROOM-DEMO",
            booking_date="08 ธ.ค. 2569",
            time_slot="16:00 - 17:00 น.",
            court_type="เต็มสนาม (Full Court)",
            default_mode="5v5 เต็มสนาม",
        )

    room_codes = list(rooms.keys())
    default_idx = 0
    if "active_room_code" in st.session_state and st.session_state.active_room_code in room_codes:
        default_idx = room_codes.index(st.session_state.active_room_code)

    selected_room_code = st.selectbox("เลือกห้องนัดหมาย:", options=room_codes, index=default_idx)
    room = rooms[selected_room_code]

    st.markdown(f"**สนาม: {room['court_type']} ({room['time_slot']} | {room['booking_date']})**")

    mode_options = ["5v5 เต็มสนาม", "3v3 ครึ่งสนาม"]
    current_mode_idx = mode_options.index(room["mode"]) if room["mode"] in mode_options else 0
    chosen_mode = st.radio(
        "โหมดการเล่น",
        options=mode_options,
        index=current_mode_idx,
        horizontal=True,
        label_visibility="collapsed",
    )
    if chosen_mode != room["mode"]:
        change_room_mode(selected_room_code, chosen_mode)
        st.rerun()

    cap = get_team_capacity(room["mode"])
    count_a = sum(1 for s in room["team_a"] if s["player"] is not None)
    count_b = sum(1 for s in room["team_b"] if s["player"] is not None)
    ready_a = sum(1 for s in room["team_a"] if s["player"] is not None and s["ready"])
    ready_b = sum(1 for s in room["team_b"] if s["player"] is not None and s["ready"])

    if count_a == cap and count_b == cap and ready_a == cap and ready_b == cap:
        st.success(
            f"ผู้เล่นครบทั้ง 2 ฝั่ง ({cap}v{cap}) และกดพร้อมลงเล่นครบทุกคนแล้ว! พร้อมลงสนาม {room['court_type']}"
        )
    elif count_a < cap or count_b < cap:
        st.info("รอผู้เล่นอื่นเข้าร่วมหรือเชิญเพื่อนให้ครบจำนวนแต่ละฝั่ง")
    else:
        st.warning("ผู้เล่นครบจำนวนแล้ว — รอให้ผู้เล่นทุกคนกด 'พร้อมลงเล่น (Ready)'")

    col_a, col_b = st.columns(2)

    def render_team_column(col, side_key: str, title_prefix: str, slots: list[dict], filled_count: int) -> None:
        with col:
            st.markdown(f"### {title_prefix} - {filled_count}/{cap} คน")
            for slot in slots:
                idx = slot["slot_index"]
                p = slot["player"]
                if p is not None:
                    ready_badge = "Ready" if slot["ready"] else "รอพร้อม"
                    st.button(
                        f"🏀 {p['name']} ({p['position']}) - {ready_badge}",
                        key=f"occupied_{selected_room_code}_{side_key}_{idx}",
                        disabled=True,
                        use_container_width=True,
                    )
                else:
                    if st.button(
                        "+ กดเข้าร่วมฝั่งนี้",
                        key=f"join_{selected_room_code}_{side_key}_{idx}",
                        use_container_width=True,
                    ):
                        ok, msg = join_team_slot(selected_room_code, side_key, idx, player)
                        set_flash("success" if ok else "warning", msg)
                        st.rerun()

    render_team_column(col_a, "team_a", "ทีม A (เจ้าบ้าน)", room["team_a"], count_a)
    render_team_column(col_b, "team_b", "ทีม B (ผู้มาเยือน)", room["team_b"], count_b)

    st.divider()

    if st.button("พร้อมลงเล่น (Ready)", type="primary", use_container_width=True):
        ok, msg = toggle_ready(selected_room_code, player)
        set_flash("success" if ok else "warning", msg)
        st.rerun()

    act1, act2 = st.columns(2)
    with act1:
        if st.button("สลับฝั่ง A / B", use_container_width=True):
            ok, msg = switch_team(selected_room_code, player)
            set_flash("success" if ok else "warning", msg)
            st.rerun()

    with act2:
        if st.button("ออกจากทีม", use_container_width=True):
            ok, msg = leave_team(selected_room_code, player)
            set_flash("info" if ok else "warning", msg)
            st.rerun()
