"""
Emergency Operations Platform — Pydantic Schemas & Data Contracts
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict
import re

# Standard API Error Response
class ErrorDetail(BaseModel):
    code: str
    message: str
    requestId: Optional[str] = None
    correlationId: Optional[str] = None
    timestamp: Optional[str] = None

class ErrorResponse(BaseModel):
    error: ErrorDetail

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

# Authentication Schemas
class RegisterHospitalRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    
    fullName: str = Field(..., min_length=2, max_length=100, alias="fullName")
    email: str = Field(..., pattern=EMAIL_REGEX)
    mobile: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=8)
    organizationId: str = Field(..., alias="organizationId")
    emergencyDept: Optional[str] = Field("Emergency Medicine", alias="emergencyDept")
    medicalDesignation: Optional[str] = Field("Trauma Specialist", alias="medicalDesignation")
    medicalStaffId: Optional[str] = Field("MED-STAFF-01", alias="medicalStaffId")
    licenseId: Optional[str] = Field(None, alias="licenseId")

    @field_validator('password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not re.search(r"[A-Z]", v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r"[a-z]", v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r"[0-9]", v):
            raise ValueError('Password must contain at least one digit')
        return v

class RegisterPoliceRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    
    fullName: str = Field(..., min_length=2, max_length=100, alias="fullName")
    email: str = Field(..., pattern=EMAIL_REGEX)
    mobile: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=8)
    organizationId: str = Field(..., alias="organizationId")
    stationId: Optional[str] = Field("P-SNG-01", alias="stationId")
    employeeId: Optional[str] = Field("POL-01", alias="employeeId")
    rank: Optional[str] = Field("Officer", alias="rank")
    unit: Optional[str] = Field("Patrol", alias="unit")
    division: Optional[str] = Field(None, alias="division")

    @field_validator('password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not re.search(r"[A-Z]", v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r"[a-z]", v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r"[0-9]", v):
            raise ValueError('Password must contain at least one digit')
        return v

class VerifyOTPRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    email: str = Field(..., pattern=EMAIL_REGEX)
    otp: str = Field(..., min_length=6, max_length=6)

class ResendOTPRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    email: str = Field(..., pattern=EMAIL_REGEX)

class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    identifier: str
    password: str

class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    email: str = Field(..., pattern=EMAIL_REGEX)

class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    email: str = Field(..., pattern=EMAIL_REGEX)
    token: str
    newPassword: str

# Incident Action Schemas
class HospitalAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    icuBayAssigned: Optional[str] = Field("ICU Bay 1 Ready", alias="icuBayAssigned")
    notes: Optional[str] = None

class HospitalRejectRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    reason: str = Field(..., pattern="^(NO_EMERGENCY_BED|ICU_CAPACITY_UNAVAILABLE|TRAUMA_TEAM_UNAVAILABLE|HOSPITAL_TEMPORARILY_UNAVAILABLE|RESOURCE_LIMITATION|OTHER)$")
    explanation: Optional[str] = None

class AssignPatrolRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    incidentId: str = Field(..., alias="incidentId")
    patrolId: str = Field(..., alias="patrolId")
    notes: Optional[str] = None

class UpdatePatrolStatusRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    status: str = Field(..., pattern="^(AVAILABLE|ASSIGNED|EN_ROUTE|ON_SCENE|PATIENT_IN_TRANSIT|ARRIVED_AT_HOSPITAL)$")
    currentLat: Optional[float] = Field(None, alias="currentLat")
    currentLon: Optional[float] = Field(None, alias="currentLon")

class UpdatePatientStatusRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    condition: Optional[str] = None
    treatmentStatus: Optional[str] = Field(None, alias="treatmentStatus")
    admissionStatus: Optional[str] = Field(None, alias="admissionStatus")
    department: Optional[str] = None
    responsibleDoctor: Optional[str] = Field(None, alias="responsibleDoctor")

class NotifyStaffRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    staffId: str = Field(..., alias="staffId")
    priority: str = "HIGH"
    message: str

class OrganizationMemberActionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    userId: str = Field(..., alias="userId")
    action: str = Field(..., pattern="^(APPROVE|REJECT|SUSPEND)$")
    reason: Optional[str] = None
