from dataclasses import dataclass
from datetime import date, datetime
from mainContext.domain.models.Client import Client
from mainContext.domain.models.Employee import Employee
from mainContext.domain.models.Equipment import Equipment
from mainContext.domain.models.File import File

@dataclass
class FOCRAddEquipment:
    id : int
    equipment : str
    brand : str
    model : str
    serial_number : str
    equipment_type : str
    economic_number : str
    capability : str
    addition : str


@dataclass
class FOCR02:
    id : int
    client : Client
    employee : Employee
    equipment : Equipment
    file : File
    focr_add_equipment : FOCRAddEquipment
    reception_name : str
    date_created : date
    status : str
    signature_path : str
    date_signed : datetime
    return_reception_name : str = None
    return_signature_path : str = None
    return_date_signed : datetime = None
    return_observations : str = None
    receiver_role : str = None
    receiver_id_type : str = None
    receiver_id : str = None
    authorized_person : str = None
    authorized_usage_address : str = None
    rental_start_date : datetime = None
    return_deadline_at : datetime = None
    authorized_duration : str = None
    return_address : str = None
    authorized_return_receiver : str = None
    reception_schedule : str = None
    return_method : str = None