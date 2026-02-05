import discord
from discord.ext import commands
import logging
import json
import asyncio
from pathlib import Path

from utils.database import init_database

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

class GW2DiscordBot(commands.Bot):
    """Custom bot class for the GW2 Discord Bot."""
    
    def __init__(self, config: dict):
        # Setup intents
        intents = discord.Intents.default()
        intents.message_content = True
        intents.messages = True
        intents.guilds = True
        intents.members = True
        
        super().__init__(
            command_prefix='!',  # Fallback prefix (we use slash commands)
            intents=intents,
            help_command=None
        )
        
        self.config = config
        self.db_path = config.get('database_path', 'bot_data.db')
    
    async def setup_hook(self):
        """Setup hook called when bot is starting."""
        # Initialize database
        logger.info("Initializing database...")
        await init_database(self.db_path)
        
        # Load all cogs
        logger.info("Loading cogs...")
        cogs = [
            'cogs.channel_mirror',
            'cogs.backup',
            'cogs.gw2_updates',
            'cogs.price_tracker'
        ]
        
        for cog in cogs:
            try:
                await self.load_extension(cog)
                logger.info(f"Loaded {cog}")
            except Exception as e:
                logger.error(f"Failed to load {cog}: {e}", exc_info=True)
        
        # Sync commands
        try:
            logger.info("Syncing commands...")
            synced = await self.tree.sync()
            logger.info(f"Synced {len(synced)} command(s)")
        except Exception as e:
            logger.error(f"Failed to sync commands: {e}", exc_info=True)
    
    async def on_ready(self):
        """Called when the bot is ready."""
        logger.info(f'Logged in as {self.user} (ID: {self.user.id})')
        logger.info(f'Connected to {len(self.guilds)} guild(s)')
        logger.info('------')
        
        # Set bot status
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="Guild Wars 2"
            )
        )
    
    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError):
        """Handle command errors."""
        if isinstance(error, commands.CommandNotFound):
            return
        
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ You don't have permission to use this command.")
            return
        
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(f"❌ Missing required argument: {error.param.name}")
            return
        
        if isinstance(error, commands.BadArgument):
            await ctx.send(f"❌ Invalid argument: {error}")
            return
        
        # Log unexpected errors
        logger.error(f"Command error in {ctx.command}: {error}", exc_info=error)
        await ctx.send(f"❌ An error occurred: {str(error)}")
    
    async def on_error(self, event_method: str, *args, **kwargs):
        """Handle general errors."""
        logger.error(f"Error in {event_method}", exc_info=True)

def load_config() -> dict:
    """Load bot configuration from config.json."""
    config_path = Path('config.json')
    
    if not config_path.exists():
        logger.error("config.json not found!")
        raise FileNotFoundError("config.json not found. Please create it from the template.")
    
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    # Validate required fields
    if not config.get('bot_token') or config['bot_token'] == 'YOUR_BOT_TOKEN_HERE':
        logger.error("Bot token not configured!")
        raise ValueError("Please set your bot token in config.json")
    
    return config

async def main():
    """Main bot entry point."""
    # Load configuration
    try:
        config = load_config()
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        return
    
    # Create and run bot
    bot = GW2DiscordBot(config)
    
    try:
        await bot.start(config['bot_token'])
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")
    except Exception as e:
        logger.error(f"Bot error: {e}", exc_info=True)
    finally:
        await bot.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
