import asyncio
from asyncio import Lock, sleep
from logging import getLogger

from dbus_fast import Variant
from dbus_fast.aio import MessageBus
from dbus_fast.constants import BusType, PropertyAccess
from dbus_fast.service import ServiceInterface, dbus_method, dbus_property

from .const import DOMAIN
from .connector import BtBackend
from .encoder import Message

logger = getLogger(DOMAIN)

BLUEZ_SERVICE = "org.bluez"
BLUEZ_ROOT = "/"

OBJECT_MANAGER_INTERFACE = "org.freedesktop.DBus.ObjectManager"
ADVERTISING_MANAGER_INTERFACE = "org.bluez.LEAdvertisingManager1"
ADVERTISEMENT_INTERFACE = "org.bluez.LEAdvertisement1"

ADVERTISEMENT_PATH = "/org/lelight/advertisement0"


class Advertisement(ServiceInterface):
    def __init__(self, name: str):
        super().__init__(ADVERTISEMENT_INTERFACE)

        self._name = name
        self._manufacturer_data: dict[int, Variant] = {}

    @dbus_property(access=PropertyAccess.READ)
    def Type(self) -> "s":
        return "broadcast"

    @dbus_property(access=PropertyAccess.READ)
    def LocalName(self) -> "s":
        return self._name

    @dbus_property(access=PropertyAccess.READ)
    def ManufacturerData(self) -> "a{qv}":
        return self._manufacturer_data

    @dbus_method()
    def Release(self):
        logger.debug("advertisement released")

    def set_manufacturer_data(self, message: Message) -> None:
        self._manufacturer_data = {
            message.manufacturer_id: Variant(
                "ay",
                bytes(message.manufacturer_data),
            ),
        }


async def find_adapter(bus: MessageBus) -> str:
    introspection = await bus.introspect(
        BLUEZ_SERVICE,
        BLUEZ_ROOT,
    )

    proxy = bus.get_proxy_object(
        BLUEZ_SERVICE,
        BLUEZ_ROOT,
        introspection,
    )

    object_manager = proxy.get_interface(
        OBJECT_MANAGER_INTERFACE,
    )

    objects = await object_manager.call_get_managed_objects()

    for path, interfaces in objects.items():
        if ADVERTISING_MANAGER_INTERFACE in interfaces:
            return path

    raise RuntimeError(
        "No Bluetooth adapter with LE advertising support found"
    )


class BlueZServer:
    def __init__(self, name: str):
        self.name = name

        self.bus: MessageBus | None = None
        self.iface = None
        self.adv: Advertisement | None = None

        self.setup_task = asyncio.create_task(self.setup())

    async def setup(self) -> None:
        logger.debug("setting up BlueZ advertising backend")

        self.bus = await MessageBus(
            bus_type=BusType.SYSTEM,
        ).connect()

        adapter_path = await find_adapter(self.bus)

        logger.debug("using Bluetooth adapter %s", adapter_path)

        introspection = await self.bus.introspect(
            BLUEZ_SERVICE,
            adapter_path,
        )

        proxy = self.bus.get_proxy_object(
            BLUEZ_SERVICE,
            adapter_path,
            introspection,
        )

        self.iface = proxy.get_interface(
            ADVERTISING_MANAGER_INTERFACE,
        )

        self.adv = Advertisement(self.name)

        self.bus.export(
            ADVERTISEMENT_PATH,
            self.adv,
        )

    async def send_message(
            self,
            message: Message,
            timeout: float = 0.5,
    ) -> None:
        if self.bus is None or self.iface is None or self.adv is None:
            raise RuntimeError("BlueZ backend is not initialized")

        self.adv.set_manufacturer_data(message)

        logger.debug(
            "registering advertisement: manufacturer_id=%04x data=%s",
            message.manufacturer_id,
            message.manufacturer_data.hex(),
        )

        await self.iface.call_register_advertisement(
            ADVERTISEMENT_PATH,
            {},
        )

        try:
            logger.debug("advertising")
            await sleep(timeout)
        finally:
            logger.debug("unregistering advertisement")

            await self.iface.call_unregister_advertisement(
                ADVERTISEMENT_PATH,
            )

            logger.debug("unadvertising")

    async def stop(self) -> None:
        await self.setup_task

        if self.bus is None:
            return

        if self.adv is not None:
            try:
                self.bus.unexport(
                    ADVERTISEMENT_PATH,
                    self.adv,
                )
            except Exception:
                logger.exception("failed to unexport advertisement")

        self.bus.disconnect()

        self.bus = None
        self.iface = None
        self.adv = None


class BlueZBackend(BtBackend):
    def __init__(self):
        self.server = BlueZServer(name="ble_lelight")
        self.lock = Lock()

    async def close(self):
        await self.server.stop()

    async def send_message(self, message: Message):
        await self.server.setup_task

        async with self.lock:
            for _ in range(2):
                await self.server.send_message(
                    message,
                    timeout=0.25,
                )
