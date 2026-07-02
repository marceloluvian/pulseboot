# -*- coding: utf-8 -*-
"""Domain enumerations for Pulseboot.

Contains only enum definitions. Does not import any other project layer
or external library (stdlib enum only).
"""
from __future__ import annotations

from enum import Enum


class DeviceMode(str, Enum):
    """Operating mode of an Apple device as detected by software.

    Maps 1:1 to the JSON 'mode' field (Normal/Recovery/DFU/Unknown).
    By inheriting from str, values compare as strings and serialize
    correctly with json.dumps.

    DESIGN NOTE: WTF and Port DFU are NOT values of this enum; all DFU
    product IDs are classified as DFU. The concrete variant lives in
    DfuVariant and is exposed in the additive 'dfu_variant' field. This
    keeps 'mode' stable for existing scripts.
    """

    NORMAL = "Normal"
    RECOVERY = "Recovery"
    DFU = "DFU"
    UNKNOWN = "Unknown"


class DfuVariant(str, Enum):
    """Concrete DFU variant for a device in DeviceMode.DFU.

    By inheriting from str, values compare as strings and serialize with
    json.dumps. "PortDFU" (no space) is the fixed JSON contract value.

    A DFU idProduct with no recognized variant (e.g. 0x1228, UNCERTAIN)
    has dfu_variant=None; this is not modeled as an enum value.
    """

    DFU = "DFU"           # idProduct 0x1227, DFU estándar
    WTF = "WTF"           # idProduct 0x1222, WTF mode (DFU "previo" / restore)
    PORT_DFU = "PortDFU"  # idProduct 0xF014, Port DFU (USB-C / hubs Apple)


class DfuModelGroup(Enum):
    """Device model group used to select the correct physical DFU button sequence.

    Used by GuideDfuUseCase to display the right button combination for
    the hardware generation.
    """

    IPHONE_8_AND_LATER = "iphone_8_and_later"
    # Face ID and SE 2nd/3rd gen: Vol+, Vol-, Side button.

    IPHONE_7 = "iphone_7"
    # No physical Home button: Side + Vol-.

    IPHONE_6S_AND_EARLIER = "iphone_6s_and_earlier"
    # Physical Home button: Home + Top/Side button.

    IPAD_FACE_ID = "ipad_face_id"
    # iPad without a Home button (Face ID or side Touch ID):
    # iPad Pro 11-inch (all generations), iPad Pro 12.9-inch (3rd gen+),
    # iPad Air (4th gen+), iPad mini (6th gen+), iPad (10th gen+).
    # DFU sequence: Vol+, Vol-, Top button. Confidence MEDIUM (best-effort
    # by commercial name; not validated against iPad hardware).

    IPAD_HOME_BUTTON = "ipad_home_button"
    # iPad with a physical Home button:
    # iPad (1st-9th gen), iPad mini (1st-5th gen), iPad Air (1st-3rd gen),
    # iPad Pro (9.7-inch, 10.5-inch, 12.9-inch 1st-2nd gen).
    # DFU sequence: Home + Top button. Confidence MEDIUM (best-effort
    # by commercial name; not validated against iPad hardware).


class ConnectionType(str, Enum):
    """Connection type of a device to usbmuxd.

    By inheriting from str, values compare directly with the strings
    returned by usbmuxd in the 'ConnectionType' field.
    """

    USB = "USB"
    NETWORK = "Network"
