# chat_session.py

class ChatSession:
    def __init__(self):
        self.messages = []

    def add_user(self, text: str):
        self.messages.append({"role": "user", "content": text})

    def add_bot(self, text: str):
        self.messages.append({"role": "bot", "content": text})

    def get_messages(self):
        return self.messages

    def clear(self):
        self.messages = []
