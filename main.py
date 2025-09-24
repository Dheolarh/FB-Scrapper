import time
import pandas as pd
import random
import os
import openpyxl
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from login import init_driver, ensure_logged_in, home
from messenger import get_message_template, send_message, extract_short_name
from replies import check_replies, add_unique_replies
from telegram_bot import create_bot_instance, notify_batch_complete, send_startup_notification, send_error_notification

def prepare_processing_file(full_csv_path, processing_csv_path, processed_csv_path, batch_size=100):
    """Prepare processing.csv with next 100 unprocessed URLs."""
    try:
        processed_df = pd.read_csv(processed_csv_path)
        processed_links = set(processed_df['link'].tolist())
    except FileNotFoundError:
        processed_links = set()

    full_df = pd.read_csv(full_csv_path, header=None)
    # Skip the first row if it's not a valid URL (header-like)
    if not full_df.empty and not str(full_df.iloc[0, 0]).startswith('http'):
        full_df = full_df.iloc[1:]
    
    # Filter out pages format URLs (facebook.com/pages/...)
    def is_valid_url(url):
        url_str = str(url)
        if not url_str.startswith('http'):
            return False
        if 'facebook.com/pages/' in url_str:
            return False  # Skip pages format URLs
        return True
    
    # Apply filters: not processed AND not pages format
    valid_urls = full_df[full_df[0].apply(is_valid_url)]
    unprocessed = valid_urls[~valid_urls[0].isin(processed_links)]
    next_batch = unprocessed.head(batch_size)
    next_batch.to_csv(processing_csv_path, index=False, header=False)
    
    print(f"Selected {len(next_batch)} URLs for processing (skipped pages format URLs)")
    return next_batch

def get_csv_path(csv_folder='csv'):
    """Find CSV in folder, or convert XLSX to CSV if needed. Use first non-empty file."""
    if not os.path.exists(csv_folder):
        raise FileNotFoundError(f"Folder '{csv_folder}' not found.")

    files = sorted(os.listdir(csv_folder))  # Sort to ensure consistent order
    candidates = [f for f in files if f.lower().endswith(('.csv', '.xlsx'))]

    for file in candidates:
        file_path = os.path.join(csv_folder, file)
        try:
            if file.lower().endswith('.csv'):
                df = pd.read_csv(file_path, header=None)
            else:  # .xlsx
                df = pd.read_excel(file_path, header=None)
            
            if not df.empty:
                if file.lower().endswith('.xlsx'):
                    csv_path = file_path.replace('.xlsx', '.csv')
                    df.to_csv(csv_path, index=False, header=False)
                    print(f"Converted {file_path} to {csv_path}")
                    return csv_path
                else:
                    return file_path
        except Exception as e:
            print(f"Error reading {file}: {e}")
            continue

    raise FileNotFoundError("No valid non-empty CSV or XLSX file found in the folder.")

def countdown_with_reply_check(driver, log_data, all_replies, wait_minutes):
    """Show countdown and check for replies during wait time"""
    total_seconds = wait_minutes * 60
    
    print(f"\nWaiting {wait_minutes} minutes before next message...")
    print("Checking for replies during wait time...\n")
    
    # Check for replies every minute during countdown
    for minute in range(wait_minutes, 0, -1):
        for second in range(60, 0, -1):
            # Show countdown
            print(f"\rNext message in: {minute-1:02d}:{second:02d} | Replies found: {len(all_replies)}", end="", flush=True)
            time.sleep(1)
        
        # Check for replies every minute (quick check)
        if log_data and minute > 1:  # Skip reply check in last minute
            print(f"\nQuick reply check... (minute {wait_minutes - minute + 1})")
            minute_replies = check_replies(driver, log_data, quick_check=True)
            if minute_replies:
                print(f"Found {len(minute_replies)} new replies!")
                all_replies = add_unique_replies(all_replies, minute_replies)
                # Save replies immediately
                pd.DataFrame(all_replies).to_csv('replies.csv', index=False)
            else:
                print("No new replies")

    print(f"\nWait complete! Total replies received: {len(all_replies)}\n")
    return all_replies

def run_scraping_workflow():
    """Run the scraping workflow synchronously"""
    cookie_file = "user1.pkl"
    csv_folder = 'csv'
    processing_csv = 'processing.csv'
    processed_csv = 'processed.csv'

    # Get the CSV path (convert XLSX if needed)
    full_csv = get_csv_path(csv_folder)

    # Prepare processing file with next 100
    processing_df = prepare_processing_file(full_csv, processing_csv, processed_csv, 100)
    links_names = processing_df[[0,1]].values.tolist()

    # Start browser first so manual login can be completed while GUI is visible
    driver = init_driver()
    driver.get(home)

    # Wait for manual login using GUI confirmation
    if not ensure_logged_in(driver, cookie_file):
        print("Login not completed. Exiting...")
        driver.quit()
        return None

    # Now ask for message template (GUI will be large and resizable)
    message_template = get_message_template()

    log_data = []
    all_replies = []

    batch_size = 20
    num_batches = 5

    for batch in range(num_batches):
        print(f"\nStarting batch {batch + 1}/{num_batches}")
        batch_start = batch * batch_size
        batch_end = batch_start + batch_size
        batch_links = links_names[batch_start:batch_end]
        
        # Get profile names for this batch
        batch_profile_names = [extract_short_name(name) for _, name in batch_links]

        for i, (link, name) in enumerate(batch_links):
            success = send_message(driver, link, name, message_template)
            short_name = extract_short_name(name)
            log_data.append({
                'link': link,
                'name': short_name,
                'message': message_template.format(name=short_name),
                'sent_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                'status': 'sent' if success else 'failed'
            })

            print(f"Message {len(log_data)}/100 processed")

            # Wait between messages (except for last message in batch)
            if i < len(batch_links) - 1:
                all_replies = countdown_with_reply_check(driver, log_data, all_replies, 6)

        # Batch complete - signal to Telegram bot
        is_last_batch = (batch == num_batches - 1)
        
        # Store batch completion info for Telegram bot
        batch_info = {
            'batch_number': batch + 1,
            'profile_names': batch_profile_names,
            'is_last_batch': is_last_batch,
            'is_daily_complete': is_last_batch
        }
        
        # Write batch info to a file that the Telegram bot can read
        with open('batch_status.txt', 'w') as f:
            f.write(f"batch_complete:{batch_info}")

        # Wait between batches (except for last batch)
        if batch < num_batches - 1:
            break_time = random.randint(20, 40)
            print(f"\nBatch {batch + 1} complete!")
            all_replies = countdown_with_reply_check(driver, log_data, all_replies, break_time)
        else:
            # Final batch - update screenshots for all profiles
            print(f"\nFinal batch complete! Updating screenshots for all 100 profiles...")
            
            if log_data:
                print("Getting updated screenshots for all sent messages...")
                final_screenshot_results = check_replies(driver, log_data, quick_check=False)
                print(f"Final screenshot update complete. Captured {len(final_screenshot_results)} screenshots.")

    # Save logs
    pd.DataFrame(log_data).to_csv('sends.csv', index=False)
    
    screenshot_summary = []
    for result in all_replies:
        if isinstance(result, dict) and result.get('screenshot_taken'):
            screenshot_summary.append(result)
    
    if screenshot_summary:
        pd.DataFrame(screenshot_summary).to_csv('screenshot_log.csv', index=False)

    # Mark processed
    processed_df = pd.read_csv(processed_csv) if pd.io.common.file_exists(processed_csv) else pd.DataFrame(columns=['link', 'name'])
    new_processed = pd.DataFrame(log_data)[['link', 'name']]
    updated_processed = pd.concat([processed_df, new_processed], ignore_index=True)
    updated_processed.to_csv(processed_csv, index=False)

    print(f"\nCampaign Complete!")
    print(f"Messages sent: {len([x for x in log_data if x['status'] == 'sent'])}/100")
    print(f"Screenshots captured: Check profile_screenshots folder")
    print(f"Logs saved: sends.csv, screenshot_log.csv, processed.csv")

    driver.quit()
    return log_data

async def run_telegram_bot(bot):
    """Run the Telegram bot in async mode"""
    try:
        await bot.start_bot()
        await send_startup_notification(bot)
        
        # Start polling for updates
        await bot.application.updater.start_polling(
            poll_interval=1.0,
            timeout=10,
            drop_pending_updates=True
        )
        
        print("Telegram bot is now active and polling for messages")
        print("Bot commands available: /start, /help, /status, /replies")
        
        # Keep the bot running
        while True:
            await asyncio.sleep(1)
            
    except Exception as e:
        print(f"Telegram bot error: {e}")
        await send_error_notification(bot, str(e))

def main_with_concurrent_telegram():
    """Main function with concurrent Telegram bot and scraping"""
    
    # Initialize Telegram bot
    telegram_bot = create_bot_instance()
    if not telegram_bot:
        print("Warning: Telegram bot not configured, running scraping only")
        return run_scraping_workflow()
    
    print("Starting application with concurrent Telegram bot and scraping...")
    
    # Create event loop for the current thread
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # Start Telegram bot in a separate thread
    def start_bot_thread():
        asyncio.run(run_telegram_bot(telegram_bot))
    
    bot_thread = threading.Thread(target=start_bot_thread, daemon=True)
    bot_thread.start()
    
    print("Telegram bot started in background thread")
    time.sleep(2)  # Give bot time to initialize
    
    try:
        # Run scraping workflow in main thread
        scraping_results = run_scraping_workflow()
        
        # Keep the main thread alive to let Telegram bot continue running
        if scraping_results:
            print("\nScraping complete! Telegram bot continues running...")
            print("Send /replies in Telegram to see screenshots, or Ctrl+C to exit")
            
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\nShutting down...")
        
    except KeyboardInterrupt:
        print("\nShutting down...")
    except Exception as e:
        print(f"Error in main workflow: {e}")
    finally:
        # Clean shutdown
        try:
            asyncio.run(telegram_bot.stop_bot())
        except:
            pass

def main():
    """Original main function without Telegram"""
    return run_scraping_workflow()

if __name__ == '__main__':
    # Check for --no-telegram flag to disable Telegram bot
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == '--no-telegram':
        print("Running without Telegram bot (--no-telegram flag used)")
        main()
    else:
        print("Running with concurrent Telegram bot (use --no-telegram to disable)")
        main_with_concurrent_telegram()