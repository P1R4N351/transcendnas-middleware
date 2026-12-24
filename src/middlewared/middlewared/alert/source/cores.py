# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Project=genasis
# AI-NOTICE:Modification=Correct support destination and protect diagnostic data
from middlewared.alert.base import AlertClass, AlertCategory, AlertLevel, AlertSource, Alert
from middlewared.utils import ProductType


class CoreFilesArePresentAlertClass(AlertClass):
    category = AlertCategory.SYSTEM
    level = AlertLevel.WARNING
    title = "Core Files Detected"
    text = (
        "Core files were found in /var/db/system/cores/. Preserve the relevant files and "
        "generate a system debug for diagnosis. Known problems are listed at "
        "https://github.com/P1R4N351/TranscendNAS/blob/transcendnas/TRACKER.md. Core files and "
        "debug archives can contain sensitive information; do not publish them. "
        "Remove core files only "
        "after preserving the diagnostic information you need."
    )
    products = (ProductType.COMMUNITY_EDITION,)


class CoreFilesArePresentAlertSource(AlertSource):
    products = (ProductType.COMMUNITY_EDITION,)

    async def should_alert(self, core):
        if core["corefile"] != "present" or not core["unit"]:
            # no core file on disk, no investigation
            # not associated to a unit? probably impossible but better safe than sorry
            return False

        return core["unit"].startswith((
            # NFS related service(s)
            "nfs-blkmap.service",
            "nfs-idmapd.service",
            "nfs-mountd.service",
            "nfsdcld.service",
            "rpc-statd.service",
            "rpcbind.service",
            # SMB related service(s)
            "smbd.service",
            "winbind.service",
            "nmbd.service",
            "wsdd.service",
            # SCST related service(s)
            "scst.service",
            # ZFS related (userspace) service(s)
            "zfs-zed.service",
        ))

    async def check(self):
        corefiles = []
        for coredump in await self.middleware.call("system.coredumps"):
            if await self.should_alert(coredump):
                corefiles.append(f"{coredump['exe']} ({coredump['time']})")

        if corefiles:
            return Alert(CoreFilesArePresentAlertClass, {"corefiles": ', '.join(corefiles)})
