import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def extract_short_name(full_name):
    """Extract first 1-2 names from a full name and clean for ChromeDriver compatibility."""
    if not full_name:
        return "Friend"
    
    # Clean the name to remove non-BMP characters that ChromeDriver can't handle
    cleaned_name = ''.join(char for char in str(full_name) if ord(char) <= 0xFFFF)
    
    # Split into words
    words = cleaned_name.strip().split()
    
    # Filter out empty strings and common prefixes
    filtered_words = [word for word in words if word and len(word) > 1]
    
    if len(filtered_words) == 0:
        return "Friend"
    elif len(filtered_words) == 1:
        return filtered_words[0]
    else:
        # Return first two names
        return " ".join(filtered_words[:2])

def get_message_template():
    """Get message template from config file"""
    try:
        from config import MESSAGE_TEMPLATE
        return MESSAGE_TEMPLATE
    except ImportError:
        # Fallback message if config is not available
        return """Grüß Sie, lt. Google suchts ihr noch einen Koch👨‍🍳. Ist das noch aktuell? Würde gerne einen Lebenslauf vom Kollegen senden.
Schöne Grüße vom {name}, Peter 🙂."""

def send_message(driver, link, name, message_template):
    driver.get(link)
    time.sleep(5)  # Wait for page load

    # Extract short name (1-2 words)
    short_name = extract_short_name(name)

    # Find Message button - look for more specific selectors first
    message_button = None
    selectors = [
        "//div[@aria-label='Message']",
        "//a[@aria-label='Message']", 
        "//button[@aria-label='Message']",
        "//span[contains(text(), 'Message')]/ancestor::div[@role='button']",
        "//a[contains(text(), 'Message')]",
        "//button[contains(text(), 'Message')]",
    ]
    for selector in selectors:
        try:
            message_button = WebDriverWait(driver, 8).until(
                EC.element_to_be_clickable((By.XPATH, selector))
            )
            print(f"Found Message button with selector: {selector}")
            break
        except:
            continue

    if not message_button:
        print(f"Skipping {short_name} - No Message button available (page may not allow messaging)")
        return False

    message_button.click()
    print(f"Clicked Message button, waiting 5 seconds for popup...")
    time.sleep(5)  # Reduced from 10 to 5 seconds

    # Look specifically for the message popup input - avoid comment boxes
    try:
        # Wait for the popup/modal to appear first
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//div[@role='dialog' or contains(@class, 'x1n2onr6') or @data-testid='messenger-modal']"))
        )
        print("Message popup detected")
        
        # Now look for input field ONLY within the popup/dialog context
        popup_selectors = [
            "//div[@role='dialog']//div[@contenteditable='true' and @aria-label and not(ancestor::*[contains(@data-testid, 'comment')])]",  # Dialog message input
            "//div[contains(@class, 'x1n2onr6')]//div[@contenteditable='true' and contains(@aria-label, 'message')]",  # Messenger popup with message aria-label
            "//div[@role='dialog']//div[@role='textbox']",  # Dialog textbox
            "//div[@aria-describedby and @contenteditable='true' and not(ancestor::*[contains(@class, 'comment')])]",  # Input with description, not comment
            "//div[contains(@data-testid, 'messenger')]//div[@contenteditable='true']",  # Messenger component
        ]
        
        message_input = None
        used_input_selector = None
        for selector in popup_selectors:
            try:
                message_input = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, selector))
                )
                used_input_selector = selector
                print(f"Found message input with selector: {selector}")
                break
            except:
                continue
        
        if not message_input:
            print(f"Message input not found in popup for {short_name}")
            return False

        # Click to focus the input first
        message_input.click()
        time.sleep(1)
        
        # Prepare the message with proper encoding
        message_text = message_template.format(name=short_name)
        
        # Try to send message with emojis using JavaScript first
        try:
            # Method 1: Simulate proper user input with all necessary events
            driver.execute_script("""
                const input = arguments[0];
                const text = arguments[1];
                
                // Focus the input
                input.focus();
                
                // Clear existing content
                input.textContent = '';
                input.innerHTML = '';
                
                // Create and dispatch input events to simulate typing
                const inputEvent = new InputEvent('input', {
                    bubbles: true,
                    cancelable: true,
                    inputType: 'insertText',
                    data: text
                });
                
                // Set the content
                input.textContent = text;
                
                // Trigger all the events Facebook expects
                input.dispatchEvent(new Event('focus', { bubbles: true }));
                input.dispatchEvent(inputEvent);
                input.dispatchEvent(new Event('input', { bubbles: true }));
                input.dispatchEvent(new Event('keyup', { bubbles: true }));
                input.dispatchEvent(new Event('change', { bubbles: true }));
                
                // Make sure Facebook detects the input
                if (input._valueTracker) {
                    input._valueTracker.setValue('');
                }
            """, message_input, message_text)
            print(f"Message with emojis set using JavaScript (Method 1)")
            time.sleep(2)  # Give Facebook time to process the events
        except Exception as e:
            try:
                # Method 2: Character by character simulation
                driver.execute_script("""
                    const input = arguments[0];
                    const text = arguments[1];
                    
                    input.focus();
                    input.textContent = '';
                    
                    // Simulate typing character by character
                    for (let i = 0; i < text.length; i++) {
                        input.textContent = text.substring(0, i + 1);
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                    }
                    
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                """, message_input, message_text)
                print(f"Message with emojis set using JavaScript (Method 2)")
                time.sleep(2)
            except Exception as e2:
                try:
                    # Method 3: Use clipboard approach
                    driver.execute_script("""
                        const input = arguments[0];
                        const text = arguments[1];
                        
                        input.focus();
                        
                        // Try to use execCommand if available
                        if (document.execCommand) {
                            document.execCommand('selectAll');
                            document.execCommand('delete');
                            document.execCommand('insertText', false, text);
                        } else {
                            input.textContent = text;
                            input.dispatchEvent(new Event('input', { bubbles: true }));
                        }
                    """, message_input, message_text)
                    print(f"Message with emojis set using JavaScript (Method 3)")
                    time.sleep(2)
                except Exception as e3:
                    print(f"All JavaScript methods failed, using send_keys")
                    # Fallback: Use send_keys with cleaned message
                    cleaned_message = ''.join(char for char in message_text if ord(char) <= 0xFFFF)
                    
                    # Clear and type the message normally
                    message_input.clear()
                    message_input.send_keys(cleaned_message)
                    print(f"Using send_keys with cleaned message: {cleaned_message}")
                    time.sleep(1)
        
        time.sleep(1)  # Wait for input to register

        # Find send button in the popup context - look for button adjacent to input
        # The send button is typically right next to the message input, OUTSIDE the input container
        # Avoid emoji/sticker buttons that are INSIDE the input
        send_selectors = [
            # Look for send button OUTSIDE the input container (not descendant of input)
            "//div[@role='dialog']//div[@contenteditable='true']/ancestor::div[1]/following-sibling::*//*[@role='button' and not(ancestor::*[@contenteditable='true'])]",
            "//div[@role='dialog']//div[@contenteditable='true']/ancestor::div[2]/following-sibling::*//*[@role='button']",
            "//div[@role='dialog']//div[@contenteditable='true']/parent::*/following-sibling::*//button",
            "//div[@role='dialog']//div[@contenteditable='true']/parent::*/parent::*/following-sibling::*//*[@role='button']",
            
            # Specific send button patterns - exclude emoji buttons
            "//div[@role='dialog']//button[contains(@aria-label, 'Send') and not(contains(@aria-label, 'emoji')) and not(contains(@aria-label, 'sticker'))]",
            "//div[@role='dialog']//div[@role='button' and contains(@aria-label, 'Send') and not(contains(@aria-label, 'emoji'))]",
            
            # SVG send button patterns (from your earlier finding) - but outside input
            "//div[@role='dialog']//span/div/svg[not(ancestor::*[@contenteditable='true'])]/parent::div/parent::span",
            "//div[@role='dialog']//div/div/span/div/svg[not(ancestor::*[@contenteditable='true'])]/parent::*/parent::*",
            
            # Look for clickable elements that are siblings to input container, not children
            "//div[@role='dialog']//div[contains(@class, 'x1i10hfl') and not(ancestor::*[@contenteditable='true'])]",
            "//div[@role='dialog']//span[contains(@class, 'x1i10hfl') and not(ancestor::*[@contenteditable='true'])]",
            
            # Generic patterns but exclude anything inside contenteditable
            "//div[@role='dialog']//svg[not(ancestor::*[@contenteditable='true'])]/ancestor::*[contains(@class, 'x1i10hfl')][1]",
        ]
        
        send_button = None
        for selector in send_selectors:
            try:
                # Find all potential buttons with this selector
                potential_buttons = driver.find_elements(By.XPATH, selector)
                for button in potential_buttons:
                    # Skip if it's inside contenteditable (emoji button)
                    try:
                        button.find_element(By.XPATH, "./ancestor::*[@contenteditable='true']")
                        continue  # Skip this button - it's inside input area
                    except:
                        pass  # Good - not inside contenteditable
                    
                    # Skip if it has emoji/sticker related attributes
                    aria_label = button.get_attribute('aria-label') or ''
                    title = button.get_attribute('title') or ''
                    if any(word in aria_label.lower() or word in title.lower() 
                          for word in ['emoji', 'sticker', 'gif', 'attachment']):
                        continue
                    
                    # Check if element is actually interactable
                    if button.is_displayed() and button.is_enabled():
                        # Scroll element into view to ensure it's interactable
                        driver.execute_script("arguments[0].scrollIntoView({behavior: 'instant', block: 'center'});", button)
                        time.sleep(0.5)  # Small wait after scroll
                        send_button = button
                        print(f"Found Send button with selector: {selector}")
                        break
                
                if send_button:
                    break
            except:
                continue

        if send_button:
            try:
                # Try multiple click methods
                # Method 1: Regular click
                send_button.click()
                time.sleep(1)
                print(f"Message sent to {short_name}")
                return True
            except Exception as e1:
                try:
                    # Method 2: JavaScript click
                    driver.execute_script("arguments[0].click();", send_button)
                    time.sleep(1)
                    print(f"Message sent to {short_name} (JavaScript click)")
                    return True
                except Exception as e2:
                    try:
                        # Method 3: Action chains click
                        ActionChains(driver).move_to_element(send_button).click().perform()
                        time.sleep(1)
                        print(f"Message sent to {short_name} (ActionChains click)")
                        return True
                    except Exception as e3:
                        print(f"All click methods failed for {short_name}: {e1}, {e2}, {e3}")
        else:
            # Fallback: try Enter key since message input is focused
            print(f"Send button not found for {short_name}, trying Enter key...")
            try:
                message_input.send_keys(Keys.ENTER)
                time.sleep(1)
                print(f"Message sent to {short_name} using Enter key")
                return True
            except Exception as e:
                print(f"Enter key fallback failed for {short_name}: {e}")
                return False
            
    except Exception as e:
        print(f"Failed to send message to {short_name}: {e}")
        return False