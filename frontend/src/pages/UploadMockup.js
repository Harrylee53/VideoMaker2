/**
 * UploadMockup.js - Placeholder/Mockup for the new Upload Redesign
 * 
 * This is a visual mockup to demonstrate the new "Social Media Manager" design.
 * It's built with static placeholder data to showcase the layout and components.
 * 
 * Once approved, this will be integrated with the actual backend logic.
 */

import React, { useState } from 'react';

// Placeholder data for demonstration
const PLACEHOLDER_VIDEOS = [
  { id: 1, name: 'funny_cat_video.mp4', duration: '3:45', size: '45MB', thumbnail: null },
  { id: 2, name: 'reddit_story_compilation.mp4', duration: '8:22', size: '120MB', thumbnail: null },
  { id: 3, name: 'askreddit_answers.mp4', duration: '5:10', size: '67MB', thumbnail: null },
];

const PLACEHOLDER_PLATFORMS = [
  { id: 'youtube', name: 'YouTube', icon: '▶️', color: '#FF0000', connected: true, username: '@MyChannel' },
  { id: 'tiktok', name: 'TikTok', icon: '🎵', color: '#000000', connected: false, username: null },
  { id: 'instagram', name: 'Instagram', icon: '📸', color: '#E4405F', connected: true, username: '@my_instagram' },
  { id: 'facebook', name: 'Facebook', icon: '📘', color: '#1877F2', connected: false, username: null },
];

const PLACEHOLDER_CALENDAR = {
  month: 'March',
  year: 2026,
  days: Array.from({ length: 31 }, (_, i) => ({
    day: i + 1,
    hasScheduled: [5, 12, 18, 25].includes(i + 1),
    isToday: i + 1 === 27,
  })),
};

const UploadMockup = () => {
  const [selectedVideos, setSelectedVideos] = useState([]);
  const [activePlatformTab, setActivePlatformTab] = useState('youtube');
  const [postDetails, setPostDetails] = useState({
    title: 'My Awesome Video Title',
    caption: 'Check out this amazing content! #viral #trending',
    hashtags: 'reddit, storytime, fyp',
  });

  const toggleVideoSelection = (videoId) => {
    setSelectedVideos(prev => 
      prev.includes(videoId) 
        ? prev.filter(id => id !== videoId)
        : [...prev, videoId]
    );
  };

  return (
    <div style={{ padding: '24px', maxWidth: '1400px', margin: '0 auto' }}>
      {/* HEADER SECTION */}
      <div style={{ 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center', 
        marginBottom: '24px',
        padding: '16px 24px',
        background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
        borderRadius: '12px',
        color: 'white'
      }}>
        <div>
          <h1 style={{ margin: 0, fontSize: '1.75rem', fontWeight: 700 }}>
            📤 Content Publisher
          </h1>
          <p style={{ margin: '4px 0 0', opacity: 0.9 }}>
            Manage and publish your videos across platforms
          </p>
        </div>
        <div style={{ display: 'flex', gap: '16px' }}>
          <div style={{ textAlign: 'center', padding: '12px 20px', background: 'rgba(255,255,255,0.15)', borderRadius: '8px' }}>
            <div style={{ fontSize: '1.5rem', fontWeight: 700 }}>3</div>
            <div style={{ fontSize: '0.75rem', opacity: 0.9 }}>Pending</div>
          </div>
          <div style={{ textAlign: 'center', padding: '12px 20px', background: 'rgba(255,255,255,0.15)', borderRadius: '8px' }}>
            <div style={{ fontSize: '1.5rem', fontWeight: 700 }}>1</div>
            <div style={{ fontSize: '0.75rem', opacity: 0.9 }}>Uploading</div>
          </div>
          <div style={{ textAlign: 'center', padding: '12px 20px', background: 'rgba(255,255,255,0.15)', borderRadius: '8px' }}>
            <div style={{ fontSize: '1.5rem', fontWeight: 700 }}>12</div>
            <div style={{ fontSize: '0.75rem', opacity: 0.9 }}>Completed</div>
          </div>
        </div>
      </div>

      {/* MAIN CONTENT GRID */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: '24px' }}>
        
        {/* LEFT COLUMN */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          
          {/* MEDIA LIBRARY PANEL */}
          <div style={{ 
            background: 'var(--bg-primary)', 
            borderRadius: '12px', 
            border: '1px solid var(--border-color)',
            overflow: 'hidden'
          }}>
            <div style={{ 
              padding: '16px 20px', 
              borderBottom: '1px solid var(--border-color)',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              background: 'var(--bg-secondary)'
            }}>
              <h2 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span>📁</span> Media Library
              </h2>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                {PLACEHOLDER_VIDEOS.length} videos selected
              </span>
            </div>
            
            <div style={{ padding: '20px' }}>
              {/* DRAG & DROP ZONE */}
              <div style={{
                border: '2px dashed var(--border-color)',
                borderRadius: '12px',
                padding: '32px',
                textAlign: 'center',
                marginBottom: '20px',
                background: 'var(--bg-hover)',
                cursor: 'pointer',
                transition: 'all 0.2s ease'
              }}>
                <div style={{ fontSize: '3rem', marginBottom: '12px' }}>📂</div>
                <div style={{ fontSize: '1.1rem', fontWeight: 600, marginBottom: '4px' }}>
                  Drop videos here or click to browse
                </div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                  MP4, MOV, AVI • Max 500MB per file
                </div>
              </div>

              {/* VIDEO THUMBNAIL GRID */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px' }}>
                {PLACEHOLDER_VIDEOS.map((video) => (
                  <div 
                    key={video.id}
                    onClick={() => toggleVideoSelection(video.id)}
                    style={{
                      background: 'var(--bg-primary)',
                      borderRadius: '8px',
                      border: selectedVideos.includes(video.id) ? '2px solid #667eea' : '1px solid var(--border-color)',
                      overflow: 'hidden',
                      cursor: 'pointer',
                      transition: 'all 0.2s ease',
                      transform: selectedVideos.includes(video.id) ? 'scale(1.02)' : 'scale(1)'
                    }}
                  >
                    {/* Thumbnail Placeholder */}
                    <div style={{
                      height: '100px',
                      background: 'linear-gradient(135deg, #2a2a2a 0%, #1a1a1a 100%)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      position: 'relative'
                    }}>
                      <span style={{ fontSize: '2rem' }}>🎬</span>
                      <div style={{
                        position: 'absolute',
                        bottom: '4px',
                        right: '4px',
                        background: 'rgba(0,0,0,0.8)',
                        padding: '2px 6px',
                        borderRadius: '4px',
                        fontSize: '0.7rem',
                        fontWeight: 600
                      }}>
                        {video.duration}
                      </div>
                      {selectedVideos.includes(video.id) && (
                        <div style={{
                          position: 'absolute',
                          top: '4px',
                          left: '4px',
                          background: '#667eea',
                          width: '20px',
                          height: '20px',
                          borderRadius: '50%',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontSize: '0.7rem'
                        }}>
                          ✓
                        </div>
                      )}
                    </div>
                    {/* Video Info */}
                    <div style={{ padding: '8px' }}>
                      <div style={{ 
                        fontSize: '0.75rem', 
                        fontWeight: 600, 
                        whiteSpace: 'nowrap', 
                        overflow: 'hidden', 
                        textOverflow: 'ellipsis' 
                      }}>
                        {video.name}
                      </div>
                      <div style={{ fontSize: '0.65rem', color: 'var(--text-secondary)', marginTop: '2px' }}>
                        {video.size}
                      </div>
                    </div>
                  </div>
                ))}

                {/* ADD MORE CARD */}
                <div style={{
                  background: 'var(--bg-hover)',
                  borderRadius: '8px',
                  border: '2px dashed var(--border-color)',
                  height: '140px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  cursor: 'pointer',
                  transition: 'all 0.2s ease'
                }}>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: '2rem', marginBottom: '4px' }}>+</div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Add More</div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* TARGET PLATFORMS PANEL */}
          <div style={{ 
            background: 'var(--bg-primary)', 
            borderRadius: '12px', 
            border: '1px solid var(--border-color)',
            overflow: 'hidden'
          }}>
            <div style={{ 
              padding: '16px 20px', 
              borderBottom: '1px solid var(--border-color)',
              background: 'var(--bg-secondary)'
            }}>
              <h2 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span>🎯</span> Target Platforms
              </h2>
            </div>
            
            <div style={{ padding: '20px' }}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px' }}>
                {PLACEHOLDER_PLATFORMS.map((platform) => (
                  <div 
                    key={platform.id}
                    style={{
                      background: 'var(--bg-primary)',
                      borderRadius: '10px',
                      border: platform.connected 
                        ? `2px solid ${platform.color}40` 
                        : '1px solid var(--border-color)',
                      padding: '16px',
                      textAlign: 'center',
                      transition: 'all 0.2s ease',
                      cursor: platform.connected ? 'pointer' : 'not-allowed'
                    }}
                  >
                    {/* Platform Icon */}
                    <div style={{ 
                      fontSize: '2rem', 
                      marginBottom: '8px',
                      filter: platform.connected ? 'none' : 'grayscale(100%)',
                      opacity: platform.connected ? 1 : 0.5
                    }}>
                      {platform.icon}
                    </div>
                    
                    {/* Platform Name */}
                    <div style={{ 
                      fontWeight: 700, 
                      fontSize: '0.9rem',
                      marginBottom: '4px',
                      color: platform.color
                    }}>
                      {platform.name}
                    </div>

                    {/* Connection Status */}
                    <div style={{ 
                      fontSize: '0.75rem', 
                      marginBottom: '12px',
                      color: platform.connected ? '#28a745' : '#dc3545'
                    }}>
                      {platform.connected ? '🟢 Connected' : '🔴 Not Connected'}
                    </div>

                    {platform.connected ? (
                      <>
                        <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: '8px' }}>
                          {platform.username}
                        </div>
                        {/* Toggle Switch */}
                        <label style={{ position: 'relative', display: 'inline-block', width: '44px', height: '24px' }}>
                          <input 
                            type="checkbox" 
                            defaultChecked 
                            style={{ opacity: 0, width: 0, height: 0 }}
                          />
                          <span style={{
                            position: 'absolute',
                            cursor: 'pointer',
                            top: 0,
                            left: 0,
                            right: 0,
                            bottom: 0,
                            background: platform.color,
                            borderRadius: '24px',
                            transition: '0.2s'
                          }}>
                            <span style={{
                              position: 'absolute',
                              content: '',
                              height: '18px',
                              width: '18px',
                              left: '22px',
                              bottom: '3px',
                              background: 'white',
                              borderRadius: '50%',
                              transition: '0.2s'
                            }} />
                          </span>
                        </label>
                      </>
                    ) : (
                      <button style={{
                        background: 'var(--bg-hover)',
                        border: '1px solid var(--border-color)',
                        borderRadius: '6px',
                        padding: '6px 12px',
                        fontSize: '0.75rem',
                        cursor: 'pointer',
                        width: '100%'
                      }}>
                        Connect
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* POST DETAILS PANEL */}
          <div style={{ 
            background: 'var(--bg-primary)', 
            borderRadius: '12px', 
            border: '1px solid var(--border-color)',
            overflow: 'hidden'
          }}>
            <div style={{ 
              padding: '16px 20px', 
              borderBottom: '1px solid var(--border-color)',
              background: 'var(--bg-secondary)'
            }}>
              <h2 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span>📝</span> Post Details
              </h2>
            </div>
            
            <div style={{ padding: '20px', display: 'grid', gridTemplateColumns: '1fr 280px', gap: '24px' }}>
              {/* Form Fields */}
              <div>
                <div style={{ marginBottom: '16px' }}>
                  <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: '6px' }}>
                    Title
                  </label>
                  <input 
                    type="text"
                    value={postDetails.title}
                    onChange={(e) => setPostDetails(prev => ({ ...prev, title: e.target.value }))}
                    style={{
                      width: '100%',
                      padding: '10px 12px',
                      borderRadius: '8px',
                      border: '1px solid var(--border-color)',
                      background: 'var(--bg-primary)',
                      fontSize: '0.9rem'
                    }}
                  />
                </div>

                <div style={{ marginBottom: '16px' }}>
                  <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: '6px' }}>
                    Caption
                  </label>
                  <textarea 
                    value={postDetails.caption}
                    onChange={(e) => setPostDetails(prev => ({ ...prev, caption: e.target.value }))}
                    rows={4}
                    style={{
                      width: '100%',
                      padding: '10px 12px',
                      borderRadius: '8px',
                      border: '1px solid var(--border-color)',
                      background: 'var(--bg-primary)',
                      fontSize: '0.9rem',
                      resize: 'vertical'
                    }}
                  />
                </div>

                <div style={{ marginBottom: '16px' }}>
                  <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: '6px' }}>
                    Hashtags (comma separated)
                  </label>
                  <input 
                    type="text"
                    value={postDetails.hashtags}
                    onChange={(e) => setPostDetails(prev => ({ ...prev, hashtags: e.target.value }))}
                    style={{
                      width: '100%',
                      padding: '10px 12px',
                      borderRadius: '8px',
                      border: '1px solid var(--border-color)',
                      background: 'var(--bg-primary)',
                      fontSize: '0.9rem'
                    }}
                  />
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                  <input type="checkbox" defaultChecked style={{ width: '16px', height: '16px' }} />
                  <span style={{ fontSize: '0.85rem' }}>Auto-optimize for each platform</span>
                </label>
              </div>

              {/* Platform Preview */}
              <div>
                <div style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: '12px' }}>
                  👁️ Preview
                </div>
                
                {/* Platform Tabs */}
                <div style={{ display: 'flex', gap: '4px', marginBottom: '12px' }}>
                  {PLACEHOLDER_PLATFORMS.filter(p => p.connected).map((platform) => (
                    <button
                      key={platform.id}
                      onClick={() => setActivePlatformTab(platform.id)}
                      style={{
                        padding: '6px 12px',
                        border: 'none',
                        borderRadius: '6px 6px 0 0',
                        background: activePlatformTab === platform.id ? 'var(--bg-hover)' : 'transparent',
                        fontSize: '0.75rem',
                        cursor: 'pointer',
                        opacity: activePlatformTab === platform.id ? 1 : 0.6
                      }}
                    >
                      {platform.icon} {platform.name}
                    </button>
                  ))}
                </div>

                {/* Preview Card */}
                <div style={{
                  background: 'var(--bg-primary)',
                  border: '1px solid var(--border-color)',
                  borderRadius: '12px',
                  padding: '16px'
                }}>
                  {activePlatformTab === 'youtube' && (
                    <>
                      <div style={{ fontWeight: 600, fontSize: '0.95rem', marginBottom: '8px' }}>
                        {postDetails.title}
                      </div>
                      <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '12px' }}>
                        {postDetails.caption}
                      </div>
                      <div style={{ fontSize: '0.8rem', color: '#065fd4' }}>
                        {postDetails.hashtags.split(',').map(tag => `#${tag.trim()}`).join(' ')}
                      </div>
                      <div style={{ marginTop: '12px', paddingTop: '12px', borderTop: '1px solid var(--border-color)', display: 'flex', gap: '16px', fontSize: '0.8rem' }}>
                        <span>👁️ 1.2K views</span>
                        <span>👍 200</span>
                        <span>💬 45</span>
                      </div>
                    </>
                  )}
                  {activePlatformTab === 'instagram' && (
                    <>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
                        <div style={{ width: '32px', height: '32px', borderRadius: '50%', background: '#E4405F' }} />
                        <div>
                          <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>@my_instagram</div>
                          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Just now</div>
                        </div>
                      </div>
                      <div style={{ fontSize: '0.9rem', marginBottom: '8px' }}>
                        {postDetails.caption}
                      </div>
                      <div style={{ fontSize: '0.8rem', color: '#00376b' }}>
                        {postDetails.hashtags.split(',').map(tag => `#${tag.trim()}`).join(' ')}
                      </div>
                      <div style={{ marginTop: '12px', display: 'flex', gap: '16px', fontSize: '0.85rem' }}>
                        <span>❤️ 200</span>
                        <span>💬 45</span>
                        <span>📤 Share</span>
                      </div>
                    </>
                  )}
                  {activePlatformTab === 'tiktok' && (
                    <>
                      <div style={{ display: 'flex', gap: '12px' }}>
                        <div style={{ width: '60px', height: '80px', background: '#000', borderRadius: '8px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                          <span style={{ fontSize: '1.5rem' }}>🎵</span>
                        </div>
                        <div style={{ flex: 1 }}>
                          <div style={{ fontWeight: 600, fontSize: '0.85rem', marginBottom: '4px' }}>
                            {postDetails.title}
                          </div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '8px' }}>
                            @username • For You
                          </div>
                          <div style={{ fontSize: '0.75rem' }}>
                            {postDetails.hashtags.split(',').map(tag => `#${tag.trim()}`).join(' ')}
                          </div>
                        </div>
                      </div>
                      <div style={{ marginTop: '12px', display: 'flex', justifyContent: 'space-around', fontSize: '0.75rem' }}>
                        <div style={{ textAlign: 'center' }}>❤️<br/>200</div>
                        <div style={{ textAlign: 'center' }}>💬<br/>45</div>
                        <div style={{ textAlign: 'center' }}>↗️<br/>Share</div>
                      </div>
                    </>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN - SCHEDULER */}
        <div style={{ 
          background: 'var(--bg-primary)', 
          borderRadius: '12px', 
          border: '1px solid var(--border-color)',
          height: 'fit-content',
          position: 'sticky',
          top: '24px'
        }}>
          <div style={{ 
            padding: '16px 20px', 
            borderBottom: '1px solid var(--border-color)',
            background: 'var(--bg-secondary)'
          }}>
            <h2 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <span>📅</span> Scheduler
            </h2>
          </div>
          
          <div style={{ padding: '20px' }}>
            {/* Month Navigation */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <button style={{ background: 'none', border: 'none', fontSize: '1.2rem', cursor: 'pointer' }}>◄</button>
              <span style={{ fontWeight: 600 }}>March 2026</span>
              <button style={{ background: 'none', border: 'none', fontSize: '1.2rem', cursor: 'pointer' }}>►</button>
            </div>

            {/* Calendar Grid */}
            <div style={{ marginBottom: '16px' }}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', gap: '2px', marginBottom: '8px' }}>
                {['S', 'M', 'T', 'W', 'T', 'F', 'S'].map((day, i) => (
                  <div key={i} style={{ textAlign: 'center', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                    {day}
                  </div>
                ))}
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', gap: '2px' }}>
                {/* Empty cells for offset */}
                {Array.from({ length: 6 }).map((_, i) => (
                  <div key={`empty-${i}`} style={{ aspectRatio: '1', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    <span style={{ fontSize: '0.7rem', color: 'var(--border-color)' }}>-</span>
                  </div>
                ))}
                {PLACEHOLDER_CALENDAR.days.map((day) => (
                  <div 
                    key={day.day}
                    style={{
                      aspectRatio: '1',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      borderRadius: '6px',
                      fontSize: '0.75rem',
                      cursor: 'pointer',
                      background: day.isToday ? 'var(--primary-color)' : day.hasScheduled ? 'var(--bg-hover)' : 'transparent',
                      color: day.isToday ? 'white' : 'var(--text-primary)',
                      position: 'relative'
                    }}
                  >
                    {day.day}
                    {day.hasScheduled && !day.isToday && (
                      <div style={{
                        position: 'absolute',
                        bottom: '2px',
                        width: '4px',
                        height: '4px',
                        borderRadius: '50%',
                        background: 'var(--primary-color)'
                      }} />
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Quick Schedule Buttons */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '20px' }}>
              <button style={{
                padding: '8px 12px',
                background: 'var(--bg-hover)',
                border: '1px solid var(--border-color)',
                borderRadius: '6px',
                fontSize: '0.85rem',
                cursor: 'pointer',
                textAlign: 'left'
              }}>
                📅 Schedule for later...
              </button>
              <button style={{
                padding: '8px 12px',
                background: 'var(--bg-hover)',
                border: '1px solid var(--border-color)',
                borderRadius: '6px',
                fontSize: '0.85rem',
                cursor: 'pointer',
                textAlign: 'left'
              }}>
                🔄 Recurring schedule
              </button>
            </div>

            {/* Upcoming Posts */}
            <div>
              <div style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: '12px' }}>
                Upcoming Posts
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <div style={{ 
                  padding: '10px', 
                  background: 'var(--bg-hover)', 
                  borderRadius: '6px',
                  borderLeft: '3px solid #FF0000'
                }}>
                  <div style={{ fontSize: '0.75rem', fontWeight: 600 }}>Mar 5, 2:00 PM</div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>YouTube • 1 video</div>
                </div>
                <div style={{ 
                  padding: '10px', 
                  background: 'var(--bg-hover)', 
                  borderRadius: '6px',
                  borderLeft: '3px solid #E4405F'
                }}>
                  <div style={{ fontSize: '0.75rem', fontWeight: 600 }}>Mar 12, 6:00 PM</div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Instagram • 2 videos</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ACTION BAR */}
      <div style={{ 
        marginTop: '24px',
        padding: '20px 24px',
        background: 'var(--bg-primary)',
        borderRadius: '12px',
        border: '1px solid var(--border-color)',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center'
      }}>
        <div style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
          {selectedVideos.length} videos selected • 2 platforms selected
        </div>
        <div style={{ display: 'flex', gap: '12px' }}>
          <button style={{
            padding: '12px 24px',
            background: 'transparent',
            border: '1px solid var(--border-color)',
            borderRadius: '8px',
            fontSize: '0.9rem',
            fontWeight: 600,
            cursor: 'pointer'
          }}>
            💾 Save as Draft
          </button>
          <button style={{
            padding: '12px 24px',
            background: 'var(--bg-hover)',
            border: '1px solid var(--border-color)',
            borderRadius: '8px',
            fontSize: '0.9rem',
            fontWeight: 600,
            cursor: 'pointer'
          }}>
            📅 Schedule
          </button>
          <button style={{
            padding: '12px 32px',
            background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            border: 'none',
            borderRadius: '8px',
            fontSize: '0.9rem',
            fontWeight: 700,
            color: 'white',
            cursor: 'pointer',
            boxShadow: '0 4px 12px rgba(102, 126, 234, 0.4)'
          }}>
            ▶️ Publish Now
          </button>
        </div>
      </div>

      {/* LEGEND / NOTE */}
      <div style={{ 
        marginTop: '24px', 
        padding: '16px', 
        background: 'var(--bg-hover)', 
        borderRadius: '8px',
        fontSize: '0.8rem',
        color: 'var(--text-secondary)',
        textAlign: 'center'
      }}>
        🎨 <strong>Mockup v1.0</strong> — This is a visual placeholder. Click "Publish Now" to test the UI. 
        Backend integration coming after design approval.
      </div>
    </div>
  );
};

export default UploadMockup;
