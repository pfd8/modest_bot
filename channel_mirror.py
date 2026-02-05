import discord
from discord.ext import commands
import hashlib
import logging
import aiosqlite
from typing import Optional

from utils.permissions import is_admin, check_bot_permissions
from utils.database import get_db_connection

logger = logging.getLogger(__name__)

class ChannelMirror(commands.Cog):
    """Cog for real-time channel mirroring functionality."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.db_path = bot.config.get('database_path', 'bot_data.db')
        self.active_mirrors = {}  # Cache of active mirrors
    
    async def cog_load(self):
        """Load active mirrors from database."""
        await self.load_mirrors()
    
    async def load_mirrors(self):
        """Load all active mirrors from database into memory."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT id, source_channel_id, target_channel_id, webhook_url FROM mirrors WHERE active = 1"
            ) as cursor:
                async for row in cursor:
                    mirror_id, source_id, target_id, webhook_url = row
                    if source_id not in self.active_mirrors:
                        self.active_mirrors[source_id] = []
                    self.active_mirrors[source_id].append({
                        'id': mirror_id,
                        'target_id': target_id,
                        'webhook_url': webhook_url
                    })
        
        logger.info(f"Loaded {len(self.active_mirrors)} active mirror sources")
    
    @commands.hybrid_command(name="mirror_channel", description="Mirror messages from one channel to another")
    @is_admin()
    async def mirror_channel(
        self, 
        ctx: commands.Context, 
        source_channel: discord.TextChannel,
        target_channel: discord.TextChannel
    ):
        """
        Start mirroring messages from source channel to target channel.
        
        Args:
            source_channel: Channel to copy messages from
            target_channel: Channel to copy messages to
        """
        await ctx.defer()
        
        # Check bot permissions
        required_perms = ['read_messages', 'read_message_history', 'manage_webhooks']
        has_perms, error = await check_bot_permissions(source_channel, required_perms)
        if not has_perms:
            await ctx.send(error)
            return
        
        required_perms = ['send_messages', 'manage_webhooks', 'embed_links', 'attach_files']
        has_perms, error = await check_bot_permissions(target_channel, required_perms)
        if not has_perms:
            await ctx.send(error)
            return
        
        # Create webhook in target channel
        try:
            webhook = await target_channel.create_webhook(
                name=f"Mirror from #{source_channel.name}",
                reason=f"Channel mirror created by {ctx.author}"
            )
        except discord.Forbidden:
            await ctx.send("❌ Failed to create webhook. Check bot permissions.")
            return
        except Exception as e:
            logger.error(f"Error creating webhook: {e}")
            await ctx.send(f"❌ Error creating webhook: {e}")
            return
        
        # Save to database
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    """
                    INSERT INTO mirrors (guild_id, source_channel_id, target_channel_id, webhook_url)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(guild_id, source_channel_id, target_channel_id) 
                    DO UPDATE SET active = 1, webhook_url = ?
                    """,
                    (ctx.guild.id, source_channel.id, target_channel.id, webhook.url, webhook.url)
                )
                await db.commit()
                
                # Get the mirror ID
                async with db.execute(
                    "SELECT id FROM mirrors WHERE source_channel_id = ? AND target_channel_id = ?",
                    (source_channel.id, target_channel.id)
                ) as cursor:
                    row = await cursor.fetchone()
                    mirror_id = row[0] if row else None
            
            except Exception as e:
                logger.error(f"Database error: {e}")
                await ctx.send(f"❌ Database error: {e}")
                return
        
        # Add to active mirrors cache
        if source_channel.id not in self.active_mirrors:
            self.active_mirrors[source_channel.id] = []
        
        self.active_mirrors[source_channel.id].append({
            'id': mirror_id,
            'target_id': target_channel.id,
            'webhook_url': webhook.url
        })
        
        embed = discord.Embed(
            title="✅ Mirror Activated",
            description=f"Messages from {source_channel.mention} will now be mirrored to {target_channel.mention}",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)
    
    @commands.hybrid_command(name="stop_mirror", description="Stop mirroring from a channel")
    @is_admin()
    async def stop_mirror(
        self,
        ctx: commands.Context,
        source_channel: discord.TextChannel,
        target_channel: discord.TextChannel
    ):
        """
        Stop an active mirror.
        
        Args:
            source_channel: Source channel of the mirror
            target_channel: Target channel of the mirror
        """
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE mirrors 
                SET active = 0 
                WHERE source_channel_id = ? AND target_channel_id = ?
                """,
                (source_channel.id, target_channel.id)
            )
            await db.commit()
        
        # Remove from cache
        if source_channel.id in self.active_mirrors:
            self.active_mirrors[source_channel.id] = [
                m for m in self.active_mirrors[source_channel.id] 
                if m['target_id'] != target_channel.id
            ]
            if not self.active_mirrors[source_channel.id]:
                del self.active_mirrors[source_channel.id]
        
        embed = discord.Embed(
            title="🛑 Mirror Stopped",
            description=f"Mirror from {source_channel.mention} to {target_channel.mention} has been stopped",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)
    
    @commands.hybrid_command(name="list_mirrors", description="List all active mirrors")
    @is_admin()
    async def list_mirrors(self, ctx: commands.Context):
        """List all active mirrors in the server."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT source_channel_id, target_channel_id FROM mirrors WHERE guild_id = ? AND active = 1",
                (ctx.guild.id,)
            ) as cursor:
                mirrors = await cursor.fetchall()
        
        if not mirrors:
            await ctx.send("No active mirrors in this server.")
            return
        
        embed = discord.Embed(
            title="Active Channel Mirrors",
            color=discord.Color.blue()
        )
        
        for source_id, target_id in mirrors:
            source = ctx.guild.get_channel(source_id)
            target = ctx.guild.get_channel(target_id)
            
            source_name = source.mention if source else f"Unknown ({source_id})"
            target_name = target.mention if target else f"Unknown ({target_id})"
            
            embed.add_field(
                name="Mirror",
                value=f"{source_name} → {target_name}",
                inline=False
            )
        
        await ctx.send(embed=embed)
    
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Handle new messages for mirroring."""
        # Ignore bot messages and DMs
        if message.author.bot or not message.guild:
            return
        
        # Check if this channel is being mirrored
        if message.channel.id not in self.active_mirrors:
            return
        
        # Mirror to all target channels
        for mirror in self.active_mirrors[message.channel.id]:
            await self.mirror_message(message, mirror)
    
    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        """Handle message edits."""
        # Ignore bot messages and DMs
        if after.author.bot or not after.guild:
            return
        
        # Check if this channel is being mirrored
        if after.channel.id not in self.active_mirrors:
            return
        
        # Mirror edited message
        for mirror in self.active_mirrors[after.channel.id]:
            await self.mirror_edited_message(after, mirror)
    
    async def mirror_message(self, message: discord.Message, mirror: dict):
        """
        Mirror a message to a target channel using webhook.
        
        Args:
            message: The message to mirror
            mirror: Mirror configuration dict
        """
        try:
            webhook = discord.Webhook.from_url(
                mirror['webhook_url'],
                session=self.bot.http._HTTPClient__session
            )
            
            # Prepare files
            files = []
            for attachment in message.attachments:
                try:
                    file = await attachment.to_file()
                    files.append(file)
                except Exception as e:
                    logger.warning(f"Failed to download attachment: {e}")
            
            # Send via webhook
            sent_message = await webhook.send(
                content=message.content if message.content else None,
                username=message.author.display_name,
                avatar_url=message.author.display_avatar.url,
                embeds=message.embeds[:10],  # Discord limit
                files=files,
                wait=True
            )
            
            # Store message mapping for edit tracking
            content_hash = hashlib.md5(message.content.encode()).hexdigest() if message.content else ""
            
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    """
                    INSERT OR REPLACE INTO processed_messages 
                    (message_id, mirror_id, target_message_id, content_hash)
                    VALUES (?, ?, ?, ?)
                    """,
                    (message.id, mirror['id'], sent_message.id, content_hash)
                )
                await db.commit()
        
        except Exception as e:
            logger.error(f"Error mirroring message: {e}", exc_info=True)
    
    async def mirror_edited_message(self, message: discord.Message, mirror: dict):
        """
        Mirror an edited message.
        
        Args:
            message: The edited message
            mirror: Mirror configuration dict
        """
        try:
            # Get the original mirrored message
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute(
                    "SELECT target_message_id FROM processed_messages WHERE message_id = ? AND mirror_id = ?",
                    (message.id, mirror['id'])
                ) as cursor:
                    row = await cursor.fetchone()
            
            if not row:
                # Message wasn't mirrored, mirror it now
                await self.mirror_message(message, mirror)
                return
            
            target_message_id = row[0]
            
            # Get target channel and message
            target_channel = self.bot.get_channel(mirror['target_id'])
            if not target_channel:
                return
            
            webhook = discord.Webhook.from_url(
                mirror['webhook_url'],
                session=self.bot.http._HTTPClient__session
            )
            
            # Edit the webhook message
            edited_content = f"✏️ *Edited*\n{message.content}" if message.content else "✏️ *Edited*"
            
            await webhook.edit_message(
                target_message_id,
                content=edited_content,
                embeds=message.embeds[:10]
            )
        
        except discord.NotFound:
            # Original message was deleted, create new one
            await self.mirror_message(message, mirror)
        except Exception as e:
            logger.error(f"Error mirroring edited message: {e}", exc_info=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(ChannelMirror(bot))
