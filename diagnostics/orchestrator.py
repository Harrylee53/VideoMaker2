#!/usr/bin/env python3
"""
Main orchestration module for diagnostics and testing system.
Coordinates scanner, test runner, and reporter.
"""

from pathlib import Path
from typing import Dict, Any, Optional
import logging

from .scanner import ComprehensiveDiagnosticsScanner
from .test_runner import TestSuiteRunner
from .reporter import DiagnosticsReporter

logger = logging.getLogger(__name__)


class DiagnosticsOrchestrator:
    """Main orchestrator for diagnostics and testing workflow."""
    
    def __init__(self):
        self.scanner = ComprehensiveDiagnosticsScanner()
        self.test_runner = TestSuiteRunner()
        self.reporter = DiagnosticsReporter()
    
    def run_full_diagnostics(self, run_tests: bool = False) -> Dict[str, Any]:
        """
        Run full diagnostics workflow.
        
        Args:
            run_tests: Also run test suite
        
        Returns:
            Dict with diagnostics results, test results, and report
        """
        logger.info("Starting full diagnostics workflow...")
        
        # Run diagnostics checks
        logger.info("Running diagnostics scanner...")
        diagnostics_results = self.scanner.run_all_checks()
        
        # Convert DiagnosticsResult objects to dicts for frontend compatibility
        results_list = []
        for result in diagnostics_results:
            if hasattr(result, 'to_dict'):
                result_dict = result.to_dict()
                # Map check_name to name for frontend compatibility
                result_dict['name'] = result_dict.get('check_name', '')
                # Convert status to lowercase for frontend compatibility
                result_dict['status'] = result_dict.get('status', '').lower()
                results_list.append(result_dict)
            else:
                results_list.append(result)
        
        # Run tests if requested
        test_results = None
        if run_tests:
            logger.info("Running test suite...")
            test_results = self.test_runner.run_tests()
        
        # Generate report
        logger.info("Generating report...")
        report = self.reporter.generate_report(diagnostics_results, test_results)
        
        # Generate brief summary
        brief_summary = self.reporter.generate_brief_summary(diagnostics_results, test_results)
        
        logger.info("Diagnostics workflow completed")
        
        return {
            "results": results_list,  # Frontend-compatible format
            "diagnostics_results": results_list,  # Same as results for frontend compatibility
            "test_results": test_results,
            "report": report,
            "brief_summary": brief_summary
        }
    
    def run_diagnostics_only(self) -> Dict[str, Any]:
        """Run diagnostics without tests."""
        return self.run_full_diagnostics(run_tests=False)
    
    def run_tests_only(self) -> Dict[str, Any]:
        """Run tests without diagnostics."""
        logger.info("Running tests only...")
        test_results = self.test_runner.run_tests()
        report = self.reporter.generate_report(None, test_results)
        
        return {
            "results": [],  # No diagnostics in tests-only mode
            "diagnostics_results": [],  # Empty list for consistency
            "test_results": test_results,
            "report": report,
            "brief_summary": self.reporter.generate_brief_summary(None, test_results)
        }
    
    def run_all(self) -> Dict[str, Any]:
        """Run both diagnostics and tests."""
        return self.run_full_diagnostics(run_tests=True)
    
    def export_report(self, report: str, filename: Optional[str] = None) -> Path:
        """Export report to file."""
        return self.reporter.export_to_file(report, filename)
    
    def copy_to_clipboard(self, report: str) -> bool:
        """Copy report to clipboard."""
        return self.reporter.copy_to_clipboard(report)


def run_diagnostics(include_tests: bool = False) -> Dict[str, Any]:
    """
    Alias for run_diagnostics_workflow for backward compatibility.
    
    Args:
        include_tests: Whether to run tests as part of workflow
    
    Returns:
        Dict containing all results and report
    """
    return run_diagnostics_workflow(include_tests=include_tests)


def run_diagnostics_workflow(include_tests: bool = False) -> Dict[str, Any]:
    """
    Main entry point for diagnostics workflow.
    
    Args:
        include_tests: Whether to run tests as part of workflow
    
    Returns:
        Dict containing all results and report
    """
    orchestrator = DiagnosticsOrchestrator()
    return orchestrator.run_full_diagnostics(run_tests=include_tests)


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run full workflow
    results = run_diagnostics_workflow(include_tests=True)
    
    # Print report
    print(results['report'])
    
    # Export report
    orchestrator = DiagnosticsOrchestrator()
    output_path = orchestrator.export_report(results['report'])
    print(f"\nReport saved to: {output_path}")
