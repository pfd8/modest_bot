import discord
from discord.ext import commands, tasks
import logging
from datetime import datetime
import aiosqlite

from utils.permissions import is_admin, check_bot_permissions
from utils.formatters import create_gw2_embed, truncate_text
from utils.scrapers import GW2WikiScraper
from utils.database import get_db_connection

logger = logging.getLogger(__name__)

class GW2Updates(commands.Cog):
    """Cog for tracking Guild Wars 2 game updates."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.db_path = bot.config.get('database_path', 'bot_data.db')
        self.scraper = GW2WikiScraper()
        self.default_interval = bot.config.get('default_check_interval_hours', 4)
        self.embed_color = bot.config.get('gw2_embed_color', 10233776)
    
    async def cog_load(self):
        """Start the update checker task."""
        self.check_updates.start()
        logger.info("GW2 Updates tracker started")
    
    async def cog_unload(self):
        """Stop the update checker task."""
        self.check_updates.cancel()
    
    @commands.hybrid_command(name="setup_gw2_updates", description="Setup GW2 game update notifications")
    @is_admin()
    async def setup_gw2_updates(
        self,
        ctx: commands.Context,
        channel: discord.TextChannel,
        check_interval_hours: int = None
    ):
        """
        Setup automatic GW2 game update notifications.
        
        Args:
            channel: Channel to post updates in
            check_interval_hours: How often to check for updates (default: 4 hours)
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
                ('gw2_updates', ctx.guild.id, channel.id, interval, 1, interval)
            )
            await db.commit()
        
        embed = discord.Embed(
            title="✅ GW2 Updates Tracker Enabled",
            description=f"Game updates will be posted to {channel.mention}\n"
                       f"Check interval: Every {interval} hour(s)",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)
        
        # Send a test update
        await ctx.send("Checking for latest update...")
        await self.post_latest_update(channel, force=True)
    
    @commands.hybrid_command(name="stop_gw2_updates", description="Stop GW2 update notifications")
    @is_admin()
    async def stop_gw2_updates(self, ctx: commands.Context, channel: discord.TextChannel):
        """
        Stop GW2 update notifications for a channel.
        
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
                ('gw2_updates', ctx.guild.id, channel.id)
            )
            await db.commit()
        
        embed = discord.Embed(
            title="🛑 GW2 Updates Tracker Disabled",
            description=f"Update notifications stopped for {channel.mention}",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)
    
    @commands.hybrid_command(name="check_gw2_update", description="Manually check for latest GW2 update")
    async def check_gw2_update(self, ctx: commands.Context):
        """Manually trigger a check for the latest GW2 update."""
        await ctx.defer()
        
        update = await self.scraper.get_latest_update()
        
        if not update:
            await ctx.send("❌ Failed to fetch update information from the wiki.")
            return
        
        embed = self.create_update_embed(update)
        await ctx.send(embed=embed)
    
    @tasks.loop(minutes=30)
    async def check_updates(self):
        """Background task to check for new updates."""
        try:
            # Get all active trackers
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT id, guild_id, channel_id, last_update, interval_hours 
                    FROM trackers 
                    WHERE tracker_type = ? AND active = 1
                    """,
                    ('gw2_updates',)
                ) as cursor:
                    trackers = await cursor.fetchall()
            
            if not trackers:
                return
            
            # Fetch latest update
            update = await self.scraper.get_latest_update()
            
            if not update:
                logger.warning("Failed to fetch GW2 updates")
                return
            
            update_date = update['date']
            
            # Check each tracker
            for tracker_id, guild_id, channel_id, last_update, interval_hours in trackers:
                # Check if enough time has passed
                # (In production, you'd want proper time tracking)
                
                # Skip if we've already posted this update
                if last_update == update_date:
                    continue
                
                # Get channel and post update
                channel = self.bot.get_channel(channel_id)
                if not channel:
                    logger.warning(f"Channel {channel_id} not found")
                    continue
                
                try:
                    embed = self.create_update_embed(update)
                    await channel.send(embed=embed)
                    
                    # Update last_update in database
                    async with aiosqlite.connect(self.db_path) as db:
                        await db.execute(
                            "UPDATE trackers SET last_update = ? WHERE id = ?",
                            (update_date, tracker_id)
                        )
                        await db.commit()
                    
                    logger.info(f"Posted GW2 update to channel {channel_id}")
                
                except Exception as e:
                    logger.error(f"Error posting update to channel {channel_id}: {e}")
        
        except Exception as e:
            logger.error(f"Error in check_updates task: {e}", exc_info=True)
    
    @check_updates.before_loop
    async def before_check_updates(self):
        """Wait until the bot is ready before starting the task."""
        await self.bot.wait_until_ready()
    
    async def post_latest_update(self, channel: discord.TextChannel, force: bool = False):
        """
        Post the latest update to a channel.
        
        Args:
            channel: Channel to post to
            force: If True, post even if it's already been posted
        """
        update = await self.scraper.get_latest_update()
        
        if not update:
            await channel.send("❌ Could not fetch latest update from wiki.")
            return
        
        if not force:
            # Check if we've already posted this
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    """
                    SELECT last_update FROM trackers 
                    WHERE tracker_type = ? AND channel_id = ?
                    """,
                    ('gw2_updates', channel.id)
                ) as cursor:
                    row = await cursor.fetchone()
                    
                    if row and row[0] == update['date']:
                        await channel.send("ℹ️ Already posted the latest update.")
                        return
        
        embed = self.create_update_embed(update)
        await channel.send(embed=embed)
    
    def create_update_embed(self, update: dict) -> discord.Embed:
        """
        Create a formatted embed for a game update.
        
        Args:
            update: Update data dict
        
        Returns:
            Discord Embed
        """
        embed = create_gw2_embed(
            title=f"🎮 {update['title']}",
            description=f"[View Full Patch Notes]({update['url']})",
            color=self.embed_color
        )
        
        sections = update.get('sections', {})
        
        # Add features
        if sections.get('features'):
            features_text = '\n'.join(f"• {item}" for item in sections['features'][:5])
            if len(sections['features']) > 5:
                features_text += f"\n*...and {len(sections['features']) - 5} more*"
            embed.add_field(
                name="✨ New Features",
                value=truncate_text(features_text, 1024),
                inline=False
            )
        
        # Add balance changes
        if sections.get('balance'):
            balance_text = '\n'.join(f"• {item}" for item in sections['balance'][:5])
            if len(sections['balance']) > 5:
                balance_text += f"\n*...and {len(sections['balance']) - 5} more*"
            embed.add_field(
                name="⚖️ Balance Changes",
                value=truncate_text(balance_text, 1024),
                inline=False
            )
        
        # Add bug fixes
        if sections.get('fixes'):
            fixes_text = '\n'.join(f"• {item}" for item in sections['fixes'][:5])
            if len(sections['fixes']) > 5:
                fixes_text += f"\n*...and {len(sections['fixes']) - 5} more*"
            embed.add_field(
                name="🔧 Bug Fixes",
                value=truncate_text(fixes_text, 1024),
                inline=False
            )
        
        # Add other notes
        if sections.get('other') and not any([sections.get('features'), sections.get('balance'), sections.get('fixes')]):
            other_text = '\n'.join(f"• {item}" for item in sections['other'][:10])
            if len(sections['other']) > 10:
                other_text += f"\n*...and {len(sections['other']) - 10} more*"
            embed.add_field(
                name="📝 Update Notes",
                value=truncate_text(other_text, 1024),
                inline=False
            )
        
        embed.set_footer(text=f"Update Date: {update['date']}")
        
        return embed

async def setup(bot: commands.Bot):
    await bot.add_cog(GW2Updates(bot))
