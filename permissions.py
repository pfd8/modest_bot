import discord
from discord.ext import commands
import json

def load_config():
    """Load bot configuration."""
    with open('config.json', 'r') as f:
        return json.load(f)

def is_admin():
    """Check if user has admin permissions."""
    async def predicate(ctx: commands.Context):
        config = load_config()
        admin_role_name = config.get('admin_role_name', 'Bot Admin')
        
        # Check if user is server administrator
        if ctx.author.guild_permissions.administrator:
            return True
        
        # Check if user has the specified admin role
        if any(role.name == admin_role_name for role in ctx.author.roles):
            return True
        
        await ctx.send(f"❌ You need Administrator permission or the '{admin_role_name}' role to use this command.")
        return False
    
    return commands.check(predicate)

async def check_bot_permissions(channel: discord.TextChannel, required_perms: list[str]) -> tuple[bool, str]:
    """
    Check if bot has required permissions in a channel.
    
    Args:
        channel: The Discord channel to check
        required_perms: List of permission names (e.g., ['send_messages', 'embed_links'])
    
    Returns:
        Tuple of (has_permissions, error_message)
    """
    bot_member = channel.guild.me
    permissions = channel.permissions_for(bot_member)
    
    missing_perms = []
    for perm in required_perms:
        if not getattr(permissions, perm, False):
            missing_perms.append(perm.replace('_', ' ').title())
    
    if missing_perms:
        error_msg = f"❌ Bot is missing permissions in {channel.mention}: {', '.join(missing_perms)}"
        return False, error_msg
    
    return True, ""
