from states.base import ConversationStateBase


class RegisterNameState(ConversationStateBase):
    name = "WAITING_REGISTER_NAME"

    def get_welcome_message(self, data: dict) -> str:
        return "Para comenzar, ¿cuál es su nombre completo?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 3:
            return True
        return "Por favor ingrese un nombre válido (mínimo 3 caracteres)."

    def process_response(self, response: str, data: dict) -> dict:
        data["user_name"] = response.strip()
        return data

    def get_next_state(self, data: dict) -> str:
        return "WAITING_REGISTER_ROLE"


class RegisterRoleState(ConversationStateBase):
    name = "WAITING_REGISTER_ROLE"

    def get_welcome_message(self, data: dict) -> str:
        return "¿Cuál es su cargo o función?"

    def validate_response(self, response: str, data: dict) -> bool | str:
        if len(response.strip()) >= 2:
            return True
        return "Por favor ingrese su cargo."

    def process_response(self, response: str, data: dict) -> dict:
        data["user_role"] = response.strip()
        return data

    def get_next_state(self, data: dict) -> str:
        if not data.get("service_area"):
            return "WAITING_SERVICE_AREA"
        if not data.get("equipment_location"):
            return "WAITING_LOCATION"
        if not data.get("equipment_name"):
            return "WAITING_EQUIPMENT_DESCRIPTION"
        return "WAITING_DESCRIPTION"
