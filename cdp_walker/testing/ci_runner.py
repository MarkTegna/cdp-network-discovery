"""
Continuous Integration Test Runner for CDP Network Discovery Tool.

This module provides automated test execution, code quality gates,
security scanning, and test result reporting for CI/CD pipelines.

Author: Mark Oldham
"""

import os
import sys
import json
import subprocess
import time
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import xml.etree.ElementTree as ET

from .test_runner import TestRunner, TestSuite
from .integration_tests import (
    NetworkDiscoveryIntegrationTests, 
    ExportIntegrationTests, 
    PerformanceIntegrationTests
)
from .property_tests import (
    CDPParserPropertyTests,
    NetworkWalkerPropertyTests,
    ExclusionCheckerPropertyTests,
    ConfigurationPropertyTests,
    DNSVerifierPropertyTests,
    StateMachineTests
)
from .performance_tests import (
    ScalabilityTests,
    ConcurrencyPerformanceTests,
    MemoryPerformanceTests,
    ExportPerformanceTests,
    BenchmarkTests
)


@dataclass
class CIConfig:
    """Configuration for CI test execution."""
    enable_unit_tests: bool = True
    enable_integration_tests: bool = True
    enable_property_tests: bool = True
    enable_performance_tests: bool = False  # Disabled by default for faster CI
    enable_security_scan: bool = True
    enable_code_quality: bool = True
    
    # Quality gates
    min_code_coverage: float = 80.0
    max_test_duration: int = 1800  # 30 minutes
    max_memory_usage_mb: float = 1000.0
    
    # Output configuration
    output_directory: str = "ci_results"
    generate_junit_xml: bool = True
    generate_coverage_report: bool = True
    generate_security_report: bool = True
    
    # Parallel execution
    parallel_execution: bool = True
    max_workers: int = 4


@dataclass
class CIResult:
    """Results from CI test execution."""
    success: bool
    total_tests: int
    passed_tests: int
    failed_tests: int
    error_tests: int
    skipped_tests: int
    execution_time: float
    code_coverage: float
    security_issues: int
    quality_issues: int
    
    # Detailed results
    test_results: List[Dict] = field(default_factory=list)
    coverage_report: Optional[str] = None
    security_report: Optional[str] = None
    quality_report: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'success': self.success,
            'total_tests': self.total_tests,
            'passed_tests': self.passed_tests,
            'failed_tests': self.failed_tests,
            'error_tests': self.error_tests,
            'skipped_tests': self.skipped_tests,
            'execution_time': self.execution_time,
            'code_coverage': self.code_coverage,
            'security_issues': self.security_issues,
            'quality_issues': self.quality_issues,
            'test_results': self.test_results,
            'coverage_report': self.coverage_report,
            'security_report': self.security_report,
            'quality_report': self.quality_report
        }


class CIRunner:
    """Continuous Integration test runner with quality gates."""
    
    def __init__(self, config: CIConfig = None):
        """Initialize CI runner.
        
        Args:
            config: CI configuration, uses defaults if None
        """
        self.config = config or CIConfig()
        self.logger = logging.getLogger(__name__)
        
        # Create output directory
        self.output_dir = Path(self.config.output_directory)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize test runner
        self.test_runner = TestRunner(
            enable_performance_monitoring=True,
            enable_memory_monitoring=True,
            output_directory=str(self.output_dir)
        )
        
        # Register test suites
        self._register_test_suites()
    
    def _register_test_suites(self):
        """Register all test suites for CI execution."""
        # Unit test suites (would be imported from actual unit test modules)
        if self.config.enable_unit_tests:
            # Note: In a real implementation, these would be actual unit test classes
            unit_suite = TestSuite(
                name="unit_tests",
                description="Core unit tests for all modules",
                test_classes=[],  # Would contain actual unit test classes
                tags=["unit", "fast"]
            )
            self.test_runner.register_test_suite(unit_suite)
        
        # Integration test suites
        if self.config.enable_integration_tests:
            integration_suite = TestSuite(
                name="integration_tests",
                description="End-to-end integration tests",
                test_classes=[
                    NetworkDiscoveryIntegrationTests,
                    ExportIntegrationTests,
                    PerformanceIntegrationTests
                ],
                tags=["integration", "slow"]
            )
            self.test_runner.register_test_suite(integration_suite)
        
        # Property-based test suites
        if self.config.enable_property_tests:
            property_suite = TestSuite(
                name="property_tests",
                description="Property-based tests using Hypothesis",
                test_classes=[
                    CDPParserPropertyTests,
                    NetworkWalkerPropertyTests,
                    ExclusionCheckerPropertyTests,
                    ConfigurationPropertyTests,
                    DNSVerifierPropertyTests,
                    StateMachineTests
                ],
                tags=["property", "medium"]
            )
            self.test_runner.register_test_suite(property_suite)
        
        # Performance test suites
        if self.config.enable_performance_tests:
            performance_suite = TestSuite(
                name="performance_tests",
                description="Performance and scalability tests",
                test_classes=[
                    ScalabilityTests,
                    ConcurrencyPerformanceTests,
                    MemoryPerformanceTests,
                    ExportPerformanceTests,
                    BenchmarkTests
                ],
                tags=["performance", "slow"]
            )
            self.test_runner.register_test_suite(performance_suite)
    
    def run_ci_pipeline(self) -> CIResult:
        """Run the complete CI pipeline with quality gates.
        
        Returns:
            CIResult containing all test results and quality metrics
        """
        start_time = time.time()
        self.logger.info("Starting CI pipeline execution")
        
        # Initialize result
        result = CIResult(
            success=True,
            total_tests=0,
            passed_tests=0,
            failed_tests=0,
            error_tests=0,
            skipped_tests=0,
            execution_time=0.0,
            code_coverage=0.0,
            security_issues=0,
            quality_issues=0
        )
        
        try:
            # Step 1: Run all test suites
            test_results = self._run_all_tests()
            result.test_results = test_results
            
            # Aggregate test statistics
            for suite_result in test_results:
                result.total_tests += suite_result.get('total_tests', 0)
                result.passed_tests += suite_result.get('passed_tests', 0)
                result.failed_tests += suite_result.get('failed_tests', 0)
                result.error_tests += suite_result.get('error_tests', 0)
                result.skipped_tests += suite_result.get('skipped_tests', 0)
            
            # Step 2: Generate code coverage report
            if self.config.enable_code_quality:
                result.code_coverage = self._generate_coverage_report()
                result.coverage_report = str(self.output_dir / "coverage_report.html")
            
            # Step 3: Run security scanning
            if self.config.enable_security_scan:
                result.security_issues = self._run_security_scan()
                result.security_report = str(self.output_dir / "security_report.json")
            
            # Step 4: Run code quality checks
            if self.config.enable_code_quality:
                result.quality_issues = self._run_quality_checks()
                result.quality_report = str(self.output_dir / "quality_report.json")
            
            # Step 5: Apply quality gates
            result.success = self._apply_quality_gates(result)
            
            # Step 6: Generate reports
            self._generate_junit_xml(result)
            self._generate_ci_summary(result)
            
        except Exception as e:
            self.logger.error(f"CI pipeline failed with exception: {e}")
            result.success = False
        
        finally:
            result.execution_time = time.time() - start_time
            self.logger.info(f"CI pipeline completed in {result.execution_time:.2f}s")
        
        return result
    
    def _run_all_tests(self) -> List[Dict[str, Any]]:
        """Run all registered test suites."""
        self.logger.info("Running all test suites")
        
        # Determine which suites to run based on configuration
        suite_filters = []
        if self.config.enable_unit_tests:
            suite_filters.append("unit")
        if self.config.enable_integration_tests:
            suite_filters.append("integration")
        if self.config.enable_property_tests:
            suite_filters.append("property")
        if self.config.enable_performance_tests:
            suite_filters.append("performance")
        
        # Run test suites
        overall_results = self.test_runner.run_all_suites(
            filter_tags=suite_filters,
            stop_on_failure=False
        )
        
        return overall_results.get('suite_results', [])
    
    def _generate_coverage_report(self) -> float:
        """Generate code coverage report using coverage.py."""
        self.logger.info("Generating code coverage report")
        
        try:
            # Run coverage analysis
            coverage_cmd = [
                sys.executable, "-m", "coverage", "run",
                "--source=cdp_walker",
                "--omit=*/tests/*,*/testing/*",
                "-m", "unittest", "discover", "-s", "cdp_walker/testing", "-p", "*_tests.py"
            ]
            
            subprocess.run(coverage_cmd, check=True, capture_output=True, text=True)
            
            # Generate HTML report
            html_cmd = [
                sys.executable, "-m", "coverage", "html",
                "-d", str(self.output_dir / "coverage_html")
            ]
            
            subprocess.run(html_cmd, check=True, capture_output=True, text=True)
            
            # Get coverage percentage
            report_cmd = [sys.executable, "-m", "coverage", "report", "--format=json"]
            result = subprocess.run(report_cmd, capture_output=True, text=True, check=True)
            
            coverage_data = json.loads(result.stdout)
            coverage_percent = coverage_data.get('totals', {}).get('percent_covered', 0.0)
            
            self.logger.info(f"Code coverage: {coverage_percent:.1f}%")
            return coverage_percent
            
        except subprocess.CalledProcessError as e:
            self.logger.warning(f"Coverage report generation failed: {e}")
            return 0.0
        except Exception as e:
            self.logger.warning(f"Coverage analysis error: {e}")
            return 0.0
    
    def _run_security_scan(self) -> int:
        """Run security scanning using bandit."""
        self.logger.info("Running security scan")
        
        try:
            # Run bandit security scanner
            bandit_cmd = [
                sys.executable, "-m", "bandit",
                "-r", "cdp_walker",
                "-f", "json",
                "-o", str(self.output_dir / "security_report.json"),
                "--exclude", "*/tests/*,*/testing/*"
            ]
            
            result = subprocess.run(bandit_cmd, capture_output=True, text=True)
            
            # Parse results (bandit returns non-zero for issues found)
            if result.returncode == 0:
                security_issues = 0
            else:
                try:
                    with open(self.output_dir / "security_report.json", 'r') as f:
                        security_data = json.load(f)
                    security_issues = len(security_data.get('results', []))
                except Exception:
                    security_issues = 1  # Assume at least one issue if parsing fails
            
            self.logger.info(f"Security scan found {security_issues} issues")
            return security_issues
            
        except FileNotFoundError:
            self.logger.warning("Bandit not installed, skipping security scan")
            return 0
        except Exception as e:
            self.logger.warning(f"Security scan failed: {e}")
            return 0
    
    def _run_quality_checks(self) -> int:
        """Run code quality checks using flake8 and pylint."""
        self.logger.info("Running code quality checks")
        
        quality_issues = 0
        
        # Run flake8
        try:
            flake8_cmd = [
                sys.executable, "-m", "flake8",
                "cdp_walker",
                "--exclude=*/tests/*,*/testing/*",
                "--format=json",
                "--output-file=" + str(self.output_dir / "flake8_report.json")
            ]
            
            result = subprocess.run(flake8_cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                try:
                    with open(self.output_dir / "flake8_report.json", 'r') as f:
                        flake8_data = json.load(f)
                    quality_issues += len(flake8_data)
                except Exception:
                    quality_issues += 1
            
        except FileNotFoundError:
            self.logger.warning("Flake8 not installed, skipping style checks")
        except Exception as e:
            self.logger.warning(f"Flake8 check failed: {e}")
        
        # Run pylint (simplified)
        try:
            pylint_cmd = [
                sys.executable, "-m", "pylint",
                "cdp_walker",
                "--output-format=json",
                "--reports=no"
            ]
            
            result = subprocess.run(pylint_cmd, capture_output=True, text=True)
            
            if result.stdout:
                try:
                    pylint_data = json.loads(result.stdout)
                    # Count errors and warnings
                    for issue in pylint_data:
                        if issue.get('type') in ['error', 'warning']:
                            quality_issues += 1
                except Exception:
                    pass
            
        except FileNotFoundError:
            self.logger.warning("Pylint not installed, skipping lint checks")
        except Exception as e:
            self.logger.warning(f"Pylint check failed: {e}")
        
        # Save quality report
        quality_report = {
            'timestamp': datetime.now().isoformat(),
            'total_issues': quality_issues,
            'flake8_report': str(self.output_dir / "flake8_report.json"),
            'tools_used': ['flake8', 'pylint']
        }
        
        with open(self.output_dir / "quality_report.json", 'w') as f:
            json.dump(quality_report, f, indent=2)
        
        self.logger.info(f"Code quality check found {quality_issues} issues")
        return quality_issues
    
    def _apply_quality_gates(self, result: CIResult) -> bool:
        """Apply quality gates to determine if CI should pass or fail."""
        self.logger.info("Applying quality gates")
        
        gates_passed = True
        
        # Gate 1: Test success rate
        if result.total_tests > 0:
            success_rate = (result.passed_tests / result.total_tests) * 100
            if success_rate < 95.0:  # Require 95% test success rate
                self.logger.error(f"Test success rate too low: {success_rate:.1f}% (required: 95%)")
                gates_passed = False
        
        # Gate 2: Code coverage
        if result.code_coverage < self.config.min_code_coverage:
            self.logger.error(f"Code coverage too low: {result.code_coverage:.1f}% "
                            f"(required: {self.config.min_code_coverage}%)")
            gates_passed = False
        
        # Gate 3: Execution time
        if result.execution_time > self.config.max_test_duration:
            self.logger.error(f"Test execution too slow: {result.execution_time:.1f}s "
                            f"(max: {self.config.max_test_duration}s)")
            gates_passed = False
        
        # Gate 4: Security issues
        if result.security_issues > 0:
            self.logger.error(f"Security issues found: {result.security_issues}")
            gates_passed = False
        
        # Gate 5: Critical quality issues (allow some minor issues)
        if result.quality_issues > 50:  # Allow up to 50 minor quality issues
            self.logger.error(f"Too many quality issues: {result.quality_issues} (max: 50)")
            gates_passed = False
        
        if gates_passed:
            self.logger.info("All quality gates passed")
        else:
            self.logger.error("One or more quality gates failed")
        
        return gates_passed
    
    def _generate_junit_xml(self, result: CIResult):
        """Generate JUnit XML report for CI systems."""
        if not self.config.generate_junit_xml:
            return
        
        self.logger.info("Generating JUnit XML report")
        
        # Create root element
        testsuites = ET.Element("testsuites")
        testsuites.set("name", "CDP Network Discovery Tool")
        testsuites.set("tests", str(result.total_tests))
        testsuites.set("failures", str(result.failed_tests))
        testsuites.set("errors", str(result.error_tests))
        testsuites.set("skipped", str(result.skipped_tests))
        testsuites.set("time", f"{result.execution_time:.3f}")
        
        # Add test suites
        for suite_result in result.test_results:
            testsuite = ET.SubElement(testsuites, "testsuite")
            testsuite.set("name", suite_result.get('suite_name', 'unknown'))
            testsuite.set("tests", str(suite_result.get('total_tests', 0)))
            testsuite.set("failures", str(suite_result.get('failed_tests', 0)))
            testsuite.set("errors", str(suite_result.get('error_tests', 0)))
            testsuite.set("skipped", str(suite_result.get('skipped_tests', 0)))
            testsuite.set("time", f"{suite_result.get('execution_duration', 0):.3f}")
            
            # Add individual test cases
            for test_result in suite_result.get('test_results', []):
                testcase = ET.SubElement(testsuite, "testcase")
                testcase.set("name", test_result.get('test_name', 'unknown'))
                testcase.set("classname", test_result.get('test_class', 'unknown'))
                testcase.set("time", f"{test_result.get('duration', 0):.3f}")
                
                # Add failure/error details
                if test_result.get('status') == 'failed':
                    failure = ET.SubElement(testcase, "failure")
                    failure.set("message", test_result.get('error_message', ''))
                    failure.text = test_result.get('error_traceback', '')
                elif test_result.get('status') == 'error':
                    error = ET.SubElement(testcase, "error")
                    error.set("message", test_result.get('error_message', ''))
                    error.text = test_result.get('error_traceback', '')
                elif test_result.get('status') == 'skipped':
                    ET.SubElement(testcase, "skipped")
        
        # Write XML file
        tree = ET.ElementTree(testsuites)
        junit_file = self.output_dir / "junit_results.xml"
        tree.write(junit_file, encoding='utf-8', xml_declaration=True)
        
        self.logger.info(f"JUnit XML report generated: {junit_file}")
    
    def _generate_ci_summary(self, result: CIResult):
        """Generate CI summary report."""
        self.logger.info("Generating CI summary report")
        
        summary = {
            'ci_execution': {
                'timestamp': datetime.now().isoformat(),
                'success': result.success,
                'execution_time': result.execution_time
            },
            'test_summary': {
                'total_tests': result.total_tests,
                'passed_tests': result.passed_tests,
                'failed_tests': result.failed_tests,
                'error_tests': result.error_tests,
                'skipped_tests': result.skipped_tests,
                'success_rate': (result.passed_tests / result.total_tests * 100) if result.total_tests > 0 else 0
            },
            'quality_metrics': {
                'code_coverage': result.code_coverage,
                'security_issues': result.security_issues,
                'quality_issues': result.quality_issues
            },
            'quality_gates': {
                'min_coverage_required': self.config.min_code_coverage,
                'max_duration_allowed': self.config.max_test_duration,
                'coverage_passed': result.code_coverage >= self.config.min_code_coverage,
                'duration_passed': result.execution_time <= self.config.max_test_duration,
                'security_passed': result.security_issues == 0,
                'quality_passed': result.quality_issues <= 50
            },
            'reports': {
                'junit_xml': str(self.output_dir / "junit_results.xml"),
                'coverage_report': result.coverage_report,
                'security_report': result.security_report,
                'quality_report': result.quality_report
            }
        }
        
        # Write summary
        summary_file = self.output_dir / "ci_summary.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        # Also write a human-readable summary
        readable_summary = self._format_readable_summary(result)
        with open(self.output_dir / "ci_summary.txt", 'w') as f:
            f.write(readable_summary)
        
        self.logger.info(f"CI summary generated: {summary_file}")
    
    def _format_readable_summary(self, result: CIResult) -> str:
        """Format a human-readable CI summary."""
        status = "PASSED" if result.success else "FAILED"
        
        summary = f"""
CDP Network Discovery Tool - CI Pipeline Results
===============================================

Overall Status: {status}
Execution Time: {result.execution_time:.2f} seconds

Test Results:
  Total Tests: {result.total_tests}
  Passed: {result.passed_tests}
  Failed: {result.failed_tests}
  Errors: {result.error_tests}
  Skipped: {result.skipped_tests}
  Success Rate: {(result.passed_tests / result.total_tests * 100) if result.total_tests > 0 else 0:.1f}%

Quality Metrics:
  Code Coverage: {result.code_coverage:.1f}%
  Security Issues: {result.security_issues}
  Quality Issues: {result.quality_issues}

Quality Gates:
  Coverage Gate: {'PASSED' if result.code_coverage >= self.config.min_code_coverage else 'FAILED'} (required: {self.config.min_code_coverage}%)
  Duration Gate: {'PASSED' if result.execution_time <= self.config.max_test_duration else 'FAILED'} (max: {self.config.max_test_duration}s)
  Security Gate: {'PASSED' if result.security_issues == 0 else 'FAILED'} (issues: {result.security_issues})
  Quality Gate: {'PASSED' if result.quality_issues <= 50 else 'FAILED'} (issues: {result.quality_issues})

Reports Generated:
  - JUnit XML: junit_results.xml
  - Coverage Report: coverage_html/index.html
  - Security Report: security_report.json
  - Quality Report: quality_report.json
"""
        
        return summary


def main():
    """Main entry point for CI runner."""
    import argparse
    
    parser = argparse.ArgumentParser(description="CDP Network Discovery Tool CI Runner")
    parser.add_argument("--config", help="CI configuration file (JSON)")
    parser.add_argument("--output-dir", default="ci_results", help="Output directory")
    parser.add_argument("--no-performance", action="store_true", help="Skip performance tests")
    parser.add_argument("--no-security", action="store_true", help="Skip security scan")
    parser.add_argument("--min-coverage", type=float, default=80.0, help="Minimum code coverage")
    
    args = parser.parse_args()
    
    # Load configuration
    if args.config and Path(args.config).exists():
        with open(args.config, 'r') as f:
            config_data = json.load(f)
        config = CIConfig(**config_data)
    else:
        config = CIConfig()
    
    # Apply command line overrides
    config.output_directory = args.output_dir
    config.enable_performance_tests = not args.no_performance
    config.enable_security_scan = not args.no_security
    config.min_code_coverage = args.min_coverage
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run CI pipeline
    runner = CIRunner(config)
    result = runner.run_ci_pipeline()
    
    # Print summary
    print(f"\nCI Pipeline {'PASSED' if result.success else 'FAILED'}")
    print(f"Tests: {result.passed_tests}/{result.total_tests} passed")
    print(f"Coverage: {result.code_coverage:.1f}%")
    print(f"Duration: {result.execution_time:.2f}s")
    
    # Exit with appropriate code
    sys.exit(0 if result.success else 1)


if __name__ == '__main__':
    main()