# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
# Historical enclosure parser base: BSD-2-Clause, TrueNAS middlewared c31d6a02df^.
# Hardware behavior and newer mapping facts require separate review.

import logging

from middlewared.utils.scsi_generic import inquiry

from ixhardware import parse_dmi
from .constants import (
    MINI_MODEL_BASE, SYSFS_SLOT_KEY, MAPPED_SLOT_KEY,
    SUPPORTS_IDENTIFY_KEY, SUPPORTS_IDENTIFY_STATUS_KEY,
    DISK_FRONT_KEY, DISK_TOP_KEY, DISK_REAR_KEY, DISK_INTERNAL_KEY,
    DRIVE_BAY_LIGHT_STATUS,
)
from .element_types import ELEMENT_TYPES, ELEMENT_DESC
from .enums import ControllerModels, ElementDescriptorsToIgnore, ElementStatusesToIgnore, JbodModels
from .sysfs_disks import map_disks_to_enclosure_slots
from .slot_mappings import get_slot_info

logger = logging.getLogger(__name__)


class _OpenEnclosureBase:
    def __init__(self, bsg, sg, dmi, enc_stat):
        self.bsg, self.sg, self.pci, self.dmi = bsg, sg, bsg.removeprefix('/dev/bsg/'), dmi
        self.encid, self.status = enc_stat['id'], list(enc_stat['status'])
        self.vendor, self.product, self.revision, self.encname = self._get_vendor_product_revision_and_encname()
        self._get_model_and_controller()
        self._should_ignore_enclosure()
        self.sysfs_map, self.disks_map, self.elements = dict(), dict(), dict()
        if not self.should_ignore:
            self.sysfs_map = map_disks_to_enclosure_slots(self.pci)
            self.disks_map = self._get_array_device_mapping_info()
            self.elements = self._parse_elements(enc_stat['elements'])

    def asdict(self):
        """This method is what is returned in enclosure2.query"""
        return {
            'should_ignore': self.should_ignore,  # enclosure device we dont need or expect
            'name': self.encname,  # vendor, product and revision joined by whitespace
            'model': self.model,  # M60, F100, MINI-R, etc
            'controller': self.controller,  # if True, represents the "head-unit"
            'dmi': self.dmi,  # comes from system.dmidecode_info[system-product-name]
            'status': self.status,  # the overall status reported by the enclosure
            'id': self.encid,
            'vendor': self.vendor,  # t10 vendor from INQUIRY
            'product': self.product,  # product from INQUIRY
            'revision': self.revision,  # revision from INQUIRY
            'bsg': self.bsg,  # the path for which this maps to a bsg device (/dev/bsg/0:0:0:0)
            'sg': self.sg,  # the scsi generic device (/dev/sg0)
            'pci': self.pci,  # the pci info (0:0:0:0)
            'elements': self.elements  # dictionary with all element types and their relevant information
        }

    def _should_ignore_enclosure(self):
        if not self.model:
            # being unable to determine the model means many other things will not work
            self.should_ignore = True
        elif all((
            (not any((self.is_r20_series, self.is_mini))),
            self.vendor == 'AHCI',
            self.product == 'SGPIOEnclosure',
        )):
            # if this isn't an R20 or MINI platform and this is the Virtual AHCI
            # enclosure, then we can ignore them
            self.should_ignore = True
        elif all((
            self.is_r20_series,
            (self.model in (
                ControllerModels.MINI3XP.value,
                ControllerModels.MINI3E.value,
            )),
            self.encid == '3000000000000002'
        )):
            # These platforms have 2x virtual AHCI enclosures but we only map the
            # drives on 1 of them
            self.should_ignore = True
        else:
            self.should_ignore = False

    def _get_vendor_product_revision_and_encname(self):
        """Sends a standard INQUIRY command to the enclosure device
        so we can parse the vendor/prodcut/revision(and /serial if we ever wanted
        to use that information) for the enclosure device. It's important
        that we parse this information into their own top-level keys since we
        base some of our drive mappings (potentially) on the "revision" (aka firmware)
        for the enclosure
        """
        inq = inquiry(self.sg)
        data = [inq['vendor'], inq['product'], inq['revision']]
        data.append(' '.join(data))
        return data

    def _get_model_and_controller(self):
        """This determines the model and whether or not this a controller enclosure.
        The term "controller" refers to the enclosure device where the TrueNAS OS
        is installed (sometimes referred to as the head-unit). We check 2 different
        values to determine the model/controller.

        1. We check SMBIOS DMI type "system" buffer, specifically the product name
        2. We check the t10 vendor and product strings returned from the enclosure
            using a standard inquiry command
        """
        model = self.dmi.removeprefix('TRUENAS-').removeprefix('FREENAS-')
        model = model.removesuffix('-HA').removesuffix('-S')
        try:
            dmi_model = ControllerModels[model]
        except KeyError:
            try:
                # the member names of this enum just so happen to line
                # up with the string we get from DMI, however, the MINIs
                # get flashed with strings that have invalid characters
                # for members of an enum. If we get here, then we change
                # to using the parenthesis approach because that matches
                # an entry in the enum by value
                dmi_model = ControllerModels(model)
            except KeyError:
                # this shouldn't ever happen because the instantiator of this class
                # checks DMI before we even get here but better safe than sorry
                logger.warning('Unexpected model: %r from dmi: %r', model, self.dmi)
                self.model = ''
                self.controller = False
                return

        t10vendor_product = f'{self.vendor}_{self.product}'
        match t10vendor_product:
            case 'ECStream_4024Sp' | 'ECStream_4024Ss' | 'iX_4024Sp' | 'iX_4024Ss':
                # M series
                self.model = dmi_model.value
                self.controller = True
            case 'CELESTIC_P3215-O' | 'CELESTIC_P3217-B':
                # X series
                self.model = dmi_model.value
                self.controller = True
            case 'BROADCOM_VirtualSES':
                # H series
                self.model = dmi_model.value
                self.controller = True
            case 'ECStream_FS1' | 'ECStream_FS2' | 'ECStream_DSS212Sp' | 'ECStream_DSS212Ss':
                # R series
                self.model = dmi_model.value
                self.controller = True
            case 'iX_FS1L' | 'iX_FS2' | 'iX_DSS212Sp' | 'iX_DSS212Ss':
                # more R series
                self.model = dmi_model.value
                self.controller = True
            case 'iX_TrueNASR20p' | 'iX_2012Sp' | 'iX_TrueNASSMCSC826-P':
                # R20
                self.model = dmi_model.value
                self.controller = True
            case 'AHCI_SGPIOEnclosure':
                # R20 variants or MINIs
                self.model = dmi_model.value
                self.controller = True
            case 'iX_eDrawer4048S1' | 'iX_eDrawer4048S2':
                # R50
                self.model = dmi_model.value
                self.controller = True
            case 'CELESTIC_X2012':
                self.model = JbodModels.ES12.value
                self.controller = False
            case 'ECStream_4024J' | 'iX_4024J':
                self.model = JbodModels.ES24.value
                self.controller = False
            case 'ECStream_2024Jp' | 'ECStream_2024Js' | 'iX_2024Jp' | 'iX_2024Js':
                self.model = JbodModels.ES24F.value
                self.controller = False
            case 'CELESTIC_R0904-F0001-01':
                self.model = JbodModels.ES60.value
                self.controller = False
            case 'HGST_H4060-J':
                self.model = JbodModels.ES60G2.value
                self.controller = False
            case 'HGST_H4102-J':
                self.model = JbodModels.ES102.value
                self.controller = False
            case 'VikingES_NDS-41022-BB' | 'VikingES_VDS-41022-BB':
                self.model = JbodModels.ES102G2.value
                self.controller = False
            case _:
                logger.warning(
                    'Unexpected t10 vendor: %r and product: %r combination',
                    self.vendor, self.product
                )
                self.model = ''
                self.controller = False

    def _ignore_element(self, parsed_element_status, element):
        """We ignore certain elements reported by the enclosure, for example,
        elements that report as unsupported. Our alert system polls enclosures
        for elements that report "bad" statuses and these elements need to be
        ignored. NOTE: every hardware platform is different for knowing which
        elements are to be ignored"""
        desc = element['descriptor'].lower()
        return any((
            (parsed_element_status.lower() == ElementStatusesToIgnore.UNSUPPORTED.value),
            (self.is_xseries and desc == ElementDescriptorsToIgnore.ADISE0.value),
            (self.model == JbodModels.ES60.value and desc == ElementDescriptorsToIgnore.ADS.value),
            (not self.is_hseries and desc in (
                ElementDescriptorsToIgnore.EMPTY.value,
                ElementDescriptorsToIgnore.AD.value,
                ElementDescriptorsToIgnore.DS.value,
            )),
        ))

    def _get_array_device_mapping_info(self):
        mapped_info = get_slot_info(self)
        if not mapped_info:
            return

        # we've gotten the disk mapping information based on the
        # enclosure but we need to check if this enclosure has
        # different revisions
        vers_key = 'DEFAULT'
        if not mapped_info['any_version']:
            for key, vers in mapped_info['versions'].items():
                if self.revision == key:
                    vers_key = vers
                    break

        # Now we need to check this specific enclosure's disk slot
        # mapping information
        idkey, idvalue = 'model', self.model
        if all((
            self.vendor == 'AHCI',
            self.product == 'SGPIOEnclosure',
            any((self.is_mini, self.is_r20_series))
        )):
            idkey, idvalue = 'id', self.encid
        elif self.is_r50_series:
            idkey, idvalue = 'product', self.product

        # Now we know the specific enclosure we're on and the specific
        # key we need to use to pull out the drive slot mapping
        for mapkey, mapslots in mapped_info['versions'][vers_key].items():
            if mapkey == idkey and (found := mapslots.get(idvalue)):
                return found

    def _parse_elements(self, elements):
        final = {}
        for slot, element in elements.items():
            try:
                element_type = ELEMENT_TYPES[element['type']]
            except KeyError:
                # means the element type that's being
                # reported to us is unknown so log it
                # and continue on
                logger.warning('Unknown element type: %r for %r', element['type'], self.devname)
                continue

            try:
                element_status = ELEMENT_DESC[element['status'][0]]
            except KeyError:
                # means the elements status reported by the enclosure
                # is not mapped so just report unknown
                element_status = 'UNKNOWN'

            if self._ignore_element(element_status, element):
                continue

            if element_type[0] not in final:
                # first time seeing this element type so add it
                final[element_type[0]] = {}

            # convert list of integers representing the elements
            # raw status to an integer so it can be converted
            # appropriately based on the element type
            value_raw = 0
            for val in element['status']:
                value_raw = (value_raw << 8) + val

            mapped_slot = slot
            parsed = {
                'descriptor': element['descriptor'].strip(),
                'status': element_status,
                'value': element_type[1](value_raw),
                'value_raw': value_raw,
            }
            if element_type[0] == 'Array Device Slot' and self.disks_map:
                try:
                    parsed['dev'] = self.sysfs_map[self.disks_map[slot][SYSFS_SLOT_KEY]]
                except KeyError:
                    # this happens on some of the MINI platforms, for example,
                    # the MINI-3.0-XL+ because we map the 1st drive and only
                    # the 1st drive from the Virtual AHCI controller with id
                    # that ends with 002. However, we send a standard enclosure
                    # diagnostics command so all the other elements will return
                    continue

                mapped_slot = self.disks_map[slot][MAPPED_SLOT_KEY]
                parsed['original'] = {
                    'enclosure_id': self.encid,
                    'enclosure_sg': self.sg,
                    'enclosure_bsg': self.bsg,
                    'descriptor': f'slot{slot}',
                    'slot': slot,
                }

            final[element_type[0]].update({mapped_slot: parsed})

        return final

    @property
    def model(self):
        return self.__model

    @model.setter
    def model(self, val):
        self.__model = val

    @property
    def controller(self):
        return self.__controller

    @controller.setter
    def controller(self, val):
        self.__controller = val

    @property
    def should_ignore(self):
        """This property serves as an easy way to determine if the enclosure
        that we're parsing meets a certain set of criteria. If the criteria
        is not met, then we set this value to False so that we can short-circuit
        some of the parsing logic as well as provide a value to any caller of
        this class to more easily apply filters as necessary.
        """
        return self.__ignore

    @should_ignore.setter
    def should_ignore(self, val):
        self.__ignore = val

    @property
    def is_jbod(self):
        """Determine if the enclosure device is a JBOD
        (just a bunch of disks) unit.

        Args:
        Returns: bool
        """
        return self.model in (i.value for i in JbodModels)

    @property
    def is_rseries(self):
        """Determine if the enclosure device is a r-series controller.

        Args:
        Returns: bool
        """
        return all((self.controller, self.model[0] == 'R'))

    @property
    def is_r20_series(self):
        """Determine if the enclosure device is a r20-series controller.

        Args:
        Returns: bool
        """
        return all((
            self.is_rseries,
            self.model.startswith((
                ControllerModels.R20.value,
                ControllerModels.R20A.value,
                ControllerModels.R20B.value,
            ))
        ))

    @property
    def is_r50_series(self):
        """Determine if the enclosure device is a r50-series controller.

        Args:
        Returns: bool
        """
        return all((
            self.is_rseries,
            self.model.startswith((
                ControllerModels.R50.value,
                ControllerModels.R50B.value,
                ControllerModels.R50BM.value,
            ))
        ))

    @property
    def is_fseries(self):
        """Determine if the enclosure device is a f-series controller.

        Args:
        Returns: bool
        """
        return all((self.controller, self.model[0] == 'F'))

    @property
    def is_hseries(self):
        """Determine if the enclosure device is a h-series controller.

        Args:
        Returns: bool
        """
        return all((self.controller, self.model[0] == 'H'))

    @property
    def is_mseries(self):
        """Determine if the enclosure device is a m-series controller.

        Args:
        Returns: bool
        """
        return all((
            self.controller, not self.is_mini, self.model[0] == 'M'
        ))

    @property
    def is_xseries(self):
        """Determine if the enclosure device is a x-series controller.

        Args:
        Returns: bool
        """
        return all((
            self.controller, self.model[0] == 'X'
        ))

    @property
    def is_mini(self):
        """Determine if the enclosure device is a mini-series controller.

        Args:
        Returns: bool
        """
        return all((
            self.controller, self.model.startswith(MINI_MODEL_BASE)
        ))

    @property
    def is_24_bay_jbod(self):
        """Determine if the enclosure device is a 24 bay JBOD.

        Args:
        Returns: bool
        """
        return all((
            self.is_jbod,
            self.model in (
                JbodModels.ES24.value,
                JbodModels.ES24F.value,
            )
        ))

    @property
    def is_60_bay_jbod(self):
        """Determine if the enclosure device is a 60 bay JBOD.

        Args:
        Returns: bool
        """
        return all((
            self.is_jbod,
            self.model in (
                JbodModels.ES60.value,
                JbodModels.ES60G2.value,
            )
        ))


class Enclosure(_OpenEnclosureBase):
    """Adapt the open enclosure parser to the current middleware interface."""

    def __init__(self, bsg, sg, enc_stat):
        self.dmi = parse_dmi()
        self.bsg, self.sg = bsg, sg
        self.pci = bsg.removeprefix('/dev/bsg/')
        self.encid = enc_stat['id']
        self.status = list(enc_stat['status'])
        self.vendor, self.product, self.revision, self.encname = self._get_vendor_product_revision_and_encname()
        self._get_model_and_controller()
        self._should_ignore_enclosure()
        self.sysfs_map, self.disks_map, self.elements = {}, {}, {}
        if not self.should_ignore:
            self.sysfs_map = map_disks_to_enclosure_slots(self)
            self.disks_map = self._get_array_device_mapping_info()
            self.elements = self._parse_elements(enc_stat['elements'])

    def asdict(self):
        data = super().asdict()
        data['dmi'] = self.dmi.system_product_name
        data.update({
            'rackmount': self.rackmount,
            'top_loaded': self.top_loaded,
            'top_slots': self.top_slots,
            'front_loaded': self.front_loaded,
            'front_slots': self.front_slots,
            'rear_slots': self.rear_slots,
            'internal_slots': self.internal_slots,
        })
        return data

    def _get_model_and_controller(self):
        dmi = self.dmi
        self.dmi = dmi.system_product_name
        try:
            try:
                super()._get_model_and_controller()
            except ValueError:
                logger.warning('Unexpected model from DMI: %r', self.dmi)
                self.model, self.controller = '', False
            product = f'{self.vendor}_{self.product}'
            extra = {
                'CELESTIC_X2012-MT': JbodModels.ES12.value,
                'CELESTIC_R0904-F1001-01': JbodModels.ES60.value,
                'WDC_UData60': JbodModels.ES60G3.value,
            }
            if product in extra:
                self.model, self.controller = extra[product], False
            elif product.startswith(('ECStream_4024J', 'iX_4024J')):
                self.model, self.controller = JbodModels.ES24.value, False
        finally:
            self.dmi = dmi

    def _should_ignore_enclosure(self):
        self.should_ignore = (
            not self.model
            or (
                not (self.is_r20_series or self.is_mini)
                and self.vendor == 'AHCI' and self.product == 'SGPIOEnclosure'
            )
            or (
                self.encid == '3000000000000002'
                and (self.is_r20_series or self.model in (
                    ControllerModels.MINI3XP.value, ControllerModels.MINI3E.value,
                ))
            )
        )

    def _get_array_device_mapping_info(self):
        info = get_slot_info(self)
        if not info:
            return None
        version = 'DEFAULT'
        if not info['any_version'] and self.dmi.system_version in info['versions']:
            version = self.dmi.system_version
        identifier = ('model', self.model)
        if self.vendor == 'AHCI' and self.product == 'SGPIOEnclosure' and (self.is_mini or self.is_r20_series):
            identifier = ('id', self.encid)
        elif self.is_r50_series:
            identifier = ('product', self.product)
        for key, grouped in info['versions'][version].items():
            if key == identifier[0] and identifier[1] in grouped:
                return grouped[identifier[1]]
        return None

    def _parse_elements(self, elements):
        parsed = super()._parse_elements(elements)
        positions = self.determine_disk_slot_positions()
        for mapped_bays in parsed.values():
            for mapped_bay, record in mapped_bays.items():
                original = record.get('original')
                if original is None:
                    continue
                source_bay = original['slot']
                info = self.disks_map[source_bay]
                sysfs_bay = info[SYSFS_SLOT_KEY]
                sysfs_record = self.sysfs_map[sysfs_bay]
                record['dev'] = sysfs_record.name
                identify = info[SUPPORTS_IDENTIFY_KEY]
                record[SUPPORTS_IDENTIFY_KEY] = identify
                record[DRIVE_BAY_LIGHT_STATUS] = (
                    sysfs_record.locate if info.get(SUPPORTS_IDENTIFY_STATUS_KEY, identify) else None
                )
                record.update(positions.get(mapped_bay, {}))
                original['slot'] = sysfs_bay
                original['descriptor'] = f'slot{sysfs_bay}'
        return parsed

    @property
    def is_rseries(self):
        return self.controller and self.model.startswith('R')

    @property
    def is_fseries(self):
        return self.controller and self.model.startswith('F')

    @property
    def is_hseries(self):
        return self.controller and self.model.startswith('H')

    @property
    def is_mseries(self):
        return self.controller and self.model.startswith('M') and not self.is_mini

    @property
    def is_xseries(self):
        return self.controller and self.model.startswith('X')

    @property
    def is_r10(self):
        return self.is_rseries and self.model == ControllerModels.R10.value

    @property
    def is_r30(self):
        return self.is_rseries and self.model == ControllerModels.R30.value

    @property
    def is_r40(self):
        return self.is_rseries and self.model == ControllerModels.R40.value

    @property
    def is_mini_3e(self):
        return self.is_mini and self.model == ControllerModels.MINI3E.value

    @property
    def is_mini_3e_plus(self):
        return self.is_mini and self.model == ControllerModels.MINI3EP.value

    @property
    def is_mini_3_x(self):
        return self.is_mini and self.model == ControllerModels.MINI3X.value

    @property
    def is_mini_3_x_plus(self):
        return self.is_mini and self.model == ControllerModels.MINI3XP.value

    @property
    def is_mini_3_xl_plus(self):
        return self.is_mini and self.model == ControllerModels.MINI3XLP.value

    @property
    def is_mini_r(self):
        return self.is_mini and self.model == ControllerModels.MINIR.value

    @property
    def is_12_bay_jbod(self):
        return self.is_jbod and self.model == JbodModels.ES12.value

    @property
    def is_60_bay_jbod(self):
        return self.is_jbod and self.model in (JbodModels.ES60.value, JbodModels.ES60G2.value, JbodModels.ES60G3.value)

    @property
    def is_102_bay_jbod(self):
        return self.is_jbod and self.model in (JbodModels.ES102.value, JbodModels.ES102G2.value)

    @property
    def rackmount(self):
        return self.is_jbod or self.is_mini_r or self.is_rseries or self.is_fseries or self.is_hseries or self.is_mseries or self.is_xseries

    @property
    def top_loaded(self):
        return self.is_r50_series or self.is_60_bay_jbod or self.is_102_bay_jbod

    @property
    def top_slots(self):
        return 48 if self.is_r50_series else 60 if self.is_60_bay_jbod else 102 if self.is_102_bay_jbod else 0

    @property
    def front_loaded(self):
        return self.is_xseries or self.is_r30 or self.is_r40 or self.is_12_bay_jbod or self.is_r20_series or self.is_hseries or self.is_r10 or self.is_fseries or self.is_mseries or self.is_mini or self.is_24_bay_jbod

    @property
    def front_slots(self):
        if not self.front_loaded:
            return 0
        if self.is_mini_3e or self.is_mini_3e_plus:
            return 6
        if self.is_mini_3_x or self.is_mini_3_x_plus:
            return 7
        if self.is_mini_3_xl_plus:
            return 10
        if self.is_mini_r or self.is_hseries or self.is_xseries or self.is_r30 or self.is_12_bay_jbod:
            return 12
        if self.is_r20_series:
            return 14
        if self.is_r10:
            return 16
        if self.is_fseries or self.is_mseries or self.is_24_bay_jbod:
            return 24
        return 48 if self.is_rseries else 0

    @property
    def rear_slots(self):
        return {
            ControllerModels.R50.value: 3,
            ControllerModels.R50B.value: 2,
            ControllerModels.R50BM.value: 4,
            ControllerModels.M50.value: 4,
            ControllerModels.M60.value: 4,
        }.get(self.model, 0)

    @property
    def internal_slots(self):
        return 4 if self.is_r30 else 0

    def determine_disk_slot_positions(self):
        primary = self.front_slots or self.top_slots
        secondary = self.rear_slots or self.internal_slots
        if not primary:
            return {}
        return {
            bay: {
                DISK_FRONT_KEY: bool(self.front_slots and bay <= self.front_slots),
                DISK_TOP_KEY: bool(self.top_slots and bay <= self.top_slots),
                DISK_REAR_KEY: bool(self.rear_slots and bay > primary),
                DISK_INTERNAL_KEY: bool(self.internal_slots and not self.rear_slots and bay > primary),
            }
            for bay in range(1, primary + secondary + 1)
        }
