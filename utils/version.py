import json
import logging
import requests

from utils.console import print_step

logger = logging.getLogger(__name__)


def checkversion(__VERSION__: str):
    try:
        response = requests.get(
            "https://api.github.com/repos/elebumm/RedditVideoMakerBot/releases/latest"
        )
        latestversion = response.json()["tag_name"]
    except requests.exceptions.RequestException as e:
        logger.warning(f"Network error during version check: {e}")
        return False
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse version response: {e}")
        return False
    except KeyError as e:
        logger.warning(f"Missing 'tag_name' in version response: {e}")
        return False
    if __VERSION__ == latestversion:
        print_step(f"You are using the newest version ({__VERSION__}) of the bot")
        return True
    elif __VERSION__ < latestversion:
        print_step(
            f"You are using an older version ({__VERSION__}) of the bot. Download the newest version ({latestversion}) from https://github.com/elebumm/RedditVideoMakerBot/releases/latest"
        )
    else:
        print_step(
            f"Welcome to the test version ({__VERSION__}) of the bot. Thanks for testing and feel free to report any bugs you find."
        )
