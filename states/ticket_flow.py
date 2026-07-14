from states.base import ConversationStateBase


class WaitingServiceState(ConversationStateBase):
    name = "WAITING_SERVICE"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Desde qué servicio o área reporta?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 2:
            return True
        return "Por favor ingrese el servicio o área."

    def process_response(self, response: str, data: dict) -> dict:
        data["service_area"] = response.strip()
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_EQUIPMENT"


class WaitingEquipmentState(ConversationStateBase):
    name = "WAITING_EQUIPMENT"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Cuál es el nombre o tipo de equipo que presenta la falla?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 2:
            return True
        return "Por favor ingrese el nombre o tipo de equipo."

    def process_response(self, response: str, data: dict) -> dict:
        data["equipment_name"] = response.strip()
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_LOCATION"


class WaitingLocationState(ConversationStateBase):
    name = "WAITING_LOCATION"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Dónde se encuentra ubicado el equipo? (Camilla 1, Cubiculo 2, etc.)"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 2:
            return True
        return "Por favor ingrese la ubicación del equipo."

    def process_response(self, response: str, data: dict) -> dict:
        data["equipment_location"] = response.strip()
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_DESCRIPTION"


class WaitingDescriptionState(ConversationStateBase):
    name = "WAITING_DESCRIPTION"

    def get_welcome_message(self, data: dict) -> str:
        return "Describa brevemente la falla que presenta el equipo."

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 5:
            return True
        return "Por favor ingrese una descripción más detallada (mínimo 5 caracteres)."

    def process_response(self, response: str, data: dict) -> dict:
        data["description"] = response.strip()
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_PHOTO"


class WaitingPhotoState(ConversationStateBase):
    name = "WAITING_PHOTO"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Desea adjuntar una fotografía del equipo?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if response.upper() in ["SI", "SÍ", "NO"]:
            return True
        return "Por favor seleccione una opción."

    def process_response(self, response: str, data: dict) -> dict:
        data["wants_photo"] = response.upper() in ["SI", "SÍ"]
        return data

    def get_next_state(self, data: dict) -> str:
        if data.get("wants_photo"):
            return "WAITING_PHOTO_UPLOAD"
        return "WAITING_IMPACT"

    def get_buttons(self, data: dict) -> list[dict] | None:
        return [
            {"id": "photo_si", "title": "Sí, adjuntar"},
            {"id": "photo_no", "title": "No, gracias"},
        ]


class WaitingPhotoUploadState(ConversationStateBase):
    name = "WAITING_PHOTO_UPLOAD"

    def get_welcome_message(self, data: dict) -> str:
        return "Por favor envíe la fotografía del equipo."

    def validate_response(self, response: str, data: dict) -> bool | str:
        if data.get("photo_received"):
            return True
        return "Por favor envíe una imagen."

    def process_response(self, response: str, data: dict) -> dict:
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_IMPACT"


class WaitingImpactState(ConversationStateBase):
    name = "WAITING_IMPACT"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Cuál es el impacto clínico de esta falla?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if response.strip() in ["1", "2", "3", "4", "5"]:
            return True
        return "Por favor seleccione una opción."

    def process_response(self, response: str, data: dict) -> dict:
        data["clinical_impact"] = int(response.strip())
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_OPERATIONAL_STATUS"

    def get_list_options(self, data: dict) -> dict | None:
        return {
            "message": "Seleccione el nivel de impacto clínico:",
            "button": "Ver niveles",
            "options": [
                {"id": "impact_1", "title": "1 - Sin impacto", "description": "No afecta la atención al paciente"},
                {"id": "impact_2", "title": "2 - Impacto bajo", "description": "Mínima afectación, hay alternativa"},
                {"id": "impact_3", "title": "3 - Impacto moderado", "description": "Afectación parcial del servicio"},
                {"id": "impact_4", "title": "4 - Impacto alto", "description": "Servicio comprometido"},
                {"id": "impact_5", "title": "5 - Impacto crítico", "description": "Riesgo directo para pacientes"},
            ],
        }


class WaitingOperationalStatusState(ConversationStateBase):
    name = "WAITING_OPERATIONAL_STATUS"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Cuál es el estado operativo del equipo?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if response.strip() in ["1", "2", "3", "4"]:
            return True
        return "Por favor seleccione una opción."

    def process_response(self, response: str, data: dict) -> dict:
        status_map = {
            "1": "no_funciona",
            "2": "funciona_parcialmente",
            "3": "funcionamiento_intermitente",
            "4": "requiere_revision",
        }
        data["operational_status"] = status_map[response.strip()]
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_PATIENT_INCIDENT"

    def get_list_options(self, data: dict) -> dict | None:
        return {
            "message": "Seleccione el estado operativo del equipo:",
            "button": "Ver estados",
            "options": [
                {"id": "op_1", "title": "No funciona", "description": "Completamente inoperativo"},
                {"id": "op_2", "title": "Funciona parcial", "description": "Cumple funciones limitadas"},
                {"id": "op_3", "title": "Intermitente", "description": "Funciona de forma irregular"},
                {"id": "op_4", "title": "Requiere revision", "description": "Necesita mantenimiento"},
            ],
        }


class WaitingPatientIncidentState(ConversationStateBase):
    name = "WAITING_PATIENT_INCIDENT"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Hubo alguna incidencia con el paciente?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if response.upper() in ["SI", "SÍ", "NO"]:
            return True
        return "Por favor seleccione una opción."

    def process_response(self, response: str, data: dict) -> dict:
        data["patient_incident"] = response.upper() in ["SI", "SÍ"]
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_STAFF_INCIDENT"

    def get_buttons(self, data: dict) -> list[dict] | None:
        return [
            {"id": "patient_si", "title": "Sí"},
            {"id": "patient_no", "title": "No"},
        ]


class WaitingStaffIncidentState(ConversationStateBase):
    name = "WAITING_STAFF_INCIDENT"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Hubo alguna incidencia con el personal asistencial?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if response.upper() in ["SI", "SÍ", "NO"]:
            return True
        return "Por favor seleccione una opción."

    def process_response(self, response: str, data: dict) -> dict:
        data["staff_incident"] = response.upper() in ["SI", "SÍ"]
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_CONFIRMATION"

    def get_buttons(self, data: dict) -> list[dict] | None:
        return [
            {"id": "staff_si", "title": "Sí"},
            {"id": "staff_no", "title": "No"},
        ]


class WaitingConfirmationState(ConversationStateBase):
    name = "WAITING_CONFIRMATION"

    def get_welcome_message(self, data: dict) -> str:
        return (
            "📋 *RESUMEN DEL REPORTE*\n\n"
            f"👤 Reportante: {data.get('user_name', 'N/A')}\n"
            f"💼 Cargo: {data.get('user_role', 'N/A')}\n"
            f"🏥 Servicio: {data.get('service_area', 'N/A')}\n"
            f"🔧 Equipo: {data.get('equipment_name', 'N/A')}\n"
            f"📍 Ubicación: {data.get('equipment_location', 'N/A')}\n"
            f"📝 Descripción: {data.get('description', 'N/A')}\n"
            f"⚠️ Impacto clínico: {data.get('clinical_impact', 'N/A')}/5\n"
            f"🔄 Estado: {data.get('operational_status', 'N/A')}\n"
            f"🏥 Incidencia paciente: {'Sí' if data.get('patient_incident') else 'No'}\n"
            f"👨‍⚕️ Incidencia personal: {'Sí' if data.get('staff_incident') else 'No'}\n\n"
            "¿Confirmar el reporte?"
        )

    def validate_response(self, response: str, data: dict) -> bool | str:
        if response.upper() in ["SI", "SÍ", "NO"]:
            return True
        return "Por favor seleccione una opción."

    def process_response(self, response: str, data: dict) -> dict:
        data["confirmed"] = response.upper() in ["SI", "SÍ"]
        return data

    def get_next_state(self, data: dict) -> str:
        if data.get("confirmed"):
            return "TICKET_CREATED"
        return "IDLE"

    def get_buttons(self, data: dict) -> list[dict] | None:
        return [
            {"id": "confirm_si", "title": "Confirmar"},
            {"id": "confirm_no", "title": "Cancelar"},
        ]
