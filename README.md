# Battle.net Helper

A Decky Loader plugin for the Steam Deck. It adds a panel to the Quick Access
menu (the **...** button) in Gaming Mode. From the panel you can:

- Start Battle.net.
- Start a Battle.net game, such as World of Warcraft, with one button.
- Close the Battle.net launcher automatically once a game starts.
- Add other Battle.net games by hand.

It never types or stores your password. Sign in to Battle.net once and keep
"keep me logged in" turned on.

## Install on your Steam Deck

You need [Decky Loader](https://decky.xyz) installed on the Deck first.

You can do all of this with the controller. No terminal is needed.

1. In the Deck's browser, open the `release` folder in this repository and
   download `Battle.net-Helper.zip`. Don't unzip it.
2. Open Quick Access, then the Decky (plug) icon, then the **gear** icon
   (Decky settings).
3. Under **General**, turn on **Developer mode**.
4. Open the new **Developer** page and choose **Install Plugin from ZIP**.
   Pick `Battle.net-Helper.zip` in your **Downloads** folder.
5. Battle.net Helper now appears in the Decky list.

To update the plugin, remove the old copy first (Decky list, **Battle.net
Helper**, then the **menu** button, then **Uninstall**), and install the new ZIP.

## First-time setup

The plugin finds your installed games by itself, and starts Battle.net with
the Battle.net shortcut already in your Steam library (for example the one
NonSteamLaunchers made). It prefers a shortcut that doesn't also start a game.
To send a game to Battle.net, it copies the exact Proton setup of the running
Battle.net, so the Proton version always matches your prefix.

1. Open Quick Access, then **Battle.net Helper**.
2. In **Settings**, the panel names the Steam shortcut it will use. If it says
   none was found, add Battle.net to Steam, or enter a launch command and
   select **Save launch command**.
3. Under **Games**, select **Play** next to the game you want.

## Known limits

- Patch status always shows "unknown" for now. Battle.net has no public way to
  read it, and this plugin needs more data from a real Deck to find one.
- Game detection works from Battle.net's own install list. The program names
  for Diablo IV and Hearthstone are best guesses until tested on a Deck.
- The "close launcher" feature only closes a process named `Battle.net.exe`.
  It needs testing on a Deck while the Battle.net window is open.
- Not yet tested on a Steam Deck.

## Develop

Python tests (run on any computer with Python 3.10 or later):

    pip install pytest
    pytest

Build the panel:

    pnpm install
    pnpm build
