from abc import abstractmethod
from asyncio import sleep

from .encoder import Command, Encryptor, Message


class BtBackend:
    @abstractmethod
    async def send_message(self, message: Message):
        pass

    @abstractmethod
    async def close(self):
        pass


class App:
    def __init__(self, mac: str, backend: BtBackend, group_id: int = 0):
        _mac = [int.from_bytes(x, "big", signed=True) for x in
                (x.to_bytes(1, "little", signed=False) for x in bytearray.fromhex(mac))]
        self.encryptor = Encryptor(_mac)
        self.backend = backend
        self.group_id = group_id

    def _make_message(self, command: Command) -> Message:
        return self.encryptor.message(command, self.group_id)

    async def send(self, command: Command):
        await self.backend.send_message(self._make_message(command))

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.backend.close()
