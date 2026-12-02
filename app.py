
import streamlit as st
from supabase import create_client
from datetime import date, datetime, time, timedelta

# ----------------------------------
# 1. APP SETTINGS
# ----------------------------------

st.set_page_config(
    page_title="Student Slot Booking",
    page_icon="📅",
    layout="centered"
)

START_DATE = date(2026, 12, 22)
END_DATE = date(2026, 12, 31)

SLOT_DURATION = 45

# ----------------------------------
# 2. CONNECT TO SUPABASE
# ----------------------------------

@st.cache_resource
def connect_database():

    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_SERVICE_ROLE_KEY"]

    return create_client(url, key)


supabase = connect_database()


# ----------------------------------
# 3. HELPER FUNCTIONS
# ----------------------------------

def get_available_slots():

    result = (
        supabase.table("availability")
        .select("*")
        .order("slot_start")
        .execute()
    )

    all_slots = result.data

    booked = (
        supabase.table("bookings")
        .select("slot_start")
        .execute()
    )

    booked_slots = {
        item["slot_start"] for item in booked.data
    }

    available = [
        slot for slot in all_slots
        if slot["slot_start"] not in booked_slots
    ]

    return available


def format_time(value):

    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    return dt.strftime("%d %b %Y - %I:%M %p")


# ----------------------------------
# 4. STUDENT BOOKING PAGE
# ----------------------------------

def student_page():

    st.title("📅 Student Slot Booking")

    st.write(
        "Welcome! Select an available date and time "
        "to book your 45-minute session."
    )

    slots = get_available_slots()

    if not slots:

        st.info("No available slots currently.")
        return

    slot_options = {
        format_time(slot["slot_start"]): slot
        for slot in slots
    }

    with st.form("student_booking"):

        name = st.text_input("Student Name")

        student_id = st.text_input("Student ID")

        selected = st.selectbox(
            "Choose an available date and time",
            list(slot_options.keys())
        )

        submit = st.form_submit_button(
            "Confirm Booking",
            use_container_width=True
        )

    if submit:

        if not name.strip() or not student_id.strip():

            st.error("Please enter your name and student ID.")

        else:

            selected_slot = slot_options[selected]

            try:

                supabase.table("bookings").insert({

                    "slot_start": selected_slot["slot_start"],

                    "slot_end": selected_slot["slot_end"],

                    "student_name": name.strip(),

                    "student_id": student_id.strip()

                }).execute()

                st.success("Booking confirmed successfully!")

                st.write("Student:", name)

                st.write("Date and Time:", selected)

                st.info(
                    "This slot is now booked and "
                    "will not appear for other students."
                )

                st.rerun()

            except Exception:

                st.error(
                    "This slot may have just been booked "
                    "by another student, or this student "
                    "ID already has a booking. "
                    "Please refresh and select another slot."
                )


# ----------------------------------
# 5. ADMIN DASHBOARD
# ----------------------------------

def admin_page():

    st.title("🔐 Admin Dashboard")

    if not st.session_state.get("admin_logged_in", False):

        password = st.text_input(
            "Enter Admin Password",
            type="password"
        )

        if st.button("Login", use_container_width=True):

            if password == st.secrets["ADMIN_PASSWORD"]:

                st.session_state.admin_logged_in = True

                st.rerun()

            else:

                st.error("Incorrect password.")

        return

    if st.button("Logout"):

        st.session_state.admin_logged_in = False

        st.rerun()

    st.subheader("Add Your Availability")

    st.info(
        "Set up your availability between December 5 and 20. "
        "Students will book sessions for December 22–31."
    )

    with st.form("availability_form"):

        selected_date = st.date_input(
            "Select Booking Date",
            value=START_DATE,
            min_value=START_DATE,
            max_value=END_DATE
        )

        col1, col2 = st.columns(2)

        start_time = col1.time_input(
            "Start Time",
            value=time(9, 0)
        )

        end_time = col2.time_input(
            "End Time",
            value=time(18, 0)
        )

        add = st.form_submit_button(
            "Add Available Slots",
            use_container_width=True
        )

    if add:

        start = datetime.combine(selected_date, start_time)

        end = datetime.combine(selected_date, end_time)

        if end <= start:

            st.error("End time must be after start time.")

        elif start_time < time(9, 0) or end_time > time(18, 0):

            st.error("Please choose timings between 9 AM and 6 PM.")

        else:

            new_slots = []

            current = start

            while current + timedelta(minutes=SLOT_DURATION) <= end:

                slot_end = current + timedelta(minutes=SLOT_DURATION)

                new_slots.append({

                    "slot_start": current.isoformat(),

                    "slot_end": slot_end.isoformat()

                })

                current = slot_end

            if new_slots:

                try:

                    supabase.table("availability").upsert(
                        new_slots,
                        on_conflict="slot_start"
                    ).execute()

                    st.success(
                        str(len(new_slots)) +
                        " available slots added successfully!"
                    )

                    st.rerun()

                except Exception:

                    st.error("Unable to save availability.")

            else:

                st.warning("Please select at least 45 minutes.")

    # ----------------------------------
    # VIEW BOOKINGS
    # ----------------------------------

    st.divider()

    st.subheader("📋 Student Bookings")

    result = (
        supabase.table("bookings")
        .select("*")
        .order("slot_start")
        .execute()
    )

    bookings = result.data

    if bookings:

        st.metric("Total Bookings", len(bookings))

        for booking in bookings:

            with st.container(border=True):

                st.write("**Student:**", booking["student_name"])

                st.write("**Student ID:**", booking["student_id"])

                st.write(
                    "**Date & Time:**",
                    format_time(booking["slot_start"])
                )

    else:

        st.info("No bookings yet.")

    # ----------------------------------
    # VIEW AND DELETE AVAILABLE SLOTS
    # ----------------------------------

    st.divider()

    st.subheader("Manage Available Slots")

    available = get_available_slots()

    if available:

        for slot in available:

            col1, col2 = st.columns([4, 1])

            col1.write(format_time(slot["slot_start"]))

            if col2.button("Delete", key=slot["slot_start"]):

                supabase.table("availability").delete().eq(
                    "slot_start",
                    slot["slot_start"]
                ).execute()

                st.rerun()

    else:

        st.info("No unbooked slots available.")


# ----------------------------------
# 6. MAIN APPLICATION
# ----------------------------------

student_tab, admin_tab = st.tabs(
    ["👩‍🎓 Student Booking", "🔐 Admin"]
)

with student_tab:

    student_page()

with admin_tab:

    admin_page()
