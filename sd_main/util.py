import os
import json

import requests
from cachetools import LRUCache

from sd_core.server_discovery import get_active_server_url
from sd_core.cache import credentials
from sd_core.const import SETTINGS_CACHE_KEY

os.environ.pop('HTTP_PROXY', None)
os.environ.pop('HTTPS_PROXY', None)

cache = LRUCache(maxsize=100)
events_cache = LRUCache(maxsize=2000)

# Functions to interact with settings

def add_settings(key, value):
    headers = {'Content-Type': 'application/json',
               'Accept': 'application/json'}
    data = json.dumps({"code": key, "value": value})
    base_url = get_active_server_url()
    settings = requests.post(base_url + "/api/0/settings", data=data, headers=headers)
    print("############",settings.json())

    sundail_token = ""
    creds = credentials()
    if creds:
        sundail_token = creds["token"] if creds['token'] else None

        sett = requests.get(base_url + "/api/0/getallsettings",
                                    headers={"Authorization": sundail_token})
        cache[SETTINGS_CACHE_KEY] = sett.json()

        # Clear the events cache to make effect on enabling or disabling on "Enable idle time detection" 
        events_cache.clear()
    else:
        cache[SETTINGS_CACHE_KEY] = settings.json()

def retrieve_settings():
    creds = credentials()
    sundail_token = ""
    cached_settings = cache.get(SETTINGS_CACHE_KEY)
    base_url = get_active_server_url()
    # import pdb; pdb.set_trace()
    if cached_settings:
        return cached_settings
    else:
        if creds:
            sundail_token = creds["token"] if creds['token'] else None
        try:
            sett = requests.get(base_url + "/api/0/getallsettings",
                                headers={"Authorization": sundail_token})
            settings = sett.json()
            cache[SETTINGS_CACHE_KEY] = settings

            # Clear the events cache to make effect on enabling or disabling on "Enable idle time detection" 
            events_cache.clear()
        except:
            settings = {}
        return settings

def check_server_status() -> bool:
    
    base_url = get_active_server_url()
    if not base_url:
        return False

    try:
        with requests.Session() as session:
            session.trust_env = False  # Prevent local HTTP_PROXY from intercepting loopback
            resp = session.get(f"{base_url}/api/0/server_status", timeout=2)
            return resp.status_code == 200
    except requests.RequestException:
        return False
    
def clear_cache():
    """
    Clears both the general cache and the events cache.
    """
    try:
        cache.clear()
        events_cache.clear()
        print("Cache cleared successfully.")
    except Exception as e:
        print(f"An error occurred while clearing the cache: {e}")
