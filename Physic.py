import streamlit as st

# ตั้งค่าหน้าเว็บ
st.set_page_config(
    page_title="เกมทายสูตรฟิสิกส์ การเคลื่อนที่แนวตรง",
    page_icon="⚡",
    layout="centered"
)

st.title("⚡ เกมทายสูตรฟิสิกส์ ม.4")
st.subheader("หัวข้อ: การเคลื่อนที่แนวตรง (กดเลือกตัวเลือกที่ถูกต้อง)")

# ข้อ 1
st.write("### 1. สูตรหาความเร็วปลาย (เมื่อไม่มีระยะทาง s)")
q1 = st.radio(
    "เลือกสูตรที่ถูกต้อง:",
    ["v = u - at", "v = u + 2at", "v = u + at", "v = at / u"],
    key="q1"
)

# ข้อ 2
st.write("### 2. สูตรหาระยะทาง (เมื่อไม่มีความเร่ง a)")
q2 = st.radio(
    "เลือกสูตรที่ถูกต้อง:",
    ["s = [(u + v) / t] * 2", "s = (u + v) * t", "s = [(u - v) / 2] * t", "s = [(u + v) / 2] * t"],
    key="q2"
)

# ข้อ 3
st.write("### 3. สูตรหาระยะทาง (เมื่อไม่มีความเร็วปลาย v)")
q3 = st.radio(
    "เลือกสูตรที่ถูกต้อง:",
    ["s = ut + (1/2)at²", "s = ut + at²", "s = ut - (1/2)at²", "s = vt + (1/2)at²"],
    key="q3"
)

# ข้อ 4
st.write("### 4. สูตรหาระยะทาง (เมื่อไม่มีความเร็วต้น u)")
q4 = st.radio(
    "เลือกสูตรที่ถูกต้อง:",
    ["s = ut - (1/2)at²", "s = vt - (1/2)at²", "s = vt + (1/2)at²", "s = vt - at²"],
    key="q4"
)

# ข้อ 5
st.write("### 5. สูตรหาความเร็วปลายยกกำลังสอง (เมื่อไม่มีเวลา t)")
q5 = st.radio(
    "เลือกสูตรที่ถูกต้อง:",
    ["v = u² + 2as", "v² = u² + as", "v² = u² + 2as", "v² = u² - 2as"],
    key="q5"
)

st.divider()

# ปุ่มส่งคำตอบและคำนวณคะแนน
if st.button("🎯 ส่งคำตอบ", type="primary", use_container_width=True):
    score = 0
    answers = {
        "q1": "v = u + at",
        "q2": "s = [(u + v) / 2] * t",
        "q3": "s = ut + (1/2)at²",
        "q4": "s = vt - (1/2)at²",
        "q5": "v² = u² + 2as"
    }

    user_answers = {"q1": q1, "q2": q2, "q3": q3, "q4": q4, "q5": q5}

    # ตรวจคะแนน
    for key in answers:
        if user_answers[key] == answers[key]:
            score += 1

    # แสดงผลลัพธ์
    st.balloons()
    st.header(f"📊 คุณได้คะแนน: {score} / 5")
    
    if score == 5:
        st.success("🎉 ยอดเยี่ยมมาก! คุณจำสูตรฟิสิกส์การเคลื่อนที่แนวตรงได้แม่นยำมาก")
    elif score >= 3:
        st.warning("👍 ทำได้ดีครับ! ลองทบทวนสูตรที่ตอบผิดอีกนิดหน่อยนะ")
    else:
        st.error("💪 พยายามอีกนิด! ลองทบทวนสูตรและกลับมาเล่นใหม่อีกครั้งนะครับ")

    # แสดงเฉลยละเอียด
    with st.expander("📌 ดูเฉลยคำตอบที่ถูกต้อง"):
        st.write("1. **ไม่มี s:** v = u + at")
        st.write("2. **ไม่มี a:** s = [(u + v) / 2] * t")
        st.write("3. **ไม่มี v:** s = ut + (1/2)at²")
        st.write("4. **ไม่มี u:** s = vt - (1/2)at²")
        st.write("5. **ไม่มี t:** v² = u² + 2as")
