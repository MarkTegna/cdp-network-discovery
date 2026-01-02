#!/usr/bin/env python3
"""
GitHub Preparation Script

This script performs final cleanup and validation before pushing to GitHub.
It ensures all sensitive information is removed and the repository is ready for public distribution.

Author: Mark Oldham
Version: 1.0.0
"""

import os
import glob
import shutil
from pathlib import Path


def remove_sensitive_files():
    """Remove files that should not be in the GitHub repository."""
    sensitive_patterns = [
        "*.log",
        "**/test_discovery.log",
        "**/debug_*.log",
        "test_reports/**/*",
        "debug_reports/**/*",
        "reports/**/*.xlsx",
        "**/real_*.ini",
        "**/production_*.ini",
        "**/live_*.ini"
    ]
    
    removed_files = []
    
    for pattern in sensitive_patterns:
        files = glob.glob(pattern, recursive=True)
        for file_path in files:
            if os.path.exists(file_path):
                try:
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                        removed_files.append(file_path)
                        print(f"  - Removed file: {file_path}")
                    elif os.path.isdir(file_path) and not os.listdir(file_path):
                        # Remove empty directories
                        os.rmdir(file_path)
                        removed_files.append(file_path)
                        print(f"  - Removed empty directory: {file_path}")
                except Exception as e:
                    print(f"  - Warning: Could not remove {file_path}: {e}")
    
    return removed_files


def validate_no_credentials():
    """Validate that no credential information remains in the repository."""
    print("Validating credential removal...")
    
    # Check all .ini files for credential sections
    ini_files = glob.glob("**/*.ini", recursive=True)
    issues = []
    
    for ini_file in ini_files:
        try:
            with open(ini_file, 'r') as f:
                content = f.read().lower()
                
            # Check for credential-related content
            if '[testing]' in content:
                issues.append(f"{ini_file}: Contains [testing] section")
            if 'test_username' in content:
                issues.append(f"{ini_file}: Contains test_username")
            if 'test_password' in content:
                issues.append(f"{ini_file}: Contains test_password")
            if 'save_test_credentials = true' in content:
                issues.append(f"{ini_file}: Has save_test_credentials enabled")
                
        except Exception as e:
            print(f"  - Warning: Could not check {ini_file}: {e}")
    
    return issues


def validate_gitignore():
    """Validate that .gitignore properly excludes sensitive files."""
    gitignore_path = ".gitignore"
    
    if not os.path.exists(gitignore_path):
        return ["Missing .gitignore file"]
    
    with open(gitignore_path, 'r') as f:
        gitignore_content = f.read()
    
    required_patterns = [
        "*.log",
        "*_creds.ini",
        "test_reports/",
        "debug_reports/",
        "reports/",
        "*.xlsx",
        "*.exe",
        "__pycache__/",
        ".venv/"
    ]
    
    missing_patterns = []
    for pattern in required_patterns:
        if pattern not in gitignore_content:
            missing_patterns.append(pattern)
    
    return missing_patterns


def main():
    """Main function to prepare repository for GitHub."""
    print("CDP Network Discovery Tool - GitHub Preparation")
    print("=" * 60)
    print("Preparing repository for GitHub distribution...")
    print()
    
    # Step 1: Clean test credentials
    print("1. Cleaning test credentials...")
    os.system("python clean_test_credentials.py")
    print()
    
    # Step 2: Remove sensitive files
    print("2. Removing sensitive files...")
    removed_files = remove_sensitive_files()
    if removed_files:
        print(f"✓ Removed {len(removed_files)} sensitive files")
    else:
        print("✓ No sensitive files found")
    print()
    
    # Step 3: Validate credential removal
    print("3. Validating credential removal...")
    credential_issues = validate_no_credentials()
    if credential_issues:
        print("✗ Credential validation failed:")
        for issue in credential_issues:
            print(f"  - {issue}")
        return False
    else:
        print("✓ No credentials found in configuration files")
    print()
    
    # Step 4: Validate .gitignore
    print("4. Validating .gitignore...")
    missing_patterns = validate_gitignore()
    if missing_patterns:
        print("✗ .gitignore validation failed - missing patterns:")
        for pattern in missing_patterns:
            print(f"  - {pattern}")
        return False
    else:
        print("✓ .gitignore properly configured")
    print()
    
    # Final summary
    print("=" * 60)
    print("✓ Repository successfully prepared for GitHub!")
    print()
    print("NEXT STEPS:")
    print("1. Review all changes before committing")
    print("2. Create initial commit: git add . && git commit -m 'Initial commit'")
    print("3. Add GitHub remote: git remote add origin https://github.com/MarkTegna/cdp-network-discovery.git")
    print("4. Push to GitHub: git push -u origin main")
    print("5. Create release tag: git tag v1.0.12 && git push origin v1.0.12")
    print()
    print("SECURITY REMINDERS:")
    print("- Never commit real credentials to the repository")
    print("- Always run this script before pushing changes")
    print("- Review .gitignore regularly to ensure sensitive files are excluded")
    
    return True


if __name__ == "__main__":
    success = main()
    if not success:
        print("\n✗ GitHub preparation failed - please fix issues above")
        exit(1)
    else:
        print("\n✓ GitHub preparation completed successfully")
        exit(0)