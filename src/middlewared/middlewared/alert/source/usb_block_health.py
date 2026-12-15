# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Identify removable USB block storage without appliance-specific rules."""

import json
import subprocess

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, ThreadedAlertSource


class USBStorageAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.WARNING
    title = 'USB block storage is attached'
    text = 'USB block device %r is attached to this system.'


def usb_disks(lsblk_output):
    """Return whole USB disks from the explicit lsblk JSON column set."""
    result = json.loads(lsblk_output)
    return sorted({
        '/dev/' + device['name']
        for device in result['blockdevices']
        if (device.get('tran') or '').lower() == 'usb' and device.get('type') == 'disk'
        and device.get('name')
    })


class USBStorageAlertSource(ThreadedAlertSource):
    def check_sync(self):
        output = subprocess.run(
            ['lsblk', '--json', '--list', '--nodeps', '--output', 'NAME,TRAN,TYPE'],
            check=True, capture_output=True, text=True, timeout=15,
        ).stdout
        return [Alert(USBStorageAlertClass, path) for path in usb_disks(output)]
