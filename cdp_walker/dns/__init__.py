"""DNS verification components for CDP Network Discovery Tool.

This package provides DNS verification capabilities including forward and reverse
DNS lookups, RFC-1918 address detection, and intelligent address resolution.

Author: Mark Oldham
"""

from .dns_verifier import DNSVerifier
from .address_resolver import AddressResolver

__all__ = ['DNSVerifier', 'AddressResolver']