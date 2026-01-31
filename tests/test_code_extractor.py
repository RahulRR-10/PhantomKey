# ============================================================
# PhantomKey - Code Extractor Tests
# ============================================================
# Unit tests for Phase 1: Code Extractor Module
# ============================================================

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.code_extractor import CodeExtractor, ExtractionResult


def test_marker_conversion():
    """Test the whitespace marker conversion."""
    print("\n" + "="*70)
    print("🧪 Test 1: Marker Conversion")
    print("="*70)
    
    extractor = CodeExtractor()
    
    # Test cases
    test_cases = [
        ("hello world", "hello[SPACE]world"),
        ("class\tSolution", "class[TAB]Solution"),
        ("line1\nline2", "line1[NEWLINE]\nline2"),
        ("a b\tc\nd", "a[SPACE]b[TAB]c[NEWLINE]\nd"),
        ("", ""),
    ]
    
    all_passed = True
    for i, (input_str, expected) in enumerate(test_cases, 1):
        result = extractor._add_markers(input_str)
        passed = result == expected
        all_passed = all_passed and passed
        
        status = "✓" if passed else "✗"
        print(f"\n  Test {i}: {status}")
        print(f"    Input:    '{repr(input_str)}'")
        print(f"    Expected: '{expected}'")
        print(f"    Got:      '{result}'")
        if not passed:
            print(f"    ❌ MISMATCH!")
    
    print("\n" + "-"*70)
    if all_passed:
        print("✅ All marker conversion tests PASSED")
    else:
        print("❌ Some tests FAILED")
    print("="*70)
    
    return all_passed


def test_complex_code_marking():
    """Test marker conversion on realistic code."""
    print("\n" + "="*70)
    print("🧪 Test 2: Complex Code Marking")
    print("="*70)
    
    extractor = CodeExtractor()
    
    # Sample C++ code
    cpp_code = """class Solution {
    int solve() {
        return 42;
    }
};"""
    
    marked = extractor._add_markers(cpp_code)
    
    print("\n📝 Original Code:")
    print("-"*70)
    print(cpp_code)
    
    print("\n🏷️  Marked Code:")
    print("-"*70)
    print(marked)
    
    print("\n📊 Statistics:")
    print("-"*70)
    print(f"  Original length: {len(cpp_code)}")
    print(f"  Marked length:   {len(marked)}")
    print(f"  [SPACE] count:   {marked.count('[SPACE]')}")
    print(f"  [TAB] count:     {marked.count('[TAB]')}")
    print(f"  [NEWLINE] count: {marked.count('[NEWLINE]')}")
    
    # Verify markers are present
    has_markers = '[SPACE]' in marked or '[TAB]' in marked or '[NEWLINE]' in marked
    
    print("\n" + "-"*70)
    if has_markers:
        print("✅ Markers successfully added")
    else:
        print("❌ No markers found")
    print("="*70)
    
    return has_markers


def test_extraction_result_dataclass():
    """Test ExtractionResult dataclass."""
    print("\n" + "="*70)
    print("🧪 Test 3: ExtractionResult Dataclass")
    print("="*70)
    
    # Create a sample result
    result = ExtractionResult(
        success=True,
        marked_code="class[SPACE]Solution",
        original_code="class Solution",
        method_used="Monaco",
        platform="leetcode",
        error=None
    )
    
    print("\n📦 ExtractionResult fields:")
    print("-"*70)
    print(f"  success:       {result.success}")
    print(f"  marked_code:   {result.marked_code}")
    print(f"  original_code: {result.original_code}")
    print(f"  method_used:   {result.method_used}")
    print(f"  platform:      {result.platform}")
    print(f"  error:         {result.error}")
    
    # Test error case
    error_result = ExtractionResult(
        success=False,
        marked_code="",
        original_code="",
        method_used="",
        platform="",
        error="Connection failed"
    )
    
    print("\n❌ Error result:")
    print("-"*70)
    print(f"  success: {error_result.success}")
    print(f"  error:   {error_result.error}")
    
    print("\n" + "-"*70)
    print("✅ ExtractionResult dataclass working correctly")
    print("="*70)
    
    return True


def test_platform_detection():
    """Test platform name constants."""
    print("\n" + "="*70)
    print("🧪 Test 4: Platform Detection")
    print("="*70)
    
    extractor = CodeExtractor()
    
    print("\n📋 Supported platforms:")
    print("-"*70)
    for i, platform in enumerate(extractor.SUPPORTED_PLATFORMS, 1):
        print(f"  {i}. {platform}")
    
    expected_count = 7  # From the spec
    actual_count = len(extractor.SUPPORTED_PLATFORMS)
    
    print("\n" + "-"*70)
    print(f"  Expected: {expected_count} platforms")
    print(f"  Actual:   {actual_count} platforms")
    
    if actual_count >= expected_count:
        print("✅ Platform list correct")
    else:
        print("❌ Platform list incomplete")
    print("="*70)
    
    return actual_count >= expected_count


def run_all_tests():
    """Run all unit tests."""
    print("\n" + "="*70)
    print("🚀 PhantomKey Code Extractor - Unit Tests")
    print("="*70)
    print("\nPhase 1 Testing: Code Extractor Module")
    print("Tests cover marker conversion, dataclass, and basic functionality")
    print("\nNote: Live extraction tests require Chrome debugging connection")
    
    results = []
    
    # Run tests
    results.append(("Marker Conversion", test_marker_conversion()))
    results.append(("Complex Code Marking", test_complex_code_marking()))
    results.append(("ExtractionResult Dataclass", test_extraction_result_dataclass()))
    results.append(("Platform Detection", test_platform_detection()))
    
    # Summary
    print("\n" + "="*70)
    print("📊 TEST SUMMARY")
    print("="*70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status} - {name}")
    
    print("\n" + "-"*70)
    print(f"  Total: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
    
    print("="*70)
    
    return passed == total


if __name__ == "__main__":
    """Run all tests."""
    success = run_all_tests()
    
    print("\n💡 Next Steps:")
    print("  1. Start Chrome: chrome.exe --remote-debugging-port=9222")
    print("  2. Open a coding platform (LeetCode, GFG, etc.)")
    print("  3. Run: python utils\\code_extractor.py")
    print("     This will test live code extraction with countdown")
    
    sys.exit(0 if success else 1)
