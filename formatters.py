import discord
from datetime import datetime
from typing import Optional

def format_price_change(old_price: int, new_price: int) -> tuple[str, str]:
    """
    Format price change with emoji indicator.
    
    Returns:
        Tuple of (emoji, percentage_string)
    """
    if old_price == 0:
        return "📊", "N/A"
    
    change_pct = ((new_price - old_price) / old_price) * 100
    
    if change_pct > 0:
        emoji = "📈"
        pct_str = f"+{change_pct:.1f}%"
    elif change_pct < 0:
        emoji = "📉"
        pct_str = f"{change_pct:.1f}%"
    else:
        emoji = "📊"
        pct_str = "0.0%"
    
    return emoji, pct_str

def format_gold_price(copper: int) -> str:
    """
    Format GW2 price from copper to gold/silver/copper.
    
    Args:
        copper: Price in copper
    
    Returns:
        Formatted string like "1g 23s 45c"
    """
    gold = copper // 10000
    silver = (copper % 10000) // 100
    copper_remaining = copper % 100
    
    parts = []
    if gold > 0:
        parts.append(f"{gold}g")
    if silver > 0 or gold > 0:
        parts.append(f"{silver}s")
    parts.append(f"{copper_remaining}c")
    
    return " ".join(parts)

def create_gw2_embed(title: str, description: str, color: int = 10233776) -> discord.Embed:
    """
    Create a standardized Guild Wars 2 themed embed.
    
    Args:
        title: Embed title
        description: Embed description
        color: Embed color (default GW2 orange)
    
    Returns:
        Discord Embed object
    """
    embed = discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=datetime.utcnow()
    )
    embed.set_footer(text="Guild Wars 2 Bot")
    return embed

def truncate_text(text: str, max_length: int = 1024) -> str:
    """
    Truncate text to fit Discord embed field limits.
    
    Args:
        text: Text to truncate
        max_length: Maximum length (default 1024 for embed fields)
    
    Returns:
        Truncated text with ellipsis if needed
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."

def format_timestamp(dt: datetime, style: str = "f") -> str:
    """
    Format datetime as Discord timestamp.
    
    Args:
        dt: Datetime object
        style: Discord timestamp style (f=full, R=relative, etc.)
    
    Returns:
        Discord timestamp string
    """
    timestamp = int(dt.timestamp())
    return f"<t:{timestamp}:{style}>"
