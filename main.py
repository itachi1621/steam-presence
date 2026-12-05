# creating rich presences for discord
from time import sleep, time

# for errors
from datetime import datetime

# for loading the config file
import json
from os.path import exists, dirname, abspath, getmtime

# for restarting the script on a failed run and capability checks
import sys
import os
import inspect

BASE_DIR = dirname(abspath(__file__))
DISCORD_CACHE_TTL = 12 * 60 * 60  # 12 hours in seconds
DISCORD_CACHE_RETRY_DELAY = 10 * 60  # retry failed refresh after 10 minutes
IGNORED_CHARS = "®©™℠"

StatusDisplayType = None

try:
    # requesting data from steam's API
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    # creating rich presences for discord
    from pypresence import Presence
    try:
        from pypresence.types import StatusDisplayType
    except ImportError:
        StatusDisplayType = None

    # used to get the game's cover art
    from steamgrid import SteamGridDB

    # used as a backup when cover art
    from bs4 import BeautifulSoup

    # used to check applications that are open locally
    import psutil

    # used to load cookies for non-steam games
    import http.cookiejar as cookielib

except ImportError:
    answer = input("looks like either requests, pypresence, steamgrid, psutil, or beautifulSoup is not installed, do you want to install them? (y/n) ")
    if answer.lower() == "y":
        from os import system
        print("installing required packages...")
        system(f"python3 -m pip install -r \"{BASE_DIR}/requirements.txt\"")

        import requests
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        from pypresence import Presence
        try:
            from pypresence.types import StatusDisplayType
        except ImportError:
            StatusDisplayType = None
        from steamgrid import SteamGridDB
        from bs4 import BeautifulSoup
        import psutil
        import http.cookiejar as cookielib

        print("\npackages installed and imported successfully!")
    else:
        sys.exit(1)


# Detect pypresence 4.6+ support for `name` and `status_display_type`
_rpc_update_params = inspect.signature(Presence.update).parameters
SUPPORTS_RPC_NAME = "name" in _rpc_update_params
SUPPORTS_STATUS_DISPLAY_TYPE = (
    "status_display_type" in _rpc_update_params and StatusDisplayType is not None
)


# shorthand for logs and errors
def log(message):
    print(f"[{datetime.now().strftime('%b %d %Y - %H:%M:%S')}] {message}")


def error(message):
    print(f"    ERROR: [{datetime.now().strftime('%b %d %Y - %H:%M:%S')}] {message}")


# --- Persistent HTTP/TLS Session ---
def createHttpSession():
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"
    })
    retry_strategy = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True,
        raise_on_status=False
    )
    adapter = HTTPAdapter(
        max_retries=retry_strategy,
        pool_connections=10,
        pool_maxsize=10
    )
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


httpSession = createHttpSession()


def resetHttpSession():
    global httpSession
    try:
        httpSession.close()
    except Exception:
        pass
    httpSession = createHttpSession()


def makeWebRequest(URL, retries=0):
    try:
        # (connect/TLS timeout, read timeout)
        return httpSession.get(URL, timeout=(5, 15))
    except requests.exceptions.SSLError as e:
        error(f"TLS/SSL error while connecting to `{URL}`: {e}")
        # Rebuild session in case a pooled TLS connection went stale, keeping cert verification intact
        resetHttpSession()
        if retries < 1:
            sleep(1)
            return makeWebRequest(URL, retries + 1)
        return "error"
    except requests.exceptions.ConnectionError as e:
        # Handles stale keep-alive sockets and `104 Connection reset by peer`
        resetHttpSession()
        if retries < 2:
            sleep(1)
            return makeWebRequest(URL, retries + 1)
        error(f"connection error while fetching `{URL}` after retries: {e}")
        return "error"
    except requests.exceptions.Timeout:
        if retries < 1:
            sleep(1)
            return makeWebRequest(URL, retries + 1)
        error(f"request timed out while fetching `{URL}`")
        return "error"
    except requests.exceptions.RequestException as e:
        error(f"request exception while fetching `{URL}`: {e}")
        return "error"


def safeJson(response, context="response"):
    try:
        return response.json()
    except (ValueError, json.JSONDecodeError) as e:
        error(f"failed to parse JSON for {context}: {e}")
        return None


# --- Meta & Config Caching ---
configCache = None
configFilePath = None
configLastMtime = None

discordGamesCache = {}
discordSteamIdCache = {}
discordCacheTimestamp = 0.0

customGameIDsCache = {}
customGameIDsLastMtime = None


def deepMergeDict(defaults: dict, overrides: dict) -> dict:
    merged = dict(defaults)
    for key, value in overrides.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = deepMergeDict(merged[key], value)
        else:
            merged[key] = value
    return merged


def getMetaFile():
    if exists(f"{BASE_DIR}/data/meta.json"):
        with open(f"{BASE_DIR}/data/meta.json", "r") as f:
            metaFile = json.load(f)

    elif exists(f"{BASE_DIR}/meta.json"):
        with open(f"{BASE_DIR}/meta.json", "r") as f:
            metaFile = json.load(f)

    else:
        log("couldn't find the meta file, creating new one")
        with open(f"{BASE_DIR}/meta.json", "w") as f:
            json.dump({"structure-version": "0"}, f)

        return getMetaFile()

    return metaFile


def writeToMetaFile(keys: list, value):
    metaFile = getMetaFile()
    target = metaFile

    for i in range(len(keys) - 1):
        target = target[keys[i]]

    target[keys[-1]] = value

    with open(f"{BASE_DIR}/data/meta.json", "w") as f:
        json.dump(metaFile, f)


def getConfigFile(force=False):
    global configCache
    global configFilePath
    global configLastMtime

    defaultSettings = {
        "STEAM_API_KEY": "STEAM_API_KEY",
        "USER_IDS": "USER_ID",

        "DISCORD_APPLICATION_ID": "869994714093465680",

        "FETCH_STEAM_RICH_PRESENCE": True,
        "FETCH_STEAM_REVIEWS": False,
        "ADD_STEAM_STORE_BUTTON": False,
        "STEAM_STORE_REGION": "us",

        "WEB_SCRAPE": False,

        "COVER_ART": {
            "STEAM_GRID_DB": {
                "ENABLED": False,
                "STEAM_GRID_API_KEY": "STEAM_GRID_API_KEY"
            },
            "USE_STEAM_STORE_FALLBACK": True
        },

        "LOCAL_GAMES": {
            "ENABLED": False,
            "LOCAL_DISCORD_APPLICATION_ID": "1062648118375616594",
            "GAMES": [
                "processName1",
                "processName2",
                "processName3"
            ]
        },

        "GAME_OVERWRITE": {
            "ENABLED": False,
            "NAME": "NAME",
            "SECONDS_SINCE_START": 0
        },

        "CUSTOM_ICON": {
            "ENABLED": False,
            "URL": "https://raw.githubusercontent.com/JustTemmie/steam-presence/main/readmeimages/defaulticon.png",
            "TEXT": "Steam Presence on Discord"
        },

        "BLACKLIST": [
            "game1",
            "game2",
            "game3"
        ],

        "WHITELIST": []
    }

    if exists(f"{BASE_DIR}/config.json"):
        path = f"{BASE_DIR}/config.json"
    elif exists(f"{BASE_DIR}/exampleconfig.json"):
        path = f"{BASE_DIR}/exampleconfig.json"
    else:
        error("Config file not found. Please read the readme and create a config file.")
        exit()

    try:
        currentMtime = getmtime(path)
    except OSError as e:
        if configCache is not None:
            error(f"could not stat config file, keeping previous settings: {e}")
            return configCache
        error(f"could not access config file: {e}")
        exit()

    if not force and configCache is not None and path == configFilePath and currentMtime == configLastMtime:
        return configCache

    try:
        with open(path, "r") as f:
            userSettings = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        if configCache is not None:
            error(f"failed to reload config file (possibly mid-save), keeping previous settings: {e}")
            return configCache
        error(f"failed to parse config file: {e}")
        exit()

    wasLoaded = configCache is not None
    configCache = deepMergeDict(defaultSettings, userSettings)
    configFilePath = path
    configLastMtime = currentMtime

    if wasLoaded:
        log("config file changed on disk, reloaded settings")

    return configCache


def removeChars(inputString: str, ignoredChars: str) -> str:
    for ignoredChar in ignoredChars:
        inputString = inputString.replace(ignoredChar, "")
    return inputString


def clean_rpc_text(value):
    if not value:
        return None
    text = str(value).strip()
    if len(text) < 2:
        return None
    return text[:128]


def getImageFromSGDB(loops=0):
    global coverImage
    global coverImageText

    log("searching for an icon using the SGDB")
    try:
        results = sgdb.search_game(gameName)
    except Exception as e:
        error(f"SGDB search failed: {e}")
        return

    if not results:
        log("could not find anything on SGDB")
        return

    log(f"found the game {results[0]} on SGDB")
    gridAppID = results[0].id

    try:
        gridIcons = sgdb.get_icons_by_gameid(game_ids=[gridAppID])
    except Exception as e:
        error(f"SGDB icon fetch failed: {e}")
        return

    if gridIcons is not None:
        gridIconsDict = {}
        for i, gridIcon in enumerate(gridIcons):
            gridIconsDict[i] = [gridIcon.height, gridIcon._nsfw, gridIcon.url, gridIcon.mime, gridIcon.author.name, gridIcon.id]

        gridIconsDict = sorted(gridIconsDict.items(), key=lambda x: x[1], reverse=True)

        for i in range(len(gridIconsDict)):
            entry = gridIconsDict[i][1]
            if entry[1] is False and entry[3] == "image/png":
                coverImage = entry[2]
                coverImageText = f"Art by {entry[4]} on SteamGrid DB"
                log("successfully retrieved icon from SGDB")
                with open(f"{BASE_DIR}/data/icons.txt", "a") as icons:
                    icons.write(f"{gameName.lower()}={coverImage}||{coverImageText}\n")
                return

        log("failed, trying to load from the website directly")
        for i in range(len(gridIconsDict)):
            entry = gridIconsDict[i][1]
            if entry[1] is False:
                URL = f"https://www.steamgriddb.com/icon/{entry[5]}"
                page = makeWebRequest(URL)
                if page == "error":
                    return

                if page.status_code != 200:
                    error(f"status code {page.status_code} received when trying to web scrape SGDB, ignoring")
                    return

                soup = BeautifulSoup(page.content, "html.parser")
                img = soup.find("meta", property="og:image")
                if not img or not img.get("content"):
                    continue

                coverImage = img["content"]
                coverImageText = f"Art by {entry[4]} on SteamGrid DB"
                log("successfully retrieved icon from SGDB")

                with open(f"{BASE_DIR}/data/icons.txt", "a") as icons:
                    icons.write(f"{gameName.lower()}={coverImage}||{coverImageText}\n")
                return

        log("failed to fetch icon from SGDB")
    else:
        log(f"SGDB doesn't seem to have any entries for {gameName}")


def getGameSteamID():
    global gameSteamID

    if not gameName:
        gameSteamID = 0
        return 0

    if gameSteamID:
        log(f"steam app ID {gameSteamID} was already set for {gameName}")
        return gameSteamID

    r = makeWebRequest(f"https://api.steampowered.com/IStoreService/GetAppList/v1/?key={steamAPIKey}&format=json")
    if r == "error":
        return 0

    sleep(0.2)

    if r.status_code == 403:
        error("Forbidden, Access to the steam API has been denied, please verify your steam API key")
        exit()

    if r.status_code != 200:
        error(f"error code {r.status_code} met when requesting list of games in order to obtain an icon for {gameName}, ignoring")
        return 0

    response = safeJson(r, "Steam GetAppList")
    if not response:
        return 0

    apps = response.get("response", {}).get("apps", [])

    for i in apps:
        if gameName.lower() == i["name"].lower():
            if gameSteamID == 0:
                log(f"steam app ID {i['appid']} found for {gameName}")
            gameSteamID = i["appid"]
            return gameSteamID

    # for handling game demos
    if " demo" in gameName.lower():
        tempGameName = gameName.lower().replace(" demo", "")
        for i in apps:
            if tempGameName == i["name"].lower():
                if gameSteamID == 0:
                    log(f"steam app ID {i['appid']} found for {gameName}")
                gameSteamID = i["appid"]
                return gameSteamID

    log(f"could not find the steam app ID for {gameName}")
    gameSteamID = 0
    return 0


def getImageFromStorepage():
    global coverImage
    global coverImageText

    if gameSteamID == 0:
        coverImage = None
        coverImageText = None
        return

    log("getting icon from the steam store")
    try:
        r = makeWebRequest(f"https://store.steampowered.com/api/appdetails?appids={gameSteamID}")
        if r == "error":
            return

        sleep(0.2)

        if r.status_code != 200:
            error(f"error code {r.status_code} met when requesting store details for {gameName}, ignoring")
            coverImage = None
            coverImageText = None
            return

        response = safeJson(r, f"Steam store details ({gameName})")
        if not response:
            coverImage = None
            coverImageText = None
            return

        app_data = response.get(str(gameSteamID), {})
        if not app_data.get("success") or "data" not in app_data:
            coverImage = None
            coverImageText = None
            return

        coverImage = app_data["data"].get("header_image")
        coverImageText = f"{gameName} on Steam" if coverImage else None

        if coverImage:
            log(f"successfully found steam's icon for {gameName}")

    except Exception as e:
        error(f"Exception {e} raised when trying to fetch {gameName}'s icon thru steam, ignoring")
        coverImage = None
        coverImageText = None


def getGameReviews(retries=0):
    global gameReviewScore
    global gameReviewString

    if retries > 3:
        return

    r = makeWebRequest(f"https://store.steampowered.com/appreviews/{gameSteamID}?json=1")
    if r == "error":
        return

    sleep(0.2)

    if r.status_code != 200:
        error(f"error code {r.status_code} met when requesting the review score for {gameName}, ignoring")
        return

    response = safeJson(r, f"Steam reviews ({gameName})")
    if not response:
        return

    if response.get("success") != 1:
        getGameReviews(retries + 1)
        return

    summary = response.get("query_summary", {})

    if summary.get("total_positive", 0) == 0 or summary.get("total_reviews", 0) == 0:
        return

    gameReviewScore = round((summary["total_positive"] / summary["total_reviews"]) * 100, 2)
    gameReviewString = summary.get("review_score_desc", "")


def getGameImage():
    global coverImage
    global coverImageText

    coverImage = None
    coverImageText = None

    log(f"fetching icon for {gameName}")

    if exists(f"{BASE_DIR}/data/icons.txt"):
        with open(f"{BASE_DIR}/data/icons.txt", "r") as icons:
            for i in icons:
                game = i.strip().split("=", 1)
                if len(game) == 2 and gameName.lower() == game[0]:
                    coverData = game[1].split("||")
                    coverImage = coverData[0] or None
                    coverImageText = coverData[1] if len(coverData) >= 2 and coverData[1] else None
                    log(f"found icon for {gameName} in cache")
                    return

    log("no image found in cache")

    if gridEnabled and not coverImage:
        getImageFromSGDB()

    if appID != defaultAppID and appID != defaultLocalAppID and not coverImage:
        getImageFromDiscord()

    if steamStoreCoverartBackup and not coverImage:
        getImageFromStorepage()


def getGamePrice():
    r = makeWebRequest(f"https://store.steampowered.com/api/appdetails?appids={gameSteamID}&cc={steamStoreRegion}")
    if r == "error":
        return None

    sleep(0.2)

    if r.status_code != 200:
        error(f"error code {r.status_code} met when requesting price for {gameName}, ignoring")
        return None

    response = safeJson(r, f"Steam price ({gameName})")
    if not response:
        return None

    app_data = response.get(str(gameSteamID), {})
    if not app_data.get("success") or "data" not in app_data:
        return None

    data = app_data["data"]
    if data.get("is_free"):
        return "Free"

    if "price_overview" not in data:
        log(f"No price data found for {gameSteamID}")
        return None

    priceFormatted = data["price_overview"]["final_formatted"]

    discount = data["price_overview"].get("discount_percent", 0)
    if discount > 0:
        priceFormatted = f"{priceFormatted} (-{discount}%)"

    return priceFormatted


def getWebScrapePresence():
    global isPlayingSteamGame
    global isPlayingLocalGame
    global gameName
    global gameSteamID

    cookiesPath = f"{BASE_DIR}/cookies.txt"
    if not exists(cookiesPath):
        print("cookies.txt not found, this is because `WEB_SCRAPE` is enabled in the config")
        return

    try:
        cj = cookielib.MozillaCookieJar(cookiesPath)
        cj.load()
    except Exception as e:
        error(f"failed to load cookies.txt: {e}")
        return

    for i in userID.split(","):
        URL = f"https://steamcommunity.com/profiles/{i}/"
        sleep(0.2)

        # Standalone POST so Steam cookies never leak into the shared httpSession
        try:
            page = requests.post(
                URL,
                cookies=cj,
                headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"},
                timeout=(5, 15)
            )
        except requests.exceptions.SSLError as e:
            error(f"TLS/SSL error while web scraping {URL}: {e}")
            return
        except requests.exceptions.RequestException as e:
            error(f"error caught while web scraping data from {URL}, ignoring\n    error: {e}")
            return

        if page.status_code == 403:
            error("Forbidden, Access to Steam has been denied, please verify that your cookies are up to date")
        elif page.status_code != 200:
            error(f"error code {page.status_code} met when trying to fetch game thru webscraping, ignoring")
        else:
            soup = BeautifulSoup(page.content, "html.parser")
            for element in soup.find_all("div", class_="profile_in_game_name"):
                result = element.text.strip()
                if result and "Last Online" not in result:
                    isPlayingSteamGame = False
                    isPlayingLocalGame = False
                    gameSteamID = 0
                    gameName = result
                    return


def getSteamPresence():
    global isPlayingSteamGame
    global isPlayingLocalGame
    global gameSteamID

    r = makeWebRequest(f"https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/?key={steamAPIKey}&format=json&steamids={userID}")
    sleep(0.2)

    if r == "error":
        return gameName

    if r.status_code == 403:
        error("Forbidden, Access to the steam API has been denied, please verify your steam API key")
        exit()

    if r.status_code != 200:
        error(f"error code {r.status_code} met when trying to fetch game, ignoring")
        return gameName

    response = safeJson(r, "Steam GetPlayerSummaries")
    if not response:
        return gameName

    players = response.get("response", {}).get("players", [])

    if len(players) != userID.count(",") + 1:
        error("There seems to be an incorrect account ID given, please verify that your user ID(s) are correct")

    sorted_response = []
    for steam_id in userID.split(","):
        for player in players:
            if player["steamid"] == steam_id:
                sorted_response.append(player)
                break

    for player in sorted_response:
        if "gameextrainfo" in player:
            game_title = player["gameextrainfo"]
            if game_title != gameName:
                log(f"found game {game_title} played by {player['personaname']}")
            isPlayingSteamGame = True
            isPlayingLocalGame = False
            gameSteamID = int(player["gameid"]) if "gameid" in player else 0
            return game_title

    isPlayingSteamGame = False
    gameSteamID = 0
    return ""


def getSteamRichPresence():
    global gameRichPresence

    for i in userID.split(","):
        URL = f"https://steamcommunity.com/miniprofile/{int(i) - 76561197960265728}"
        pageRequest = makeWebRequest(URL)
        if pageRequest == "error":
            return

        sleep(0.2)

        if pageRequest.status_code != 200:
            error(f"status code {pageRequest.status_code} returned whilst trying to fetch the enhanced rich presence info for steam user ID `{i}`, ignoring function")
            return

        soup = BeautifulSoup(pageRequest.content, "html.parser")

        miniGameName = soup.find("span", class_="miniprofile_game_name")
        if miniGameName is not None:
            mini_text = miniGameName.get_text(strip=True)
            if mini_text and gameName != mini_text:
                break

        rich_presence = soup.find("span", class_="rich_presence")
        if rich_presence is not None:
            gameRichPresence = rich_presence.get_text(strip=True)
        else:
            gameRichPresence = ""


# --- Discord Detectable Games Cache (12h TTL, indexed by Steam SKU + Title) ---
def getCustomGameIDs():
    global customGameIDsCache
    global customGameIDsLastMtime

    path = f"{BASE_DIR}/data/customGameIDs.json"
    if not exists(path):
        customGameIDsCache = {}
        customGameIDsLastMtime = None
        return customGameIDsCache

    try:
        currentMtime = getmtime(path)
    except OSError:
        return customGameIDsCache

    if currentMtime == customGameIDsLastMtime:
        return customGameIDsCache

    try:
        with open(path, "r") as f:
            raw = json.load(f)
        normalized = {}
        for name, cid in raw.items():
            normalized[removeChars(name.lower(), IGNORED_CHARS)] = str(cid)
            normalized[removeChars((name + " demo").lower(), IGNORED_CHARS)] = str(cid)
        customGameIDsCache = normalized
        customGameIDsLastMtime = currentMtime
        log(f"loaded {len(raw)} custom discord game IDs from disk")
    except (OSError, json.JSONDecodeError) as e:
        error(f"failed to load customGameIDs.json, keeping previous entries: {e}")

    return customGameIDsCache


def refreshDiscordGamesCache(force=False):
    global discordGamesCache
    global discordSteamIdCache
    global discordCacheTimestamp

    now = time()
    hasExistingCache = bool(discordGamesCache or discordSteamIdCache)
    if not force and hasExistingCache and (now - discordCacheTimestamp) < DISCORD_CACHE_TTL:
        return True

    log("refreshing Discord detectable games cache...")
    r = makeWebRequest("https://discord.com/api/v10/applications/detectable")

    if r == "error" or r.status_code != 200:
        status = "request error" if r == "error" else f"status code {r.status_code}"
        if hasExistingCache:
            error(f"failed to refresh Discord games cache ({status}); keeping existing cache and retrying in 10 minutes")
            discordCacheTimestamp = now - DISCORD_CACHE_TTL + DISCORD_CACHE_RETRY_DELAY
            return True
        error(f"failed to fetch Discord detectable games ({status})")
        return False

    data = safeJson(r, "Discord detectable games")
    if not isinstance(data, list):
        if hasExistingCache:
            discordCacheTimestamp = now - DISCORD_CACHE_TTL + DISCORD_CACHE_RETRY_DELAY
            return True
        return False

    newTitleCache = {}
    newSteamIdCache = {}

    for entry in data:
        entry_id = entry.get("id")
        entry_name = entry.get("name")
        if not entry_id or not entry_name:
            continue

        cid = str(entry_id)

        # Index Steam App IDs from Discord's third_party_skus
        skus = entry.get("third_party_skus")
        if isinstance(skus, list):
            for sku in skus:
                if isinstance(sku, dict) and sku.get("distributor") == "steam":
                    sku_id = sku.get("id") or sku.get("sku")
                    if sku_id:
                        steam_id_str = str(sku_id).strip()
                        if steam_id_str and steam_id_str not in newSteamIdCache:
                            newSteamIdCache[steam_id_str] = cid

        # Index normalized names and aliases
        names = [entry_name, entry_name + " demo"]
        if "aliases" in entry and isinstance(entry["aliases"], list):
            names.extend(entry["aliases"])

        for name in names:
            key = removeChars(name.lower(), IGNORED_CHARS)
            if key not in newTitleCache:
                newTitleCache[key] = cid

    discordGamesCache = newTitleCache
    discordSteamIdCache = newSteamIdCache
    discordCacheTimestamp = now
    log(
        f"cached {len(data)} Discord games "
        f"({len(newSteamIdCache)} Steam SKU links, {len(newTitleCache)} titles/aliases) for 12 hours"
    )
    return True


def getGameDiscordID():
    global appID
    log(f"looking up Discord game ID for {gameName}")

    target = removeChars(gameName.lower(), IGNORED_CHARS)

    # 1. Check user's manual custom overrides first
    customIDs = getCustomGameIDs()
    if target in customIDs:
        appID = customIDs[target]
        log(f"found custom Discord game ID {appID} for {target}")
        return

    # Refresh 12-hour cache if empty or expired
    refreshDiscordGamesCache()

    # 2. Exact match by Steam App ID via Discord's third_party_skus
    if gameSteamID:
        steam_id_str = str(gameSteamID)
        if steam_id_str in discordSteamIdCache:
            appID = discordSteamIdCache[steam_id_str]
            log(f"matched Discord game ID {appID} via Steam App ID {steam_id_str}")
            return

    # 3. Fallback to normalized title/alias match
    if target in discordGamesCache:
        appID = discordGamesCache[target]
        log(f"found cached Discord game ID {appID} for {target}")
        return

    # 4. Fallback to default app ID (real title will be pushed via pypresence 4.6+ override)
    if isPlayingLocalGame:
        log(f"could not find the discord game ID for {gameName}, defaulting to the secondary, local game ID")
        appID = str(defaultLocalAppID)
        return

    log(f"could not find the discord game ID for {gameName}, defaulting to the default game ID")
    appID = str(defaultAppID)


def getImageFromDiscord():
    global coverImage
    global coverImageText

    log("getting icon from Discord")

    try:
        r = makeWebRequest(f"https://discord.com/api/v10/applications/{appID}/rpc")
        if r == "error":
            return

        if r.status_code != 200:
            error(f"status code {r.status_code} returned when requesting more info about {gameName} from Discord, ignoring")
            coverImage = None
            coverImageText = None
            return

        response = safeJson(r, f"Discord RPC app info ({gameName})")
        if not response:
            coverImage = None
            coverImageText = None
            return

        icon_hash = response.get("icon")
        if not icon_hash:
            coverImage = None
            coverImageText = None
            return

        coverImage = f"https://cdn.discordapp.com/app-icons/{appID}/{icon_hash}.webp"
        coverImageText = response.get("name") or gameName
        log(f"successfully found Discord icon for {gameName}")

    except Exception as e:
        error(f"Exception {e} raised when trying to fetch {gameName}'s icon from Discord, ignoring")
        coverImage = None
        coverImageText = None


def getLocalPresence():
    global gameName
    global startTime
    global isPlayingLocalGame
    global isPlayingSteamGame
    global gameSteamID

    config = getConfigFile()
    localGames = list(map(str.lower, config["LOCAL_GAMES"]["GAMES"]))

    gameFound = False

    try:
        processCreationTimes = []
        processNames = []

        for proc in psutil.process_iter():
            try:
                processCreationTimes.append(int(proc.create_time()))
                processNames.append(proc.name().lower())
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
    except Exception:
        return

    for game in localGames:
        if game in processNames:
            processCreationTime = processCreationTimes[processNames.index(game)]
            processName = game

            if not isPlaying:
                log(f"found {processName} running locally")

            gameFound = True
            break

    if not gameFound:
        isPlayingLocalGame = False
        return

    gamesFilePath = f"{BASE_DIR}/data/games.txt"
    if exists(gamesFilePath):
        with open(gamesFilePath, "r+") as gamesFile:
            for i in gamesFile:
                game = i.strip().split("=", 1)
                if len(game) == 2 and game[0].lower() == processName.lower():
                    gameName = game[1]
                    startTime = processCreationTime
                    isPlayingLocalGame = True
                    isPlayingSteamGame = False
                    gameSteamID = 0

                    if not isPlaying:
                        log(f"found name for {gameName} on disk")
                    return

            log(f"could not find a name for {processName}, adding an entry to games.txt")
            gamesFile.write(f"{processName}={processName.title()}\n")
    else:
        log("games.txt does not exist, creating one")
        with open(gamesFilePath, "a") as gamesFile:
            gamesFile.write(f"{processName}={processName.title()}\n")

    isPlayingLocalGame = True
    isPlayingSteamGame = False
    gameSteamID = 0
    gameName = processName.title()
    startTime = processCreationTime


def setPresenceDetails():
    global activeRichPresence
    global startTime
    global currentGameBlacklisted

    details = None
    state = None
    buttons = None

    if gameName.casefold() in map(str.casefold, blacklist):
        if not currentGameBlacklisted:
            log(f"{gameName} is in blacklist, not creating RPC object.")
            currentGameBlacklisted = True
        return

    currentGameBlacklisted = False

    if whitelist and gameName.casefold() not in map(str.casefold, whitelist):
        log(f"{gameName} is not in whitelist, not creating RPC object.")
        return

    isFallbackApp = (appID == defaultAppID or appID == defaultLocalAppID)

    if isFallbackApp:
        details = gameName

    if gameRichPresence:
        if details is None:
            log(f"setting the details for {gameName} to `{gameRichPresence}`")
            details = gameRichPresence
        elif state is None:
            log(f"setting the state for {gameName} to `{gameRichPresence}`")
            state = gameRichPresence

    activeRichPresence = gameRichPresence

    if state is None and gameReviewScore != 0:
        state = f"{gameReviewString} - {gameReviewScore}%"

    if addSteamStoreButton and gameSteamID != 0:
        price = getGamePrice()
        log(f"price of {gameName} - {price}")
        if price is not None:
            label = f"{gameName} on steam - {price}"
            if len(label) > 32:
                label = f"{gameName} - {price}"
            if len(label) > 32:
                label = f"get it on steam! - {price}"
            if len(label) > 32:
                label = f"on steam! - {price}"

            buttons = [{"label": label[:32], "url": f"https://store.steampowered.com/app/{gameSteamID}"}]

    if not startTime:
        startTime = int(time())

    large_image = coverImage or None
    large_text = clean_rpc_text(coverImageText) if large_image else None
    small_image = customIconURL or None
    small_text = clean_rpc_text(customIconText) if small_image else None

    update_kwargs = {
        "details": clean_rpc_text(details),
        "state": clean_rpc_text(state),
        "start": int(startTime),
        "large_image": large_image,
        "large_text": large_text,
        "small_image": small_image,
        "small_text": small_text,
        "buttons": buttons,
    }

    # Override generic fallback title ("a game on steam") with the real game name when supported
    if isFallbackApp:
        clean_name = clean_rpc_text(gameName)
        if SUPPORTS_RPC_NAME and clean_name:
            update_kwargs["name"] = clean_name
        if SUPPORTS_STATUS_DISPLAY_TYPE and update_kwargs["details"]:
            update_kwargs["status_display_type"] = StatusDisplayType.DETAILS

    log("pushing presence to Discord")
    try:
        res = RPC.update(**update_kwargs)
        log(f"Discord RPC response: {res}")
    except Exception as e:
        if "name" in update_kwargs or "status_display_type" in update_kwargs:
            error(f"RPC update with name/status_display_type override failed ({e}); retrying with standard payload")
            update_kwargs.pop("name", None)
            update_kwargs.pop("status_display_type", None)
            try:
                res = RPC.update(**update_kwargs)
                log(f"Discord RPC response (fallback payload): {res}")
            except Exception as retry_err:
                error(f"pushing presence failed...\nError encountered: {retry_err}")
        else:
            error(f"pushing presence failed...\nError encountered: {e}")


def verifyProjectVersion():
    metaFile = getMetaFile()
    if metaFile["structure-version"] == "0":
        print("----------------------------------------------------------")
        log("updating meta.json's structure-version to `1`")
        log("importing libraries for meta update")
        try:
            import shutil
        except ImportError:
            error("import error whilst importing `shutil`, exiting")
            exit()

        if not os.path.exists(f"{BASE_DIR}/data"):
            log(f"creating {BASE_DIR}/data/")
            os.makedirs(f"{BASE_DIR}/data")

        expectedFiles = {
            "icons.txt": "",
            "games.txt": "",
            "customGameIDs.json": "{}"
        }

        for i, content in expectedFiles.items():
            if not os.path.exists(f"{BASE_DIR}/{i}"):
                log(f"creating file `{i}` with content `{content}`")
                with open(f"{BASE_DIR}/{i}", "w") as f:
                    f.write(content)

        try:
            log(f"moving {BASE_DIR}/icons.txt")
            shutil.move(f"{BASE_DIR}/icons.txt", f"{BASE_DIR}/data/icons.txt")
            log(f"moving {BASE_DIR}/games.txt")
            shutil.move(f"{BASE_DIR}/games.txt", f"{BASE_DIR}/data/games.txt")
            log(f"moving {BASE_DIR}/customGameIDs.json")
            shutil.move(f"{BASE_DIR}/customGameIDs.json", f"{BASE_DIR}/data/customGameIDs.json")
            log(f"moving {BASE_DIR}/meta.json")
            shutil.move(f"{BASE_DIR}/meta.json", f"{BASE_DIR}/data/meta.json")

            writeToMetaFile(["structure-version"], "1")
        except Exception as e:
            error(f"error encountered whilst trying to update the config-version to version 1, exiting\nError encountered: {e}")
            exit()
        print("----------------------------------------------------------")
    elif metaFile["structure-version"] == "1":
        print("----------------------------------------------------------")
        log("program's current folder structure version is up to date...")
        print("----------------------------------------------------------")
    else:
        error("invalid structure-version found in meta.json, exiting")
        exit()


def checkForUpdate():
    URL = "https://api.github.com/repos/JustTemmie/steam-presence/releases/latest"
    r = makeWebRequest(URL)
    if r == "error":
        return

    if r.status_code != 200:
        error(f"status code {r.status_code} received when trying to find latest version of steam presence, ignoring")
        return

    data = safeJson(r, "GitHub update check")
    if not data or "tag_name" not in data:
        return

    newestVersion = data["tag_name"]

    parsableCurrentVersion = currentVersion.replace("v", "").split(".")
    parsableNewestVersion = newestVersion.replace("v", "").split(".")

    for i in [parsableNewestVersion, parsableCurrentVersion]:
        while len(i) < 4:
            i.append(0)

    for new, old in zip(parsableNewestVersion, parsableCurrentVersion):
        if int(new) > int(old):
            print("----------------------------------------------------------")
            print("there's a newer update available!")
            print(f"if you wish to update from `{currentVersion}` to `{newestVersion}` simply run `git pull` from the terminal/cmd in the same folder as main.py")
            print(f"commits made in this time frame: https://github.com/JustTemmie/steam-presence/compare/{currentVersion}...{newestVersion}")
            print("----------------------------------------------------------")
            if int(parsableNewestVersion[0]) == 2:
                print("DO NOTE, UPDATING TO VERSION 2 OF STEAM PRESENCE WILL REQUIRE YOU TO COMPLETELY REDO YOUR CONFIG FILE")
                print("----------------------------------------------------------")
            return
        if int(old) > int(new):
            return


def closeRPC():
    global RPC
    if RPC is None:
        return
    try:
        RPC.clear()
        RPC.close()
    except Exception as e:
        error(f"error closing previous RPC connection (ignoring): {e}")
    finally:
        RPC = None


def parseUserIDs(raw_user_ids):
    if isinstance(raw_user_ids, str):
        return raw_user_ids
    elif isinstance(raw_user_ids, list):
        return ",".join(str(i) for i in raw_user_ids)
    else:
        error(
            'type error whilst reading the USER_IDS field, please make sure the formatting is correct\n'
            'it should be something like `"USER_IDS": "76561198845672697",`'
        )
        exit()


def main():
    global currentVersion
    currentVersion = "v1.12.4"

    checkForUpdate()
    verifyProjectVersion()

    if not (SUPPORTS_RPC_NAME and SUPPORTS_STATUS_DISPLAY_TYPE):
        log("note: installed pypresence is older than 4.6; run `python3 -m pip install -U pypresence` to enable real game title overrides on fallback games")

    global userID
    global steamAPIKey
    global localGames
    global defaultAppID
    global defaultLocalAppID
    global blacklist
    global whitelist
    global currentGameBlacklisted
    currentGameBlacklisted = False

    global appID
    global startTime
    global gameName
    global gameRichPresence
    global activeRichPresence
    global gameSteamID
    global gameReviewScore
    global gameReviewString
    global isPlaying
    global isPlayingLocalGame
    global isPlayingSteamGame

    global coverImage
    global coverImageText

    global RPC
    global sgdb

    global gridEnabled
    global steamStoreCoverartBackup
    global customIconURL
    global customIconText

    global addSteamStoreButton
    global steamStoreRegion

    log("loading config file")
    config = getConfigFile(force=True)
    lastAppliedConfig = None
    loadedGridKey = None
    sgdb = None

    # declare runtime state
    isPlaying = False
    isPlayingLocalGame = False
    isPlayingSteamGame = False
    startTime = 0
    coverImage = None
    coverImageText = None
    gameSteamID = 0
    gameReviewScore = 0
    gameReviewString = ""
    gameName = ""
    previousGameName = ""
    gameRichPresence = ""
    activeRichPresence = "beaver"
    RPC = None

    # Pre-warm the 12-hour Discord games cache once at startup
    refreshDiscordGamesCache()

    log("everything is ready!")
    print("----------------------------------------------------------")

    try:
        while True:
            # Only reads disk & parses JSON when config.json's modified timestamp changes
            config = getConfigFile()
            if config is not lastAppliedConfig:
                steamAPIKey = config["STEAM_API_KEY"]
                userID = parseUserIDs(config["USER_IDS"])
                defaultAppID = str(config["DISCORD_APPLICATION_ID"])
                defaultLocalAppID = str(config["LOCAL_GAMES"]["LOCAL_DISCORD_APPLICATION_ID"])
                doLocalGames = config["LOCAL_GAMES"]["ENABLED"]
                localGames = config["LOCAL_GAMES"]["GAMES"]
                blacklist = config["BLACKLIST"]
                whitelist = config["WHITELIST"]

                steamStoreCoverartBackup = config["COVER_ART"]["USE_STEAM_STORE_FALLBACK"]
                gridEnabled = config["COVER_ART"]["STEAM_GRID_DB"]["ENABLED"]
                gridKey = config["COVER_ART"]["STEAM_GRID_DB"]["STEAM_GRID_API_KEY"]

                if gridEnabled and (sgdb is None or gridKey != loadedGridKey):
                    log("initializing the SteamGrid database...")
                    sgdb = SteamGridDB(gridKey)
                    loadedGridKey = gridKey

                doCustomIcon = config["CUSTOM_ICON"]["ENABLED"]
                if doCustomIcon:
                    customIconURL = config["CUSTOM_ICON"]["URL"]
                    customIconText = config["CUSTOM_ICON"]["TEXT"]
                else:
                    customIconURL = None
                    customIconText = None

                doWebScraping = config["WEB_SCRAPE"]

                doCustomGame = config["GAME_OVERWRITE"]["ENABLED"]
                customGameName = config["GAME_OVERWRITE"]["NAME"]
                customGameStartOffset = config["GAME_OVERWRITE"]["SECONDS_SINCE_START"]

                doSteamRichPresence = config["FETCH_STEAM_RICH_PRESENCE"]
                fetchSteamReviews = config["FETCH_STEAM_REVIEWS"]
                addSteamStoreButton = config["ADD_STEAM_STORE_BUTTON"]
                steamStoreRegion = config["STEAM_STORE_REGION"]

                lastAppliedConfig = config

            if doCustomGame:
                gameName = customGameName
                isPlayingLocalGame = False
                isPlayingSteamGame = False
            else:
                gameName = getSteamPresence()

                if gameName == "" and doLocalGames:
                    getLocalPresence()

                if gameName == "" and doWebScraping:
                    getWebScrapePresence()

                if doSteamRichPresence and isPlayingSteamGame:
                    getSteamRichPresence()
                elif not isPlayingSteamGame:
                    gameRichPresence = ""

            if previousGameName != gameName:
                if gameName == "":
                    if isPlaying:
                        log(f"closing previous rich presence object, no longer playing {previousGameName}")
                        print("----------------------------------------------------------")
                        closeRPC()

                        previousGameName = ""
                        startTime = 0
                        gameSteamID = 0
                        gameReviewScore = 0
                        gameRichPresence = ""
                        activeRichPresence = "beaver"
                        isPlaying = False
                        isPlayingLocalGame = False
                        isPlayingSteamGame = False
                else:
                    if doCustomGame:
                        gameSteamID = 0

                    getGameSteamID()

                    if fetchSteamReviews:
                        if gameSteamID != 0:
                            getGameReviews()
                        else:
                            gameReviewScore = 0

                    if not isPlayingLocalGame:
                        startTime = int(time())

                    if doCustomGame:
                        log(f"using custom game '{customGameName}'")
                        if customGameStartOffset != 0:
                            startTime = int(time() - customGameStartOffset)

                    log(f"game changed, updating to '{gameName}'")

                    getGameDiscordID()
                    getGameImage()

                    if isPlaying:
                        log(f"RPC for {previousGameName} still open, closing it")
                        closeRPC()

                    log(f"creating new rich presence object for {gameName} (appID={appID})")
                    try:
                        RPC = Presence(client_id=str(appID))
                        RPC.connect()
                    except Exception as e:
                        error(f"failed to connect to Discord RPC: {e}")
                        RPC = None
                        isPlaying = False
                        previousGameName = ""
                        sleep(30 * (userID.count(",") + 1))
                        continue

                    setPresenceDetails()

                    isPlaying = True
                    previousGameName = gameName

                    print("----------------------------------------------------------")

            if activeRichPresence != gameRichPresence and isPlaying and not currentGameBlacklisted:
                setPresenceDetails()
                print("----------------------------------------------------------")

            sleep(30 * (userID.count(",") + 1))

    except KeyboardInterrupt:
        log("shutting down cleanly...")
        closeRPC()
        try:
            httpSession.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
