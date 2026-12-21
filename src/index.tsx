import {
  ButtonItem,
  PanelSection,
  PanelSectionRow,
  TextField,
  ToggleField,
  staticClasses,
} from "@decky/ui";
import { definePlugin, toaster } from "@decky/api";
import { useCallback, useEffect, useState } from "react";
import { FaGamepad } from "react-icons/fa";
import {
  Status,
  UpdateResult,
  addGame,
  applyUpdate,
  checkUpdate,
  closeLauncher,
  installUpdate,
  getStatus,
  launchBattlenet,
  play,
  removeGame,
  saveSample,
  setAutoClose,
  setLaunchCommand,
} from "./api";

const PATCH_TEXT: Record<string, string> = {
  up_to_date: "up to date",
  update_needed: "update needed",
  downloading: "downloading",
  unknown: "patch status unknown",
};

// Build numbers look like 202612211530 (year, month, day, hour, minute).
function formatBuild(build: number): string {
  const s = String(build);
  if (s.length !== 12) return build ? `build ${s}` : "unknown (installed by hand)";
  return `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)} ${s.slice(8, 10)}:${s.slice(10, 12)}`;
}

function Content() {
  const [update, setUpdate] = useState<UpdateResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<Status | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [command, setCommand] = useState("");
  const [commandLoaded, setCommandLoaded] = useState(false);
  const [newName, setNewName] = useState("");
  const [newCode, setNewCode] = useState("");
  const [newProc, setNewProc] = useState("");

  const refresh = useCallback(async () => {
    const s = await getStatus();
    setStatus(s);
    if (!commandLoaded) {
      setCommand(s.launch_command);
      setCommandLoaded(true);
    }
  }, [commandLoaded]);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 3000);
    return () => clearInterval(id);
  }, [refresh]);

  const run = async (action: () => Promise<string | null | void | number>) => {
    const result = await action();
    setMessage(typeof result === "string" ? result : null);
    if (typeof result === "string") {
      toaster.toast({ title: "Battle.net Helper", body: result });
    }
    refresh();
  };

  if (!status) {
    return <PanelSection title="Battle.net Helper">Loading...</PanelSection>;
  }

  // A saved update waiting to be applied, or a newer one waiting to be installed.
  const updateReady = status.installed_build > status.running_build;
  const installable = !!update?.update_available && (update.latest ?? 0) > status.installed_build;

  return (
    <>
      <PanelSection title="Battle.net">
        {status.error && <PanelSectionRow>Error: {status.error}</PanelSectionRow>}
        {message && <PanelSectionRow>{message}</PanelSectionRow>}
        <PanelSectionRow>
          Launcher: {status.launcher_running ? "running" : "not running"}
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => run(launchBattlenet)}>
            Launch Battle.net
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => run(closeLauncher)}>
            Close launcher
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label="Close launcher when a game starts"
            checked={status.auto_close}
            onChange={async (v) => {
              await setAutoClose(v);
              refresh();
            }}
          />
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Games">
        {status.games.map((g) => (
          <PanelSectionRow key={g.product_code}>
            <ButtonItem
              layout="below"
              description={`${g.running ? "running" : "not running"}, ${PATCH_TEXT[g.patch]}`}
              onClick={() => run(() => play(g.product_code))}
            >
              Play {g.name}
            </ButtonItem>
            {g.custom && (
              <ButtonItem
                layout="below"
                onClick={async () => {
                  await removeGame(g.product_code);
                  refresh();
                }}
              >
                Remove {g.name}
              </ButtonItem>
            )}
          </PanelSectionRow>
        ))}
      </PanelSection>

      <PanelSection title="Updates">
        <PanelSectionRow>Running version: {formatBuild(status.running_build)}</PanelSectionRow>
        {updateReady && (
          <>
            <PanelSectionRow>
              Update ready: {formatBuild(status.installed_build)}
            </PanelSectionRow>
            <PanelSectionRow>
              <ButtonItem
                layout="below"
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  const r = await applyUpdate();
                  setUpdate(r);
                  setBusy(false);
                  toaster.toast({ title: "Battle.net Helper", body: r.message });
                  refresh();
                }}
              >
                Apply update now
              </ButtonItem>
            </PanelSectionRow>
          </>
        )}
        {update && <PanelSectionRow>{update.message}</PanelSectionRow>}
        {!updateReady && !installable && (
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              const r = await checkUpdate();
              setUpdate(r);
              setBusy(false);
              toaster.toast({ title: "Battle.net Helper", body: r.message });
            }}
          >
            Check for update
          </ButtonItem>
        </PanelSectionRow>
        )}
        {installable && (
          <PanelSectionRow>
            <ButtonItem
              layout="below"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                const r = await installUpdate();
                setUpdate(r);
                setBusy(false);
                toaster.toast({ title: "Battle.net Helper", body: r.message });
              }}
            >
              Install update
            </ButtonItem>
          </PanelSectionRow>
        )}
      </PanelSection>

      <PanelSection title="Settings">
        <PanelSectionRow>
          {status.launch_command
            ? "Using your launch command."
            : status.shortcut
              ? `Starts Battle.net with your Steam shortcut "${status.shortcut.name}"` +
                (status.shortcut.starts_a_game ? " (it also starts a game)." : ".")
              : "No Battle.net shortcut found in Steam. Enter a launch command below."}
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField
            label="Launch command (leave empty for automatic)"
            value={command}
            onChange={(e) => setCommand(e.target.value)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            onClick={async () => {
              await setLaunchCommand(command);
              toaster.toast({ title: "Battle.net Helper", body: "Launch command saved" });
              refresh();
            }}
          >
            Save launch command
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField label="Add game: name" value={newName} onChange={(e) => setNewName(e.target.value)} />
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField label="Product code (for example fenris)" value={newCode} onChange={(e) => setNewCode(e.target.value)} />
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField label="Program name (for example Diablo IV.exe)" value={newProc} onChange={(e) => setNewProc(e.target.value)} />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            onClick={() =>
              run(async () => {
                const err = await addGame(newName, newCode, newProc);
                if (!err) {
                  setNewName("");
                  setNewCode("");
                  setNewProc("");
                }
                return err;
              })
            }
          >
            Add game
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            description="Saves bnet-sample.zip in your home folder to send to the builder"
            onClick={() => run(saveSample)}
          >
            Save sample for builder
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}

export default definePlugin(() => ({
  name: "Battle.net Helper",
  titleView: <div className={staticClasses.Title}>Battle.net Helper</div>,
  content: <Content />,
  icon: <FaGamepad />,
  onDismount() {},
}));
