from states.base import ConversationStateBase


class WaitingServiceAreaState(ConversationStateBase):
    name = "WAITING_SERVICE_AREA"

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
        if data.get("equipment_location"):
            if data.get("equipment_name"):
                return "WAITING_DESCRIPTION"
            return "WAITING_EQUIPMENT_DESCRIPTION"
        return "WAITING_LOCATION"


class WaitingLocationState(ConversationStateBase):
    name = "WAITING_LOCATION"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Dónde se encuentra ubicado el equipo? (Piso, camilla, cubiculo, etc.)"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 2:
            return True
        return "Por favor ingrese la ubicación del equipo."

    def process_response(self, response: str, data: dict) -> dict:
        data["equipment_location"] = response.strip()
        return data

    def get_next_state(self, data: dict) -> str:
        if data.get("equipment_location"):
            if data.get("equipment_name"):
                return "WAITING_DESCRIPTION"
            return "WAITING_EQUIPMENT_DESCRIPTION"
        if data.get("equipment_name"):
            return "WAITING_DESCRIPTION"
        return "WAITING_EQUIPMENT_DESCRIPTION"


class WaitingEquipmentDescriptionState(ConversationStateBase):
    name = "WAITING_EQUIPMENT_DESCRIPTION"

    def get_welcome_message(self, data: dict) -> str:
        if data.get("equipment_name"):
            return (
                f"Equipo identificado: *{data['equipment_name']}*.\n\n"
                "Si este no es el equipo, escriba el nombre correcto. "
                "Si es correcto, confirme escribiendo *continuar*."
            )
        return "¿Cuál es el nombre o tipo de equipo que presenta la falla?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 2:
            return True
        return "Por favor ingrese el nombre o tipo de equipo."

    def process_response(self, response: str, data: dict) -> dict:
        answer = response.strip()
        if answer.upper() != "CONTINUAR":
            data["equipment_name"] = answer
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_DESCRIPTION"


class WaitingDescriptionState(ConversationStateBase):
    name = "WAITING_DESCRIPTION"

    def get_welcome_message(self, data: dict) -> str:
        prompt = "Describa brevemente la falla que presenta el equipo."
        equipment_summary = data.get("qr_equipment_summary")
        if equipment_summary:
            return f"{equipment_summary}\n\n{prompt}"
        return prompt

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
        return "Por favor envíe una fotografía del equipo o de la falla. Es obligatoria para continuar."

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
        return "Por favor seleccione una opción del 1 al 5."

    def process_response(self, response: str, data: dict) -> dict:
        data["clinical_impact"] = int(response.strip())
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_OPERATIONAL_STATUS"

    def get_list_options(self, data: dict) -> dict | None:
        return {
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
        return "WAITING_CONFIRMATION"

    def get_list_options(self, data: dict) -> dict | None:
        return {
            "button": "Ver estados",
            "options": [
                {"id": "op_1", "title": "No funciona", "description": "Completamente inoperativo"},
                {"id": "op_2", "title": "Funciona parcial", "description": "Cumple funciones limitadas"},
                {"id": "op_3", "title": "Intermitente", "description": "Funciona de forma irregular"},
                {"id": "op_4", "title": "Requiere revision", "description": "Necesita mantenimiento"},
            ],
        }


class WaitingConfirmationState(ConversationStateBase):
    name = "WAITING_CONFIRMATION"

    def get_welcome_message(self, data: dict) -> str:
        equipment = data.get("equipment_name") or "No especificado"
        return (
            "📋 *RESUMEN DEL REPORTE*\n\n"
            f"👤 Reportante: {data.get('user_name', 'N/A')}\n"
            f"💼 Cargo: {data.get('user_role', 'N/A')}\n"
            f"🏥 Servicio: {data.get('service_area', 'N/A')}\n"
            f"📍 Ubicación: {data.get('equipment_location', 'N/A')}\n"
            f"🔧 Equipo: {equipment}\n"
            f"📝 Descripción: {data.get('description', 'N/A')}\n"
            f"📸 Foto: Recibida\n"
            f"⚠️ Impacto clínico: {data.get('clinical_impact', 'N/A')}/5\n"
            f"🔄 Estado operativo: {data.get('operational_status', 'N/A')}\n\n"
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
            return "REPORT_CREATED"
        return "IDLE"

    def get_buttons(self, data: dict) -> list[dict] | None:
        return [
            {"id": "confirm_si", "title": "Confirmar"},
            {"id": "confirm_no", "title": "Cancelar"},
        ]
