FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy bot files
COPY . .

# Create directory for database
RUN mkdir -p /data

# Set environment variable for database path
ENV DATABASE_PATH=/data/bot_data.db

# Run the bot
CMD ["python", "bot.py"]
