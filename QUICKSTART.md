# Quick Start Guide

## Step 1: Get a Discord Bot Token

1. Go to https://discord.com/developers/applications
2. Click "New Application" and give it a name
3. Go to the "Bot" tab
4. Click "Add Bot"
5. Under "Token", click "Reset Token" and copy the token
6. Enable these Privileged Gateway Intents:
   - MESSAGE CONTENT INTENT ✓
   - SERVER MEMBERS INTENT ✓

## Step 2: Configure the Bot

1. Open `config.json`
2. Replace `"YOUR_BOT_TOKEN_HERE"` with your actual bot token
3. (Optional) Customize other settings

## Step 3: Invite Bot to Server

1. Go to "OAuth2" > "URL Generator"
2. Select scopes:
   - `bot`
   - `applications.commands`
3. Select bot permissions:
   - Read Messages
   - Send Messages
   - Manage Webhooks
   - Embed Links
   - Attach Files
   - Read Message History
4. Copy the generated URL and open it in your browser
5. Select your server and authorize

## Step 4: Run the Bot

### Option A: Using Startup Scripts (Recommended)

**On Linux/Mac:**
```bash
./start.sh
```

**On Windows:**
```
start.bat
```

### Option B: Manual Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run bot
python bot.py
```

### Option C: Using Docker

```bash
# Build and run
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

## Step 5: Test the Bot

In your Discord server:

1. Type `/` to see available commands
2. Try a test command:
   ```
   /check_gw2_update
   ```
3. If it works, you're all set! 🎉

## Common First Commands

### Setup Channel Mirroring
```
/mirror_channel source:#announcements target:#mirror
```

### Setup GW2 Updates
```
/setup_gw2_updates channel:#gw2-news check_interval_hours:4
```

### Setup Price Tracker
```
/setup_price_tracker channel:#trading-post check_interval_hours:6
```

### Backup a Channel
```
/backup_channel source:#old-chat target:#archive limit:500
```

## Troubleshooting

### Commands don't appear
- Make sure you invited the bot with `applications.commands` scope
- Restart the bot
- Wait a few minutes for Discord to sync commands

### Permission errors
- Check bot role position (should be high in role hierarchy)
- Verify channel permissions
- Enable required intents in developer portal

### Bot offline
- Check `bot.log` for errors
- Verify bot token is correct
- Ensure internet connection is stable

## Need Help?

Check the full README.md for detailed documentation.
