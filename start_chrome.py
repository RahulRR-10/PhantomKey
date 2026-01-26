# ============================================================
# PhantomKey - Chrome Setup Script
# ============================================================
# Starts Chrome with remote debugging enabled for cursor extraction
# ============================================================

import subprocess
import sys
import os

def start_chrome_with_debugging(port: int = 9222):
    """
    Start Chrome with remote debugging enabled.
    
    Args:
        port: Remote debugging port (default: 9222)
    """
    print("="*60)
    print("🌐 Starting Chrome with Remote Debugging")
    print("="*60)
    
    # Create user data directory
    user_data_dir = os.path.join(os.path.expanduser("~"), "PhantomKey_Chrome_Profile")
    os.makedirs(user_data_dir, exist_ok=True)
    
    # Chrome executable paths
    chrome_paths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe"),
    ]
    
    chrome_exe = None
    for path in chrome_paths:
        if os.path.exists(path):
            chrome_exe = path
            break
    
    if not chrome_exe:
        print("❌ Chrome not found in standard locations!")
        print("\n📋 Manual Setup Instructions:")
        print("1. Find your chrome.exe location")
        print("2. Run this command in CMD:")
        print(f'   chrome.exe --remote-debugging-port={port} --user-data-dir="{user_data_dir}"')
        sys.exit(1)
    
    # Start Chrome
    cmd = [
        chrome_exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        "https://leetcode.com"  # Default starting page
    ]
    
    print(f"\n✓ Found Chrome: {chrome_exe}")
    print(f"✓ Remote debugging port: {port}")
    print(f"✓ Profile directory: {user_data_dir}")
    print(f"\n🚀 Starting Chrome...")
    
    try:
        subprocess.Popen(cmd, shell=False)
        print("\n" + "="*60)
        print("✅ Chrome started successfully!")
        print("="*60)
        print("\n📋 Next Steps:")
        print("1. Navigate to your coding platform (LeetCode, GeeksforGeeks, etc.)")
        print("2. Open a coding problem")
        print("3. In a NEW terminal, run:")
        print(f"   python main.py --selenium --selenium-port={port}")
        print("\n💡 PhantomKey will now be able to extract cursor position from the web IDE!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ Failed to start Chrome: {e}")
        sys.exit(1)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Start Chrome with remote debugging for PhantomKey")
    parser.add_argument(
        '--port',
        type=int,
        default=9222,
        help='Remote debugging port (default: 9222)'
    )
    
    args = parser.parse_args()
    start_chrome_with_debugging(args.port)
