import datetime as dt

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, create_engine, inspect, text
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

DATABASE_URL = "sqlite:///./appointments_db.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class Patient(Base):
    __tablename__ = "patients"
    id = Column(Integer, primary_key=True, index=True)
    patient_name = Column(String, unique=True, index=True, nullable=False)
    appointments = relationship("Appointment", back_populates="patient")


class Doctor(Base):
    __tablename__ = "doctors"
    id = Column(Integer, primary_key=True, index=True)
    doctor_name = Column(String, unique=True, index=True, nullable=False)
    appointments = relationship("Appointment", back_populates="doctor")


class Appointment(Base):
    __tablename__ = "appointments"
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), index=True, nullable=False)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), index=True, nullable=False)
    reason = Column(String, nullable=True)
    start_time = Column(DateTime, index=True, nullable=False)
    cancelled = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=dt.datetime.now)
    updated_at = Column(DateTime, default=dt.datetime.now)
    patient = relationship("Patient", back_populates="appointments")
    doctor = relationship("Doctor", back_populates="appointments")


def _drop_legacy_appointments_table_if_needed():
    inspector = inspect(engine)
    if "appointments" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("appointments")}
    expected_columns = {
        "id",
        "patient_id",
        "doctor_id",
        "reason",
        "start_time",
        "cancelled",
        "created_at",
        "updated_at",
    }
    if columns != expected_columns:
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS appointments"))

def init_db():
    _drop_legacy_appointments_table_if_needed()
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()