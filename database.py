import aiosqlite
import logging

logger = logging.getLogger(__name__)

async def init_database(db_path: str):
    """Initialize the SQLite database with required tables."""
    async with aiosqlite.connect(db_path) as db:
        # Mirror configurations table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS mirrors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                source_channel_id INTEGER NOT NULL,
                target_channel_id INTEGER NOT NULL,
                webhook_url TEXT NOT NULL,
                active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(guild_id, source_channel_id, target_channel_id)
            )
        """)
        
        # Processed messages for edit tracking
        await db.execute("""
            CREATE TABLE IF NOT EXISTS processed_messages (
                message_id INTEGER PRIMARY KEY,
                mirror_id INTEGER NOT NULL,
                target_message_id INTEGER,
                content_hash TEXT,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (mirror_id) REFERENCES mirrors(id) ON DELETE CASCADE
            )
        """)
        
        # Trackers for GW2 updates and price tracking
        await db.execute("""
            CREATE TABLE IF NOT EXISTS trackers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracker_type TEXT NOT NULL,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                last_update TEXT,
                interval_hours INTEGER DEFAULT 4,
                active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(tracker_type, guild_id, channel_id)
            )
        """)
        
        # Create indexes for performance
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_mirrors_guild 
            ON mirrors(guild_id)
        """)
        
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_mirrors_source 
            ON mirrors(source_channel_id)
        """)
        
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_trackers_type 
            ON trackers(tracker_type, active)
        """)
        
        await db.commit()
        logger.info("Database initialized successfully")

async def get_db_connection(db_path: str):
    """Get a database connection."""
    return await aiosqlite.connect(db_path)
