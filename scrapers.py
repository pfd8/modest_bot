import aiohttp
from bs4 import BeautifulSoup
import logging
from datetime import datetime
from typing import Optional, List, Dict
import re

logger = logging.getLogger(__name__)

class GW2WikiScraper:
    """Scraper for Guild Wars 2 wiki updates."""
    
    BASE_URL = "https://wiki.guildwars2.com"
    UPDATES_URL = f"{BASE_URL}/wiki/Game_updates"
    
    async def get_latest_update(self) -> Optional[Dict]:
        """
        Fetch the latest game update from the wiki.
        
        Returns:
            Dict with 'date', 'title', 'url', and 'sections' or None
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(self.UPDATES_URL) as response:
                    if response.status != 200:
                        logger.error(f"Failed to fetch wiki updates: {response.status}")
                        return None
                    
                    html = await response.text()
                    soup = BeautifulSoup(html, 'lxml')
                    
                    # Find the first update entry
                    # The wiki uses <h3> for update dates
                    first_update = soup.find('h3')
                    if not first_update:
                        return None
                    
                    # Extract date from heading
                    date_text = first_update.get_text().strip()
                    
                    # Get the link to the full update page
                    update_link = first_update.find('a')
                    if update_link and update_link.get('href'):
                        full_url = self.BASE_URL + update_link['href']
                    else:
                        full_url = self.UPDATES_URL
                    
                    # Get content until next h3
                    content_parts = []
                    for sibling in first_update.find_next_siblings():
                        if sibling.name == 'h3':
                            break
                        if sibling.name in ['ul', 'p']:
                            content_parts.append(sibling.get_text().strip())
                    
                    # Parse sections
                    sections = self._parse_update_content('\n'.join(content_parts))
                    
                    return {
                        'date': date_text,
                        'title': f"Game Update - {date_text}",
                        'url': full_url,
                        'sections': sections
                    }
        
        except Exception as e:
            logger.error(f"Error scraping wiki updates: {e}", exc_info=True)
            return None
    
    def _parse_update_content(self, content: str) -> Dict[str, List[str]]:
        """Parse update content into categorized sections."""
        sections = {
            'features': [],
            'balance': [],
            'fixes': [],
            'other': []
        }
        
        lines = content.split('\n')
        current_category = 'other'
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Detect category headers
            lower_line = line.lower()
            if 'feature' in lower_line or 'new' in lower_line:
                current_category = 'features'
            elif 'balance' in lower_line or 'skill' in lower_line:
                current_category = 'balance'
            elif 'bug' in lower_line or 'fix' in lower_line:
                current_category = 'fixes'
            else:
                sections[current_category].append(line)
        
        return sections


class GW2TradingPostScraper:
    """Scraper for GW2 Trading Post price changes."""
    
    BASE_URL = "https://www.gw2bltc.com"
    API_URL = "https://api.gw2bltc.com/api/tp/search"
    
    async def get_top_price_changes(self, limit: int = 10) -> List[Dict]:
        """
        Fetch items with biggest price changes.
        
        Args:
            limit: Number of items to return
        
        Returns:
            List of dicts with item data
        """
        try:
            params = {
                'sell-ddp-min': 10,
                'sort': 'trend',
                'limit': limit
            }
            
            async with aiohttp.ClientSession() as session:
                # Try API first
                try:
                    async with session.get(self.API_URL, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            return self._parse_api_data(data, limit)
                except Exception as api_error:
                    logger.warning(f"API fetch failed, falling back to scraping: {api_error}")
                
                # Fallback to scraping
                search_url = f"{self.BASE_URL}/en/tp/search?sell-ddp-min=10&sort=trend"
                async with session.get(search_url) as response:
                    if response.status != 200:
                        logger.error(f"Failed to fetch trading post data: {response.status}")
                        return []
                    
                    html = await response.text()
                    return self._parse_html_data(html, limit)
        
        except Exception as e:
            logger.error(f"Error scraping trading post: {e}", exc_info=True)
            return []
    
    def _parse_api_data(self, data: dict, limit: int) -> List[Dict]:
        """Parse API response data."""
        items = []
        
        if not isinstance(data, dict) or 'items' not in data:
            return items
        
        for item in data['items'][:limit]:
            items.append({
                'name': item.get('name', 'Unknown'),
                'sell_price': item.get('sell', 0),
                'buy_price': item.get('buy', 0),
                'change_percent': item.get('sell_ddp', 0),
                'volume': item.get('sold_day', 0),
                'supply': item.get('supply', 0),
                'demand': item.get('demand', 0)
            })
        
        return items
    
    def _parse_html_data(self, html: str, limit: int) -> List[Dict]:
        """Parse HTML page data as fallback."""
        soup = BeautifulSoup(html, 'lxml')
        items = []
        
        # Find item rows in the table
        rows = soup.select('tr.item-row')[:limit]
        
        for row in rows:
            try:
                name_elem = row.select_one('.item-name')
                price_elem = row.select_one('.sell-price')
                change_elem = row.select_one('.sell-change')
                
                if name_elem:
                    items.append({
                        'name': name_elem.get_text().strip(),
                        'sell_price': self._parse_price(price_elem.get_text() if price_elem else "0"),
                        'buy_price': 0,  # Not easily available from HTML
                        'change_percent': self._parse_percent(change_elem.get_text() if change_elem else "0%"),
                        'volume': 0,
                        'supply': 0,
                        'demand': 0
                    })
            except Exception as e:
                logger.warning(f"Error parsing item row: {e}")
                continue
        
        return items
    
    def _parse_price(self, price_str: str) -> int:
        """Parse price string to copper value."""
        try:
            # Remove non-numeric characters except digits
            numbers = re.findall(r'\d+', price_str)
            if numbers:
                return int(numbers[0])
        except:
            pass
        return 0
    
    def _parse_percent(self, percent_str: str) -> float:
        """Parse percentage string to float."""
        try:
            # Extract number from string like "+15.3%" or "-5.2%"
            match = re.search(r'[+-]?\d+\.?\d*', percent_str)
            if match:
                return float(match.group())
        except:
            pass
        return 0.0
