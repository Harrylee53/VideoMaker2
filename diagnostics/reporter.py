#!/usr/bin/env python3
"""
Report generation system for diagnostics and test results.
Formats results into human-readable reports with export capabilities.
"""

import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class DiagnosticsReporter:
    """Generate human-readable reports from diagnostics and test results."""
    
    def __init__(self):
        self.project_root = Path(__file__).parent.parent
    
    def generate_report(self, 
                       diagnostics_results: Optional[List] = None,
                       test_results: Optional[Dict] = None,
                       include_details: bool = True) -> str:
        """
        Generate comprehensive report from diagnostics and test results.
        
        Args:
            diagnostics_results: List of DiagnosticsResult objects
            test_results: Dict from TestSuiteRunner
            include_details: Include detailed findings (vs brief summary)
        
        Returns:
            Formatted report string
        """
        report_lines = []
        
        # Header
        report_lines.append("=" * 80)
        report_lines.append("REDDIT VIDEO MAKER BOT - DIAGNOSTICS & TEST REPORT")
        report_lines.append("=" * 80)
        report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append("")
        
        # Summary section
        report_lines.extend(self._generate_summary(diagnostics_results, test_results))
        report_lines.append("")
        
        # Detailed diagnostics section
        if diagnostics_results and include_details:
            report_lines.extend(self._generate_diagnostics_details(diagnostics_results))
            report_lines.append("")
        
        # Detailed test results section
        if test_results and include_details:
            report_lines.extend(self._generate_test_details(test_results))
            report_lines.append("")
        
        # Recommendations section
        report_lines.extend(self._generate_recommendations(diagnostics_results, test_results))
        report_lines.append("")
        
        # Footer
        report_lines.append("=" * 80)
        report_lines.append("END OF REPORT")
        report_lines.append("=" * 80)
        
        return "\n".join(report_lines)
    
    def _generate_summary(self, diagnostics_results: Optional[List], 
                         test_results: Optional[Dict]) -> List[str]:
        """Generate summary section."""
        lines = []
        lines.append("─" * 80)
        lines.append("SUMMARY")
        lines.append("─" * 80)
        
        # Diagnostics summary
        if diagnostics_results:
            summary = self._count_by_status(diagnostics_results)
            lines.append("")
            lines.append("Diagnostics Checks:")
            lines.append(f"  Total Checks:    {summary['total']}")
            lines.append(f"  ✓ Passed:        {summary['passed']} ({self._percentage(summary['passed'], summary['total'])}%)")
            lines.append(f"  ⚠ Warnings:      {summary['warnings']} ({self._percentage(summary['warnings'], summary['total'])}%)")
            lines.append(f"  ✗ Failed:        {summary['failed']} ({self._percentage(summary['failed'], summary['total'])}%)")
            
            # Overall health
            if summary['failed'] == 0 and summary['warnings'] == 0:
                lines.append(f"  Status:          ✅ EXCELLENT - All checks passed")
            elif summary['failed'] == 0:
                lines.append(f"  Status:          ⚠️  GOOD - Minor warnings present")
            elif summary['failed'] <= 2:
                lines.append(f"  Status:          ⚠️  FAIR - Some issues detected")
            else:
                lines.append(f"  Status:          ❌ POOR - Multiple issues require attention")
        
        # Test results summary
        if test_results:
            test_summary = test_results.get('summary', {})
            lines.append("")
            lines.append("Test Suite Results:")
            lines.append(f"  Total Tests:     {test_summary.get('total', 0)}")
            lines.append(f"  ✓ Passed:        {test_summary.get('passed', 0)}")
            lines.append(f"  ✗ Failed:        {test_summary.get('failed', 0)}")
            lines.append(f"  ⊘ Skipped:       {test_summary.get('skipped', 0)}")
            lines.append(f"  Duration:        {test_summary.get('duration', 0):.2f}s")
            
            # Test health
            total = test_summary.get('total', 0)
            passed = test_summary.get('passed', 0)
            if total > 0:
                pass_rate = (passed / total) * 100
                if pass_rate == 100:
                    lines.append(f"  Status:          ✅ ALL TESTS PASSING")
                elif pass_rate >= 90:
                    lines.append(f"  Status:          ⚠️  MOSTLY PASSING ({pass_rate:.0f}%)")
                else:
                    lines.append(f"  Status:          ❌ TESTS FAILING ({pass_rate:.0f}% pass rate)")
        
        return lines
    
    def _generate_diagnostics_details(self, diagnostics_results: List) -> List[str]:
        """Generate detailed diagnostics section."""
        lines = []
        lines.append("─" * 80)
        lines.append("DETAILED DIAGNOSTICS RESULTS")
        lines.append("─" * 80)
        
        # Group by category
        by_category = {}
        for result in diagnostics_results:
            result_dict = result.to_dict() if hasattr(result, 'to_dict') else result
            category = result_dict['category']
            if category not in by_category:
                by_category[category] = []
            by_category[category].append(result_dict)
        
        # Print each category
        for category in sorted(by_category.keys()):
            lines.append("")
            lines.append(f"[{category}]")
            lines.append("")
            
            for result in by_category[category]:
                status_icon = self._get_status_icon(result['status'])
                lines.append(f"  {status_icon} {result['check_name']}")
                lines.append(f"     {result['message']}")
                
                # Add details if present
                if result.get('details'):
                    for key, value in result['details'].items():
                        if isinstance(value, list) and len(value) > 5:
                            lines.append(f"       {key}: {len(value)} items")
                        else:
                            lines.append(f"       {key}: {value}")
        
        return lines
    
    def _generate_test_details(self, test_results: Dict) -> List[str]:
        """Generate detailed test results section."""
        lines = []
        lines.append("─" * 80)
        lines.append("DETAILED TEST RESULTS")
        lines.append("─" * 80)
        
        results = test_results.get('results', [])
        
        # Show failed tests first
        failed_tests = [r for r in results if r['status'] in ['failed', 'error']]
        if failed_tests:
            lines.append("")
            lines.append("Failed Tests:")
            lines.append("")
            for test in failed_tests:
                lines.append(f"  ✗ {test['test_name']}")
                lines.append(f"    Duration: {test['duration']:.3f}s")
                if test.get('error'):
                    # Truncate long error messages
                    error = test['error']
                    if len(error) > 500:
                        error = error[:500] + "... (truncated)"
                    lines.append(f"    Error: {error}")
                lines.append("")
        
        # Show passed tests summary (don't list all)
        passed_count = sum(1 for r in results if r['status'] == 'passed')
        if passed_count > 0:
            lines.append("")
            lines.append(f"✓ {passed_count} tests passed")
        
        # Show skipped tests
        skipped_tests = [r for r in results if r['status'] == 'skipped']
        if skipped_tests:
            lines.append("")
            lines.append("Skipped Tests:")
            for test in skipped_tests:
                lines.append(f"  ⊘ {test['test_name']}")
        
        return lines
    
    def _generate_recommendations(self, diagnostics_results: Optional[List],
                                 test_results: Optional[Dict]) -> List[str]:
        """Generate recommendations section."""
        lines = []
        lines.append("─" * 80)
        lines.append("RECOMMENDATIONS")
        lines.append("─" * 80)
        lines.append("")
        
        recommendations = []
        
        # Analyze diagnostics
        if diagnostics_results:
            failed = [r.to_dict() if hasattr(r, 'to_dict') else r 
                     for r in diagnostics_results 
                     if (r.to_dict() if hasattr(r, 'to_dict') else r)['status'] == 'FAIL']
            warnings = [r.to_dict() if hasattr(r, 'to_dict') else r 
                       for r in diagnostics_results 
                       if (r.to_dict() if hasattr(r, 'to_dict') else r)['status'] == 'WARNING']
            
            # Critical issues
            if failed:
                recommendations.append("CRITICAL ISSUES:")
                for result in failed[:5]:  # Show top 5
                    recommendations.append(f"  • Fix {result['check_name']}: {result['message']}")
                if len(failed) > 5:
                    recommendations.append(f"  • ... and {len(failed) - 5} more issues")
                recommendations.append("")
            
            # Warnings
            if warnings:
                recommendations.append("WARNINGS:")
                for result in warnings[:5]:  # Show top 5
                    recommendations.append(f"  • {result['check_name']}: {result['message']}")
                if len(warnings) > 5:
                    recommendations.append(f"  • ... and {len(warnings) - 5} more warnings")
                recommendations.append("")
        
        # Analyze test failures
        if test_results:
            test_summary = test_results.get('summary', {})
            if test_summary.get('failed', 0) > 0:
                recommendations.append("TEST FAILURES:")
                recommendations.append(f"  • Investigate and fix {test_summary['failed']} failing test(s)")
                recommendations.append(f"  • Run: pytest tests/ -v --tb=long")
                recommendations.append("")
        
        # General recommendations
        if not recommendations:
            recommendations.append("✅ No critical issues detected!")
            recommendations.append("")
            recommendations.append("Your bot is healthy and ready to use.")
        else:
            recommendations.append("NEXT STEPS:")
            recommendations.append("  1. Address critical failures first")
            recommendations.append("  2. Review and resolve warnings")
            recommendations.append("  3. Fix failing tests")
            recommendations.append("  4. Re-run diagnostics to verify fixes")
        
        lines.extend(recommendations)
        return lines
    
    def export_to_file(self, report: str, filename: Optional[str] = None) -> Path:
        """
        Export report to a timestamped text file.
        
        Args:
            report: Report string to export
            filename: Optional filename (defaults to timestamped)
        
        Returns:
            Path to the exported file
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filename = f"diagnostics_report_{timestamp}.txt"
        
        output_path = self.project_root / filename
        
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report)
            logger.info(f"Report exported to: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Failed to export report: {e}")
            raise
    
    def copy_to_clipboard(self, report: str) -> bool:
        """
        Copy report to system clipboard.
        
        Args:
            report: Report string to copy
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Try pyperclip first
            try:
                import pyperclip
                pyperclip.copy(report)
                logger.info("Report copied to clipboard via pyperclip")
                return True
            except ImportError:
                pass
            
            # Try tkinter as fallback
            try:
                import tkinter as tk
                root = tk.Tk()
                root.withdraw()
                root.clipboard_clear()
                root.clipboard_append(report)
                root.update()
                root.destroy()
                logger.info("Report copied to clipboard via tkinter")
                return True
            except Exception:
                pass
            
            logger.warning("Could not copy to clipboard - no clipboard library available")
            return False
            
        except Exception as e:
            logger.error(f"Failed to copy to clipboard: {e}")
            return False
    
    def generate_brief_summary(self, 
                              diagnostics_results: Optional[List] = None,
                              test_results: Optional[Dict] = None) -> str:
        """Generate a brief 10-15 line summary."""
        lines = []
        
        lines.append("=== QUICK DIAGNOSTICS SUMMARY ===")
        lines.append(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")
        
        if diagnostics_results:
            summary = self._count_by_status(diagnostics_results)
            lines.append(f"Diagnostics: {summary['passed']} passed, "
                        f"{summary['warnings']} warnings, {summary['failed']} failed")
        
        if test_results:
            test_summary = test_results.get('summary', {})
            lines.append(f"Tests: {test_summary.get('passed', 0)} passed, "
                        f"{test_summary.get('failed', 0)} failed, "
                        f"{test_summary.get('skipped', 0)} skipped")
        
        lines.append("")
        
        # Quick status
        has_failures = False
        if diagnostics_results:
            failed_count = sum(1 for r in diagnostics_results 
                             if (r.to_dict() if hasattr(r, 'to_dict') else r)['status'] == 'FAIL')
            if failed_count > 0:
                has_failures = True
                lines.append(f"⚠️  {failed_count} critical diagnostic issue(s)")
        
        if test_results and test_results.get('summary', {}).get('failed', 0) > 0:
            has_failures = True
            lines.append(f"⚠️  {test_results['summary']['failed']} test failure(s)")
        
        if not has_failures:
            lines.append("✅ All systems operational!")
        
        lines.append("")
        lines.append("Run full diagnostics for detailed report.")
        
        return "\n".join(lines)
    
    @staticmethod
    def _count_by_status(results: List) -> Dict[str, int]:
        """Count results by status."""
        summary = {'total': len(results), 'passed': 0, 'warnings': 0, 'failed': 0}
        for result in results:
            result_dict = result.to_dict() if hasattr(result, 'to_dict') else result
            status = result_dict['status']
            if status == 'PASS':
                summary['passed'] += 1
            elif status == 'WARNING':
                summary['warnings'] += 1
            elif status == 'FAIL':
                summary['failed'] += 1
        return summary
    
    @staticmethod
    def _percentage(value: int, total: int) -> int:
        """Calculate percentage."""
        if total == 0:
            return 0
        return int((value / total) * 100)
    
    @staticmethod
    def _get_status_icon(status: str) -> str:
        """Get icon for status."""
        icons = {
            'PASS': '✓',
            'WARNING': '⚠',
            'FAIL': '✗'
        }
        return icons.get(status, '?')


if __name__ == "__main__":
    # Example usage
    reporter = DiagnosticsReporter()
    
    # Generate a sample report
    sample_report = reporter.generate_report()
    print(sample_report)
