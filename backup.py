import discord
from discord.ext import commands
import logging
from datetime import datetime, timedelta
from typing import Optional
import asyncio

from utils.permissions import is_admin, check_bot_permissions

logger = logging.getLogger(__name__)

class Backup(commands.Cog):
    """Cog for backing up historical messages from a channel."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_backups = set()  # Track ongoing backups
    
    @commands.hybrid_command(name="backup_channel", description="Backup all messages from a channel")
    @is_admin()
    async def backup_channel(
        self,
        ctx: commands.Context,
        source_channel: discord.TextChannel,
        target_channel: discord.TextChannel,
        limit: Optional[int] = None,
        days: Optional[int] = None
    ):
        """
        Backup messages from source to target channel.
        
        Args:
            source_channel: Channel to backup from
            target_channel: Channel to copy messages to
            limit: Maximum number of messages (optional)
            days: Only backup messages from last N days (optional)
        """
        # Check if backup is already running for this channel
        if source_channel.id in self.active_backups:
            await ctx.send("❌ A backup is already running for this channel.")
            return
        
        # Check permissions
        required_perms = ['read_messages', 'read_message_history']
        has_perms, error = await check_bot_permissions(source_channel, required_perms)
        if not has_perms:
            await ctx.send(error)
            return
        
        required_perms = ['send_messages', 'manage_webhooks', 'embed_links', 'attach_files']
        has_perms, error = await check_bot_permissions(target_channel, required_perms)
        if not has_perms:
            await ctx.send(error)
            return
        
        # Create webhook for authentic-looking messages
        try:
            webhook = await target_channel.create_webhook(
                name=f"Backup from #{source_channel.name}",
                reason=f"Backup initiated by {ctx.author}"
            )
        except Exception as e:
            logger.error(f"Error creating webhook: {e}")
            await ctx.send(f"❌ Error creating webhook: {e}")
            return
        
        # Calculate time threshold if days specified
        after_date = None
        if days:
            after_date = datetime.utcnow() - timedelta(days=days)
        
        # Start backup
        self.active_backups.add(source_channel.id)
        
        initial_msg = await ctx.send(
            embed=discord.Embed(
                title="🔄 Backup Started",
                description=f"Backing up messages from {source_channel.mention} to {target_channel.mention}\n"
                           f"This may take a while...",
                color=discord.Color.blue()
            )
        )
        
        try:
            result = await self.perform_backup(
                source_channel,
                webhook,
                limit,
                after_date,
                initial_msg
            )
            
            # Final status
            embed = discord.Embed(
                title="✅ Backup Complete" if result['success'] else "⚠️ Backup Completed with Errors",
                description=f"**Messages processed:** {result['total']}\n"
                           f"**Successfully copied:** {result['success_count']}\n"
                           f"**Failed:** {result['failed_count']}",
                color=discord.Color.green() if result['success'] else discord.Color.orange()
            )
            
            if result['errors']:
                error_summary = "\n".join(result['errors'][:5])
                if len(result['errors']) > 5:
                    error_summary += f"\n... and {len(result['errors']) - 5} more errors"
                embed.add_field(name="Errors", value=error_summary, inline=False)
            
            await initial_msg.edit(embed=embed)
        
        except Exception as e:
            logger.error(f"Backup error: {e}", exc_info=True)
            await initial_msg.edit(
                embed=discord.Embed(
                    title="❌ Backup Failed",
                    description=f"An error occurred: {str(e)}",
                    color=discord.Color.red()
                )
            )
        
        finally:
            self.active_backups.discard(source_channel.id)
            # Clean up webhook
            try:
                await webhook.delete()
            except:
                pass
    
    async def perform_backup(
        self,
        source: discord.TextChannel,
        webhook: discord.Webhook,
        limit: Optional[int],
        after: Optional[datetime],
        status_msg: discord.Message
    ) -> dict:
        """
        Perform the actual backup operation.
        
        Args:
            source: Source channel
            webhook: Webhook to send messages through
            limit: Message limit
            after: Only get messages after this date
            status_msg: Message to update with progress
        
        Returns:
            Dict with backup statistics
        """
        total = 0
        success_count = 0
        failed_count = 0
        errors = []
        
        messages_to_backup = []
        
        # Fetch messages (Discord returns in reverse chronological order)
        try:
            async for message in source.history(limit=limit, after=after, oldest_first=False):
                # Skip bot messages
                if message.author.bot:
                    continue
                
                messages_to_backup.append(message)
                total += 1
                
                # Update progress every 50 messages
                if total % 50 == 0:
                    try:
                        await status_msg.edit(
                            embed=discord.Embed(
                                title="🔄 Backup In Progress",
                                description=f"Fetched {total} messages...",
                                color=discord.Color.blue()
                            )
                        )
                    except:
                        pass
        
        except Exception as e:
            logger.error(f"Error fetching messages: {e}")
            errors.append(f"Error fetching messages: {str(e)}")
        
        # Reverse to post in chronological order
        messages_to_backup.reverse()
        
        # Post messages
        for idx, message in enumerate(messages_to_backup):
            try:
                # Prepare attachments
                files = []
                for attachment in message.attachments:
                    try:
                        # Skip files larger than 8MB (Discord limit for webhooks)
                        if attachment.size > 8 * 1024 * 1024:
                            logger.warning(f"Skipping large attachment: {attachment.filename}")
                            continue
                        
                        file = await attachment.to_file()
                        files.append(file)
                    except Exception as e:
                        logger.warning(f"Failed to download attachment: {e}")
                
                # Prepare content
                content = message.content if message.content else None
                
                # Add timestamp footer to content
                timestamp = message.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
                if content:
                    content = f"{content}\n\n*Original: {timestamp}*"
                else:
                    content = f"*Original: {timestamp}*"
                
                # Send via webhook
                await webhook.send(
                    content=content,
                    username=message.author.display_name,
                    avatar_url=message.author.display_avatar.url,
                    embeds=message.embeds[:10],
                    files=files
                )
                
                success_count += 1
                
                # Update progress every 25 messages
                if (idx + 1) % 25 == 0:
                    try:
                        await status_msg.edit(
                            embed=discord.Embed(
                                title="🔄 Backup In Progress",
                                description=f"Copied {idx + 1}/{total} messages...",
                                color=discord.Color.blue()
                            )
                        )
                    except:
                        pass
                
                # Rate limit: wait a bit between messages
                await asyncio.sleep(0.5)
            
            except discord.HTTPException as e:
                failed_count += 1
                error_msg = f"Failed to copy message {message.id}: {str(e)}"
                logger.error(error_msg)
                errors.append(error_msg)
                
                # If rate limited, wait longer
                if e.status == 429:
                    await asyncio.sleep(2)
            
            except Exception as e:
                failed_count += 1
                error_msg = f"Error copying message: {str(e)}"
                logger.error(error_msg)
                errors.append(error_msg)
        
        return {
            'success': failed_count == 0,
            'total': total,
            'success_count': success_count,
            'failed_count': failed_count,
            'errors': errors
        }
    
    @commands.hybrid_command(name="cancel_backup", description="Cancel an ongoing backup")
    @is_admin()
    async def cancel_backup(self, ctx: commands.Context, channel: discord.TextChannel):
        """
        Cancel an ongoing backup for a channel.
        
        Args:
            channel: The channel whose backup should be cancelled
        """
        if channel.id in self.active_backups:
            self.active_backups.discard(channel.id)
            await ctx.send(f"✅ Backup cancelled for {channel.mention}")
        else:
            await ctx.send(f"❌ No active backup found for {channel.mention}")

async def setup(bot: commands.Bot):
    await bot.add_cog(Backup(bot))
