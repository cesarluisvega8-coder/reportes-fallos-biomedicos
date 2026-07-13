from abc import ABC, abstractmethod


class ConversationStateBase(ABC):
    name: str

    @abstractmethod
    def get_welcome_message(self, data: dict) -> str:
        pass

    @abstractmethod
    def validate_response(self, response: str, data: dict) -> bool | str:
        pass

    @abstractmethod
    def process_response(self, response: str, data: dict) -> dict:
        pass

    @abstractmethod
    def get_next_state(self, data: dict) -> str:
        pass
