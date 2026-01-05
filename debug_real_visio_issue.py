#!/usr/bin/env python3
"""
Debug script to analyze real Visio generation issues.
This will help us understand why only 2 boxes are being drawn.
"""

import sys
import os
import glob
from datetime import datetime

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def analyze_recent_logs():
    """Analyze recent log files to understand what's happening."""
    
    print("Analyzing Recent Log Files")
    print("=" * 50)
    
    # Find recent log files
    log_patterns = [
        "reports/*.log",
        "test_executable_output/*.log",
        "*.log"
    ]
    
    log_files = []
    for pattern in log_patterns:
        log_files.extend(glob.glob(pattern))
    
    if not log_files:
        print("No log files found")
        return
    
    # Sort by modification time (newest first)
    log_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
    
    print(f"Found {len(log_files)} log files:")
    for i, log_file in enumerate(log_files[:5]):  # Show top 5
        mtime = datetime.fromtimestamp(os.path.getmtime(log_file))
        size = os.path.getsize(log_file)
        print(f"  {i+1}. {log_file} ({size} bytes, {mtime})")
    
    # Analyze the most recent log file
    if log_files:
        recent_log = log_files[0]
        print(f"\nAnalyzing most recent log: {recent_log}")
        print("-" * 50)
        
        try:
            with open(recent_log, 'r') as f:
                lines = f.readlines()
            
            # Look for key information
            visio_lines = []
            network_lines = []
            error_lines = []
            
            for line in lines:
                line_lower = line.lower()
                if 'visio' in line_lower:
                    visio_lines.append(line.strip())
                elif 'network links' in line_lower or 'discovered' in line_lower:
                    network_lines.append(line.strip())
                elif 'error' in line_lower or 'failed' in line_lower:
                    error_lines.append(line.strip())
            
            print(f"Network Discovery Information ({len(network_lines)} lines):")
            for line in network_lines[-10:]:  # Last 10 lines
                print(f"  {line}")
            
            print(f"\nVisio Processing Information ({len(visio_lines)} lines):")
            for line in visio_lines:
                print(f"  {line}")
            
            if error_lines:
                print(f"\nErrors/Failures ({len(error_lines)} lines):")
                for line in error_lines[-5:]:  # Last 5 errors
                    print(f"  {line}")
            
        except Exception as e:
            print(f"Error reading log file: {e}")

def analyze_recent_excel_files():
    """Analyze recent Excel files to see what data was discovered."""
    
    print("\n" + "=" * 50)
    print("Analyzing Recent Excel Files")
    print("=" * 50)
    
    # Find recent Excel files
    excel_patterns = [
        "reports/*.xlsx",
        "test_executable_output/*.xlsx",
        "*.xlsx"
    ]
    
    excel_files = []
    for pattern in excel_patterns:
        excel_files.extend(glob.glob(pattern))
    
    if not excel_files:
        print("No Excel files found")
        return
    
    # Sort by modification time (newest first)
    excel_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
    
    print(f"Found {len(excel_files)} Excel files:")
    for i, excel_file in enumerate(excel_files[:3]):  # Show top 3
        mtime = datetime.fromtimestamp(os.path.getmtime(excel_file))
        size = os.path.getsize(excel_file)
        print(f"  {i+1}. {excel_file} ({size} bytes, {mtime})")
    
    # Try to analyze the most recent Excel file
    if excel_files:
        recent_excel = excel_files[0]
        print(f"\nTrying to analyze: {recent_excel}")
        
        try:
            import openpyxl
            wb = openpyxl.load_workbook(recent_excel)
            
            print(f"Excel sheets: {wb.sheetnames}")
            
            # Check consolidated sheet
            if 'Consolidated Topology' in wb.sheetnames:
                sheet = wb['Consolidated Topology']
                print(f"Consolidated sheet has {sheet.max_row} rows")
                
                # Show first few rows
                print("First few rows of data:")
                for row in range(1, min(6, sheet.max_row + 1)):
                    row_data = []
                    for col in range(1, min(8, sheet.max_column + 1)):
                        cell_value = sheet.cell(row=row, col=col).value
                        if cell_value:
                            row_data.append(str(cell_value)[:20])  # Truncate long values
                    if row_data:
                        print(f"  Row {row}: {' | '.join(row_data)}")
            
        except ImportError:
            print("openpyxl not available for Excel analysis")
        except Exception as e:
            print(f"Error analyzing Excel file: {e}")

def analyze_recent_visio_files():
    """Analyze recent Visio files."""
    
    print("\n" + "=" * 50)
    print("Analyzing Recent Visio Files")
    print("=" * 50)
    
    # Find recent Visio files
    visio_patterns = [
        "reports/*.vsdx",
        "test_executable_output/*.vsdx",
        "debug_visio_output/*.vsdx",
        "*.vsdx"
    ]
    
    visio_files = []
    for pattern in visio_patterns:
        visio_files.extend(glob.glob(pattern))
    
    if not visio_files:
        print("No Visio files found")
        return
    
    # Sort by modification time (newest first)
    visio_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
    
    print(f"Found {len(visio_files)} Visio files:")
    for i, visio_file in enumerate(visio_files[:3]):  # Show top 3
        mtime = datetime.fromtimestamp(os.path.getmtime(visio_file))
        size = os.path.getsize(visio_file)
        print(f"  {i+1}. {visio_file} ({size} bytes, {mtime})")

def main():
    """Main analysis function."""
    
    print("CDP Network Discovery - Visio Issue Analysis")
    print("=" * 60)
    print("This script will analyze recent files to understand why only 2 boxes")
    print("are being drawn in Visio when more devices should be present.")
    print()
    
    analyze_recent_logs()
    analyze_recent_excel_files()
    analyze_recent_visio_files()
    
    print("\n" + "=" * 60)
    print("ANALYSIS COMPLETE")
    print("=" * 60)
    print()
    print("Key things to check:")
    print("1. How many network links were discovered vs how many were successful?")
    print("2. Are there filtering messages in the Visio processing logs?")
    print("3. Does the Excel file show more devices than the Visio diagram?")
    print("4. Are there any errors during Visio generation?")
    print()
    print("If you see a mismatch between Excel data and Visio shapes,")
    print("please share the relevant log output above.")

if __name__ == "__main__":
    main()