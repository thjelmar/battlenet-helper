# Send Battle.net's data to the builder

This gives the plugin's builder a sample to work out patch status and
automatic game detection. You do it with the controller. No terminal is needed.

The sample holds only:

- `product.db`, the file where Battle.net lists your installed games.
- A list of file names and sizes.
- A list of the Battle.net and WoW programs that are running.

It never includes `Battle.net.config`, which can contain your saved account
name.

## Steps

1. In Gaming Mode, start Battle.net and then World of Warcraft. Wait until the
   character screen shows. Then return to Battle.net's panel: press the
   **Steam** button, then open Quick Access with the **...** button.
   This lets the sample record the running program names.
2. Open **Battle.net Helper**, scroll to **Settings** and select
   **Save sample for builder**.
3. The panel shows "Saved" and the file path, `bnet-sample.zip` in your home
   folder. If it says it could not find `product.db`, open Battle.net once,
   then try again.
4. Press the **Steam** button, then choose **Power > Switch to Desktop**.
5. Open **Dolphin** (the file manager). The home folder shows first. Drag
   `bnet-sample.zip` onto a USB drive. You can also open the browser, sign in
   to your email and attach the file.
6. Move the zip to your PC. Tell the builder where it is. Don't upload it to
   the plugin's GitHub page.
