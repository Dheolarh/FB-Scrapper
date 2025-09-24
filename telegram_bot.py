import os
import time
import zipfile
import asyncio
from datetime import datetime
from telegram import Bot, Update, InputMediaPhoto
from telegram.ext import Application, CommandHandler, ContextTypes
import logging

# Configure logging with explicit stdout
import sys
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    stream=sys.stdout,
    force=True
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

class FBScrapeTelegramBot:
    def __init__(self, bot_token, chat_id):
        """
        Initialize Telegram bot for FB scrape notifications
        
        Args:
            bot_token (str): Telegram bot token from @BotFather
            chat_id (str): Telegram chat ID where messages will be sent
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.bot = Bot(token=bot_token)
        self.application = Application.builder().token(bot_token).build()
        self.setup_handlers()
        
        # Directories
        self.profile_screenshots_dir = "profile_screenshots"
        self.zip_archive_dir = "telegram_archives"
        
        # Create directories if they don't exist
        os.makedirs(self.zip_archive_dir, exist_ok=True)
    
    def setup_handlers(self):
        """Setup command handlers for the bot"""
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("status", self.status_command))
        self.application.add_handler(CommandHandler("replies", self.replies_scan_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        await update.message.reply_text(
            "Bot Started!\n\n"
            "Available commands:\n"
            "/status - Check bot status\n"
            "/replies - Send existing screenshots from folder\n"
            "/help - Show this help message"
        )
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command"""
        profile_count = len([f for f in os.listdir(self.profile_screenshots_dir) 
                            if f.endswith('.png')]) if os.path.exists(self.profile_screenshots_dir) else 0
        
        status_msg = (
            f"**FB Scrape Status**\n\n"
            f"Profile Screenshots: {profile_count}\n"
            f"Last Update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        
        await update.message.reply_text(status_msg, parse_mode='Markdown')
    
    async def replies_scan_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /replies command - send existing screenshots from folder"""
        print(f"[DEBUG] replies_scan_command called")
        print(f"[DEBUG] Checking for screenshots in: {self.profile_screenshots_dir}")
        sys.stdout.flush()
        
        if not os.path.exists(self.profile_screenshots_dir):
            print(f"[ERROR] Directory doesn't exist: {self.profile_screenshots_dir}")
            sys.stdout.flush()
            await update.message.reply_text("No screenshots folder found!")
            return
        
        try:
            screenshots = [f for f in os.listdir(self.profile_screenshots_dir) if f.endswith('.png')]
            print(f"[DEBUG] Found {len(screenshots)} .png files: {screenshots}")
            sys.stdout.flush()
            
            if not screenshots:
                print("[DEBUG] No screenshots found")
                sys.stdout.flush()
                await update.message.reply_text(
                    "**No screenshots available yet**\n"
                )
                return
            
            print(f"[DEBUG] Sending reply about {len(screenshots)} screenshots")
            sys.stdout.flush()
            await update.message.reply_text(f"Found {len(screenshots)} existing screenshots. Sending...")
            print(f"[DEBUG] About to send {len(screenshots)} screenshots to Telegram")
            sys.stdout.flush()
            
            # Send screenshots in batches of 10 (Telegram media group limit)
            for i in range(0, len(screenshots), 10):
                batch = screenshots[i:i+10]
                batch_num = (i // 10) + 1
                total_batches = ((len(screenshots) - 1) // 10) + 1
                
                print(f"[DEBUG] Sending batch {batch_num}/{total_batches} with {len(batch)} screenshots")
                sys.stdout.flush()
                
                try:
                    await self.send_screenshot_batch(batch, f"Screenshots Batch {batch_num}/{total_batches}")
                    print(f"[SUCCESS] Successfully sent batch {batch_num}")
                    sys.stdout.flush()
                    await asyncio.sleep(2)  # Delay between batches to avoid rate limits
                except Exception as batch_error:
                    print(f"[ERROR] Failed to send batch {batch_num}: {batch_error}")
                    sys.stdout.flush()
                    await update.message.reply_text(f"Failed to send batch {batch_num}: {str(batch_error)[:100]}")
                    
        except Exception as e:
            print(f"[ERROR] Error in replies_scan_command: {e}")
            sys.stdout.flush()
            import traceback
            traceback.print_exc()
            await update.message.reply_text(f"Error accessing screenshots: {str(e)[:100]}")
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = (
            "**FB Scrape Bot Help**\n\n"
            "**Commands:**\n"
            "/start - Initialize bot\n"
            "/status - Show current statistics\n"
            "/replies - Send existing screenshots from folder\n"
            "/help - Show this help\n\n"
            "**Automatic Features:**\n"
            "• Sends batch screenshots (20 profiles)\n"
            "• Updates screenshots for last batch\n"
            "• Creates daily ZIP archives\n"
            "• Real-time notifications"
        )
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def send_message(self, message):
        """Send a text message to the configured chat"""
        try:
            await self.bot.send_message(chat_id=self.chat_id, text=message, parse_mode='Markdown')
            logger.info(f"Message sent: {message[:50]}...")
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
    
    async def send_screenshot_batch(self, screenshot_files, batch_description="Screenshots"):
        """Send a batch of screenshots to Telegram with improved error handling"""
        print(f"[DEBUG] send_screenshot_batch called with {len(screenshot_files)} files")
        sys.stdout.flush()
        
        try:
            if not screenshot_files:
                print("[DEBUG] No screenshot files provided to send_screenshot_batch")
                sys.stdout.flush()
                return
            
            print(f"[DEBUG] Sending batch: {batch_description} with {len(screenshot_files)} files")
            sys.stdout.flush()
            
            # Send batch info message
            print("[DEBUG] Sending batch info message...")
            sys.stdout.flush()
            await self.send_message(f"**{batch_description}** ({len(screenshot_files)} images)")
            print("[DEBUG] Batch info message sent")
            sys.stdout.flush()
            
            # Prepare media group
            print("[DEBUG] Preparing media group...")
            sys.stdout.flush()
            media_group = []
            file_handles = []
            
            try:
                for i, screenshot_file in enumerate(screenshot_files):
                    file_path = os.path.join(self.profile_screenshots_dir, screenshot_file)
                    print(f"[DEBUG] File {i+1}/{len(screenshot_files)}: Checking {file_path}")
                    sys.stdout.flush()
                    
                    if os.path.exists(file_path):
                        print(f"[DEBUG] File exists: {screenshot_file}")
                        sys.stdout.flush()
                        profile_name = screenshot_file.replace('.png', '').replace('_', ' ')
                        
                        try:
                            print(f"[DEBUG] Opening file: {screenshot_file}")
                            sys.stdout.flush()
                            f = open(file_path, 'rb')
                            file_handles.append(f)
                            media_group.append(InputMediaPhoto(
                                media=f, 
                                caption=f"{profile_name}"
                            ))
                            print(f"[DEBUG] Successfully added {screenshot_file} to media group")
                            sys.stdout.flush()
                        except Exception as file_error:
                            print(f"[ERROR] Error opening file {screenshot_file}: {file_error}")
                            sys.stdout.flush()
                            continue
                    else:
                        print(f"[ERROR] File not found: {file_path}")
                        sys.stdout.flush()
                        
                print(f"[DEBUG] Media group prepared with {len(media_group)} items")
                sys.stdout.flush()
                
                if media_group:
                    try:
                        print("[DEBUG] Sending media group to Telegram...")
                        sys.stdout.flush()
                        await self.bot.send_media_group(chat_id=self.chat_id, media=media_group)
                        print(f"[SUCCESS] Successfully sent media group with {len(media_group)} images")
                        sys.stdout.flush()
                        logger.info(f"Sent batch of {len(screenshot_files)} screenshots")
                    except Exception as send_error:
                        print(f"[ERROR] Failed to send media group: {send_error}")
                        sys.stdout.flush()
                        import traceback
                        traceback.print_exc()
                        # Try sending individually as fallback
                        print("[DEBUG] Attempting to send screenshots individually...")
                        sys.stdout.flush()
                        await self.send_screenshots_individually(screenshot_files)
                else:
                    print("[ERROR] No valid screenshots to send")
                    sys.stdout.flush()
                    await self.send_message("No valid screenshot files found in batch")
                    
            finally:
                # Always close file handles
                print(f"[DEBUG] Closing {len(file_handles)} file handles...")
                sys.stdout.flush()
                for i, f in enumerate(file_handles):
                    try:
                        f.close()
                        print(f"[DEBUG] Closed file handle {i+1}")
                        sys.stdout.flush()
                    except Exception as close_error:
                        print(f"[ERROR] Error closing file handle {i+1}: {close_error}")
                        sys.stdout.flush()
                
        except Exception as e:
            print(f"[ERROR] Critical error in send_screenshot_batch: {e}")
            sys.stdout.flush()
            import traceback
            traceback.print_exc()
            logger.error(f"Failed to send screenshot batch: {e}")
            await self.send_message(f"Failed to send screenshots: {str(e)[:100]}")

    async def send_screenshots_individually(self, screenshot_files):
        """Fallback method to send screenshots one by one"""
        try:
            for screenshot_file in screenshot_files:
                file_path = os.path.join(self.profile_screenshots_dir, screenshot_file)
                if os.path.exists(file_path):
                    profile_name = screenshot_file.replace('.png', '').replace('_', ' ')
                    try:
                        with open(file_path, 'rb') as f:
                            await self.bot.send_photo(
                                chat_id=self.chat_id,
                                photo=f,
                                caption=f"{profile_name}"
                            )
                        print(f"Sent individual screenshot: {screenshot_file}")
                        await asyncio.sleep(1)  # Rate limiting
                    except Exception as e:
                        print(f"Failed to send individual screenshot {screenshot_file}: {e}")
        except Exception as e:
            print(f"Error in send_screenshots_individually: {e}")
    
    async def send_zip_archive(self, zip_file_path, description="Archive"):
        """Send a ZIP file to Telegram"""
        try:
            if not os.path.exists(zip_file_path):
                logger.error(f"ZIP file not found: {zip_file_path}")
                return
            
            file_size_mb = os.path.getsize(zip_file_path) / (1024 * 1024)
            
            await self.send_message(f"**{description}**\nSize: {file_size_mb:.1f} MB")
            
            with open(zip_file_path, 'rb') as zip_file:
                await self.bot.send_document(
                    chat_id=self.chat_id,
                    document=zip_file,
                    filename=os.path.basename(zip_file_path),
                    caption=f"{description}"
                )
            
            logger.info(f"Sent ZIP archive: {zip_file_path}")
            
        except Exception as e:
            logger.error(f"Failed to send ZIP archive: {e}")
            await self.send_message(f"Failed to send archive: {str(e)[:100]}")
    
    def create_zip_archive(self, screenshot_files, archive_name):
        """Create a ZIP archive of screenshots"""
        try:
            zip_path = os.path.join(self.zip_archive_dir, f"{archive_name}.zip")
            
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for screenshot_file in screenshot_files:
                    file_path = os.path.join(self.profile_screenshots_dir, screenshot_file)
                    if os.path.exists(file_path):
                        # Add file to ZIP with just the filename (no path)
                        zip_file.write(file_path, screenshot_file)
            
            logger.info(f"Created ZIP archive: {zip_path}")
            return zip_path
            
        except Exception as e:
            logger.error(f"Failed to create ZIP archive: {e}")
            return None
    
    async def handle_batch_complete(self, batch_number, profile_names, is_last_batch=False, is_daily_complete=False):
        """
        Handle batch completion notifications
        
        Args:
            batch_number (int): Current batch number
            profile_names (list): List of profile names in this batch
            is_last_batch (bool): Whether this is the last batch of the session
            is_daily_complete (bool): Whether this is the end of daily 100 messages
        """
        try:
            # Get current screenshots for this batch
            batch_screenshots = []
            for profile in profile_names:
                # Clean profile name to match filename format
                clean_name = "".join(c for c in profile if c.isalnum() or c in (' ', '-', '_')).rstrip()
                clean_name = clean_name.replace(' ', '_')
                screenshot_file = f"{clean_name}.png"
                
                if os.path.exists(os.path.join(self.profile_screenshots_dir, screenshot_file)):
                    batch_screenshots.append(screenshot_file)
            
            if is_daily_complete:
                # End of day - send all 100 screenshots as ZIP
                await self.send_message("**Daily Goal Complete!** (100 messages sent)")
                
                all_screenshots = [f for f in os.listdir(self.profile_screenshots_dir) if f.endswith('.png')]
                
                if all_screenshots:
                    # Create ZIP archive
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    archive_name = f"daily_replies_{timestamp}"
                    zip_path = self.create_zip_archive(all_screenshots, archive_name)
                    
                    if zip_path:
                        await self.send_zip_archive(zip_path, f"Daily Replies Archive ({len(all_screenshots)} screenshots)")
                    else:
                        # Fallback: send screenshots in batches
                        await self.send_message("ZIP creation failed, sending screenshots individually...")
                        for i in range(0, len(all_screenshots), 20):
                            batch = all_screenshots[i:i+20]
                            await self.send_screenshot_batch(batch, f"Daily Archive Batch {i//20 + 1}")
                
            elif is_last_batch:
                # Last batch of current session - update and send screenshots
                await self.send_message(f"**Batch {batch_number} Complete** - Updating screenshots...")
                
                if batch_screenshots:
                    await self.send_screenshot_batch(batch_screenshots, f"Updated Batch {batch_number} Screenshots")
                else:
                    await self.send_message(f"No screenshots found for batch {batch_number}")
                    
            else:
                # Regular batch completion
                await self.send_message(f"**Batch {batch_number} Complete** ({len(profile_names)} profiles)")
                
                if batch_screenshots:
                    await self.send_screenshot_batch(batch_screenshots, f"Batch {batch_number} Screenshots")
                else:
                    await self.send_message(f"No screenshots available yet for batch {batch_number}")
            
        except Exception as e:
            logger.error(f"Error handling batch completion: {e}")
            await self.send_message(f"Error processing batch {batch_number}: {str(e)[:100]}")
    
    async def start_bot(self):
        """Start the Telegram bot"""
        try:
            await self.application.initialize()
            await self.application.start()
            
            # Send startup message
            await self.send_message("**FB Scrape Bot Started**\n\nReady to monitor screenshots and send notifications!")
            
            logger.info("Telegram bot started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start bot: {e}")
    
    async def stop_bot(self):
        """Stop the Telegram bot"""
        try:
            await self.send_message("**FB Scrape Bot Stopped**")
            await self.application.stop()
            await self.application.shutdown()
            logger.info("Telegram bot stopped")
            
        except Exception as e:
            logger.error(f"Error stopping bot: {e}")

# Configuration
def create_bot_instance():
    """
    Create bot instance with your configuration
    
    To use this bot:
    1. Create a bot with @BotFather on Telegram
    2. Get your bot token
    3. Get your chat ID (send a message to @userinfobot)
    4. Update config.py with your values
    """
    
    try:
        from config import BOT_TOKEN, CHAT_ID
        
        if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE" or CHAT_ID == "YOUR_CHAT_ID_HERE":
            print("Please configure your bot token and chat ID in config.py")
            return None
        
        return FBScrapeTelegramBot(BOT_TOKEN, CHAT_ID)
        
    except ImportError:
        print("config.py not found. Please create it with your Telegram bot credentials.")
        return None
    except Exception as e:
        print(f"Error loading Telegram bot config: {e}")
        return None

# Example usage functions
async def notify_batch_complete(bot, batch_num, profiles, is_last=False, is_daily=False):
    """Helper function to notify about batch completion"""
    if bot:
        await bot.handle_batch_complete(batch_num, profiles, is_last, is_daily)

async def send_startup_notification(bot):
    """Send notification when scraping starts"""
    if bot:
        await bot.send_message("**FB Scraping Started**\n\nBeginning message sending and screenshot monitoring...")

async def send_error_notification(bot, error_msg):
    """Send error notifications"""
    if bot:
        await bot.send_message(f"**Error Occurred**\n\n{error_msg[:200]}...")

if __name__ == "__main__":
    # Enable debug mode
    import sys
    print("=" * 50)
    print("TELEGRAM BOT DEBUG MODE")
    print("=" * 50)
    print(f"Python version: {sys.version}")
    print(f"Current directory: {os.getcwd()}")
    print(f"Available files: {os.listdir('.')}")
    
    # Check for screenshots directory
    screenshots_dir = "profile_screenshots"
    if os.path.exists(screenshots_dir):
        screenshots = [f for f in os.listdir(screenshots_dir) if f.endswith('.png')]
        print(f"Screenshots directory exists: {len(screenshots)} .png files found")
        if screenshots:
            print(f"First few screenshots: {screenshots[:5]}")
    else:
        print(f"Screenshots directory '{screenshots_dir}' does not exist!")
    
    print("=" * 50)
    
    # Test the bot
    async def test_bot():
        print("\n[DEBUG] Starting bot creation...")
        bot = create_bot_instance()
        
        if bot:
            print(f"[DEBUG] Bot created successfully with chat_id: {bot.chat_id}")
            print("[DEBUG] Starting bot application...")
            
            try:
                await bot.start_bot()
                print("[DEBUG] Bot started successfully")
            except Exception as e:
                print(f"[DEBUG] Failed to start bot: {e}")
                return
            
            print("\n[DEBUG] Testing /replies command...")
            
            # Create a proper mock update and context for testing replies command
            class MockMessage:
                async def reply_text(self, text, parse_mode=None):
                    print(f"[MOCK REPLY]: {text}")
            
            class MockUpdate:
                def __init__(self, chat_id):
                    self.message = MockMessage()
                    self.effective_chat = MockChat(chat_id)
            
            class MockChat:
                def __init__(self, chat_id):
                    self.id = chat_id
            
            class MockContext:
                pass
            
            # Create mock objects with proper chat ID
            mock_update = MockUpdate(bot.chat_id)
            mock_context = MockContext()
            
            try:
                print("[DEBUG] Calling replies_scan_command...")
                # Test the replies command directly
                await bot.replies_scan_command(mock_update, mock_context)
                print("[DEBUG] replies_scan_command completed")
            except Exception as e:
                print(f"[DEBUG] Test error: {e}")
                import traceback
                traceback.print_exc()
            
            # Keep bot running for manual testing
            print("\n[DEBUG] Bot running... Send /replies command in Telegram to test, or press Ctrl+C to stop")
            try:
                while True:
                    await asyncio.sleep(1)
            except KeyboardInterrupt:
                print("\n[DEBUG] Stopping bot...")
            finally:
                try:
                    await bot.stop_bot()
                    print("[DEBUG] Bot stopped successfully")
                except Exception as e:
                    print(f"[DEBUG] Error stopping bot: {e}")
        else:
            print("[DEBUG] Bot configuration incomplete! Please check your config.py file.")
    
    # Run test
    print("\n[DEBUG] Running asyncio.run(test_bot())...")
    try:
        asyncio.run(test_bot())
    except Exception as e:
        print(f"[DEBUG] Fatal error: {e}")
        import traceback
        traceback.print_exc()