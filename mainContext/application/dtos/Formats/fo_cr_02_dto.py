from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional


class FOCRAddEquipmentDTO(BaseModel):
    equipment: str
    brand: str
    model: str
    serial_number: str
    equipment_type: str
    economic_number: str
    capability: str
    addition: str


class CreateFOCR02DTO(BaseModel):
    client_id: int
    equipment_id: int
    employee_id: int


class UpdateFOCR02DTO(BaseModel):
    reception_name: Optional[str] = None
    additional_equipment: Optional[FOCRAddEquipmentDTO] = None
    employee_id: Optional[int] = None
    receiver_role: Optional[str] = None
    receiver_id_type: Optional[str] = None
    receiver_id: Optional[str] = None
    authorized_person: Optional[str] = None
    authorized_usage_address: Optional[str] = None
    rental_start_date: Optional[datetime] = None
    return_deadline_at: Optional[datetime] = None
    authorized_duration: Optional[str] = None
    return_address: Optional[str] = None
    authorized_return_receiver: Optional[str] = None
    reception_schedule: Optional[str] = None
    return_method: Optional[str] = None



class FOCR02SignatureDTO(BaseModel):
    signature_base64: str
    employee_id: int


class FOCR02ReturnSignatureDTO(BaseModel):
    signature_base64: str
    return_reception_name: str
    return_observations: Optional[str] = None
    employee_id: int


class FOCR02TableRowDTO(BaseModel):
    id: int
    status: str
    equipment_name: str
    employee_name: str
    date_created: date
    client_name: Optional[str] = None
    file_id: Optional[str] = None
    file_status: Optional[str] = None
    file_folio: Optional[str] = None
