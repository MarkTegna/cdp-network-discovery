"""
Comprehensive Test Runner for CDP Network Discovery Tool.

This module provides a unified test execution framework with support for
unit tests, integration tests, performance tests, and property-based tests.

Author: Mark Oldham
"""

import unittest
import logging
import time
import traceback
from typing import List, Dict, Any, Optional, Callable, Type
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import json
import sys
import io

from ..utils.performance_profiler import profile_performance, PerformanceContext
from ..utils.memory_monitor import get_memory_monitor
from ..logging_config import log_error_with_context


@dataclass
class TestResult:
    """Data class for storing test execution results."""
    test_name: str
    test_class: str
    status: str  # 'passed', 'failed', 'error', 'skipped'
    duration: float
    memory_usage_mb: float
    error_message: str = ""
    error_traceback: str = ""
    assertions: int = 0
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'test_name': self.test_name,
            'test_class': self.test_class,
            'status': self.status,
            'duration': self.duration,
            'memory_usage_mb': self.memory_usage_mb,
            'error_message': self.error_message,
            'error_traceback': self.error_traceback,
            'assertions': self.assertions,
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class TestSuite:
    """Data class for organizing test suites."""
    name: str
    description: str
    test_classes: List[Type[unittest.TestCase]]
    setup_function: Optional[Callable] = None
    teardown_function: Optional[Callable] = None
    tags: List[str] = field(default_factory=list)
    
    def get_test_count(self) -> int:
        """Get total number of tests in this suite."""
        total = 0
        for test_class in self.test_classes:
            loader = unittest.TestLoader()
            suite = loader.loadTestsFromTestCase(test_class)
            total += suite.countTestCases()
        return total


class TestRunner:
    """Comprehensive test runner with performance and memory monitoring."""
    
    def __init__(self, 
                 enable_performance_monitoring: bool = True,
                 enable_memory_monitoring: bool = True,
                 output_directory: str = "test_results"):
        """Initialize test runner.
        
        Args:
            enable_performance_monitoring: Enable performance profiling during tests
            enable_memory_monitoring: Enable memory monitoring during tests
            output_directory: Directory for test result outputs
        """
        self.enable_performance_monitoring = enable_performance_monitoring
        self.enable_memory_monitoring = enable_memory_monitoring
        self.output_directory = Path(output_directory)
        
        self.logger = logging.getLogger(__name__)
        self.test_results: List[TestResult] = []
        self.test_suites: Dict[str, TestSuite] = {}
        
        # Ensure output directory exists
        self.output_directory.mkdir(parents=True, exist_ok=True)
        
        # Initialize monitoring
        if self.enable_memory_monitoring:
            self.memory_monitor = get_memory_monitor()
            if not self.memory_monitor.monitoring_active:
                self.memory_monitor.start_monitoring()
    
    def register_test_suite(self, suite: TestSuite) -> None:
        """Register a test suite for execution.
        
        Args:
            suite: TestSuite to register
        """
        self.test_suites[suite.name] = suite
        self.logger.info(f"Registered test suite '{suite.name}' with {suite.get_test_count()} tests")
    
    @profile_performance(operation="test_suite_execution", include_context=True)
    def run_test_suite(self, suite_name: str, 
                      filter_pattern: str = None,
                      stop_on_failure: bool = False) -> Dict[str, Any]:
        """Run a specific test suite.
        
        Args:
            suite_name: Name of test suite to run
            filter_pattern: Optional pattern to filter test names
            stop_on_failure: Stop execution on first failure
            
        Returns:
            Dictionary containing execution results
        """
        if suite_name not in self.test_suites:
            raise ValueError(f"Test suite '{suite_name}' not found")
        
        suite = self.test_suites[suite_name]
        execution_start = datetime.now()
        
        self.logger.info(f"Starting test suite: {suite.name}")
        
        # Run suite setup if provided
        if suite.setup_function:
            try:
                suite.setup_function()
                self.logger.debug(f"Suite setup completed for {suite.name}")
            except Exception as e:
                self.logger.error(f"Suite setup failed for {suite.name}: {e}")
                return self._create_suite_result(suite, execution_start, setup_error=str(e))
        
        suite_results = []
        total_tests = 0
        passed_tests = 0
        failed_tests = 0
        error_tests = 0
        skipped_tests = 0
        
        try:
            # Execute each test class in the suite
            for test_class in suite.test_classes:
                class_results = self._run_test_class(
                    test_class, 
                    filter_pattern, 
                    stop_on_failure
                )
                
                suite_results.extend(class_results)
                
                # Update counters
                for result in class_results:
                    total_tests += 1
                    if result.status == 'passed':
                        passed_tests += 1
                    elif result.status == 'failed':
                        failed_tests += 1
                    elif result.status == 'error':
                        error_tests += 1
                    elif result.status == 'skipped':
                        skipped_tests += 1
                
                # Stop on failure if requested
                if stop_on_failure and (failed_tests > 0 or error_tests > 0):
                    self.logger.warning(f"Stopping test suite {suite.name} due to failure")
                    break
            
        finally:
            # Run suite teardown if provided
            if suite.teardown_function:
                try:
                    suite.teardown_function()
                    self.logger.debug(f"Suite teardown completed for {suite.name}")
                except Exception as e:
                    self.logger.error(f"Suite teardown failed for {suite.name}: {e}")
        
        # Add results to global results
        self.test_results.extend(suite_results)
        
        execution_end = datetime.now()
        execution_duration = (execution_end - execution_start).total_seconds()
        
        # Create suite summary
        suite_summary = {
            'suite_name': suite.name,
            'suite_description': suite.description,
            'execution_start': execution_start.isoformat(),
            'execution_end': execution_end.isoformat(),
            'execution_duration': execution_duration,
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'failed_tests': failed_tests,
            'error_tests': error_tests,
            'skipped_tests': skipped_tests,
            'success_rate': (passed_tests / total_tests * 100) if total_tests > 0 else 0,
            'test_results': [result.to_dict() for result in suite_results]
        }
        
        self.logger.info(f"Test suite {suite.name} completed: "
                        f"{passed_tests}/{total_tests} passed "
                        f"({suite_summary['success_rate']:.1f}% success rate)")
        
        return suite_summary
    
    def _run_test_class(self, test_class: Type[unittest.TestCase],
                       filter_pattern: str = None,
                       stop_on_failure: bool = False) -> List[TestResult]:
        """Run all tests in a test class.
        
        Args:
            test_class: Test class to execute
            filter_pattern: Optional pattern to filter test names
            stop_on_failure: Stop on first failure
            
        Returns:
            List of TestResult objects
        """
        results = []
        
        # Load tests from class
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromTestCase(test_class)
        
        # Extract individual test methods
        for test_group in suite:
            if hasattr(test_group, '_tests'):
                # Test suite containing multiple tests
                for test in test_group._tests:
                    if filter_pattern and filter_pattern not in test._testMethodName:
                        continue
                    
                    result = self._run_single_test(test)
                    results.append(result)
                    
                    if stop_on_failure and result.status in ['failed', 'error']:
                        break
            else:
                # Single test
                if filter_pattern and filter_pattern not in test_group._testMethodName:
                    continue
                
                result = self._run_single_test(test_group)
                results.append(result)
                
                if stop_on_failure and result.status in ['failed', 'error']:
                    break
        
        return results
    
    def _run_single_test(self, test: unittest.TestCase) -> TestResult:
        """Run a single test method.
        
        Args:
            test: Test case to execute
            
        Returns:
            TestResult object
        """
        test_name = test._testMethodName
        test_class = test.__class__.__name__
        
        # Capture memory before test
        memory_before = 0
        if self.enable_memory_monitoring:
            snapshot = self.memory_monitor.take_snapshot()
            memory_before = snapshot.rss_mb
        
        # Redirect stdout/stderr to capture test output
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        
        start_time = time.time()
        
        try:
            sys.stdout = stdout_capture
            sys.stderr = stderr_capture
            
            # Run the test
            test_result = unittest.TestResult()
            test.run(test_result)
            
            end_time = time.time()
            duration = end_time - start_time
            
            # Determine test status
            if test_result.wasSuccessful():
                status = 'passed'
                error_message = ""
                error_traceback = ""
            elif test_result.failures:
                status = 'failed'
                error_message = test_result.failures[0][1]
                error_traceback = test_result.failures[0][1]
            elif test_result.errors:
                status = 'error'
                error_message = test_result.errors[0][1]
                error_traceback = test_result.errors[0][1]
            else:
                status = 'skipped'
                error_message = ""
                error_traceback = ""
            
        except Exception as e:
            end_time = time.time()
            duration = end_time - start_time
            status = 'error'
            error_message = str(e)
            error_traceback = traceback.format_exc()
            
        finally:
            # Restore stdout/stderr
            sys.stdout = old_stdout
            sys.stderr = old_stderr
        
        # Capture memory after test
        memory_after = memory_before
        if self.enable_memory_monitoring:
            snapshot = self.memory_monitor.take_snapshot()
            memory_after = snapshot.rss_mb
        
        # Create test result
        result = TestResult(
            test_name=test_name,
            test_class=test_class,
            status=status,
            duration=duration,
            memory_usage_mb=memory_after - memory_before,
            error_message=error_message,
            error_traceback=error_traceback,
            assertions=getattr(test_result, 'testsRun', 0)
        )
        
        # Log test result
        if status == 'passed':
            self.logger.debug(f"PASS: {test_class}.{test_name} ({duration:.3f}s)")
        elif status == 'failed':
            self.logger.warning(f"FAIL: {test_class}.{test_name} ({duration:.3f}s) - {error_message}")
        elif status == 'error':
            self.logger.error(f"ERROR: {test_class}.{test_name} ({duration:.3f}s) - {error_message}")
        elif status == 'skipped':
            self.logger.info(f"SKIP: {test_class}.{test_name}")
        
        return result
    
    def run_all_suites(self, 
                      filter_tags: List[str] = None,
                      exclude_tags: List[str] = None,
                      stop_on_failure: bool = False) -> Dict[str, Any]:
        """Run all registered test suites.
        
        Args:
            filter_tags: Only run suites with these tags
            exclude_tags: Exclude suites with these tags
            stop_on_failure: Stop execution on first suite failure
            
        Returns:
            Dictionary containing overall execution results
        """
        execution_start = datetime.now()
        suite_results = []
        
        # Filter suites by tags
        suites_to_run = []
        for suite_name, suite in self.test_suites.items():
            # Check filter tags
            if filter_tags and not any(tag in suite.tags for tag in filter_tags):
                continue
            
            # Check exclude tags
            if exclude_tags and any(tag in suite.tags for tag in exclude_tags):
                continue
            
            suites_to_run.append(suite_name)
        
        self.logger.info(f"Running {len(suites_to_run)} test suites")
        
        # Execute suites
        for suite_name in suites_to_run:
            try:
                suite_result = self.run_test_suite(suite_name, stop_on_failure=stop_on_failure)
                suite_results.append(suite_result)
                
                # Stop on failure if requested
                if stop_on_failure and suite_result['failed_tests'] > 0:
                    self.logger.warning("Stopping test execution due to suite failure")
                    break
                    
            except Exception as e:
                self.logger.error(f"Failed to run test suite {suite_name}: {e}")
                suite_results.append({
                    'suite_name': suite_name,
                    'error': str(e),
                    'total_tests': 0,
                    'passed_tests': 0,
                    'failed_tests': 0,
                    'error_tests': 1,
                    'skipped_tests': 0
                })
        
        execution_end = datetime.now()
        
        # Calculate overall statistics
        total_tests = sum(result.get('total_tests', 0) for result in suite_results)
        total_passed = sum(result.get('passed_tests', 0) for result in suite_results)
        total_failed = sum(result.get('failed_tests', 0) for result in suite_results)
        total_errors = sum(result.get('error_tests', 0) for result in suite_results)
        total_skipped = sum(result.get('skipped_tests', 0) for result in suite_results)
        
        overall_results = {
            'execution_start': execution_start.isoformat(),
            'execution_end': execution_end.isoformat(),
            'execution_duration': (execution_end - execution_start).total_seconds(),
            'total_suites': len(suite_results),
            'total_tests': total_tests,
            'total_passed': total_passed,
            'total_failed': total_failed,
            'total_errors': total_errors,
            'total_skipped': total_skipped,
            'overall_success_rate': (total_passed / total_tests * 100) if total_tests > 0 else 0,
            'suite_results': suite_results
        }
        
        self.logger.info(f"Test execution completed: {total_passed}/{total_tests} passed "
                        f"({overall_results['overall_success_rate']:.1f}% success rate)")
        
        return overall_results
    
    def _create_suite_result(self, suite: TestSuite, start_time: datetime, 
                           setup_error: str = None) -> Dict[str, Any]:
        """Create a suite result for setup/teardown errors."""
        return {
            'suite_name': suite.name,
            'suite_description': suite.description,
            'execution_start': start_time.isoformat(),
            'execution_end': datetime.now().isoformat(),
            'setup_error': setup_error,
            'total_tests': 0,
            'passed_tests': 0,
            'failed_tests': 0,
            'error_tests': 1 if setup_error else 0,
            'skipped_tests': 0,
            'success_rate': 0,
            'test_results': []
        }
    
    def generate_test_report(self, output_format: str = 'json') -> str:
        """Generate comprehensive test report.
        
        Args:
            output_format: Report format ('json', 'html', 'xml')
            
        Returns:
            Path to generated report file
        """
        timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
        
        if output_format.lower() == 'json':
            return self._generate_json_report(timestamp)
        elif output_format.lower() == 'html':
            return self._generate_html_report(timestamp)
        elif output_format.lower() == 'xml':
            return self._generate_xml_report(timestamp)
        else:
            raise ValueError(f"Unsupported report format: {output_format}")
    
    def _generate_json_report(self, timestamp: str) -> str:
        """Generate JSON test report."""
        report_path = self.output_directory / f"test_report_{timestamp}.json"
        
        report_data = {
            'report_timestamp': datetime.now().isoformat(),
            'test_results': [result.to_dict() for result in self.test_results],
            'summary': self._calculate_summary_stats(),
            'configuration': {
                'performance_monitoring': self.enable_performance_monitoring,
                'memory_monitoring': self.enable_memory_monitoring,
                'output_directory': str(self.output_directory)
            }
        }
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"JSON test report generated: {report_path}")
        return str(report_path)
    
    def _calculate_summary_stats(self) -> Dict[str, Any]:
        """Calculate summary statistics for all test results."""
        if not self.test_results:
            return {}
        
        total_tests = len(self.test_results)
        passed_tests = len([r for r in self.test_results if r.status == 'passed'])
        failed_tests = len([r for r in self.test_results if r.status == 'failed'])
        error_tests = len([r for r in self.test_results if r.status == 'error'])
        skipped_tests = len([r for r in self.test_results if r.status == 'skipped'])
        
        durations = [r.duration for r in self.test_results]
        memory_usage = [r.memory_usage_mb for r in self.test_results]
        
        return {
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'failed_tests': failed_tests,
            'error_tests': error_tests,
            'skipped_tests': skipped_tests,
            'success_rate': (passed_tests / total_tests * 100) if total_tests > 0 else 0,
            'average_duration': sum(durations) / len(durations) if durations else 0,
            'total_duration': sum(durations),
            'max_duration': max(durations) if durations else 0,
            'average_memory_usage': sum(memory_usage) / len(memory_usage) if memory_usage else 0,
            'max_memory_usage': max(memory_usage) if memory_usage else 0
        }
    
    def clear_results(self) -> None:
        """Clear all test results."""
        self.test_results.clear()
        self.logger.info("Test results cleared")