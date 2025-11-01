# Manual Testing Guide for Hardened TikTok Uploader

This guide provides step-by-step instructions for manually testing the hardened TikTok uploader implementation.

## Prerequisites

1. **Python Environment**: Ensure all dependencies are installed
   ```bash
   pip install playwright toml pathlib
   python -m playwright install
   ```

2. **TikTok Account**: Valid TikTok account for testing
3. **Test Video**: Small MP4 video file for upload testing

## Test Scenarios

### 1. Session Validation Testing

**Objective**: Verify session validation works correctly

**Steps**:
1. Launch the GUI: `python GUInew_optimized.py`
2. Navigate to "Uploads" tab
3. Observe session status indicator
4. Click "Login to TikTok" if no session exists
5. Complete TikTok login in browser window
6. Verify session status changes to "Session: Valid"
7. Verify upload button becomes enabled

**Expected Results**:
- Status shows checking, then valid/invalid/expired appropriately
- Upload button disabled when session invalid, enabled when valid
- Detailed logs appear in GUI log area

### 2. Upload Queue Testing  

**Objective**: Verify upload queue functionality

**Steps**:
1. Ensure valid TikTok session (from test 1)
2. Click "Browse Source" and select directory with test videos
3. Add videos to upload queue using "Add to Queue"
4. Set caption and hashtags
5. Verify queue shows videos with "Queued" status

**Expected Results**:
- Videos appear in upload queue
- Status updates correctly
- Caption and hashtag fields populate

### 3. Basic Upload Testing

**Objective**: Verify basic upload functionality

**Steps**:
1. Prepare with valid session and queued videos
2. Set simple caption: "Test upload from hardened uploader"
3. Set hashtags: "#test #uploader"
4. Click "Start Upload" button
5. Monitor progress in GUI logs
6. Observe browser window performing upload
7. Verify video appears in TikTok account

**Expected Results**:
- Browser opens and navigates to upload page
- File upload progresses with status updates
- Caption and hashtags are filled
- Video posts successfully
- Queue status updates to "Posted"
- File moved to uploaded directory

### 4. Scheduling Testing

**Objective**: Verify video scheduling works

**Steps**:
1. Prepare valid session and queued video
2. Enable "Schedule Upload" checkbox
3. Set future date (tomorrow)
4. Set future time (2 hours from now)
5. Click "Start Upload"
6. Monitor scheduling process

**Expected Results**:
- Schedule toggle activated in TikTok interface
- Date and time fields populated
- Schedule button clicked successfully
- Queue status updates to "Scheduled"
- File moved to uploaded directory

### 5. Error Handling Testing

**Objective**: Verify error handling and user feedback

**Test 5a: Invalid Session**
1. Clear TikTok session (delete profile files)
2. Try to upload without logging in
3. Verify error message appears

**Test 5b: Invalid File**
1. Add non-existent file to upload queue
2. Try to upload
3. Verify validation error

**Test 5c: Network Issues**
1. Disconnect network during upload
2. Verify network error handling
3. Reconnect and retry

**Expected Results**:
- Clear, actionable error messages
- Upload process stops gracefully
- Detailed error context in logs
- Queue status updated appropriately

### 6. Multiple UI Compatibility Testing

**Objective**: Verify selector fallbacks work

**Steps**:
1. Test with different TikTok interfaces:
   - Standard upload page
   - Creator Center
   - TikTok Studio
2. Verify upload works across interfaces

**Expected Results**:
- Upload succeeds regardless of UI version
- Fallback selectors engage when needed
- No selector-related crashes

### 7. Batch Upload Testing

**Objective**: Verify multiple video processing

**Steps**:
1. Add 3-5 videos to upload queue
2. Start batch upload
3. Monitor sequential processing
4. Verify all videos processed

**Expected Results**:
- Videos processed sequentially
- Status updates for each video
- Delays between uploads
- Final completion notification

## Success Criteria

### Functional Requirements ✅

- [ ] Session validation works (quick + full)
- [ ] Upload button correctly enabled/disabled
- [ ] Basic upload completes successfully
- [ ] Caption and hashtags applied correctly
- [ ] Scheduling functionality works
- [ ] File management (move to uploaded)
- [ ] Error messages are clear and actionable
- [ ] Browser automation is robust

### Quality Requirements ✅

- [ ] No crashes during normal operation
- [ ] Graceful handling of edge cases
- [ ] Comprehensive logging for debugging
- [ ] User-friendly error messages
- [ ] Progress feedback during uploads
- [ ] Multiple selector fallbacks work

### Performance Requirements ✅

- [ ] Session validation completes in reasonable time
- [ ] Uploads complete without excessive delays
- [ ] Memory usage remains reasonable
- [ ] No memory leaks during batch processing

## Troubleshooting

### Common Issues

1. **"Session validation failed"**
   - Check profile directory permissions
   - Verify TikTok login completed
   - Check network connectivity

2. **"Upload failed with UI_ERROR"**
   - TikTok may have updated interface
   - Check logs for specific selector failures
   - May need selector updates

3. **"Upload timeout"**
   - Check video file size
   - Verify network speed
   - Try with smaller test file

### Debug Information

Enable detailed logging by checking GUI logs:
- Look for `[TikTok Uploader]` prefixed messages
- Check `[Session Validator]` messages for validation issues
- Note any selector failures or timeouts

### File Locations

- Profile directory: `profiles/tiktok/`
- Uploaded directory: `uploaded/`
- Log messages: GUI log area
- Error details: GUI logs with context

## Test Data

### Recommended Test Video
- Duration: 10-30 seconds
- Format: MP4
- Size: < 50MB
- Content: Simple test pattern or animation

### Test Captions
- Basic: "Test upload from hardened uploader"
- With emojis: "Test 🚀 upload ✨ from uploader"
- Long: 2000+ character test for truncation

### Test Hashtags
- Basic: "#test #uploader"
- Mixed: "#test #uploader #tiktok #验证"
- Many: 8+ hashtags to test limits

## Validation Checklist

After completing all test scenarios:

- [ ] All test scenarios executed
- [ ] Success criteria met
- [ ] No unexpected errors
- [ ] Performance acceptable
- [ ] Documentation matches behavior
- [ ] Error messages helpful
- [ ] Session management robust

## Reporting Issues

If issues are found during testing:

1. **Document the Issue**:
   - Step-by-step reproduction
   - Expected vs actual behavior
   - GUI logs and error messages
   - Browser console errors (if any)

2. **Gather Context**:
   - TikTok interface version
   - Browser version
   - Network conditions
   - File details (size, format)

3. **Test Variations**:
   - Different accounts
   - Different files
   - Different times
   - Different interfaces

## Final Verification

After successful testing:

1. **Verify Integration**: GUI works seamlessly with new uploader
2. **Verify Robustness**: Handles edge cases gracefully
3. **Verify Usability**: Clear feedback and error messages
4. **Verify Performance**: Acceptable speed and resource usage
5. **Verify Documentation**: README and guide are accurate

The hardened TikTok uploader should provide a significant improvement in reliability and user experience compared to the original implementation.