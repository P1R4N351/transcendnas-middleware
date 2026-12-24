# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Project=genasis
# AI-NOTICE:Modification=Product wording updated; upstream notices retained
import os
import subprocess

from middlewared.service import Service
from middlewared.utils.functools_ import cache


class HardwareVirtualization(Service):
    class Config:
        namespace = "hardware.virtualization"
        private = True

    @cache
    def variant(self) -> str:
        rv = subprocess.run(["systemd-detect-virt"], capture_output=True)
        return rv.stdout.decode().strip()

    def is_virtualized(self) -> bool:
        """Detect if the TranscendNAS system is virtualized"""
        return self.variant() != 'none'

    @cache
    def guest_vms_supported(self) -> bool:
        """Detect if TranscendNAS system supports guest VMs"""
        return os.path.exists('/dev/kvm')
