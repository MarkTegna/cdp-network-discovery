"""
Visio Models Module

This module provides data structures specifically for Visio network diagram generation.
These models support network graph representation, device positioning, and connection
consolidation for professional network topology visualization.

Author: Mark Oldham
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Tuple


class DeviceType(Enum):
    """Enumeration of network device types for Visio diagram representation."""
    ROUTER = "router"
    SWITCH = "switch"
    FIREWALL = "firewall"
    ACCESS_POINT = "access_point"
    UNKNOWN = "unknown"


@dataclass
class Position:
    """Represents device position in Visio diagram coordinate system."""
    x: float
    y: float
    layer: int  # 0=core, 1=distribution, 2=access


@dataclass
class ConsolidatedLink:
    """Represents a consolidated connection between two devices for Visio diagrams.
    
    When multiple CDP entries exist between the same two devices, they are
    consolidated into a single connection with multiple interface pairs.
    """
    local_device: str
    remote_device: str
    interface_pairs: List[Tuple[str, str]]  # [(local_int, remote_int), ...]
    connection_type: str  # "single", "multiple", "trunk"
    primary_platform: str
    capabilities: str


@dataclass
class DeviceNode:
    """Represents a network device node in the graph representation."""
    name: str
    clean_name: str
    device_type: DeviceType
    platform: str
    capabilities: str
    depth: int
    connections: List[str]  # Connected device names


@dataclass
class NetworkGraph:
    """Graph representation of network topology for layout calculation.
    
    This structure provides a complete graph view of the network topology
    with devices as nodes and consolidated connections as edges.
    """
    devices: Dict[str, DeviceNode]
    connections: List[ConsolidatedLink]