from asyncio import Lock, sleep, timeout
from logging import getLogger

from dbus_fast import (
    AuthError,
    DBusError,
    InterfaceNotFoundError,
    InvalidAddressError,
    Variant,
)
from dbus_fast.aio import MessageBus
from dbus_fast.constants import BusType, PropertyAccess
from dbus_fast.service import ServiceInterface, dbus_property, method
from homeassistant.exceptions import HomeAssistantError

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
ADVERTISING_INTERVAL_MS = 100
ADVERTISING_WINDOW_SECONDS = 0.5
DBUS_TIMEOUT = 10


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

    @dbus_property(access=PropertyAccess.READ)
    def MinInterval(self) -> "u":
        return ADVERTISING_INTERVAL_MS

    @dbus_property(access=PropertyAccess.READ)
    def MaxInterval(self) -> "u":
        return ADVERTISING_INTERVAL_MS

    @method()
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

    raise HomeAssistantError(
        "No Bluetooth adapter with LE advertising support found"
    )


class BlueZServer:
    def __init__(self, name: str):
        self.name = name

        self.bus: MessageBus | None = None
        self.iface = None
        self.adv: Advertisement | None = None

    async def setup(self) -> None:
        logger.debug("setting up BlueZ advertising backend")

        self.bus = MessageBus(bus_type=BusType.SYSTEM)
        await self.bus.connect()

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

    async def send_message(self, message: Message) -> None:
        if self.bus is None or self.iface is None or self.adv is None:
            raise RuntimeError("BlueZ backend is not initialized")

        self.adv.set_manufacturer_data(message)

        logger.debug(
            "registering advertisement: manufacturer_id=%04x data=%s",
            message.manufacturer_id,
            message.manufacturer_data.hex(),
        )

        async with timeout(DBUS_TIMEOUT):
            await self.iface.call_register_advertisement(ADVERTISEMENT_PATH, {})

        try:
            logger.debug("advertising for %.2f seconds", ADVERTISING_WINDOW_SECONDS)
            await sleep(ADVERTISING_WINDOW_SECONDS)
        finally:
            logger.debug("unregistering advertisement")

            async with timeout(DBUS_TIMEOUT):
                await self.iface.call_unregister_advertisement(ADVERTISEMENT_PATH)

            logger.debug("unadvertising")

    def stop(self) -> None:
        bus, advertisement = self.bus, self.adv
        self.bus = None
        self.iface = None
        self.adv = None

        if bus is not None:
            try:
                if advertisement is not None:
                    bus.unexport(ADVERTISEMENT_PATH, advertisement)
            finally:
                bus.disconnect()


class BlueZBackend(BtBackend):
    def __init__(self, adapter_lock: Lock) -> None:
        self.server = BlueZServer(name="ble_lelight")
        self._adapter_lock = adapter_lock
        self._closed = False

    async def close(self) -> None:
        self._closed = True
        async with self._adapter_lock:
            self.server.stop()

    async def send_message(self, message: Message) -> None:
        async with self._adapter_lock:
            if self._closed:
                raise HomeAssistantError("The LeLight Bluetooth transport is closed")
            try:
                if self.server.bus is None:
                    async with timeout(DBUS_TIMEOUT):
                        await self.server.setup()
                for _ in range(2):
                    await self.server.send_message(message)
            except BaseException as error:
                # BlueZ releases registrations when the bus owner disconnects,
                # including one whose registration reply we never received.
                self.server.stop()
                if isinstance(
                    error,
                    (
                        AuthError,
                        DBusError,
                        EOFError,
                        InterfaceNotFoundError,
                        InvalidAddressError,
                        OSError,
                    ),
                ):
                    raise HomeAssistantError(
                        f"LeLight Bluetooth send failed: {error}"
                    ) from error
                raise
