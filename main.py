# creating rich presences for discord
from time import sleep, time

# for errors
from datetime import datetime

# for loading the config file
import json
from os.path import exists, dirname, abspath

# for restarting the script on a failed run
import sys
import os

BASE_DIR = dirname(abspath(__file__))

try:
    # requesting data from steam's API
    import requests

    # creating rich presences for discord
    from pypresence import Presence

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

        from pypresence import Presence
        from steamgrid import SteamGridDB
        from bs4 import BeautifulSoup
        import psutil
        import requests
        import http.cookiejar as cookielib

        print("\npackages installed and imported successfully!")
    else:
        sys.exit(1)


# shorthand for logs and errors
def log(message):
    print(f"[{datetime.now().strftime('%b %d %Y - %H:%M:%S')}] {message}")


def error(message):
    print(f"    ERROR: [{datetime.now().strftime('%b %d %Y - %H:%M:%S')}] {message}")


def makeWebRequest(URL, loops=0):
    try:
        r = requests.get(
            URL,
            headers={
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"
            },
            timeout=15
        )
        return r
    except Exception as e:
        if loops > 10:
            error(f"falling back... the script got caught in a loop while fetching data from `{URL}`")
            return "error"
        elif "104 'Connection reset by peer'" in str(e):
            return makeWebRequest(URL, loops + 1)
        else:
            return "error"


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


# opens the config file and loads the data
def getConfigFile():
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
        with open(f"{BASE_DIR}/config.json", "r") as f:
            userSettings = json.load(f)

    elif exists(f"{BASE_DIR}/exampleconfig.json"):
        with open(f"{BASE_DIR}/exampleconfig.json", "r") as f:
            userSettings = json.load(f)

    else:
        error("Config file not found. Please read the readme and create a config file.")
        exit()

    settings = {**defaultSettings, **userSettings}
    for key, value in defaultSettings.items():
        if key in settings and isinstance(value, dict):
            settings[key] = {**value, **settings[key]}

    return settings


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

    gridIcons = sgdb.get_icons_by_gameid(game_ids=[gridAppID])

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
        return

    sleep(0.2)

    if r.status_code == 403:
        error("Forbidden, Access to the steam API has been denied, please verify your steam API key")
        exit()

    if r.status_code != 200:
        error(f"error code {r.status_code} met when requesting list of games in order to obtain an icon for {gameName}, ignoring")
        return

    response = r.json()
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

        response = r.json()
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

    response = r.json()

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

    response = r.json()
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

    if not exists(f"{BASE_DIR}/cookies.txt"):
        print("cookies.txt not found, this is because `WEB_SCRAPE` is enabled in the config")
        return

    cj = cookielib.MozillaCookieJar(f"{BASE_DIR}/cookies.txt")
    cj.load()

    for i in userID.split(","):
        URL = f"https://steamcommunity.com/profiles/{i}/"
        sleep(0.2)

        try:
            page = requests.post(URL, cookies=cj, timeout=15)
        except requests.exceptions.RetryError as e:
            log(f"failed connecting to {URL}, perhaps steam is down for maintenance?\n    error:{e}")
            return
        except Exception as e:
            error(f"error caught while web scraping data from {URL}, ignoring\n    error:{e}")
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

    response = r.json()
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
        try:
            pageRequest = makeWebRequest(URL)
        except requests.exceptions.RetryError as e:
            log(f"failed connecting to {URL}, perhaps steam is down for maintenance?\n    error:{e}")
            return
        except Exception as e:
            error(f"error caught while fetching enhanced RPC data from {URL}, ignoring\n    error:{e}")
            return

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


def getGameDiscordID(loops=0):
    global appID
    log(f"fetching the Discord game ID for {gameName}")
    r = makeWebRequest("https://discord.com/api/v10/applications/detectable")

    if r == "error":
        if loops > 3:
            error("failed to fetch the list of discord's game IDs")
            response = []
        else:
            getGameDiscordID(loops + 1)
            return
    elif r.status_code != 200:
        error(f"status code {r.status_code} returned whilst trying to find the game's ID from discord")
        response = []
    else:
        response = r.json()

    ignoredChars = "®©™℠"

    if exists(f"{BASE_DIR}/data/customGameIDs.json"):
        with open(f"{BASE_DIR}/data/customGameIDs.json", "r") as f:
            gameIDsFile = json.load(f)
            log(f"loaded {len(gameIDsFile)} custom discord game IDs from disk")
            for name, cid in gameIDsFile.items():
                response.append({"name": name, "id": cid})

    target = removeChars(gameName.lower(), ignoredChars)
    for i in response:
        gameNames = [i["name"], i["name"] + " demo"]
        if "aliases" in i:
            gameNames.extend(i["aliases"])

        gameNames = [removeChars(name.lower(), ignoredChars) for name in gameNames]

        if target in gameNames:
            log(f"found the discord game ID for {target}")
            appID = str(i["id"])
            return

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

        response = r.json()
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

    if exists(f"{BASE_DIR}/data/games.txt"):
        with open(f"{BASE_DIR}/data/games.txt", "r+") as gamesFile:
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
        with open(f"{BASE_DIR}/data/games.txt", "a") as gamesFile:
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

    if appID == defaultAppID or appID == defaultLocalAppID:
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

    log("pushing presence to Discord")
    try:
        res = RPC.update(
            details=clean_rpc_text(details),
            state=clean_rpc_text(state),
            start=int(startTime),
            large_image=large_image,
            large_text=large_text,
            small_image=small_image,
            small_text=small_text,
            buttons=buttons
        )
        log(f"Discord RPC response: {res}")
    except Exception as e:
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
    try:
        r = requests.get(URL, timeout=10)
    except Exception as e:
        error(f"failed to check if a newer version is available, falling back...\nfull error: {e}")
        return

    if r.status_code != 200:
        error(f"status code {r.status_code} received when trying to find latest version of steam presence, ignoring")
        return

    newestVersion = r.json()["tag_name"]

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
    try:
        RPC.clear()
        RPC.close()
    except Exception as e:
        error(f"error closing previous RPC connection (ignoring): {e}")


def main():
    global currentVersion
    currentVersion = "v1.12.4"

    checkForUpdate()
    verifyProjectVersion()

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
    config = getConfigFile()

    steamAPIKey = config["STEAM_API_KEY"]
    defaultAppID = str(config["DISCORD_APPLICATION_ID"])
    defaultLocalAppID = str(config["LOCAL_GAMES"]["LOCAL_DISCORD_APPLICATION_ID"])
    doLocalGames = config["LOCAL_GAMES"]["ENABLED"]
    localGames = config["LOCAL_GAMES"]["GAMES"]
    blacklist = config["BLACKLIST"]
    whitelist = config["WHITELIST"]

    steamStoreCoverartBackup = config["COVER_ART"]["USE_STEAM_STORE_FALLBACK"]
    gridEnabled = config["COVER_ART"]["STEAM_GRID_DB"]["ENABLED"]
    gridKey = config["COVER_ART"]["STEAM_GRID_DB"]["STEAM_GRID_API_KEY"]

    doCustomIcon = config["CUSTOM_ICON"]["ENABLED"]
    doWebScraping = config["WEB_SCRAPE"]

    doCustomGame = config["GAME_OVERWRITE"]["ENABLED"]
    customGameName = config["GAME_OVERWRITE"]["NAME"]
    customGameStartOffset = config["GAME_OVERWRITE"]["SECONDS_SINCE_START"]

    doSteamRichPresence = config["FETCH_STEAM_RICH_PRESENCE"]
    fetchSteamReviews = config["FETCH_STEAM_REVIEWS"]
    addSteamStoreButton = config["ADD_STEAM_STORE_BUTTON"]
    steamStoreRegion = config["STEAM_STORE_REGION"]

    customIconURL = None
    customIconText = None

    userID = ""
    if isinstance(config["USER_IDS"], str):
        userID = config["USER_IDS"]
    elif isinstance(config["USER_IDS"], list):
        userID = ",".join(str(i) for i in config["USER_IDS"])
    else:
        error(
            'type error whilst reading the USER_IDS field, please make sure the formatting is correct\n'
            'it should be something like `"USER_IDS": "76561198845672697",`'
        )
        exit()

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

    if doCustomIcon:
        log("loading custom icon")
        customIconURL = config["CUSTOM_ICON"]["URL"]
        customIconText = config["CUSTOM_ICON"]["TEXT"]

    if gridEnabled:
        log("initializing the SteamGrid database...")
        sgdb = SteamGridDB(gridKey)

    log("everything is ready!")
    print("----------------------------------------------------------")

    while True:
        config = getConfigFile()

        steamAPIKey = config["STEAM_API_KEY"]
        defaultAppID = str(config["DISCORD_APPLICATION_ID"])
        defaultLocalAppID = str(config["LOCAL_GAMES"]["LOCAL_DISCORD_APPLICATION_ID"])
        doLocalGames = config["LOCAL_GAMES"]["ENABLED"]
        localGames = config["LOCAL_GAMES"]["GAMES"]
        blacklist = config["BLACKLIST"]
        whitelist = config["WHITELIST"]

        steamStoreCoverartBackup = config["COVER_ART"]["USE_STEAM_STORE_FALLBACK"]
        gridEnabled = config["COVER_ART"]["STEAM_GRID_DB"]["ENABLED"]
        gridKey = config["COVER_ART"]["STEAM_GRID_DB"]["STEAM_GRID_API_KEY"]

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


if __name__ == "__main__":
    main()
