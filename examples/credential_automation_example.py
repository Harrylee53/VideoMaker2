#!/usr/bin/env python3
"""
Example usage of the Credential Automation System.

This script demonstrates how to use the credential automation manager
to retrieve credentials for different platforms using browser automation.
"""

import time
from pathlib import Path

from uploads import (
    CredentialAutomationManager,
    YouTubeOAuthFlow,
    TikTokCredentialFlow,
    FacebookCredentialFlow,
    get_automation_manager
)
from config.manager import ConfigManager
from utils.playwright_session_manager import get_session_manager


def example_youtube_oauth():
    """Example: YouTube OAuth2 credential flow."""
    print("=== YouTube OAuth Example ===")
    
    # Configuration (normally from UploadConfig.toml)
    youtube_config = {
        "client_id": "your_youtube_client_id.apps.googleusercontent.com",
        "client_secret": "your_youtube_client_secret"
    }
    
    # Create and run the flow
    flow = YouTubeOAuthFlow(youtube_config)
    manager = get_automation_manager()
    
    print("Starting YouTube OAuth flow...")
    print("A browser window will open. Please complete the OAuth process.")
    
    flow_id = manager.run_flow(
        flow,
        headless=False,  # Show browser for user interaction
        reuse_browser=False,
        timeout=300000  # 5 minutes
    )
    
    # Monitor progress
    while True:
        result = manager.get_flow_result(flow_id)
        if result and result.status.value in ["completed", "failed", "cancelled"]:
            break
        
        # Check for events
        for event in manager.get_events():
            print(f"Event: {event.event_type} - {event.data}")
        
        time.sleep(0.5)
    
    # Display results
    if result.success:
        print("✅ YouTube credentials retrieved successfully!")
        print(f"Credentials: {result.credentials}")
        print(f"Config updates: {result.config_updates}")
        print(f"Secret files: {result.secret_files}")
    else:
        print(f"❌ YouTube flow failed: {result.error_message}")
    
    return result


def example_tiktok_credentials():
    """Example: TikTok consumer login with cookie capture."""
    print("\n=== TikTok Login Example ===")
    
    # Configuration
    tiktok_config = {
        "username": "",  # Optional - will be extracted from logged-in session
        "session_id_path": "secrets/tiktok_session.txt",
        "profile_dir": "profiles/tiktok"
    }
    
    # Create and run the flow
    flow = TikTokCredentialFlow(tiktok_config)
    manager = get_automation_manager()
    
    print("Starting TikTok login flow...")
    print("A browser window will open. Please:")
    print("  1. Log in to your TikTok account")
    print("  2. Complete any SMS/email verification if prompted")
    print("  3. Wait for the script to detect successful login")
    print()
    print("The script will automatically capture your session cookies.")
    
    flow_id = manager.run_flow(
        flow,
        headless=False,  # Must be visible for user login
        reuse_browser=False,
        timeout=300000  # 5 minutes for user to complete login + MFA
    )
    
    # Monitor progress
    while True:
        result = manager.get_flow_result(flow_id)
        if result and result.status.value in ["completed", "failed", "cancelled"]:
            break
        
        for event in manager.get_events():
            print(f"Event: {event.event_type} - {event.data}")
        
        time.sleep(0.5)
    
    # Display results
    if result.success:
        print("✅ TikTok session cookies captured successfully!")
        print(f"Username: {result.credentials.get('username', 'Unknown')}")
        print(f"Session ID saved to: secrets/tiktok_session.txt")
        print(f"Profile state saved to: {tiktok_config['profile_dir']}")
        print(f"Secret files created: {list(result.secret_files.keys())}")
    else:
        print(f"❌ TikTok flow failed: {result.error_message}")
    
    return result


def example_facebook_oauth():
    """Example: Facebook Graph API credential flow."""
    print("\n=== Facebook OAuth Example ===")
    
    # Configuration
    facebook_config = {
        "app_id": "your_facebook_app_id",
        "app_secret": "your_facebook_app_secret"
    }
    
    # Create and run the flow
    flow = FacebookCredentialFlow(facebook_config)
    manager = get_automation_manager()
    
    print("Starting Facebook OAuth flow...")
    print("A browser window will open. Please complete the OAuth process.")
    
    flow_id = manager.run_flow(
        flow,
        headless=False,
        reuse_browser=False,
        timeout=300000
    )
    
    # Monitor progress
    while True:
        result = manager.get_flow_result(flow_id)
        if result and result.status.value in ["completed", "failed", "cancelled"]:
            break
        
        for event in manager.get_events():
            print(f"Event: {event.event_type} - {event.data}")
        
        time.sleep(0.5)
    
    # Display results
    if result.success:
        print("✅ Facebook credentials retrieved successfully!")
        print(f"Credentials: {result.credentials}")
    else:
        print(f"❌ Facebook flow failed: {result.error_message}")
    
    return result


def example_with_config_integration():
    """Example: Integration with ConfigManager and session reuse."""
    print("\n=== Config Integration Example ===")
    
    # Initialize managers
    config_manager = ConfigManager()
    config_manager.load()  # Load existing config
    
    session_manager = get_session_manager()
    automation_manager = get_automation_manager()
    
    # Set up integration
    automation_manager.set_config_manager(config_manager)
    automation_manager.set_session_manager(session_manager)
    
    # Example YouTube flow with config integration
    youtube_config = config_manager.get_section("upload.youtube") or {
        "client_id": "your_client_id",
        "client_secret": "your_client_secret"
    }
    
    flow = YouTubeOAuthFlow(youtube_config)
    
    print("Starting YouTube flow with config integration...")
    flow_id = automation_manager.run_flow(
        flow,
        headless=False,
        reuse_browser=True,  # Reuse existing browser session
        timeout=300000
    )
    
    # Monitor progress (same as above)
    while True:
        result = automation_manager.get_flow_result(flow_id)
        if result and result.status.value in ["completed", "failed", "cancelled"]:
            break
        
        for event in automation_manager.get_events():
            print(f"Event: {event.event_type} - {event.data}")
        
        time.sleep(0.5)
    
    # Results will be automatically saved to config by the flow
    if result.success:
        print("✅ YouTube credentials saved to config!")
        print("Check UploadConfig.toml and secrets/ directory.")
    else:
        print(f"❌ Flow failed: {result.error_message}")
    
    # Cleanup
    automation_manager.cleanup()
    
    return result


def example_concurrent_flows():
    """Example: Running multiple credential flows concurrently."""
    print("\n=== Concurrent Flows Example ===")
    
    manager = get_automation_manager()
    
    # Create multiple flows
    flows = []
    flow_ids = []
    
    # YouTube flow
    youtube_flow = YouTubeOAuthFlow({
        "client_id": "youtube_client_id",
        "client_secret": "youtube_client_secret"
    })
    flow_id = manager.run_flow(youtube_flow, headless=False, reuse_browser=False)
    flows.append(("YouTube", youtube_flow, flow_id))
    
    # TikTok flow
    tiktok_flow = TikTokCredentialFlow({"app_id": "tiktok_app_id"})
    flow_id = manager.run_flow(tiktok_flow, headless=False, reuse_browser=False)
    flows.append(("TikTok", tiktok_flow, flow_id))
    
    # Facebook flow
    facebook_flow = FacebookCredentialFlow({
        "app_id": "facebook_app_id",
        "app_secret": "facebook_app_secret"
    })
    flow_id = manager.run_flow(facebook_flow, headless=False, reuse_browser=False)
    flow_id = manager.run_flow(facebook_flow, headless=False, reuse_browser=False)
    flows.append(("Facebook", facebook_flow, flow_id))
    
    print(f"Started {len(flows)} concurrent credential flows...")
    
    # Monitor all flows
    completed = set()
    while len(completed) < len(flows):
        for platform, flow, flow_id in flows:
            if flow_id in completed:
                continue
            
            result = manager.get_flow_result(flow_id)
            if result and result.status.value in ["completed", "failed", "cancelled"]:
                completed.add(flow_id)
                status = "✅ Success" if result.success else f"❌ Failed: {result.error_message}"
                print(f"{platform}: {status}")
        
        # Process events
        for event in manager.get_events():
            print(f"Event from {event.platform}: {event.event_type}")
        
        time.sleep(0.5)
    
    print("All flows completed!")
    
    # Cleanup
    manager.cleanup()


def main():
    """Main function demonstrating various usage patterns."""
    print("Credential Automation System Examples")
    print("=" * 50)
    
    # Note: These examples use placeholder credentials.
    # Replace with your actual application credentials to test.
    
    try:
        # Example 1: YouTube OAuth
        # example_youtube_oauth()
        
        # Example 2: TikTok credentials
        # example_tiktok_credentials()
        
        # Example 3: Facebook OAuth
        # example_facebook_oauth()
        
        # Example 4: Config integration
        # example_with_config_integration()
        
        # Example 5: Concurrent flows
        # example_concurrent_flows()
        
        print("\n📝 Note: Uncomment the example functions above to test them.")
        print("Make sure to replace placeholder credentials with your actual ones.")
        print("Each example will open a browser window for manual authentication.")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Example interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Example failed: {e}")


if __name__ == "__main__":
    main()