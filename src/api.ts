import { callable } from "@decky/api";

export type GameStatus = {
  name: string;
  product_code: string;
  running: boolean;
  custom: boolean;
  patch: "up_to_date" | "update_needed" | "downloading" | "unknown";
};

export type Status = {
  launcher_running: boolean;
  auto_close: boolean;
  launch_command: string;
  installed_build: number;
  running_build: number;
  shortcut: { name: string; starts_a_game: boolean } | null;
  games: GameStatus[];
  error: string | null;
};

export type UpdateResult = {
  ok: boolean;
  message: string;
  installed?: number;
  latest?: number | null;
  update_available?: boolean;
};

export const checkUpdate = callable<[], UpdateResult>("check_update");
export const installUpdate = callable<[], UpdateResult>("install_update");
export const applyUpdate = callable<[], UpdateResult>("apply_update");
export const getStatus = callable<[], Status>("get_status");
export const launchBattlenet = callable<[], string | null>("launch_battlenet");
export const play = callable<[code: string], string | null>("play");
export const closeLauncher = callable<[], number>("close_launcher");
export const setAutoClose = callable<[value: boolean], void>("set_auto_close");
export const saveSample = callable<[], string>("save_sample");
export const setLaunchCommand = callable<[command: string], void>("set_launch_command");
export const addGame = callable<[name: string, code: string, proc: string], string | null>("add_game");
export const removeGame = callable<[code: string], void>("remove_game");
