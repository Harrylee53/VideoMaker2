# Upload Job Lifecycle Debugging

This document describes the comprehensive debugging system added to trace upload job lifecycle issues, specifically the problem where cancelled jobs persist after restart.

## Problem Description

The original issue was:
1. User clicks "Start uploads" → jobs created
2. User clicks "Stop" → jobs marked as CANCELLED  
3. User clicks "Start uploads" again → jobs still show as CANCELLED
4. New uploads won't start because old cancelled job is stuck

## Debugging System Overview

I've added comprehensive logging throughout the upload system to trace every aspect of the job lifecycle:

### 1. UploadManager Debugging (uploads/manager.py)

#### Initialization Logging
- Records initial state on startup
- Logs jobs dict size, queue size, cancelled set size
- Provides baseline for comparison

#### Job Creation Debugging
- Logs every job created with full details:
  - Job ID, platform, video path, title
  - Visibility, tags, max retries
  - Current state of jobs dict and cancelled set
  - Queue size before/after job creation
- Shows initial status assigned to new jobs

#### Job Queue Debugging
- Logs when jobs are queued
- Records queue size before/after queuing
- Shows job ID and platform being queued
- Tracks relationship between jobs dict and queue

#### Job Cancellation Debugging
- Logs each job cancellation attempt
- Records job state before/after cancellation
- Shows whether job was found in jobs dict
- Tracks cancelled jobs set size changes
- Logs that cancelled jobs remain in jobs dict (not removed)

#### Worker Lifecycle Debugging
- **Start Workers**: Logs worker creation, clearing old workers, running flag
- **Stop Workers**: Logs queue clearing, job cancellation during stop
- **Worker Processing**: Logs job pickup, status checks, processing start/stop
- Records worker thread names for identification

#### Queue Management Debugging
- Logs every job cleared from queue during stop
- Shows which jobs get marked as cancelled during queue clearing
- Records final state after stop operation

#### Comprehensive State Debugging
- Added `debug_state()` method for complete system inspection
- Returns detailed breakdown of all jobs by status
- Includes cancelled jobs details with timestamps
- Shows worker status and queue state

### 2. UI Debugging (GUInew_optimized.py)

#### Start/Stop Pipeline Debugging
- Logs user interactions (button clicks)
- Records manager state before/after operations
- Shows UI state transitions (button enable/disable)
- Logs worker count and configuration

#### History Refresh Debugging
- Logs history refresh operations
- Records number of jobs retrieved from manager
- Shows job status breakdown before display
- Specifically highlights cancelled jobs found
- Logs tree clearing and repopulation

#### Event Handling Debugging
- Logs every upload event received
- Records event type, job ID, platform, timestamp
- Shows event data payload
- Tracks event queuing for UI processing

#### Debug State Button
- Added "Debug State" button to upload actions toolbar
- Triggers comprehensive state dump to logs
- Shows UI state (buttons, trees, manager availability)
- Includes complete manager state from UploadManager.debug_state()
- Provides detailed cancelled jobs listing

### 3. UploadWorkflow Debugging (uploads/workflow.py)

#### Video Queueing Debugging
- Logs video file validation
- Records platform determination logic
- Shows metadata extraction results
- Logs each job creation and queuing
- Records final job count created

#### Worker Control Debugging
- Logs worker start/stop operations
- Records manager state before/after operations
- Shows running flag and worker count changes

## Key Questions Answered by Debugging

The debugging system will reveal:

1. **Job Creation**: What jobs are being created and with what status?
2. **Job Cancellation**: Which jobs are cancelled and how does their status change?
3. **Queue Operations**: What's in the queue and how is it managed?
4. **Worker Behavior**: Are workers starting/stopping correctly?
5. **State Persistence**: Are cancelled jobs being removed from memory?
6. **UI Synchronization**: Is the UI showing accurate state?

## Using the Debug System

### 1. Check Logs During Normal Operation
All operations now log detailed information to the system logs. Look for sections like:
- `=== JOB CREATION DEBUG ===`
- `=== JOB CANCELLATION DEBUG ===`
- `=== START WORKERS DEBUG ===`
- `=== STOP WORKERS DEBUG ===`

### 2. Use Debug State Button
Click the "Debug State" button in the Uploads tab to get a comprehensive state dump showing:
- Current UI state
- Manager running status
- Worker counts and status
- Complete job breakdown
- Detailed cancelled jobs information

### 3. Monitor Specific Patterns

**Job Lifecycle Tracing:**
```
=== JOB CREATION DEBUG ===
Creating new job: [job-id]
  Platform: youtube
  Current jobs dict size: 1 jobs
  Job status after creation: pending

=== JOB QUEUE DEBUG ===
Queueing job: [job-id]
  Current job status: pending
  Queue size before queuing: 0
  Queue size after queuing: 1

=== STOP WORKERS DEBUG ===
Cleared 1 pending jobs from queue
Marked job [job-id] as CANCELLED during stop (was: pending)
```

**Worker State Tracing:**
```
=== START WORKERS DEBUG ===
Starting 1 upload worker(s)
  Current workers count: 0
  Running flag before start: False
Worker UploadWorker-0 starting
Worker UploadWorker-0: Got job [job-id] from queue
```

## Expected Patterns

### Normal Operation
1. Job creation → queue → processing → completion
2. Each step logged with status transitions
3. Queue size changes tracked
4. Worker lifecycle managed properly

### Problem Scenarios
1. **Cancelled Jobs Persisting**: Will show cancelled jobs remaining in jobs dict
2. **Queue Blockage**: Will show queue state after stop operations
3. **Worker Issues**: Will show worker startup/shutdown problems
4. **State Mismatch**: Will reveal UI vs manager state differences

## Debug Output Interpretation

### Cancelled Jobs Problem
Look for patterns like:
```
CANCELLED jobs found: 2 jobs - [job1-id], [job2-id]
```
This indicates jobs were cancelled but not cleaned up from memory.

### Queue Management Issues
```
Queue size after stop: 2 jobs
```
This shows jobs remaining in queue after stop operation.

### Worker State Problems
```
Workers: 0 total, [] alive
```
This indicates workers failed to start or exited unexpectedly.

## Troubleshooting Steps

1. **Reproduce the issue** while monitoring logs
2. **Click Debug State** to get current snapshot
3. **Analyze job lifecycle** in logs for cancelled jobs
4. **Check worker behavior** during start/stop cycles
5. **Verify UI synchronization** with manager state

## Implementation Files

- `uploads/manager.py` - Core UploadManager with comprehensive logging
- `uploads/workflow.py` - Workflow coordinator with job queue debugging
- `GUInew_optimized.py` - UI with start/stop debugging and debug button

The debugging system provides complete visibility into the upload job lifecycle, making it possible to identify exactly where cancelled jobs are getting stuck and why new uploads won't start.