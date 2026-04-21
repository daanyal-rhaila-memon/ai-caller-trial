# Step5: Streamlit dashboard (Just for Testing)
import streamlit as st
import datetime as dt
import requests


def _format_api_error(response: requests.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return response.text or f"HTTP {response.status_code}"
    if isinstance(data, dict) and "message" in data and "code" in data and "detail" not in data:
        return str(data["message"])
    detail = data.get("detail")
    if isinstance(detail, dict):
        return detail.get("message") or str(detail)
    if isinstance(detail, list):
        return str(detail)
    if detail is not None:
        return str(detail)
    message = data.get("message")
    if message is not None:
        return str(message)
    return str(data)


st.title("Appointment Booking Portal")
base_url = st.text_input("Backend URL", "http://localhost:4444").rstrip("/")

st.subheader("Overview (from API)")
col_docs, col_appts = st.columns(2)
with col_docs:
    if st.button("Refresh all doctors", key="refresh_doctors"):
        try:
            resp = requests.get(f"{base_url}/doctors/", timeout=10)
            resp.raise_for_status()
            st.session_state["all_doctors"] = resp.json()
        except requests.HTTPError as exc:
            st.error(_format_api_error(exc.response))
        except requests.RequestException as exc:
            st.error(f"Failed to load doctors: {exc}")
    if "all_doctors" in st.session_state and st.session_state["all_doctors"]:
        st.dataframe(st.session_state["all_doctors"], use_container_width=True, hide_index=True)
    elif "all_doctors" in st.session_state:
        st.caption("No doctors yet. Add one below.")

with col_appts:
    if st.button("Refresh all appointments", key="refresh_all_appointments"):
        try:
            resp = requests.get(f"{base_url}/appointments/all/", timeout=10)
            resp.raise_for_status()
            st.session_state["all_appointments"] = resp.json()
        except requests.HTTPError as exc:
            st.error(_format_api_error(exc.response))
        except requests.RequestException as exc:
            st.error(f"Failed to load appointments: {exc}")
    if "all_appointments" in st.session_state and st.session_state["all_appointments"]:
        st.dataframe(st.session_state["all_appointments"], use_container_width=True, hide_index=True)
    elif "all_appointments" in st.session_state:
        st.caption("No appointments yet.")

st.divider()
st.subheader("Create Patient")
new_patient_name = st.text_input("Patient Name", key="new_patient_name")
if st.button("Create Patient"):
    payload = {"patient_name": new_patient_name.strip()}
    try:
        resp = requests.post(f"{base_url}/create_patient/", json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        st.success(f"Patient ready: id={data['id']} name={data['patient_name']}")
    except requests.HTTPError as exc:
        st.error(_format_api_error(exc.response))
    except requests.RequestException as exc:
        st.error(f"Failed to create patient: {exc}")

st.subheader("Create Doctor")
new_doctor_name = st.text_input("Doctor Name", key="new_doctor_name")
if st.button("Create Doctor"):
    payload = {"doctor_name": new_doctor_name.strip()}
    try:
        resp = requests.post(f"{base_url}/create_doctor/", json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        st.success(f"Doctor ready: id={data['id']} name={data['doctor_name']}")
        for key in ("all_doctors", "all_appointments"):
            if key in st.session_state:
                del st.session_state[key]
    except requests.HTTPError as exc:
        st.error(_format_api_error(exc.response))
    except requests.RequestException as exc:
        st.error(f"Failed to create doctor: {exc}")

st.divider()
st.subheader("Schedule Appointment")
patient_name_for_booking = st.text_input("Patient Name (required)", key="booking_patient_name")
doctor_name_for_booking = st.text_input(
    "Doctor Name (optional, leave empty for random allocation)",
    key="booking_doctor_name",
)
reason = st.text_input("Reason", key="appointment_reason")
start_date = st.date_input("Date", value=dt.date.today() + dt.timedelta(days=1), key="start_date")
start_time = st.time_input("Time", value=dt.time(hour=9, minute=0), key="start_time")
st.caption("Each booking is a **1-hour** slot from start time; duration is fixed and not configurable.")

if st.button("Schedule Appointment"):
    start_dt = dt.datetime.combine(start_date, start_time)
    payload = {
        "patient_name": patient_name_for_booking.strip(),
        "doctor_name": doctor_name_for_booking.strip() or None,
        "reason": reason.strip() or None,
        "start_time": start_dt.isoformat()
    }

    try:
        resp = requests.post(f"{base_url}/schedule_appointment/", json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        st.success(
            f"Appointment scheduled. ID **{data.get('id')}**, doctor **{data.get('doctor_name')}**, "
            f"slot **{data.get('start_time')}** → **{data.get('end_time')}** (1 hour)."
        )
        st.json(data)
        if "all_appointments" in st.session_state:
            del st.session_state["all_appointments"]
    except requests.HTTPError as exc:
        st.error(_format_api_error(exc.response))
    except requests.exceptions.RequestException as exc:
        st.error(f"Failed to schedule appointment: {exc}")

st.divider()
st.subheader("Cancel Appointment")

appointment_id = st.number_input("Appointment ID to cancel", min_value=1, step=1, key="cancel_appointment_id")

if st.button("Cancel Appointment"):
    payload = {"appointment_id": int(appointment_id)}

    try:
        resp = requests.post(f"{base_url}/cancel_appointment/", json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        st.success(data.get("message", "Done"))
        st.json(data)
        if "all_appointments" in st.session_state:
            del st.session_state["all_appointments"]
    except requests.HTTPError as exc:
        st.error(_format_api_error(exc.response))
    except requests.RequestException as exc:
        st.error(f"Failed to cancel appointment: {exc}")

st.divider()
st.subheader("Check Appointment by ID")
check_appointment_id = st.number_input(
    "Appointment ID to check",
    min_value=1,
    step=1,
    key="check_appointment_id",
)
if st.button("Check Appointment"):
    payload = {"appointment_id": int(check_appointment_id)}
    try:
        resp = requests.post(f"{base_url}/check_appointment/", json=payload, timeout=10)
        resp.raise_for_status()
        st.json(resp.json())
    except requests.HTTPError as exc:
        st.error(_format_api_error(exc.response))
    except requests.RequestException as exc:
        st.error(f"Failed to check appointment: {exc}")

st.divider()
st.subheader("Check Doctor Availability")
availability_doctor_name = st.text_input("Doctor Name", key="availability_doctor_name")
availability_date = st.date_input("Availability Date", key="availability_date", value=dt.date.today())
availability_time = st.time_input("Availability Time", key="availability_time", value=dt.time(hour=9, minute=0))
st.caption("Availability is always checked for a **specific 1-hour slot** starting at the given date and time.")
if st.button("Check Doctor Availability"):
    payload = {
        "doctor_name": availability_doctor_name.strip(),
        "start_time": dt.datetime.combine(availability_date, availability_time).isoformat(),
    }
    try:
        resp = requests.post(f"{base_url}/check_doctor_availability/", json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        st.info(data.get("message", "Done"))
        st.json(data)
    except requests.HTTPError as exc:
        st.error(_format_api_error(exc.response))
    except requests.RequestException as exc:
        st.error(f"Failed to check doctor availability: {exc}")

st.divider()
st.subheader("List Appointments (Optional Filters)")

appointments_date = st.date_input("Date to check appointments", key="check_appointment_date", value=dt.date.today())
filter_patient_id = st.number_input("Filter Patient ID (optional)", min_value=0, step=1, value=0)
filter_doctor_id = st.number_input("Filter Doctor ID (optional)", min_value=0, step=1, value=0)

if st.button("Check Appointments"):
    try:
        payload = {"date": appointments_date.isoformat()}
        if filter_patient_id > 0:
            payload["patient_id"] = int(filter_patient_id)
        if filter_doctor_id > 0:
            payload["doctor_id"] = int(filter_doctor_id)
        resp = requests.post(f"{base_url}/list_appointments/", json=payload, timeout=10)
        resp.raise_for_status()
        st.dataframe(resp.json(), use_container_width=True, hide_index=True)
    except requests.HTTPError as exc:
        st.error(_format_api_error(exc.response))
    except requests.RequestException as exc:
        st.error(f"Failed to list appointments: {exc}")