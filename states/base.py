from abc import ABC, abstractmethod


class ConversationStateBase(ABC):
    name: str

    @abstractmethod
    def get_welcome_message(self, data: dict) -> str:
        pass

    @abstractmethod
    def validate_response(self, response: str, data: dict) -> bool | str:
        """True si la respuesta es válida; str con mensaje de error si no."""
        pass

    @abstractmethod
    def process_response(self, response: str, data: dict) -> dict:
        pass

    @abstractmethod
    def get_next_state(self, data: dict) -> str:
        pass

    def get_buttons(self, data: dict) -> list[dict] | None:
        """Optional: return up to 3 reply buttons [{"id": "x", "title": "X"}]."""
        return None

    def get_list_options(self, data: dict) -> dict | None:
        """Optional: return list message config
        {"button": "Ver opciones",
         "options": [{"id": "x", "title": "X", "description": "D"}]}
        """
        return None
