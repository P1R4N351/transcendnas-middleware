#!/usr/bin/env python3
# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis

"""Check supported HBA firmware against locally supplied images."""

import logging
import re
import subprocess
from pathlib import Path

FIRMWARE_DIR = Path('/usr/local/share/firmware')
FAILED_MARKER = Path('/data/.hba_firmware_update_fail')
PENDING_MARKER = Path('/data/.hba_firmware_update')
LOG_FILE = Path('/data/hba_firmware_update.log')
FLASHERS = {
    'SAS92xx': Path('/usr/local/sbin/sas2flash'),
    'SAS93xx': Path('/usr/local/sbin/sas3flash'),
    'HBA94xx': Path('/usr/local/sbin/storcli'),
}
VERSION_PATTERN = re.compile(r'\d+\.\d+\.\d+\.\d+')
LOG = logging.getLogger('hba-firmware')


def firmware_version(value):
    return tuple(int(part) for part in value.split('.'))


def command(argv):
    return subprocess.run([str(arg) for arg in argv], capture_output=True, text=True, check=False)


def image_for(board, prefix, directory=FIRMWARE_DIR):
    prefix = f'{prefix}_{board}.'
    candidates = []
    for path in directory.glob(f'{prefix}*.bin'):
        raw_version = path.name[len(prefix):-4]
        if VERSION_PATTERN.fullmatch(raw_version):
            candidates.append((firmware_version(raw_version), path))
    return max(candidates, default=None)


def sas_adapters(output):
    for line in output.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[0].isdigit() and VERSION_PATTERN.fullmatch(fields[2]):
            yield fields[0], firmware_version(fields[2])


def sas_board(output, family):
    match = re.search(r'^Board Name\s*:\s*(.+?)\s*$', output, re.MULTILINE)
    if match is None:
        return None
    board = match.group(1)
    if family == 'SAS92xx' and board[-1:] in ('E', 'I'):
        board = board[:-1] + board[-1].lower()
    if family == 'SAS93xx' and board == 'Echostreams HBA':
        board = 'SAS9300-8i'
    return board


def update_sas(family, tool, directory=FIRMWARE_DIR):
    successes, failures = [], []
    if not tool.is_file():
        LOG.info('%s flasher unavailable; skipping', family)
        return successes, failures
    listing = command([tool, '-listall'])
    if listing.returncode:
        LOG.error('%s adapter listing failed: %s', family, listing.stderr.strip())
        return successes, [f'{family}:list']
    prefix, bios_name = ('mps', 'mps_bios.rom') if family == 'SAS92xx' else ('mpr', 'mpr_bios.rom')
    for number, installed in sas_adapters(listing.stdout):
        label = f'{family}#{number}'
        details = command([tool, '-list', '-c', number])
        board = sas_board(details.stdout, family) if details.returncode == 0 else None
        if board is None:
            failures.append(label)
            LOG.error('%s board identification failed', label)
            continue
        image = image_for(board, prefix, directory)
        if image is None or installed >= image[0]:
            continue
        bios = directory / bios_name
        if not bios.is_file():
            failures.append(label)
            LOG.error('%s BIOS image unavailable', label)
            continue
        result = command([tool, '-c', number, '-b', bios, '-f', image[1]])
        (successes if result.returncode == 0 else failures).append(label)
        LOG.info('%s firmware update exit %d', label, result.returncode)
    return successes, failures


def storcli_adapters(output):
    for line in output.splitlines():
        match = re.match(r'^\s*(\d+)\s+(HBA\s+94\S+)\s+SAS\b', line)
        if match:
            yield match.group(1), match.group(2).replace(' ', '')


def update_storcli(tool, directory=FIRMWARE_DIR):
    successes, failures = [], []
    if not tool.is_file():
        LOG.info('storcli unavailable; skipping')
        return successes, failures
    listing = command([tool, 'show'])
    if listing.returncode:
        return successes, ['HBA94xx:list']
    for number, board in storcli_adapters(listing.stdout):
        label = f'HBA94xx#{number}'
        details = command([tool, f'/c{number}', 'show'])
        match = re.search(r'^FW Version\s*=\s*(\d+\.\d+\.\d+\.\d+)\s*$', details.stdout, re.MULTILINE)
        if details.returncode or match is None:
            failures.append(label)
            continue
        image = image_for(board, 'mpr', directory)
        if image is None or firmware_version(match.group(1)) >= image[0]:
            continue
        bios = directory / 'mpr_HBA_efibios.rom'
        if not bios.is_file():
            failures.append(label)
            continue
        firmware = command([tool, f'/c{number}', 'download', f'file={image[1]}'])
        if firmware.returncode:
            failures.append(label)
            continue
        efi = command([tool, f'/c{number}', 'download', 'efibios', f'file={bios}'])
        (successes if efi.returncode == 0 else failures).append(label)
    return successes, failures


def configure_logging():
    handlers = [logging.StreamHandler()]
    try:
        handlers.append(logging.FileHandler(LOG_FILE))
    except OSError:
        LOG.warning('Firmware log file unavailable; using console')
    logging.basicConfig(level=logging.INFO, handlers=handlers, format='%(asctime)s %(message)s')


def main():
    configure_logging()
    if FAILED_MARKER.exists():
        LOG.error('Previous HBA firmware flash failed; refusing automatic retry')
        return 255
    successes, failures = [], []
    for family in ('SAS92xx', 'SAS93xx'):
        done, failed = update_sas(family, FLASHERS[family])
        successes.extend(done)
        failures.extend(failed)
    done, failed = update_storcli(FLASHERS['HBA94xx'])
    successes.extend(done)
    failures.extend(failed)
    if failures:
        FAILED_MARKER.write_text(', '.join(failures))
    PENDING_MARKER.unlink(missing_ok=True)
    if successes:
        return 0
    if failures:
        return min(len(failures), 253)
    return 254


if __name__ == '__main__':
    raise SystemExit(main())
