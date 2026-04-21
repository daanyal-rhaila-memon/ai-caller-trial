# Step1: Import Database objects
import datetime as dt
import random
from typing import List, Optional

import uvicorn

from database import Appointment, Doctor, Patient, get_db, init_db

init_db()

# All appointments are 1-hour blocks [start_time, start_time + 1h); duration is not exposed to patients.
APPOINTMENT_DURATION = dt.timedelta(hours=1)


# Step3: Create Data Contracts using Pydant ic Models
from pydantic import BaseModel

class AppointmentRequest(BaseModel):
    patient_name: str
    doctor_name: Optional[str] = None
    reason: Optional[str] = None
    start_time: dt.datetime


class AppointmentResponse(BaseModel):
    id: int
    patient_id: int
    patient_name: str
    doctor_id: int
    doctor_name: str
    reason: Optional[str]
    start_time: dt.datetime
    end_time: dt.datetime
    duration_minutes: int = 60
    cancelled: bool
    created_at: dt.datetime
    updated_at: dt.datetime


class CreatePatientRequest(BaseModel):
    patient_name: str


class CreatePatientResponse(BaseModel):
    id: int
    patient_name: str


class CreateDoctorRequest(BaseModel):
    doctor_name: str


class CreateDoctorResponse(BaseModel):
    id: int
    doctor_name: str


class CancelAppointmentRequest(BaseModel):
    appointment_id: int


class CancelAppointmentResponse(BaseModel):
    appointment_id: int
    cancelled: bool
    message: str


class ListAppointmentsRequest(BaseModel):
    date: Optional[dt.date] = None
    doctor_id: Optional[int] = None
    patient_id: Optional[int] = None

class GetAppointmentRequest(BaseModel):
    appointment_id: int


class DoctorAvailabilityRequest(BaseModel):
    doctor_name: str
    start_time: dt.datetime


class DoctorAvailabilityResponse(BaseModel):
    doctor_id: int
    doctor_name: str
    start_time: dt.datetime
    end_time: dt.datetime
    duration_minutes: int = 60
    available: bool
    message: str

# Step2: Create FastAPI application and endpoints pseudocode
from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from starlette.requests import Request

app = FastAPI()


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "code": "validation_error",
            "message": "The request body or parameters are invalid.",
            "errors": exc.errors(),
        },
    )


@app.get("/health")
def health_check():
    return {"status": "ok"}


def _slot_end(start: dt.datetime) -> dt.datetime:
    return start + APPOINTMENT_DURATION


def _intervals_overlap(
    a_start: dt.datetime,
    a_end: dt.datetime,
    b_start: dt.datetime,
    b_end: dt.datetime,
) -> bool:
    return a_start < b_end and b_start < a_end


def _http_error(status_code: int, code: str, message: str) -> None:
    raise HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _build_appointment_response(appointment: Appointment) -> AppointmentResponse:
    return AppointmentResponse(
        id=appointment.id,
        patient_id=appointment.patient_id,
        patient_name=appointment.patient.patient_name,
        doctor_id=appointment.doctor_id,
        doctor_name=appointment.doctor.doctor_name,
        reason=appointment.reason,
        start_time=appointment.start_time,
        end_time=_slot_end(appointment.start_time),
        duration_minutes=60,
        cancelled=appointment.cancelled,
        created_at=appointment.created_at,
        updated_at=appointment.updated_at,
    )


def _get_or_create_patient(patient_name: str, db: Session) -> Patient:
    normalized_name = patient_name.strip()
    if not normalized_name:
        _http_error(400, "validation_error", "patient_name is required and cannot be empty.")

    existing_patient = db.execute(
        select(Patient).where(Patient.patient_name == normalized_name)
    ).scalar_one_or_none()
    if existing_patient:
        return existing_patient

    new_patient = Patient(patient_name=normalized_name)
    db.add(new_patient)
    db.commit()
    db.refresh(new_patient)
    return new_patient


def _doctor_has_time_conflict(
    doctor_id: int,
    start_time: dt.datetime,
    db: Session,
    exclude_appointment_id: Optional[int] = None,
) -> bool:
    """True if another active appointment overlaps [start_time, start_time + 1 hour)."""
    new_start = start_time
    new_end = _slot_end(start_time)

    window_low = start_time - APPOINTMENT_DURATION
    window_high = start_time + APPOINTMENT_DURATION
    query = (
        select(Appointment)
        .where(Appointment.doctor_id == doctor_id)
        .where(Appointment.cancelled.is_(False))
        .where(Appointment.start_time > window_low)
        .where(Appointment.start_time < window_high)
    )
    if exclude_appointment_id is not None:
        query = query.where(Appointment.id != exclude_appointment_id)
    candidates = db.execute(query).scalars().all()
    for appt in candidates:
        existing_start = appt.start_time
        existing_end = _slot_end(existing_start)
        if _intervals_overlap(new_start, new_end, existing_start, existing_end):
            return True
    return False


@app.post("/create_patient/", response_model=CreatePatientResponse)
def create_patient(request: CreatePatientRequest, db: Session = Depends(get_db)):
    name = request.patient_name.strip()
    if not name:
        _http_error(400, "validation_error", "patient_name is required and cannot be empty.")

    existing_patient = db.execute(
        select(Patient).where(Patient.patient_name == name)
    ).scalar_one_or_none()
    if existing_patient:
        return CreatePatientResponse(
            id=existing_patient.id,
            patient_name=existing_patient.patient_name,
        )

    new_patient = Patient(patient_name=name)
    db.add(new_patient)
    db.commit()
    db.refresh(new_patient)
    return CreatePatientResponse(
        id=new_patient.id,
        patient_name=new_patient.patient_name,
    )


@app.post("/create_doctor/", response_model=CreateDoctorResponse)
def create_doctor(request: CreateDoctorRequest, db: Session = Depends(get_db)):
    name = request.doctor_name.strip()
    if not name:
        _http_error(400, "validation_error", "doctor_name is required and cannot be empty.")

    existing_doctor = db.execute(
        select(Doctor).where(Doctor.doctor_name == name)
    ).scalar_one_or_none()
    if existing_doctor:
        return CreateDoctorResponse(
            id=existing_doctor.id,
            doctor_name=existing_doctor.doctor_name,
        )

    new_doctor = Doctor(doctor_name=name)
    db.add(new_doctor)
    db.commit()
    db.refresh(new_doctor)
    return CreateDoctorResponse(
        id=new_doctor.id,
        doctor_name=new_doctor.doctor_name,
    )


@app.post("/schedule_appointment/", response_model=AppointmentResponse)
def schedule_appointment(request: AppointmentRequest, db: Session = Depends(get_db)):
    patient = _get_or_create_patient(request.patient_name, db)

    doctor: Optional[Doctor] = None
    if request.doctor_name is not None and request.doctor_name.strip():
        doctor_name = request.doctor_name.strip()
        doctor = db.execute(
            select(Doctor).where(Doctor.doctor_name == doctor_name)
        ).scalar_one_or_none()
        if doctor is None:
            _http_error(404, "doctor_not_found", "No doctor exists with that name.")

        if _doctor_has_time_conflict(doctor.id, request.start_time, db):
            _http_error(
                409,
                "doctor_unavailable",
                "This doctor is already booked during that time slot (appointments are 1 hour). "
                "Choose another time or another doctor.",
            )
    else:
        doctors = db.execute(select(Doctor).order_by(Doctor.id.asc())).scalars().all()
        if not doctors:
            _http_error(
                404,
                "no_doctors",
                "No doctors are registered yet. Add at least one doctor first.",
            )

        available_doctors = [
            doctor_item
            for doctor_item in doctors
            if not _doctor_has_time_conflict(doctor_item.id, request.start_time, db)
        ]
        if not available_doctors:
            _http_error(
                409,
                "all_doctors_unavailable",
                "Every doctor is already booked during that time slot (appointments are 1 hour). "
                "Choose a different time.",
            )
        doctor = random.choice(available_doctors)

    new_appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        reason=request.reason,
        start_time=request.start_time,
        cancelled=False,
        created_at=dt.datetime.now(),
        updated_at=dt.datetime.now(),
    )
    db.add(new_appointment)
    db.commit()
    db.refresh(new_appointment)

    appointment = db.execute(
        select(Appointment)
        .options(joinedload(Appointment.patient), joinedload(Appointment.doctor))
        .where(Appointment.id == new_appointment.id)
    ).scalar_one()
    return _build_appointment_response(appointment)


@app.post("/cancel_appointment/", response_model=CancelAppointmentResponse)
def cancel_appointment(request: CancelAppointmentRequest, db: Session = Depends(get_db)):
    appointment = db.get(Appointment, request.appointment_id)
    if appointment is None:
        _http_error(
            404,
            "appointment_not_found",
            "No appointment exists with this appointment_id.",
        )

    if appointment.cancelled:
        return CancelAppointmentResponse(
            appointment_id=appointment.id,
            cancelled=False,
            message="This appointment was already cancelled.",
        )

    appointment.cancelled = True
    appointment.updated_at = dt.datetime.now()
    db.commit()
    db.refresh(appointment)
    return CancelAppointmentResponse(
        appointment_id=appointment.id,
        cancelled=True,
        message="Appointment cancelled successfully.",
    )


@app.post("/check_appointment/", response_model=AppointmentResponse)
def check_appointment(request: GetAppointmentRequest, db: Session = Depends(get_db)):
    appointment = db.execute(
        select(Appointment)
        .options(joinedload(Appointment.patient), joinedload(Appointment.doctor))
        .where(Appointment.id == request.appointment_id)
    ).scalar_one_or_none()
    if appointment is None:
        _http_error(
            404,
            "appointment_not_found",
            "No appointment exists with this appointment_id.",
        )
    return _build_appointment_response(appointment)


@app.post(
    "/check_doctor_availability/",
    response_model=DoctorAvailabilityResponse,
)
def check_doctor_availability(
    request: DoctorAvailabilityRequest,
    db: Session = Depends(get_db),
):
    doctor_name = request.doctor_name.strip()
    if not doctor_name:
        _http_error(400, "validation_error", "doctor_name is required and cannot be empty.")

    doctor = db.execute(
        select(Doctor).where(Doctor.doctor_name == doctor_name)
    ).scalar_one_or_none()
    if doctor is None:
        _http_error(404, "doctor_not_found", "No doctor exists with that name.")

    target_start_time = request.start_time
    busy = _doctor_has_time_conflict(doctor.id, target_start_time, db)
    available = not busy
    slot_end = _slot_end(target_start_time)
    message = (
        "Doctor is available for a 1-hour slot starting at this time."
        if available
        else "Doctor is already booked during this 1-hour time slot."
    )
    return DoctorAvailabilityResponse(
        doctor_id=doctor.id,
        doctor_name=doctor.doctor_name,
        start_time=target_start_time,
        end_time=slot_end,
        duration_minutes=60,
        available=available,
        message=message,
    )


@app.post("/list_appointments/", response_model=List[AppointmentResponse])
def list_appointments(request: ListAppointmentsRequest, db: Session = Depends(get_db)):
    query = (
        select(Appointment)
        .options(joinedload(Appointment.patient), joinedload(Appointment.doctor))
        .where(Appointment.cancelled.is_(False))
        .order_by(Appointment.start_time.asc())
    )

    if request.date:
        start_dt = dt.datetime.combine(request.date, dt.time.min)
        end_dt = start_dt + dt.timedelta(days=1)
        query = query.where(Appointment.start_time >= start_dt).where(
            Appointment.start_time < end_dt
        )

    if request.doctor_id is not None:
        query = query.where(Appointment.doctor_id == request.doctor_id)

    if request.patient_id is not None:
        query = query.where(Appointment.patient_id == request.patient_id)

    result = db.execute(query)
    return [_build_appointment_response(appointment) for appointment in result.scalars().all()]


@app.get("/doctors/", response_model=List[CreateDoctorResponse])
def get_all_doctors(db: Session = Depends(get_db)):
    doctors = db.execute(select(Doctor).order_by(Doctor.id.asc())).scalars().all()
    return [
        CreateDoctorResponse(id=doctor.id, doctor_name=doctor.doctor_name)
        for doctor in doctors
    ]


@app.get("/appointments/all/", response_model=List[AppointmentResponse])
def get_all_appointments(db: Session = Depends(get_db)):
    """All appointments (any date/time), including cancelled."""
    result = db.execute(
        select(Appointment)
        .options(joinedload(Appointment.patient), joinedload(Appointment.doctor))
        .order_by(Appointment.start_time.asc())
    )
    return [
        _build_appointment_response(appointment)
        for appointment in result.scalars().all()
    ]


if __name__ == "__main__":
    # uvicorn.run("backend:app", host="127.0.0.1", port=4444, reload=True)
    uvicorn.run("backend:app", host="0.0.0.0", port=8000, reload=True)