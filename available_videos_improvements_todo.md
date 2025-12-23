# Available Videos UI Improvements - Task Progress

## Phase 1: Analysis and Understanding
- [ ] Examine current Available Videos table implementation
- [ ] Review upload metadata structure and persistence
- [ ] Understand current UI layout and constraints
- [ ] Identify existing upload settings dialogs and workflows

## Phase 2: Surface Per-Video Settings in Table
- [ ] Add Platforms column with compact platform indicators
- [ ] Add Text Mode column showing "Shared" vs "Per-platform"
- [ ] Add Schedule column showing "Now" or human-readable datetime
- [ ] Implement real-time table updates when settings change
- [ ] Add tooltips for detailed information (optional)

## Phase 3: Implement Pop-out/Expand Functionality
- [ ] Implement "Pop out Available Videos" control
- [ ] Create separate, resizable window for Available Videos table
- [ ] Ensure full functionality in pop-out (double-click, right-click, live updates)
- [ ] Implement fallback expand/collapse mode if pop-out not feasible
- [ ] Maintain synchronization between main view and pop-out

## Phase 4: UX Consistency and Testing
- [ ] Verify double-click still opens Edit Upload Settings
- [ ] Verify right-click menu still available
- [ ] Test that changes in pop-out reflect immediately in main app
- [ ] Ensure no regressions to upload workflow
- [ ] Test all existing functionality

## Phase 5: Final Verification
- [ ] Confirm Available Videos can be viewed comfortably
- [ ] Verify metadata is properly surfaced in table format
- [ ] Test pop-out or expand behavior works correctly
- [ ] Document changes and provide summary

## Success Criteria
- Per-video upload configuration visible at a glance
- Comfortable viewing experience with pop-out/expand functionality
- No regressions to existing workflows
- Real-time updates when settings change
