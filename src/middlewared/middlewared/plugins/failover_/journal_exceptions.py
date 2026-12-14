# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=BSD-2-Clause
# AI-NOTICE:Project=genasis
# Copyright (c) iXsystems Inc. dba TrueNAS

class UnableToDetermineOSVersion(Exception):
    """
    Raised in JournalSync thread when we're unable
    to detect the remote node's OS version.
    (i.e. if remote node goes down (upgrade/reboot, etc)
    """
    pass


class OSVersionMismatch(Exception):
    """
    Raised in JournalSync thread when the remote nodes OS version
    does not match the local nodes OS version.
    """
    pass
