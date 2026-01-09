"""
Deployment and Build Automation Package for CDP Network Discovery Tool.

This package provides automated build, deployment, and release management
functionality for production deployment and CI/CD integration.

Author: Mark Oldham
"""

from .build_manager import BuildManager, BuildResult, BuildConfiguration
from .deployment_manager import DeploymentManager, DeploymentTarget
from .release_manager import ReleaseManager, ReleasePackage

__all__ = [
    'BuildManager', 'BuildResult', 'BuildConfiguration',
    'DeploymentManager', 'DeploymentTarget',
    'ReleaseManager', 'ReleasePackage'
]