/**
 * Platform tutorials data for connecting to upload platforms
 * Based on GUInew_optimized.py instructions (lines 4116-4192)
 */

export const PLATFORM_TUTORIALS = {
  youtube: {
    title: 'YouTube',
    shortLabel: 'YT',
    description: 'Connect your YouTube channel for automated video uploads',
    icon: '▶️',
    color: '#FF0000',
    authType: 'oauth2',
    requirements: [
      'Google Cloud project with YouTube Data API v3 enabled',
      'Client ID and Client Secret from Google Cloud Console',
      'Browser for OAuth2 authentication flow',
      'Valid Google account with channel',
    ],
    steps: [
      {
        title: 'Create Google Cloud Project',
        content: 'Go to console.cloud.google.com and create a new project. Enable YouTube Data API v3.',
      },
      {
        title: 'Configure OAuth Consent Screen',
        content: 'Set up OAuth consent screen with your email as a test user.',
      },
      {
        title: 'Create OAuth Credentials',
        content: 'Create OAuth 2.0 Client ID credentials for a Web application.',
      },
      {
        title: 'Enter Credentials',
        content: 'Enter your Client ID and Client Secret in the credentials form.',
      },
      {
        title: 'Launch OAuth Flow',
        content: 'Click "Connect" to launch the OAuth flow in your browser.',
      },
      {
        title: 'Grant Permissions',
        content: 'Sign in to your Google account and grant YouTube upload permissions.',
      },
      {
        title: 'Tokens Saved',
        content: 'Access and refresh tokens will be saved automatically.',
      },
    ],
    credentials: [
      { key: 'client_id', label: 'Client ID', type: 'text', required: true },
      { key: 'client_secret', label: 'Client Secret', type: 'password', required: true },
      { key: 'refresh_token', label: 'OAuth Refresh Token', type: 'password', required: true },
    ],
    notes: [
      'Tokens are automatically refreshed when they expire',
      'You can also generate tokens manually using the command-line uploader',
      'Ensure your Google Cloud project has the correct redirect URIs configured',
    ],
  },

  tiktok: {
    title: 'TikTok',
    shortLabel: 'TT',
    description: 'Prepare uploads in TikTok Studio using a remembered browser login',
    icon: '🎵',
    color: '#000000',
    authType: 'browser',
    requirements: [
      'Microsoft Edge or the bundled Playwright Chromium browser',
      'A TikTok account you can sign into normally',
      'Your final review and click on TikTok\'s Post button',
    ],
    steps: [
      {
        title: 'Name the browser profile',
        content: 'Add an account below. Its profile name keeps each TikTok login separate.',
      },
      {
        title: 'Queue a TikTok video',
        content: 'The publishing worker opens a visible TikTok Studio browser and selects the video automatically.',
      },
      {
        title: 'Sign in once',
        content: 'Log in normally when asked. The dedicated local browser profile remembers the session.',
      },
      {
        title: 'Review and post',
        content: 'Check TikTok\'s caption, privacy and disclosure settings, then click Post yourself.',
      },
    ],
    credentials: [
      { key: 'browser_profile', label: 'Browser profile name', type: 'text', required: true, default: 'main' },
    ],
    notes: [
      'No TikTok developer app or OAuth publishing token is required',
      'The browser remains open until you click Post or close it',
      'Official API mode remains available through upload_mode = official_api',
    ],
  },

  instagram: {
    title: 'Instagram',
    shortLabel: 'IG',
    description: 'Connect Instagram using Facebook\'s Graph API',
    icon: '📸',
    color: '#E4405F',
    authType: 'oauth2',
    prerequisites: [
      {
        platform: 'facebook',
        message: 'Facebook credentials must be configured first',
      },
    ],
    requirements: [
      'Facebook Developer account',
      'Instagram Graph API app with content publishing permission',
      'Valid Instagram business account linked to Facebook',
    ],
    steps: [
      {
        title: 'Configure Facebook First',
        content: 'Ensure Facebook credentials are set up (see Facebook section below).',
      },
      {
        title: 'Open Token Generator',
        content: 'Click "Connect" to open the Instagram OAuth flow.',
      },
      {
        title: 'Authenticate',
        content: 'Sign in with your Instagram account.',
      },
      {
        title: 'Grant Permissions',
        content: 'Allow access to your Instagram account and page.',
      },
      {
        title: 'Token Saved',
        content: 'Long-lived access token will be saved automatically.',
      },
    ],
    credentials: [
      { key: 'business_account_id', label: 'Business Account ID', type: 'text', required: true },
      { key: 'username', label: 'Instagram Username', type: 'text', required: false },
      { key: 'access_token', label: 'Long-lived Access Token', type: 'password', required: true },
    ],
    notes: [
      'The app transfers the local video directly with Meta\'s resumable upload flow',
      'Tokens expire and require periodic renewal',
      'Your Instagram account must be a business account',
    ],
  },

  facebook: {
    title: 'Facebook',
    shortLabel: 'FB',
    description: 'Connect Facebook using Graph API with page access tokens',
    icon: '👥',
    color: '#1877F2',
    authType: 'oauth2',
    requirements: [
      'Facebook Developer account',
      'Facebook app with video publishing permissions',
      'Facebook page with admin access',
    ],
    steps: [
      {
        title: 'Create Facebook App',
        content: 'Go to developers.facebook.com and create a new app.',
      },
      {
        title: 'Add Products',
        content: 'Add "Graph API" product to your app.',
      },
      {
        title: 'Configure Permissions',
        content: 'Request video_upload, pages_show_list, and pages_read_engagement permissions.',
      },
      {
        title: 'Open Token Generator',
        content: 'Click "Connect" to launch the OAuth flow.',
      },
      {
        title: 'Authenticate',
        content: 'Sign in with your Facebook account.',
      },
      {
        title: 'Grant Page Permissions',
        content: 'Select your page and grant the required permissions.',
      },
      {
        title: 'Token Saved',
        content: 'Page access token will be saved automatically.',
      },
    ],
    credentials: [
      { key: 'app_id', label: 'App ID', type: 'text', required: true },
      { key: 'app_secret', label: 'App Secret', type: 'password', required: true },
      { key: 'page_id', label: 'Page ID', type: 'text', required: true },
      { key: 'access_token', label: 'Page Access Token', type: 'password', required: true },
    ],
    notes: [
      'Page tokens have specific expiration policies',
      'You may need to extend token validity periodically',
      'Ensure your app has the required permissions approved',
    ],
  },
};

/**
 * Get tutorial for a specific platform
 * @param {string} platform - Platform key (youtube, tiktok, instagram, facebook)
 * @returns {object|null} Tutorial object or null if not found
 */
export const getPlatformTutorial = (platform) => {
  if (!platform || typeof platform !== 'string') return null;
  return PLATFORM_TUTORIALS[platform.toLowerCase()] || null;
};

/**
 * Get all platform keys
 * @returns {string[]} Array of platform keys
 */
export const getAllPlatforms = () => {
  return Object.keys(PLATFORM_TUTORIALS);
};

/**
 * Check if a platform has prerequisites
 * @param {string} platform - Platform key
 * @returns {object|null} Prerequisite object or null
 */
export const getPlatformPrerequisites = (platform) => {
  const tutorial = getPlatformTutorial(platform);
  return tutorial?.prerequisites?.[0] || null;
};

export default PLATFORM_TUTORIALS;
