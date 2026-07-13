from states.base import ConversationStateBase


class IdleState(ConversationStateBase):
    name = "IDLE"

    def get_welcome_message(self, data: dict) -> str:
        return (
            "Hola, soy el sistema de reporte de incidencias biomédicas.\n\n"
            "¿Desea reportar una falla en un equipo? Responda *SI* para comenzar."
        )

    def validate_response(self, response: str, data: dict) -> bool | str:
        if response.upper() in ["SI", "SÍ", "NO"]:
            return True
        return "Por favor responda SI o NO."

    def process_response(self, response: str, data: dict) -> dict:
        return data

    def get_next_state(self, data: dict) -> str:
        if data.get("response", "").upper() in ["SI", "SÍ"]:
            return "REGISTER_NAME"
        return "IDLE"
