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

1. In **Settings** in the panel, enter the command that starts Battle.net, then
   select **Save launch command**. The right command depends on how you
   installed Battle.net on the Deck. Test candidates in a terminal first. The
   command must start Battle.net and accept `--exec="launch wow"` to start WoW.
2. Select **Play World of Warcraft**.

## Known limits

- Patch status always shows "unknown" for now. Battle.net has no public way to
  read it, and this plugin needs a sample from a real Deck to find one.
- Only World of Warcraft is built in. Other games are added by hand
  (name, Battle.net product code, program name) until automatic detection is
  added.
- Not yet tested on a Steam Deck.

## Develop

Python tests (run on any computer with Python 3.10 or later):

    pip install pytest
    pytest

Build the panel:

    pnpm install
    pnpm build
