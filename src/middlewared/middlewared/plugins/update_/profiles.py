# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Operator-selected update risk levels for an explicitly configured feed."""

PROFILES = {
    'DEVELOPER': ('Developer', 'Development releases that may contain significant defects.'),
    'EARLY_ADOPTER': ('Early Adopter', 'Prerelease functionality for operators accepting workarounds.'),
    'GENERAL': ('General', 'Field-tested releases for ordinary use.'),
    'MISSION_CRITICAL': ('Mission Critical', 'Infrequent, mature updates for stable installations.'),
}
PROFILE_RANK = {name: rank for rank, name in enumerate(PROFILES)}


def profile_allows(release_profile, selected_profile):
    """A release qualifies only when the feed explicitly tags its risk level."""
    if release_profile not in PROFILE_RANK or selected_profile not in PROFILE_RANK:
        return False
    return PROFILE_RANK[release_profile] >= PROFILE_RANK[selected_profile]
