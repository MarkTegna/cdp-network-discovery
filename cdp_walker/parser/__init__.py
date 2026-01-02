"""
CDP Parser Package

This package provides functionality for parsing Cisco Discovery Protocol (CDP) output.

Author: Mark Oldham
"""

from .cdp_parser import CDPParser, CDPNeighbor

__all__ = ['CDPParser', 'CDPNeighbor']