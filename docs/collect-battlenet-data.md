# Copy Battle.net's data from your Steam Deck

This gives the plugin's builder a sample to work out patch status and
automatic game detection. It takes about 10 minutes.

You copy only two things:

- `product.db`, the file where Battle.net lists your installed games.
- Two small text files that list file names and running programs.

Don't copy `Battle.net.config`. It can contain your saved account name.

## Before you start

1. Press the **Steam** button, then choose **Power > Switch to Desktop**.
2. Open Battle.net and sign in. Leave it running.
3. Start World of Warcraft, wait until the character screen shows, then
   return to the desktop. This lets the sample include the running programs.

## Steps

1. Open **Konsole** (the terminal) from the application menu.
2. Find the file. Run this command. It searches the usual places and prints
   one or more paths that end in `product.db`:

   ```
   find ~/.local/share/Steam/steamapps/compatdata ~/Games ~/.var -iname product.db 2>/dev/null
   ```

   If it prints nothing, tell the builder how you installed Battle.net and stop here.
3. Make a folder for the sample:

   ```
   mkdir ~/bnet-sample
   ```
4. Copy the file. Replace `PATH-FROM-STEP-2` with the path that step printed.
   Keep the quote marks:

   ```
   cp "PATH-FROM-STEP-2" ~/bnet-sample/
   ```
5. Save a list of the file names in the same folder. Replace `AGENT-FOLDER` with
   the path from step 2, without the final `/product.db`:

   ```
   ls -lR "AGENT-FOLDER" > ~/bnet-sample/agent-files.txt
   ```
6. Save a list of running programs:

   ```
   ps -eo args | grep -i -E "battle.net|wow" > ~/bnet-sample/processes.txt
   ```
7. Pack the folder into one file. You should see `bnet-sample.zip` appear in
   your home folder:

   ```
   cd ~ && zip -r bnet-sample.zip bnet-sample
   ```
8. Move `bnet-sample.zip` to your PC with a USB drive, or send it to yourself
   in an email. Don't upload it to the plugin's GitHub page. Then tell the
   builder where the file is on your PC.

## What the builder looks at

- `product.db` shows which games are installed and their product codes.
- `agent-files.txt` shows where Battle.net keeps update information.
- `processes.txt` shows the exact program names to watch, such as `Wow.exe`.
