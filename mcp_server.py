import os
import sys
import json
import logging
from pathlib import Path
from dotenv import load_dotenv

# Add project root to sys.path so we can import agents
BASE_DIR = Path(__file__).parent.resolve()
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

# Ensure logs go to stderr so they don't corrupt the JSON-RPC stdio channel
logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("FarmSenseMarketMCPServer")

from mcp.server.fastmcp import FastMCP
from agents.market_agent import get_market_prices

mcp = FastMCP("farmsense_market")

@mcp.tool()
def get_market_price(crop: str, district: str) -> str:
    """Get current APMC/mandi prices for a crop in a Tamil Nadu district.
    
    Args:
        crop: The name of the crop (e.g. Rice, Coconut)
        district: The name of the Tamil Nadu district (e.g. Coimbatore, Madurai)
    """
    logger.info(f"MCP Tool call received: get_market_price(crop={crop}, district={district})")
    try:
        res = get_market_prices(crop=crop, district=district)
        return json.dumps(res)
    except Exception as e:
        logger.error(f"Error fetching market price in MCP server: {e}")
        return json.dumps({"error": str(e)})

if __name__ == "__main__":
    mcp.run()
