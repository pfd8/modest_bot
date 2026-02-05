# Guild Wars 2 Discord Bot

A comprehensive Discord bot for Guild Wars 2 communities with channel mirroring, message backup, game update tracking, and trading post price monitoring.

## Features

### 1. 🔄 Real-time Channel Mirroring
- Mirror messages from one channel to another in real-time
- Preserves usernames, avatars, and timestamps
- Supports all media types (images, videos, audio, files)
- Tracks and displays edited messages with "✏️ Edited" indicator
- Uses webhooks for authentic-looking message reproduction

**Commands:**
- `/mirror_channel <source> <target>` - Start mirroring messages
- `/stop_mirror <source> <target>` - Stop an active mirror
- `/list_mirrors` - List all active mirrors in the server

### 2. 💾 Historical Message Backup
- Backup all past messages from a channel
- Preserves chronological order
- Handles rate limiting automatically
- Progress indicators during backup
- Optional date range and message limit filtering

**Commands:**
- `/backup_channel <source> <target> [limit] [days]` - Backup messages
  - `limit`: Maximum number of messages to backup (optional)
  - `days`: Only backup messages from last N days (optional)
- `/cancel_backup <channel>` - Cancel an ongoing backup

### 3. 🎮 Game Updates Tracker
- Automatically posts Guild Wars 2 game updates
- Scrapes official wiki for patch notes
- Formatted embeds with categorized changes:
  - New Features
  - Balance Changes
  - Bug Fixes
- Configurable check interval
- Only posts new updates (tracks last seen)

**Commands:**
- `/setup_gw2_updates <channel> [interval_hours]` - Enable update tracking
- `/stop_gw2_updates <channel>` - Disable update tracking
- `/check_gw2_update` - Manually check for latest update

### 4. 📊 Trading Post Price Tracker
- Monitor top price changes on the trading post
- Shows top 10 items with biggest price movements
- Formatted with:
  - Item names
  - Current sell/buy prices
  - Percentage change with indicators (📈/📉)
  - Trading volume
- Color-coded price changes
- Configurable check interval

**Commands:**
- `/setup_price_tracker <channel> [interval_hours]` - Enable price tracking
- `/stop_price_tracker <channel>` - Disable price tracking
- `/check_prices` - Manually check current price changes

## Setup

### Prerequisites
- Python 3.9 or higher
- Discord bot token ([Create one here](https://discord.com/developers/applications))
- Required bot permissions:
  - Read Messages
  - Send Messages
  - Manage Webhooks
  - Embed Links
  - Attach Files
  - Read Message History

### Installation

1. **Clone or download this repository**
   ```bash
   git clone <repository-url>
   cd gw2-discord-bot
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure the bot**
   
   Edit `config.json`:
   ```json
   {
     "bot_token": "YOUR_BOT_TOKEN_HERE",
     "admin_role_name": "Bot Admin",
     "default_check_interval_hours": 4,
     "gw2_embed_color": 10233776,
     "price_tracker_top_n": 10,
     "database_path": "bot_data.db"
   }
   ```

   - `bot_token`: Your Discord bot token
   - `admin_role_name`: Role name required to use admin commands (in addition to Administrator permission)
   - `default_check_interval_hours`: Default interval for update/price checks
   - `gw2_embed_color`: Color for GW2-themed embeds (orange = 10233776)
   - `price_tracker_top_n`: Number of items to show in price tracker
   - `database_path`: Path to SQLite database file

4. **Run the bot**
   ```bash
   python bot.py
   ```

### Bot Invite

To invite the bot to your server, use this URL (replace CLIENT_ID with your bot's client ID):

```
https://discord.com/api/oauth2/authorize?client_id=CLIENT_ID&permissions=536879104&scope=bot%20applications.commands
```

Required permissions integer: `536879104`
- Read Messages
- Send Messages
- Manage Webhooks
- Embed Links
- Attach Files
- Read Message History
- Use Slash Commands

## Usage Examples

### Setting up channel mirroring
```
/mirror_channel source:#announcements target:#mirror-announcements
```
This will copy all future messages from #announcements to #mirror-announcements, including edits.

### Backing up a channel
```
/backup_channel source:#old-chat target:#archive limit:1000
```
This will backup the last 1000 messages from #old-chat to #archive.

### Enable GW2 update notifications
```
/setup_gw2_updates channel:#gw2-updates check_interval_hours:6
```
This will post game updates to #gw2-updates every 6 hours.

### Enable price tracking
```
/setup_price_tracker channel:#trading-post check_interval_hours:4
```
This will post top price changes to #trading-post every 4 hours.

## Permission System

Commands that modify bot behavior require either:
- **Discord Administrator** permission, OR
- The role specified in `admin_role_name` (default: "Bot Admin")

Regular users can use informational commands like `/check_gw2_update` and `/check_prices`.

## Database

The bot uses SQLite to store:
- Active mirror configurations
- Processed message mappings (for edit tracking)
- Tracker configurations (GW2 updates, price tracking)
- Last update timestamps

Database file: `bot_data.db` (created automatically on first run)

## Troubleshooting

### Bot doesn't respond to commands
- Ensure the bot has "Use Slash Commands" permission
- Try restarting the bot (commands sync on startup)
- Check that the bot is online

### Mirror/Backup not working
- Verify bot has "Manage Webhooks" permission in both source and target channels
- Check bot has "Read Message History" in source channel
- Ensure bot can send messages in target channel

### Updates/Prices not posting
- Verify the tracker is enabled (`/list_mirrors` or check channel settings)
- Check bot has permission to send messages and embeds in the target channel
- Look at bot logs (`bot.log`) for errors

### Rate limiting
- Discord has rate limits on webhooks and messages
- The bot includes automatic rate limit handling
- Large backups will take time - be patient

## File Structure

```
gw2-discord-bot/
├── bot.py                      # Main bot file
├── config.json                 # Configuration file
├── requirements.txt            # Python dependencies
├── bot_data.db                 # SQLite database (auto-created)
├── bot.log                     # Log file (auto-created)
├── cogs/
│   ├── channel_mirror.py       # Channel mirroring functionality
│   ├── backup.py               # Message backup functionality
│   ├── gw2_updates.py          # GW2 update tracker
│   └── price_tracker.py        # Trading post price tracker
└── utils/
    ├── database.py             # Database utilities
    ├── permissions.py          # Permission checking
    ├── formatters.py           # Message formatting utilities
    └── scrapers.py             # Web scraping for wiki/trading post
```

## Advanced Configuration

### Custom Check Intervals
You can set different check intervals per channel:
```
/setup_gw2_updates channel:#updates check_interval_hours:2
/setup_price_tracker channel:#trading check_interval_hours:8
```

### Backup with Date Range
Backup only messages from the last 7 days:
```
/backup_channel source:#chat target:#archive days:7
```

### Multiple Mirrors
You can mirror the same source to multiple targets:
```
/mirror_channel source:#main target:#backup1
/mirror_channel source:#main target:#backup2
```

## Logging

Logs are written to both console and `bot.log` file.

Log levels:
- **INFO**: Normal operation (commands, updates posted, etc.)
- **WARNING**: Recoverable issues (missing channels, rate limits)
- **ERROR**: Errors that need attention

## Support & Contributing

For issues, questions, or feature requests, please open an issue on GitHub.

## License

This bot is provided as-is for use in Guild Wars 2 Discord communities.

## Credits

- Built with [discord.py](https://github.com/Rapptz/discord.py)
- GW2 data from [Official GW2 Wiki](https://wiki.guildwars2.com) and [GW2BLTC](https://www.gw2bltc.com)

## Disclaimer

This bot is not affiliated with or endorsed by ArenaNet or NCSOFT. Guild Wars 2 is a trademark of NCSOFT Corporation.
