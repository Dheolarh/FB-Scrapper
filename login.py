import pickle
import time
import tkinter as tk
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common import exceptions
from webdriver_manager.chrome import ChromeDriverManager

home = 'https://www.facebook.com/'

def init_driver():
    from config import HEADLESS_MODE
    options = webdriver.ChromeOptions()
    options.add_argument('--no-sandbox')
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument('--disable-blink-features=AutomationControlled')
    if HEADLESS_MODE:
        options.add_argument('--headless')
        options.add_argument('--window-size=1920,1080')
    else:
        options.add_argument('--start-maximized')
    try:
        # Use webdriver-manager to automatically download and manage ChromeDriver
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        try:
            driver.maximize_window()
        except Exception:
            pass
        return driver
    except Exception as e:
        print('Failed to start Chrome WebDriver:', e)
        print('Make sure Chrome and chromedriver are installed and in PATH.')
        raise

def find(driver, by, attribute, value, timeout=10):
    try:
        el = WebDriverWait(driver, timeout).until(
            lambda d: driver.find_element(By.XPATH, f'//{by}[@{attribute}="{value}"]')
        )
        return el
    except exceptions.TimeoutException:
        return False

def check_before_login_cookies(driver):
    el = find(driver, 'button', 'class', '_42ft _4jy0 _9xo7 _4jy3 _4jy1 selected _51sy')
    if not el:
        return False
    el.click()
    return True

def login(driver, email, password):
    check_before_login_cookies(driver)
    email_element = find(driver, 'input', 'name', 'email')
    if email_element:
        email_element.send_keys(email)
    password_element = find(driver, 'input', 'name', 'pass')
    if password_element:
        password_element.send_keys(password)
    login_button = find(driver, 'button', 'name', 'login')
    if login_button:
        login_button.click()
    time.sleep(5)
    check_after_login_cookies(driver)
    return check_home(driver)

def check_after_login_cookies(driver):
    el = find(driver, 'div', 'class', 'l9j0dhe7 du4w35lb j83agx80 pfnyh3mw taijpn5t bp9cbjyn owycx6da btwxx1t3 kt9q3ron ak7q8e6j isp2s0ed ri5dt5u2 rt8b4zig n8ej3o3l agehan2d sk4xxmp2 rq0escxv d1544ag0 tw6a2znq s1i5eluu tv7at329')
    if el:
        el.click()

def check_home(driver):
    driver.get(home)
    time.sleep(3)
    if find(driver, 'a', 'aria-label', 'Home'):
        return True
    return False

def save_cookies(driver, filename):
    pickle.dump(driver.get_cookies(), open(filename, 'wb'))

def add_cookies(driver, filename):
    try:
        cookies = pickle.load(open(filename, 'rb'))
        for cookie in cookies:
            driver.add_cookie(cookie)
    except FileNotFoundError:
        pass

def show_login_confirmation():
    """Show GUI to confirm if user is logged in"""
    root = tk.Tk()
    root.title("Login Confirmation")
    root.geometry("400x200")
    root.resizable(False, False)
    
    # Center the window
    root.eval('tk::PlaceWindow . center')
    
    logged_in = None
    
    def on_yes():
        nonlocal logged_in
        logged_in = True
        root.destroy()
    
    def on_no():
        nonlocal logged_in
        logged_in = False
        root.destroy()
    
    # Main message
    label = tk.Label(root, text="Are you logged in to Facebook?", font=("Arial", 14))
    label.pack(pady=30)
    
    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=20)
    
    yes_btn = tk.Button(btn_frame, text="Yes, I'm logged in", command=on_yes, 
                       bg="#4CAF50", fg="white", font=("Arial", 12), padx=20, pady=10)
    yes_btn.pack(side="left", padx=10)
    
    no_btn = tk.Button(btn_frame, text="No, not logged in", command=on_no,
                      bg="#f44336", fg="white", font=("Arial", 12), padx=20, pady=10)
    no_btn.pack(side="left", padx=10)
    
    root.mainloop()
    return logged_in

def show_restart_countdown():
    """Show restart countdown window"""
    root = tk.Tk()
    root.title("Account Issues - System Restart")
    root.geometry("500x250")
    root.resizable(False, False)
    
    # Center the window
    root.eval('tk::PlaceWindow . center')
    
    # Main message
    title_label = tk.Label(root, text="Account Login Issues", font=("Arial", 16, "bold"), fg="red")
    title_label.pack(pady=20)
    
    msg_label = tk.Label(root, text="Please solve your Facebook account issues.", font=("Arial", 12))
    msg_label.pack(pady=10)
    
    # Countdown label
    countdown_label = tk.Label(root, text="System will restart in 10:00 minutes", 
                              font=("Arial", 14, "bold"), fg="orange")
    countdown_label.pack(pady=20)
    
    # Progress bar or additional info
    info_label = tk.Label(root, text="• Check if account is suspended\n• Verify login credentials\n• Clear browser cache if needed", 
                         font=("Arial", 10), justify="left")
    info_label.pack(pady=10)
    
    # Countdown timer
    countdown_seconds = 10 * 60  # 10 minutes
    
    def update_countdown():
        nonlocal countdown_seconds
        if countdown_seconds > 0:
            minutes = countdown_seconds // 60
            seconds = countdown_seconds % 60
            countdown_label.config(text=f"System will restart in {minutes:02d}:{seconds:02d} minutes")
            countdown_seconds -= 1
            root.after(1000, update_countdown)  # Update every second
        else:
            root.destroy()
    
    update_countdown()
    root.mainloop()

def ensure_logged_in(driver, cookie_file):
    """Ensure we are logged in using GUI confirmation."""
    driver.get(home)
    # Try with existing cookies first
    add_cookies(driver, cookie_file)
    driver.get(home)
    if check_home(driver):
        return True

    # Show login confirmation GUI
    print("Opening login confirmation dialog...")
    logged_in = show_login_confirmation()
    
    if logged_in:
        # User confirmed they're logged in, check again
        driver.get(home)
        if check_home(driver):
            save_cookies(driver, cookie_file)
            print("Login confirmed and cookies saved!")
            return True
        else:
            print("Login verification failed despite confirmation")
            return False
    else:
        print("User indicated not logged in. Starting restart countdown...")
        show_restart_countdown()
        print("Restarting system...")
        return False