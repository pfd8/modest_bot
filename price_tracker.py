import discord
from discord.ext import commands, tasks
import logging
from datetime import datetime
import aiosqlite

from utils.permissions import is_admin, check_bot_permissions
from utils.formatters import create_gw2_embed, format_price_change, format_gold_price
from utils.scrapers import GW2TradingPostScraper
from utils.database import get_db_connection

logger = logging.getLogger(__name__)

class PriceTracker(commands.Cog):
    """Cog for tracking GW2 Trading Post price changes."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.db_path = bot.config.get('database_path', 'bot_data.db')
        self.scraper = GW2TradingPostScraper()
        self.default_interval = bot.config.get('default_check_interval_hours', 4)
        self.top_n = bot.config.get('price_tracker_top_n', 10)
        self.embed_color = bot.config.get('gw2_embed_color', 10233776)
    
    async def cog_load(self):
        """Start the price tracker task."""
        self.check_prices.start()
        logger.info("Price tracker started")
    
    async def cog_unload(self):
        """Stop the price tracker task."""
        self.check_prices.cancel()
    
    @commands.hybrid_command(name="setup_price_tracker", description="Setup GW2 trading post price alerts")
    @is_admin()
    async def setup_price_tracker(
        self,
        ctx: commands.Context,
        channel: discord.TextChannel,
        check_interval_hours: int = None
    ):
        """
        Setup automatic trading post price change notifications.
        
        Args:
            channel: Channel to post updates in
            check_interval_hours: How often to check prices (default: 4 hours)
        """
        # Check permissions
        required_perms = ['send_messages', 'embed_links']
        has_perms, error = await check_bot_permissions(channel, required_perms)
        if not has_perms:
            await ctx.send(error)
            return
        
        interval = check_interval_hours or self.default_interval
        
        if interval < 1 or interval > 24:
            await ctx.send("❌ Check interval must be between 1 and 24 hours.")
            return
        
        # Save to database
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO trackers (tracker_type, guild_id, channel_id, interval_hours, active)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(tracker_type, guild_id, channel_id)
                DO UPDATE SET interval_hours = ?, active = 1
                """,
                ('price_tracker', ctx.guild.id, channel.id, interval, 1, interval)
            )
            await db.commit()
        
        embed = discord.Embed(
            title="✅ Price Tracker Enabled",
            description=f"Trading post price changes will be posted to {channel.mention}\n"
                       f"Check interval: Every {interval} hour(s)\n"
                       f"Showing top {self.top_n} items",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)
        
        # Send a test update
        await ctx.send("Fetching current price changes...")
        await self.post_price_changes(channel)
    
    @commands.hybrid_command(name="stop_price_tracker", description="Stop price tracking notifications")
    @is_admin()
    async def stop_price_tracker(self, ctx: commands.Context, channel: discord.TextChannel):
        """
        Stop price tracking for a channel.
        
        Args:
            channel: Channel to stop notifications for
        """
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE trackers 
                SET active = 0 
                WHERE tracker_type = ? AND guild_id = ? AND channel_id = ?
                """,
                ('price_tracker', ctx.guild.id, channel.id)
            )
            await db.commit()
        
        embed = discord.Embed(
            title="🛑 Price Tracker Disabled",
            description=f"Price tracking stopped for {channel.mention}",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)
    
    @commands.hybrid_command(name="check_prices", description="Manually check current price changes")
    async def check_prices_command(self, ctx: commands.Context):
        """Manually check current trading post price changes."""
        await ctx.defer()
        
        items = await self.scraper.get_top_price_changes(self.top_n)
        
        if not items:
            await ctx.send("❌ Failed to fetch price data from the trading post.")
            return
        
        embed = self.create_price_embed(items)
        await ctx.send(embed=embed)
    
    @tasks.loop(minutes=30)
    async def check_prices(self):
        """Background task to check for price changes."""
        try:
            # Get all active trackers
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT id, guild_id, channel_id, last_update, interval_hours 
                    FROM trackers 
                    WHERE tracker_type = ? AND active = 1
                    """,
                    ('price_tracker',)
                ) as cursor:
                    trackers = await cursor.fetchall()
            
            if not trackers:
                return
            
            # Fetch price data
            items = await self.scraper.get_top_price_changes(self.top_n)
            
            if not items:
                logger.warning("Failed to fetch price data")
                return
            
            current_time = datetime.utcnow().isoformat()
            
            # Check each tracker
            for tracker_id, guild_id, channel_id, last_update, interval_hours in trackers:
                # Simple time-based check (you may want more sophisticated logic)
                if last_update:
                    last_time = datetime.fromisoformat(last_update)
                    time_diff = (datetime.utcnow() - last_time).total_seconds() / 3600
                    
                    if time_diff < interval_hours:
                        continue
                
                # Get channel and post update
                channel = self.bot.get_channel(channel_id)
                if not channel:
                    logger.warning(f"Channel {channel_id} not found")
                    continue
                
                try:
                    embed = self.create_price_embed(items)
                    await channel.send(embed=embed)
                    
                    # Update last_update in database
                    async with aiosqlite.connect(self.db_path) as db:
                        await db.execute(
                            "UPDATE trackers SET last_update = ? WHERE id = ?",
                            (current_time, tracker_id)
                        )
                        await db.commit()
                    
                    logger.info(f"Posted price update to channel {channel_id}")
                
                except Exception as e:
                    logger.error(f"Error posting prices to channel {channel_id}: {e}")
        
        except Exception as e:
            logger.error(f"Error in check_prices task: {e}", exc_info=True)
    
    @check_prices.before_loop
    async def before_check_prices(self):
        """Wait until the bot is ready before starting the task."""
        await self.bot.wait_until_ready()
    
    async def post_price_changes(self, channel: discord.TextChannel):
        """
        Post current price changes to a channel.
        
        Args:
            channel: Channel to post to
        """
        items = await self.scraper.get_top_price_changes(self.top_n)
        
        if not items:
            await channel.send("❌ Could not fetch price data.")
            return
        
        embed = self.create_price_embed(items)
        await channel.send(embed=embed)
    
    def create_price_embed(self, items: list) -> discord.Embed:
        """
        Create a formatted embed for price changes.
        
        Args:
            items: List of item dicts with price data
        
        Returns:
            Discord Embed
        """
        embed = create_gw2_embed(
            title="📊 Top Trading Post Price Changes",
            description="Items with the biggest price movements",
            color=self.embed_color
        )
        
        if not items:
            embed.add_field(
                name="No Data",
                value="No price data available at this time.",
                inline=False
            )
            return embed
        
        # Create a formatted table
        for idx, item in enumerate(items[:self.top_n], 1):
            emoji, pct_str = format_price_change(
                item.get('sell_price', 0) - int(item.get('sell_price', 0) * item.get('change_percent', 0) / 100),
                item.get('sell_price', 0)
            )
            
            name = item.get('name', 'Unknown')
            sell_price = format_gold_price(item.get('sell_price', 0))
            buy_price = format_gold_price(item.get('buy_price', 0))
            change_pct = item.get('change_percent', 0)
            
            # Determine color based on change
            if change_pct > 0:
                indicator = "🟢"
            elif change_pct < 0:
                indicator = "🔴"
            else:
                indicator = "⚪"
            
            value_text = f"{indicator} **{pct_str}**\n"
            value_text += f"Sell: {sell_price}"
            
            if buy_price != "0c":
                value_text += f" | Buy: {buy_price}"
            
            # Add volume if available
            volume = item.get('volume', 0)
            if volume > 0:
                value_text += f"\nVolume: {volume:,}"
            
            embed.add_field(
                name=f"{idx}. {name}",
                value=value_text,
                inline=True
            )
            
            # Add spacing every 3 items for better readability
            if idx % 3 == 0 and idx < len(items):
                embed.add_field(name="\u200b", value="\u200b", inline=False)
        
        embed.set_footer(text=f"Data from GW2BLTC • Updated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
        
        return embed

async def setup(bot: commands.Bot):
    await bot.add_cog(PriceTracker(bot))
