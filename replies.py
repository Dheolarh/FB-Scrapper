import time
import os
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from messenger import extract_short_name

def take_profile_screenshot(driver, profile_name, description=""):
    """Take a screenshot for a specific profile, replacing any existing one"""
    try:
        # Create screenshots directory if it doesn't exist
        screenshot_dir = "profile_screenshots"
        if not os.path.exists(screenshot_dir):
            os.makedirs(screenshot_dir)
        
        # Clean profile name for filename
        clean_name = "".join(c for c in profile_name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        clean_name = clean_name.replace(' ', '_')
        
        filename = f"{screenshot_dir}/{clean_name}.png"
        
        # Delete existing screenshot if it exists
        if os.path.exists(filename):
            os.remove(filename)
            print(f"Deleted existing screenshot: {filename}")
        
        # Take screenshot
        driver.save_screenshot(filename)
        print(f"Screenshot saved: {filename} - {description}")
        return filename
    except Exception as e:
        print(f"Failed to take screenshot: {e}")
        return None



def add_unique_replies(all_replies, new_replies):
    """Add new replies to all_replies list, avoiding duplicates"""
    if not new_replies:
        return all_replies
    
    existing_signatures = set()
    for reply in all_replies:
        if isinstance(reply, dict) and 'profile_name' in reply:
            signature = f"{reply['profile_name']}"
            existing_signatures.add(signature)
    
    added_count = 0
    for new_reply in new_replies:
        if isinstance(new_reply, dict) and 'profile_name' in new_reply:
            signature = f"{new_reply['profile_name']}"
            if signature not in existing_signatures:
                all_replies.append(new_reply)
                existing_signatures.add(signature)
                added_count += 1
            else:
                print(f"Skipping duplicate screenshot for {new_reply['profile_name']}")
    
    if added_count > 0:
        print(f"Added {added_count} unique screenshots (skipped {len(new_replies) - added_count} duplicates)")
    
    return all_replies

def get_entire_chat_content(driver, link, name):
    """Go to Facebook page and capture screenshot of chat conversation"""
    
    print(f"Getting chat screenshot for: {name}")
    short_name = extract_short_name(name)
    
    # Go directly to the Facebook page URL
    print(f"Going to page: {link}")
    driver.get(link)
    time.sleep(5)

    try:
        # Find Message button - same logic as sending messages
        message_button = None
        message_selectors = [
            "//div[@aria-label='Message']",
            "//a[@aria-label='Message']", 
            "//button[@aria-label='Message']",
            "//span[contains(text(), 'Message')]/ancestor::div[@role='button']",
            "//a[contains(text(), 'Message')]",
            "//button[contains(text(), 'Message')]",
        ]
        
        for selector in message_selectors:
            try:
                message_button = WebDriverWait(driver, 8).until(
                    EC.element_to_be_clickable((By.XPATH, selector))
                )
                print(f"Found Message button with: {selector}")
                break
            except:
                continue

        if not message_button:
            print(f"Skipping {short_name} - No Message button available")
            return {'screenshot_taken': False, 'reason': 'No Message button found'}

        # Click the Message button to open chat
        try:
            message_button.click()
            time.sleep(3)
            print(f"Opened chat for {short_name}")
        except Exception as e:
            print(f"Failed to click Message button: {e}")
            return {'screenshot_taken': False, 'reason': f'Click failed: {str(e)[:50]}'}
        
        # Wait for chat dialog to appear
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@role='dialog' or @data-testid='messenger-modal']"))
            )
            print("Chat dialog opened")
        except:
            print("Chat dialog not found")
            return {'screenshot_taken': False, 'reason': 'Chat dialog not found'}

        # Wait a bit more for messages to load
        time.sleep(4)

        # Take the main profile screenshot of the chat area
        screenshot_path = take_profile_screenshot(driver, short_name, f"Chat conversation for {short_name}")
        
        if screenshot_path:
            print(f"Successfully captured chat screenshot for {short_name}")
            result = {
                'screenshot_taken': True, 
                'screenshot_path': screenshot_path,
                'profile_name': short_name,
                'captured_at': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        else:
            print(f"Failed to capture screenshot for {short_name}")
            result = {'screenshot_taken': False, 'reason': 'Screenshot capture failed'}
        
        # Close the chat dialog
        try:
            driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
            time.sleep(1)
            print("Closed chat dialog")
        except:
            try:
                # Try clicking outside to close
                main_content = driver.find_element(By.XPATH, "//div[@role='main']")
                main_content.click()
                time.sleep(1)
            except:
                pass
        
        return result
        
    except Exception as e:
        print(f"Failed to get chat screenshot for {name}: {e}")
        try:
            driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
        except:
            pass
        return {'screenshot_taken': False, 'reason': f'Error: {str(e)[:50]}'}

def check_replies(driver, previous_sends, quick_check=False):
    """Check for replies to previous messages - returns screenshot results instead of text"""
    screenshot_results = []
    
    try:
        # Limit to recent messages for quick checks
        contacts_to_check = previous_sends[-10:] if quick_check else previous_sends
        
        print(f"Checking {len(contacts_to_check)} contacts for screenshots...")
        
        for i, contact in enumerate(contacts_to_check, 1):
            try:
                # Handle different data types that might be passed
                if isinstance(contact, dict):
                    name = contact.get('name', 'Unknown')
                    link = contact.get('link', '')
                elif isinstance(contact, str):
                    # If contact is just a string (likely a URL), skip it
                    print(f"Skipping contact {i}: Invalid data format (string)")
                    continue
                else:
                    print(f"Skipping contact {i}: Invalid data format ({type(contact)})")
                    continue
                
                if not link:
                    print(f"Skipping contact {i}: No link available")
                    continue
                
                print(f"Checking contact {i}/{len(contacts_to_check)}: {name}")
                
                # Get screenshot of chat content
                result = get_entire_chat_content(driver, link, name)
                
                if result.get('screenshot_taken'):
                    screenshot_results.append(result)
                    print(f"Screenshot captured for {name}")
                else:
                    print(f"Failed to capture screenshot for {name}: {result.get('reason', 'Unknown error')}")
                
                # Small delay between contacts
                time.sleep(2)
                
            except Exception as e:
                print(f"Error checking contact {i}: {e}")
                continue
        
        print(f"Screenshot check completed. Captured {len(screenshot_results)} screenshots.")
        return screenshot_results
        
    except Exception as e:
        print(f"Error in check_replies: {e}")
        return screenshot_results