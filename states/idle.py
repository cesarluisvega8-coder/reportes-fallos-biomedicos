from states.base import ConversationStateBase


class IdleState(ConversationStateBase):
    name = "IDLE"

    def get_welcome_message(self, data: dict) -> str:
        return (
            "Hola, soy el sistema de reporte de incidencias biomédicas.\n\n"
            "Puede escanear un código QR de equipo o escribir directamente su reporte. "
            "¿Desea reportar una falla en un equipo?"
        )

    def validate_response(self, response: str, data: dict) -> bool | str:
        return True

    def process_response(self, response: str, data: dict) -> dict:
        data["idle_response"] = response.strip().upper()
        return data

    def get_next_state(self, data: dict) -> str:
        resp = data.get("idle_response", "")
        if resp in ["NO", "N"]:
            return "IDLE"
        return "WAITING_REGISTER_NAME"

    def get_buttons(self, data: dict) -> list[dict] | None:
        return [
            {"id": "start_yes", "title": "Sí, reportar"},
            {"id": "start_no", "title": "No, gracias"},
        ]
