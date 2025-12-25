# page_id Undefined Error Fix

## Task Progress
- [x] Analyze the undefined page_id error in uploads/credential_flows.py
- [x] Identify root cause: variable scoping issue in InstagramCredentialFlow
- [x] Fix method signature of _wait_for_manual_credential_input
- [x] Update method call to properly pass page_id parameter
- [ ] Test the fix to ensure it resolves the error

## Problem Details
- File: uploads/credential_flows.py
- Class: InstagramCredentialFlow  
- Method: _wait_for_manual_credential_input
- Issue: page_id variable not in scope
- Solution: Add page_id parameter to method signature and pass it from caller
