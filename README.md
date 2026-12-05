<div align="center">

![Steam Presence Banner](https://user-images.githubusercontent.com/47639983/212717243-8325d457-5eb3-4948-ab45-865a763445c3.png)

# Steam Presence

**Fetch your current Steam game, rich presence, reviews, and local apps — and display them as Discord Rich Presence.**

*A maintained & enhanced fork of [JustTemmie/steam-presence](https://github.com/JustTemmie/steam-presence)*

<p>
  <a href="https://github.com/itachi1621/steam-presence/commits/main">
    <img src="https://img.shields.io/github/last-commit/itachi1621/steam-presence?style=for-the-badge&logo=github" alt="Last Commit" />
  </a>
  <a href="https://github.com/itachi1621/steam-presence/stargazers">
    <img src="https://img.shields.io/github/stars/itachi1621/steam-presence?style=for-the-badge&logo=github" alt="GitHub Stars" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/github/license/itachi1621/steam-presence?style=for-the-badge" alt="License" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.8%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/Platform-Linux%20%7C%20macOS%20%7C%20Windows-5865F2?style=for-the-badge" alt="Platforms" />
</p>

<p>
  <a href="#-whats-new-in-this-fork">What's New</a> •
  <a href="#-showcase">Showcase</a> •
  <a href="#-how-it-works">How It Works</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-configuration">Configuration</a> •
  <a href="#-run-on-startup">Auto-Start</a> •
  <a href="#-credits--license">Credits</a>
</p>

</div>

---

## ✨ What's New in This Fork

This fork builds on [JustTemmie/steam-presence](https://github.com/JustTemmie/steam-presence) with reliability, performance, and Discord API improvements:

| Improvement | Details |
| :--- | :--- |
| 🏷️ **Real Game Titles on Fallback Games** | Uses `pypresence 4.6` (`name` & `status_display_type`) so unlisted or niche games display their **actual title** instead of a generic *"a game on steam"*. |
| ⚡ **Discord API v10 & 12-Hour Local Cache** | Migrated to Discord's `v10` endpoints and caches Discord's detectable games list for 12 hours, matching by **Steam App ID (`third_party_skus`)** first and normalized titles/aliases second. |
| 🔒 **Single Persistent HTTP/TLS Session** | Reuses a pooled `requests.Session` with automatic retries/backoff and clean recovery from stale connections or TLS errors (while isolating web-scraping cookies). |
| 📂 **Smarter File Reading** | Tracks modification timestamps (`mtime`) so `config.json` and `data/customGameIDs.json` are only re-read from disk when they actually change. |
| 🌍 **Localized Steam Store Pricing** | Supports `STEAM_STORE_REGION` (e.g. `us`, `gb`, `eu`, `ca`, `jp`) for the Steam store button, showing live discounts while ignoring `0%` discounts. |
| 🔄 **Automatic Service Recovery** | Updated `steam-presence.service` and `installer.sh` with `Restart=on-failure` (`RestartSec=10`) so the background daemon recovers automatically after unexpected exits or RPC drops. |

---

## 🎯 Features

- 🎮 **Steam → Discord Rich Presence** — Automatically syncs your active Steam game, elapsed playtime, and cover art to Discord.
- 💬 **Steam Enhanced Rich Presence** — Pulls in-game status details from Steam (e.g., *"Battling out of Elysium"* in Hades or *"Browsing Menus"* in BTD6).
- 🖼️ **High-Res Cover Art** — Supports [SteamGridDB](https://www.steamgriddb.com/) icons with local caching (`data/icons.txt`), Discord app icons, and Steam Store fallback artwork.
- 💻 **Local Applications & Games** — Detects locally running programs/games (like Minecraft or browsers) via process scanning.
- 🛒 **Store Button & Reviews** — Optionally displays Steam review scores and a clickable Steam Store button with localized pricing.
- 🎛️ **Live Config Reloading & Filtering** — Edit `config.json` on the fly without restarting, plus full `BLACKLIST`, `WHITELIST`, custom icons, custom Discord App IDs, and game overwrite support.
- 👥 **Multi-Account Support** — Monitor one or multiple Steam accounts in priority order.

---

## 📸 Showcase

| Steam Game Detection | Store Art Fallback | Local App Detection |
| :---: | :---: | :---: |
| ![Playing BTD6 with Steam Presence](readmeimages/example1.png) | ![Playing Snake vs Snake with Steam Presence](readmeimages/example2.png) | ![Playing a local app](readmeimages/example3.png) |
| Playing *Bloons TD 6* with matched Discord game & cover art. | Niche titles fall back to Steam store art (and override the fallback title with `pypresence 4.6+`). | Tracking a locally running application outside of Steam. |

<div align="center">

![Steam Enhanced Rich Presence Example](https://user-images.githubusercontent.com/47639983/237048939-d08c1b01-f85a-40d5-928e-df3e88116063.png)

*Steam Enhanced Rich Presence in action (e.g. "Browsing Menus").*

</div>

---

## 🤔 How It Works

Discord's built-in game detection often struggles on **Linux** (games running through Proton/Wine frequently appear as generic wrappers like `pr-wrap`), and keeping Discord running constantly on a **Steam Deck** drains battery life.

**Steam Presence** solves this by querying the Steam Web API and pushing your status to a local Discord client—either on your gaming PC/Deck or on another always-on machine (desktop, Mac, or home server) where Discord is open.

```mermaid
flowchart LR
    A["🎮 Steam Deck / Gaming PC<br/>(Launches Game)"] --> B["☁️ Steam Web API"]
    B -->|"Polled every 30s"| C["🐍 steam-presence<br/>(PC / Mac / Server / Deck)"]
    C -->|"Local Discord RPC"| D["💬 Discord Client"]
    D --> E["👀 Friends see your<br/>Rich Presence"]
```

> [!NOTE]
> Discord RPC requires a running Discord desktop client on the **same machine** where `steam-presence` runs. If you run `steam-presence` directly on a Steam Deck, Discord must remain open in the background; alternatively, run both `steam-presence` and Discord on another computer while gaming on your Deck.

---

## 📋 Requirements

- **Python 3.8+** and `pip`
- A **non-limited (verified) Steam account** (Steam requires at least $5 USD spent to generate a Web API key)
- Your Steam profile's **Game Details** set to **Public** and your Steam status set to **Online**
- **Discord desktop client** running on the host machine

---

## 🚀 Quick Start

### 1. Clone the repository

```sh
git clone https://github.com/itachi1621/steam-presence.git
cd steam-presence
```

### 2. Install dependencies

```sh
python3 -m pip install -r requirements.txt
```

> [!TIP]
> Using a virtual environment (or running `./installer.sh` on Linux/macOS) is recommended to keep dependencies isolated and ensure `pypresence == 4.6` is installed.

### 3. Create `config.json`

Copy `exampleconfig.json` or create a minimal `config.json` next to `main.py`:

```json
{
    "STEAM_API_KEY": "YOUR_STEAM_WEB_API_KEY",
    "USER_IDS": "YOUR_STEAMID64"
}
```

- Get your `STEAM_API_KEY` → [Steam Web API Key](#steam-web-api-key)
- Find your `USER_IDS` → [Steam User IDs](#steam-user-ids)

### 4. Run it

```sh
python3 main.py
```

When everything is configured properly, you will see `everything is ready!` in the console.

> [!TIP]
> Want it to start automatically on boot? Jump to [Run on Startup](#-run-on-startup) for the Linux/macOS installer, `systemd` service, `cron`, or NixOS flake instructions.

---

## ⚙️ Configuration

On first run, `steam-presence` automatically creates a `data/` directory for cache and mapping files (`data/icons.txt`, `data/games.txt`, `data/customGameIDs.json`, and `data/meta.json`). Any changes made to `config.json` are picked up automatically—no restart required.

### Full `config.json` Reference

You only need to include keys you want to override from the defaults:

```json
{
    "STEAM_API_KEY": "STEAM_API_KEY",
    "USER_IDS": "USER_ID",

    "DISCORD_APPLICATION_ID": "869994714093465680",

    "FETCH_STEAM_RICH_PRESENCE": true,
    "FETCH_STEAM_REVIEWS": false,
    "ADD_STEAM_STORE_BUTTON": false,
    "STEAM_STORE_REGION": "us",

    "WEB_SCRAPE": false,

    "COVER_ART": {
        "STEAM_GRID_DB": {
            "ENABLED": false,
            "STEAM_GRID_API_KEY": "STEAM_GRID_API_KEY"
        },
        "USE_STEAM_STORE_FALLBACK": true
    },

    "LOCAL_GAMES": {
        "ENABLED": false,
        "LOCAL_DISCORD_APPLICATION_ID": "1062648118375616594",
        "GAMES": [
            "processName1",
            "processName2"
        ]
    },

    "GAME_OVERWRITE": {
        "ENABLED": false,
        "NAME": "Breath of the Wild, now on Steam!",
        "SECONDS_SINCE_START": 0
    },

    "CUSTOM_ICON": {
        "ENABLED": false,
        "URL": "https://raw.githubusercontent.com/itachi1621/steam-presence/main/readmeimages/defaulticon.png",
        "TEXT": "Steam Presence on Discord"
    },

    "BLACKLIST": [
        "game1",
        "game2"
    ],

    "WHITELIST": []
}
```

### Quick Options Overview

| Option | Default | Description |
| :--- | :--- | :--- |
| [`STEAM_API_KEY`](#steam-web-api-key) | *Required* | Your Steam Web API key. |
| [`USER_IDS`](#steam-user-ids) | *Required* | Single SteamID64, comma-separated string, or JSON array of IDs. |
| [`DISCORD_APPLICATION_ID`](#discord-application-id) | `"869994714093465680"` | Fallback Discord App ID when a game isn't in Discord's catalog. |
| [`FETCH_STEAM_RICH_PRESENCE`](#fetch-steam-rich-presence) | `true` | Fetch Steam's in-game enhanced rich presence text. |
| [`FETCH_STEAM_REVIEWS`](#fetch-steam-reviews) | `false` | Display the game's Steam review rating & percentage. |
| [`ADD_STEAM_STORE_BUTTON`](#steam-store-button--region) | `false` | Add a clickable Steam Store button with live price & discount. |
| [`STEAM_STORE_REGION`](#steam-store-button--region) | `"us"` | Two-letter country/region code for store currency (e.g. `us`, `gb`, `eu`, `ca`). |
| [`WEB_SCRAPE`](#non-steam-games-web-scraping) | `false` | Detect non-Steam games launched via Steam using `cookies.txt`. |
| [`COVER_ART`](#cover-art) | SGDB `false`, Store `true` | Configure SteamGridDB artwork and Steam Store header fallback. |
| [`LOCAL_GAMES`](#local-games) | `false` | Track local non-Steam processes (e.g. Minecraft, browsers). |
| [`GAME_OVERWRITE`](#game-overwrite) | `false` | Manually force a custom game title & elapsed time. |
| [`CUSTOM_ICON`](#custom-icon) | `false` | Show a small custom badge icon in the bottom-right corner. |
| [`BLACKLIST` / `WHITELIST`](#blacklist--whitelist) | `[]` | Hide specific games or allow only specific games. |

---

### Steam Web API Key

1. Log in and register a key at [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey).
2. The **Domain Name** field does not matter—anything like `127.0.0.1` or `github.com` works fine.
3. Paste the generated key into `STEAM_API_KEY`.

### Steam User IDs

`USER_IDS` expects your **17-digit SteamID64** (not your vanity URL or display name).

The quickest way to look it up is via [SteamDB Calculator](https://steamdb.info/calculator/)—paste your profile URL and copy the ID from the resulting page URL:

![Finding your SteamID64 with SteamDB](readmeimages/steamDB.png)

> [!TIP]
> You can track **multiple Steam accounts** using either a comma-separated string (`"id1,id2"`) or a JSON array (`["id1", "id2"]`). Accounts are checked in order.

### Discord Application ID

Used as the fallback application when a game cannot be matched in Discord's detectable games catalog. With `pypresence 4.6`, this fork automatically overrides the displayed name with the actual game title, though you can still customize the fallback app:

- Use the built-in default `"869994714093465680"`, **or**
- Create your own app at the [Discord Developer Portal](https://discord.com/developers/applications/) (only the application name needs to be set) and copy its Application ID.

### Cover Art

Cover art is resolved in this order:
1. Local cache (`data/icons.txt`)
2. **SteamGridDB** (if enabled)
3. **Discord** official game icon (when a Discord App ID was matched)
4. **Steam Store** header image fallback (if enabled)

#### SteamGridDB (SGDB)

1. Generate an API key at [steamgriddb.com/profile/preferences/api](https://www.steamgriddb.com/profile/preferences/api).
2. Set `COVER_ART.STEAM_GRID_DB.ENABLED` to `true` and paste your key into `STEAM_GRID_API_KEY`.

#### Customizing Cached Icons (`data/icons.txt`)

Fetched SteamGridDB icons are cached in `data/icons.txt`. You can override any game's image or hover text manually using `game name=image_url||optional hover text`:

```text
hades=https://cdn2.steamgriddb.com/file/sgdb-cdn/icon/fe50ae64d08d4f8245aaabc55d1baf79/32/80x80.png||Art by DIGGRID on SteamGrid DB
deep rock galactic=https://cdn2.steamgriddb.com/file/sgdb-cdn/icon/fb508ef074ee78a0e58c68be06d8a2eb/32/256x256.png||Art by darklinkpower on SteamGrid DB
```

#### Steam Store Fallback

When `USE_STEAM_STORE_FALLBACK` is `true`, the script uses the game's Steam Store header image whenever no icon was found via SteamGridDB or Discord.

### Local Games

Scan for locally running games or applications outside of Steam by setting `LOCAL_GAMES.ENABLED` to `true`.

- **`LOCAL_DISCORD_APPLICATION_ID`**: Fallback Discord App ID for local apps (default `"1062648118375616594"`, or create your own at the [Discord Developer Portal](https://discord.com/developers/applications/)).
- **`GAMES`**: Case-insensitive process names to watch for:
  - **Linux / macOS**: `["minesweeper", "firefox-bin"]`
  - **Windows**: `["osu!.exe", "firefox.exe"]`
- Run `python3 runningApps.py` to print all currently running process names on your system.

#### Custom Display Names (`data/games.txt`)

Map raw process names to clean display names in `data/games.txt`:

```text
firefox-bin=Firefox Web Browser
steam=Steam Store
```

### Fetch Steam Rich Presence

Enabled by default (`"FETCH_STEAM_RICH_PRESENCE": true`). Pulls Steam's "enhanced rich presence" text (e.g., current level, menu, or match status) from your Steam miniprofile for games that support it.

### Fetch Steam Reviews

Set `"FETCH_STEAM_REVIEWS": true` to display the game's Steam review summary (e.g., `Overwhelmingly Positive - 97.45%`) in your Discord presence.

### Steam Store Button & Region

Set `"ADD_STEAM_STORE_BUTTON": true` to attach a button linking directly to the game's Steam Store page, including its price (or `Free`) and active discount percentage.

Set `"STEAM_STORE_REGION"` to any 2-letter Steam store country code (default `"us"`, e.g. `"gb"`, `"ca"`, `"de"`, `"jp"`, `"au"`) to localize the displayed currency and price.

### Non-Steam Games (Web Scraping)

> [!WARNING]
> Steam's Web API does not expose non-Steam games. Enabling `WEB_SCRAPE` works around this by scraping your Steam profile page using exported session cookies, which typically expire after **~1 week** and must be refreshed periodically.

1. Install the [cookies.txt Firefox add-on](https://addons.mozilla.org/en-US/firefox/addon/cookies-txt/).
2. Visit your Steam profile while logged in, export the cookies as `cookies.txt`, and place it in the same directory as `main.py`.
3. Set `"WEB_SCRAPE": true` in `config.json`.

> [!NOTE]
> If you monitor multiple Steam accounts, web scraping can detect non-Steam games for any listed user who is friends with the cookie's account.

### Game Overwrite

Force a specific game name to appear on your Discord profile even when nothing is running:

```json
"GAME_OVERWRITE": {
    "ENABLED": true,
    "NAME": "Hollow Knight: Silksong",
    "SECONDS_SINCE_START": 0
}
```

- `SECONDS_SINCE_START`: Offset elapsed time in seconds (e.g. `7200` to show 2 hours played; capped at 24 hours by Discord).

### Custom Icon

Adds a small badge image to the bottom-right corner of the Rich Presence cover art:

```json
"CUSTOM_ICON": {
    "ENABLED": true,
    "URL": "https://raw.githubusercontent.com/itachi1621/steam-presence/main/readmeimages/defaulticon.png",
    "TEXT": "Steam Presence on Discord"
}
```

### Custom Game IDs (`data/customGameIDs.json`)

Manually map any game (Steam or local) to a specific Discord Application ID by editing `data/customGameIDs.json` (checked first before Discord's catalog, and automatically reloaded on save):

```json
{
    "Firefox": 1065236154477203456,
    "Godot Engine": 1065241036932268073,
    "Beaver Clicker": 1065249144853254245
}
```

Create applications for any custom titles in the [Discord Developer Portal](https://discord.com/developers/applications/)—only the application name is required.

![Discord Developer Portal Application ID](https://user-images.githubusercontent.com/47639983/213175355-a082bfc3-3083-4e76-9747-d2cda4f18790.png)

### Blacklist & Whitelist

Both lists are **case-insensitive** and match the full game name:

- **`BLACKLIST`**: Games listed here will never trigger Discord Rich Presence.
- **`WHITELIST`**: When non-empty, **only** games listed here will trigger Discord Rich Presence. Leave as `[]` to allow all games.

```json
"BLACKLIST": [
    "Hades",
    "Deep Rock Galactic"
],
"WHITELIST": []
```

---

## 🔄 Run on Startup

### Automatic Installer (Linux & macOS)

Make sure `config.json` exists in the repo folder, then run:

```sh
./installer.sh
```

This creates a Python virtual environment, installs dependencies from `requirements.txt`, and configures auto-start (`systemd --user` on Linux or `launchd` on macOS).

To remove the background service and virtual environment later:

```sh
./uninstall.sh
```

### Manual `systemd` Service (Linux / Steam Deck)

See the step-by-step instructions inside [`steam-presence.service`](steam-presence.service). It includes automatic crash recovery (`Restart=on-failure`, `RestartSec=10`) and works in Steam Deck Gaming Mode as long as Discord is running in the background.

### Linux Without `systemd` (`cron` + `screen`)

1. Create a `startup.sh` script (update `/home/USER/steam-presence` to match your path):
   ```sh
   #!/bin/bash
   screen -dmS steamPresence bash -c 'python3 /home/USER/steam-presence/main.py'
   ```
2. Make it executable:
   ```sh
   chmod +x startup.sh
   ```
3. Add it to your crontab (`crontab -e`):
   ```cron
   @reboot /home/USER/startup.sh
   ```

### Nix / NixOS

If you use Nix flakes, this repository provides a package and a NixOS user service module.

1. Add the flake input:
   ```nix
   {
     inputs = {
       steam-presence = {
         url = "github:itachi1621/steam-presence";
         inputs.nixpkgs.follows = "nixpkgs";
       };
     };
   }
   ```

2. Enable the NixOS module:
   ```nix
   {
     imports = [ inputs.steam-presence.nixosModules.steam-presence ];

     programs.steam = {
       presence = {
         enable = true;
         # Either set the key directly (not recommended) or via file/secret
         # steamApiKey = "YOUR_STEAM_WEB_API_KEY";
         steamApiKeyFile = "/run/secrets/steam_api_key"; # e.g. from agenix/sops
         userIds = [ "YOUR_STEAMID64" ];
       };
     };
   }
   ```

All available NixOS options are documented in [`nix/nixos-modules/steam-presence.nix`](nix/nixos-modules/steam-presence.nix).

---

## 🤝 Credits & License

- **Original Project**: Created by [JustTemmie](https://github.com/JustTemmie/steam-presence) and [contributors](https://github.com/JustTemmie/steam-presence/graphs/contributors).
- **This Fork**: Maintained by [itachi1621](https://github.com/itachi1621/steam-presence).
- **Issues & Contributions**: Found a bug or have a suggestion for this fork? Feel free to [open an issue](https://github.com/itachi1621/steam-presence/issues) or submit a pull request!
- **License**: Released under the [MIT License](LICENSE).
